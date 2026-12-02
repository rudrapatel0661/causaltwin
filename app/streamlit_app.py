"""CausalTwin dashboard.

    streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # repo root, for Streamlit Cloud

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from app import backend as B
from app import polish as P
from app import svg as V
from app import theme as T
from explain.text import action_text
from recommend.search import DEFAULT_LIMITS

st.set_page_config(page_title="CausalTwin", page_icon="🏭", layout="wide")
st.markdown(T.CSS, unsafe_allow_html=True)
st.markdown(P.EXTRA_CSS, unsafe_allow_html=True)
st.markdown(P.COLOR_CSS, unsafe_allow_html=True)


def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


_PLOTLY_ARGS = inspect.signature(st.plotly_chart).parameters
# Stretch charts to the column width on both old and new Streamlit versions.
_STRETCH = {"width": "stretch"} if "width" in _PLOTLY_ARGS else {"use_container_width": True}


def chart(fig):
    st.plotly_chart(fig, theme=None, **_STRETCH)


# ---------------------------------------------------------------- cached computations
@st.cache_resource(show_spinner="Learning cause and effect from last week's data (about 10 s)...")
def load():
    world = B.make_world()
    twin = B.make_twin(world)
    return world, twin, B.correlated_non_causes(world, twin)


WORLD, TWIN, DECOYS = load()


@st.cache_data(show_spinner=False)
def landing_stats():
    """Proof points for the landing section, all computed by the evaluation scripts."""
    E = B.evaluation_tables()
    s = TWIN.discovery_score
    stats = [("Discovery", f"{s['found_edges']}/{s['true_edges']}",
              "true causes found from sensor data alone, with no false links" if not s["false_positives"]
              else "true causes found from sensor data alone", T.BLUE)]
    cv = E.get("causal_vs_naive_summary.csv")
    if cv is not None:
        cv = cv.set_index("method")
        stats.append(("What-if", f"{cv.loc['causaltwin', 'mean_abs_error_pp']:.1f} pts",
                      f"average error on an unseen week; ordinary ML: {cv.loc['naive_ml', 'mean_abs_error_pp']:.1f} pts",
                      T.GREEN))
        stats.append(("Direction", f"{cv.loc['causaltwin', 'direction_correct']:.0%}",
                      f"of changes predicted in the right direction; ordinary ML: "
                      f"{cv.loc['naive_ml', 'direction_correct']:.0%}", T.BLUE))
    bm = E.get("discovery_benchmark.csv")
    if bm is not None:
        stats.append(("Decoy test", f"{int(bm.decoy_causes_something.sum())}/{len(bm)}",
                      "new simulated weeks in which the correlated exhaust fan fooled it", T.GREEN))
    return stats


LANDING = landing_stats()


@st.cache_data(show_spinner=False)
def status(t0: int):
    s = B.plant_status(WORLD, TWIN, t0)
    return s, B.why_chain(TWIN, s)


@st.cache_data(show_spinner=False)
def whatif(t0: int, oven: int, conveyor: int, mixer: int, fan: int, truth: bool):
    do = {"oven_temp": oven / 100, "conveyor_speed": conveyor / 100,
          "mixer_speed": mixer / 100, "fan_speed": fan / 100}
    return B.whatif(WORLD, TWIN, t0, do, with_truth=truth)


@st.cache_data(show_spinner="Searching for the smallest fix...")
def recommendation(t0: int, target: float):
    return B.recommend(WORLD, TWIN, t0, target)


@st.cache_data(show_spinner="Re-learning on 20 resampled histories and running the placebo test...")
def confidence(t0: int, target: float):
    return B.recommend_confidence(WORLD, TWIN, t0, recommendation(t0, target)["rec"])


@st.cache_data(show_spinner=False)
def verify(t0: int, do_items: tuple):
    return B.verify_in_simulator(WORLD, t0, dict(do_items))


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### Moment to inspect")
    mode = st.radio("Moment to inspect", list(B.PRESETS) + ["Choose a time"], label_visibility="collapsed")
    if mode == "Choose a time":
        t0 = st.slider("Minute of the week", 400, len(WORLD.test.frame) - 40, 2500, step=10)
    else:
        t0 = B.PRESETS[mode]
    st.caption("The twin learned from last week (1 to 7 Nov) and sees only data before this moment.")
    st.markdown("### Target")
    target = st.slider("Acceptable failure rate", 1, 20, 5, format="%d%%") / 100
    st.markdown("### Check the twin")
    reveal = st.toggle("Show the simulator's true answers", value=False,
                       help="The plant is simulated, so every prediction can be checked against the real outcome.")
    st.caption("All data is simulated by `sim/factory.py`. Built for SNH'26, challenge SNH-AI-01.")

# ---------------------------------------------------------------- hero + why-chain
S, CHAIN = status(t0)
R = recommendation(t0, target)
rec = R["rec"]
fix_text = action_text(rec.best.do) if rec.best else ("No change needed" if rec.status == "no_action" else "")
if rec.status == "partial":
    fix_text = "Call maintenance" + (f". Stop-gap: {fix_text.lower()}" if fix_text else "")

html(P.navbar(S["time"], S["risk_next30"], target))
html(P.landing(LANDING))
if S["risk_next30"] > target:
    html("<div class='ct-haz ct-rise'></div>")
html(P.rise(V.mimic(S, CHAIN, rec, DECOYS, target), 0.1))
html(P.rise(T.cause_chain(CHAIN, DECOYS, fix_text, rec.best.risk_with if rec.best else None, rec.status, target), 0.2))

label, tone = T.risk_tone(S["risk_next30"], target)
hidden_names = ", ".join(T.NAMES.get(v, v).lower() for v in S["hidden"]) or "none detected"
abnormal_names = ", ".join(T.NAMES.get(v, v).lower() for v in S["abnormal"]) or "all in normal range"
html(P.readouts(P.tank(S["risk_next30"], target), T.strip([
    ("Failed minutes, last hour", str(S["failures_last_hour"]), "of 60", T.INK),
    ("Unmeasured causes", str(len(S["hidden"])), hidden_names, "#B58F00" if S["hidden"] else T.INK),
    ("Signals out of range", str(len(S["abnormal"])), abnormal_names, T.INK),
])))
if reveal:
    sc = B.scenario_at(t0)
    story = B.SCENARIOS[sc]["story"] if sc in B.SCENARIOS else "No fault is active."
    html(T.note(f"Simulator's truth for this moment: {story}"))

tabs = st.tabs(["Live line", "Cause map", "What-if", "Fix", "Evidence"])

# ================================================================ LIVE LINE
with tabs[0]:
    c1, c2 = st.columns([3, 1])
    with c1:
        default = ["oven_temp", "fan_speed", "core_temp", "vibration"]
        options = [v for v in TWIN.model.variables if v != "failure"]
        chosen = st.multiselect("Signals", options, default=default, format_func=lambda v: B.LABELS.get(v, v))
    with c2:
        hours = st.select_slider("Look back", options=[2, 6, 12, 24], value=6, format_func=lambda h: f"{h} hours")
    win = B.window(WORLD, t0, hours * 60)
    rows = len(chosen) + 1
    fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.035,
                        subplot_titles=[B.LABELS.get(v, v) for v in chosen] + ["Failed minutes"])
    for i, v in enumerate(chosen, start=1):
        color = T.RED if v in S["abnormal"] else T.STAGE.get(v, T.BLUE)
        fig.add_trace(go.Scatter(x=win.index, y=win[v], mode="lines", name=B.LABELS.get(v, v),
                                 line=dict(width=1.6, color=color)), row=i, col=1)
    fails = win[win["failure"] == 1]
    fig.add_trace(go.Scatter(x=fails.index, y=np.ones(len(fails)), mode="markers", name="failure",
                             marker=dict(color=T.FAIL, size=9, symbol="line-ns-open", line=dict(width=2))),
                  row=rows, col=1)
    fig.update_yaxes(showticklabels=False, row=rows, col=1)
    ev = B.events_in(WORLD, t0, hours * 60)
    for ts in ev.timestamp:
        fig.add_vline(x=ts, line_width=1, line_dash="dot", line_color=T.SENSOR, row="all", col=1)
    T.style(fig, height=150 * rows + 40, legend=False)
    fig.update_annotations(font=dict(color=T.INK, size=13), xanchor="left", x=0)
    chart(fig)
    st.caption("Red line = signal outside its normal range. Gold = exhaust fan (moves with failures, not a cause). "
               "Dotted lines mark logged events.")
    e1, e2 = st.columns([3, 2])
    with e1:
        st.markdown("#### Event log")
        if ev.empty:
            st.caption("No events in this window.")
        else:
            st.dataframe(ev.rename(columns={"timestamp": "time"}), hide_index=True)
    with e2:
        curve = S["risk_curve"] * 100
        f2 = go.Figure(go.Scatter(x=np.arange(1, len(curve) + 1), y=curve, mode="lines", fill="tozeroy",
                                  line=dict(color=tone, width=2), fillcolor="rgba(184,50,31,.12)"
                                  if tone == T.FAIL else "rgba(46,107,69,.10)"))
        f2.add_hline(y=target * 100, line_dash="dash", line_color=T.SENSOR)
        T.style(f2, 260, "Forecast if nothing changes", legend=False)
        f2.update_xaxes(title="minutes ahead")
        f2.update_yaxes(title="failure rate %")
        chart(f2)


# ================================================================ CAUSE MAP
with tabs[1]:
    view = st.radio("View", ["Learned map", "How it changed over the week"], horizontal=True,
                    label_visibility="collapsed")
    if view == "Learned map":
        edges = B.edge_table(TWIN.graph, TWIN.stability, WORLD.truth if reveal else None)
        title = "Cause and effect learned from last week's sensors"
        if reveal:
            s = TWIN.discovery_score
            title += f". Against the true map: precision {s['precision']:.2f}, recall {s['recall']:.2f}"
        html(V.cause_map(edges, B.node_roles(TWIN.graph), TWIN.graph.variables, title))
        st.caption("Arrow width shows strength. Each tag shows the delay and how often the link was found in 20 "
                   "resampled histories. Blue stripe = a setting you can change; the prohibition sign marks a "
                   "setting with no path to failure."
                   + (" Green arrows are real links, red would be false links, dashed grey would be missed links."
                      if reveal else ""))
        with st.expander("All links as a table"):
            st.dataframe(edges.assign(strength=edges.strength.round(3)), hide_index=True)
    else:
        ends = B.rolling_ends(TWIN)
        end = st.select_slider("Map re-learned from the 48 hours ending at", options=ends, value=ends[-1],
                               format_func=lambda e: pd.Timestamp(e).strftime("%a %d %b, %H:%M"))
        html(V.cause_map(B.rolling_edges_at(TWIN, end), B.node_roles(TWIN.graph), TWIN.graph.variables,
                         "Cause map in this 48-hour window", show_stability=False))
        key = ["core_temp→failure", "vibration→failure", "oven_temp→core_temp", "fan_speed→failure"]
        wide = B.edge_strength_over_time(TWIN, key)
        colors = [T.ORANGE, T.PURPLE, T.TEAL, T.RED]
        f3 = go.Figure([go.Scatter(x=wide.index, y=wide[e], mode="lines+markers", name=e.replace("_", " "),
                                   line=dict(color=c, width=2, dash="dot" if e.startswith("fan") else "solid"),
                                   marker=dict(size=5)) for e, c in zip(key, colors)])
        f3.add_vline(x=pd.Timestamp(end), line_dash="dot", line_color=T.MUTED)
        T.style(f3, 320, "Link strength across last week (0 means not found)")
        chart(f3)
        st.caption("As the conveyor bearing wears, vibration → failure appears and grows. Core temp → failure "
                   "fades once the heat faults are over. The exhaust fan never links to failure.")


# ================================================================ WHAT-IF
with tabs[2]:
    st.markdown("#### Change a setting now and see the next 30 minutes")
    st.caption("This forces the setting to a new value, so only its real downstream effects count. "
               "That is what separates a cause from a correlation.")
    c = st.columns(4)
    lim = {k: int(v * 100) for k, v in DEFAULT_LIMITS.items()}
    oven = c[0].slider("Oven temperature", -lim["oven_temp"], lim["oven_temp"], 0, format="%d%%")
    conv = c[1].slider("Conveyor speed", -lim["conveyor_speed"], lim["conveyor_speed"], 0, format="%d%%")
    mix = c[2].slider("Mixer speed", -lim["mixer_speed"], lim["mixer_speed"], 0, format="%d%%")
    fan = c[3].slider("Exhaust fan", -lim["fan_speed"], lim["fan_speed"], 0, format="%d%%")
    W = whatif(t0, oven, conv, mix, fan, reveal)
    ca = W["causal"]
    after_tone = T.FIX if ca["change"] < -0.005 else T.FAIL if ca["change"] > 0.005 else T.INK
    cells = [("No change", T.pct(ca["risk_without"]), "failure rate, next 30 min", T.INK),
             ("CausalTwin predicts", T.pct(ca["risk_with"]), f"{ca['change'] * 100:+.1f} points", after_tone),
             ("Ordinary ML predicts", f"{W['naive']['change'] * 100:+.1f} points",
              "change one input, freeze the rest", T.MUTED)]
    if reveal and W["truth"]:
        cells.append(("True outcome (simulator)", T.pct(W["truth"]["risk_with"]),
                      f"{W['truth']['change'] * 100:+.1f} points", T.INK))
    html(T.strip(cells))
    if not W["do"]:
        st.caption("Move a slider to try a change. During the heater fault, try the exhaust fan first, then the oven.")
    else:
        if abs(fan) > 0 and abs(ca["change"]) < 0.005 and not (oven or conv or mix):
            html(T.explanation_rows([
                "Not worth changing: the exhaust fan moves with failures because it follows oven temperature, "
                "but it has no causal path to failure, so changing it does nothing. Ordinary ML is fooled here."]))
        g1, g2 = st.columns(2)
        with g1:
            x = np.arange(1, len(ca["curve_without"]) + 1)
            f4 = go.Figure([go.Scatter(x=x, y=ca["curve_without"] * 100, name="no change",
                                       line=dict(color=T.SENSOR, width=2)),
                            go.Scatter(x=x, y=ca["curve_with"] * 100, name="with your change",
                                       line=dict(color=T.FIX, width=2.5))])
            f4.add_hline(y=target * 100, line_dash="dash", line_color=T.MUTED)
            T.style(f4, 330, "Failure rate, next 30 minutes")
            f4.update_xaxes(title="minutes ahead")
            chart(f4)
        with g2:
            down = pd.Series(ca["downstream"]).drop(["failure"], errors="ignore")
            down = down[down.abs() > 1e-3].sort_values()
            f5 = go.Figure(go.Bar(x=down.values, y=[B.LABELS.get(v, v) for v in down.index], orientation="h",
                                  marker_color=[T.FIX if x < 0 else T.FAIL for x in down.values]))
            T.style(f5, 330, "Knock-on effect on every signal (30-min average)", legend=False)
            chart(f5)
        st.caption(f"80% range of the predicted change: {ca['change_low'] * 100:+.1f} to "
                   f"{ca['change_high'] * 100:+.1f} points.")


# ================================================================ FIX
with tabs[3]:
    left, right = st.columns([5, 4], gap="large")
    with left:
        html(T.fix_panel(rec.status, action_text(rec.best.do) if rec.best else "", rec.risk_now,
                         rec.best.risk_with if rec.best else None, target))
        html(T.explanation_rows(R["lines"]))
        if rec.best is not None:
            if st.button("Check how far to trust this"):
                C = confidence(t0, target)
                conf = C["confidence"]
                html(T.grade_badge(conf["grade"]))
                html(T.explanation_rows([
                    f"{'Passed' if ok else 'Not met'}: {name[:1].upper() + name[1:]}."
                    for name, ok in conf["checks"].items()]))
                er = conf["effect_range"]
                st.caption(f"Effect across 20 refitted models: {er['low'] * 100:+.1f} to {er['high'] * 100:+.1f} points. "
                           f"Placebo effect: {conf['placebo']['placebo_change'] * 100:+.2f} points. "
                           f"Weakest link on the path was found in {conf['path_stability']:.0%} of resampled histories.")
            if reveal:
                VF = verify(t0, tuple(sorted(rec.best.do.items())))
                html(T.strip([("Applied in the true simulator", T.pct(VF["risk_with"]),
                               f"from {T.pct(VF['risk_without'])}; the twin predicted {T.pct(rec.best.risk_with)}",
                               T.GREEN if VF["risk_with"] <= target else "#B58F00")]))
    with right:
        f6 = go.Figure()
        palette = {"oven_temp": T.ORANGE, "conveyor_speed": T.PURPLE, "mixer_speed": T.TEAL, "fan_speed": T.RED}
        for v, curve in rec.curves.items():
            f6.add_trace(go.Scatter(x=curve.change * 100, y=curve.risk * 100, mode="lines+markers",
                                    name=T.NAMES.get(v, v), line=dict(color=palette.get(v), width=2,
                                    dash="dot" if v == "fan_speed" else "solid"), marker=dict(size=4)))
        f6.add_hline(y=target * 100, line_dash="dash", line_color=T.FAIL)
        T.style(f6, 420, "Predicted failure rate for each size of change")
        f6.update_xaxes(title="change to one setting (%)")
        f6.update_yaxes(title="failure rate %")
        chart(f6)
        st.caption("Dashed red line is the target. A flat line means that setting does not matter right now.")


# ================================================================ EVIDENCE
with tabs[4]:
    E = B.evaluation_tables()
    st.markdown("#### Every number here is computed against the simulator's true answers")
    s = TWIN.discovery_score
    cells = [("Causal links found", f"{s['found_edges']} of {s['true_edges']}",
              f"precision {s['precision']:.2f}, recall {s['recall']:.2f}", T.FIX)]
    bm = E["discovery_benchmark.csv"]
    if bm is not None:
        cells.append(("Across 10 new weeks", f"{bm.precision.mean():.2f} / {bm.recall.mean():.2f}",
                      f"precision / recall; fan blamed in {int(bm.decoy_causes_something.sum())} of 10", T.INK))
    cv = E["causal_vs_naive_summary.csv"]
    if cv is not None:
        cv = cv.set_index("method")
        cells.append(("What-if error, CausalTwin", f"{cv.loc['causaltwin', 'mean_abs_error_pp']:.1f} points",
                      f"direction right {cv.loc['causaltwin', 'direction_correct']:.0%} of the time", T.FIX))
        cells.append(("What-if error, ordinary ML", f"{cv.loc['naive_ml', 'mean_abs_error_pp']:.1f} points",
                      f"direction right {cv.loc['naive_ml', 'direction_correct']:.0%} of the time", T.FAIL))
    html(T.strip(cells))

    g1, g2 = st.columns(2)
    wf = E["whatif_eval.csv"]
    if wf is not None:
        with g1:
            colors = {"normal": T.SKY, "heater_drift": T.RED, "dry_air": T.ORANGE, "bearing_wear": T.PURPLE}
            f7 = go.Figure()
            for sc, g in wf.groupby("scenario"):
                f7.add_trace(go.Scatter(x=g.true_change * 100, y=g.pred_change * 100, mode="markers",
                                        name=sc.replace("_", " "), marker=dict(size=8, color=colors.get(sc))))
            lim_ = max(wf.true_change.abs().max(), wf.pred_change.abs().max()) * 110
            f7.add_trace(go.Scatter(x=[-lim_, lim_], y=[-lim_, lim_], mode="lines", name="perfect",
                                    line=dict(color=T.MUTED, dash="dash", width=1)))
            T.style(f7, 420, "Predicted vs true effect, 72 changes on an unseen week")
            f7.update_xaxes(title="true change (points)")
            f7.update_yaxes(title="CausalTwin prediction (points)")
            chart(f7)
    cn = E["causal_vs_naive.csv"]
    if cn is not None:
        with g2:
            sel = cn[cn.t0 == 3600].set_index("intervention")
            f8 = go.Figure([go.Bar(x=sel.index, y=sel[col] * 100, name=name, marker_color=color)
                            for col, name, color in [("true", "True outcome", T.INK),
                                                     ("causaltwin", "CausalTwin", T.FIX),
                                                     ("naive_ml", "Ordinary ML", T.FAIL)]])
            f8.update_layout(barmode="group")
            T.style(f8, 420, "Dry-air fault: effect of each change")
            f8.update_yaxes(title="change in failure rate (points)")
            chart(f8)
    rv = E["recommender_eval.csv"]
    if rv is not None:
        st.markdown("#### Recommendations applied in the simulator")
        show = rv.rename(columns={"scenario": "moment", "pred_risk_now": "predicted now",
                                  "true_risk_now": "true now", "pred_risk_after": "predicted after",
                                  "TRUE_risk_after": "true after", "maintenance_flag": "maintenance"})
        cols = [c for c in ["moment", "action", "predicted now", "true now", "predicted after", "true after",
                            "confidence", "maintenance"] if c in show]
        st.dataframe(show[cols].round(3), hide_index=True)
    html(T.explanation_rows([
        "Limit: failures are rare 0/1 events, so links into failure are the least stable (75 to 90% of "
        "resampled histories) and oven fixes are graded Medium.",
        "Limit: during bearing wear the twin under-estimates how much slowing the conveyor helps.",
        "Limit: results are on simulated data. A real plant connects through ingest/loader.py and would be "
        "judged by the same cross-validation and placebo checks.",
    ]))

html(P.footer())
