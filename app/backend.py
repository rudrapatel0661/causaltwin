"""Everything the dashboard computes, with no Streamlit code (so it can be unit-tested).

Story of the demo:
  * The twin LEARNS from last week's data (simulator seed 42).
  * The dashboard then watches THIS week (seed 7, never seen in training) as if live.
    A time slider picks "now". The twin only ever sees data before "now".
  * Because this week is simulated, every prediction can be checked against the
    simulator's TRUE answer, shown only when the user asks to reveal it.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from discovery.pcmci_lite import CausalGraph, PCMCILite
from discovery.rolling import rolling_discovery
from eval.baseline import PredictiveBaseline
from eval.metrics import score_graph, true_edges
from explain.confidence import assess, edge_stability
from explain.text import explain
from ingest.loader import PlantData, load_plant_data
from recommend.search import DEFAULT_LIMITS, Recommender
from scm.model import CausalModel
from scm.whatif import WhatIfEngine
from sim.factory import (CONTROLLABLE, SCENARIOS, FactorySimulator, SimConfig, SimResult,
                         truth_dict)

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
TRAIN_SEED, TEST_SEED = 42, 7
TEST_START = "2026-11-08 00:00"   # the "live" week comes after the training week
OUTCOME = "failure"
PRESETS = {"Normal running": 1000, "Heater fault": 2500, "Dry air": 3600, "Bearing wear": 8000}
LABELS = {"oven_temp": "Oven temp (°C)", "conveyor_speed": "Conveyor (m/min)",
          "mixer_speed": "Mixer (rpm)", "fan_speed": "Exhaust fan (%)", "humidity": "Humidity (%)",
          "grid_voltage": "Grid voltage (V)", "dough_moisture": "Dough moisture (%)",
          "motor_current": "Motor current (A)", "vibration": "Vibration (mm/s)",
          "core_temp": "Core temp (°C)", "recipe_B": "Recipe B (0/1)", "failure": "Failure (0/1)"}
# Fixed graph layout: causes on the left, failure on the right.
POS = {
    "humidity": (0, 4.6), "mixer_speed": (0, 3.4), "recipe_B": (0.7, 2.3),
    "oven_temp": (0, 1), "conveyor_speed": (0, -0.6), "grid_voltage": (0, -2.2),
    "dough_moisture": (1.8, 3.4), "fan_speed": (1.5, 2.0), "motor_current": (1.6, -1.4),
    "core_temp": (3.2, 1.6), "vibration": (3.2, -1.2), "failure": (4.6, 0.2),
}


@dataclass
class World:
    train: PlantData
    test: PlantData
    sim: FactorySimulator          # simulator of the TEST week (for true answers)
    base: SimResult                # the test week as it actually happened
    truth: dict


@dataclass
class Twin:
    graph: CausalGraph
    model: CausalModel
    engine: WhatIfEngine
    baseline: PredictiveBaseline
    stability: pd.DataFrame
    rolling: pd.DataFrame          # end, cause, effect, lag, strength
    rolling_scores: pd.DataFrame   # end, precision, recall
    discovery_score: dict


def make_world() -> World:
    train_res = FactorySimulator(SimConfig(seed=TRAIN_SEED)).run()
    sim = FactorySimulator(SimConfig(seed=TEST_SEED, start=TEST_START))
    base = sim.run()
    return World(load_plant_data(train_res.sensors, train_res.events),
                 load_plant_data(base.sensors, base.events), sim, base, truth_dict())


def _read_csv(name: str, parse=None) -> pd.DataFrame | None:
    path = DOCS / name
    return pd.read_csv(path, parse_dates=parse) if path.exists() else None


def make_twin(world: World, allow_slow: bool = True) -> Twin:
    """Learn the twin from last week. Slow extras (stability, rolling graph) are read from
    docs/*.csv when present (written by the eval scripts), otherwise computed."""
    tr = world.train
    graph = PCMCILite().fit(tr.frame, tr.variables)
    model = CausalModel(graph).fit(tr.frame)
    engine = WhatIfEngine(model, CONTROLLABLE, outcome=OUTCOME)
    baseline = PredictiveBaseline().fit(tr.frame, tr.variables)

    stability = _read_csv("edge_stability.csv")
    if stability is None:
        stability = edge_stability(tr.frame, tr.variables, n_boot=20 if allow_slow else 3)
    rolling = _read_csv("rolling_history.csv", parse=["end"])
    scores = _read_csv("rolling_scores.csv", parse=["end"])
    if rolling is None or scores is None:
        step = 240 if allow_slow else 1440
        snaps, rolling = rolling_discovery(tr.frame, tr.variables, step=step)
        scores = pd.DataFrame([{"end": s.end, "precision": score_graph(s.graph, world.truth)["precision"],
                                "recall": score_graph(s.graph, world.truth)["recall"]} for s in snaps])
    return Twin(graph, model, engine, baseline, stability, rolling, scores,
                score_graph(graph, world.truth))


# ------------------------------------------------------------------ live view
def history_at(world: World, t0: int) -> pd.DataFrame:
    """What the twin is allowed to see at minute t0: everything strictly before it."""
    return world.test.frame.iloc[:t0]


def window(world: World, t0: int, minutes: int = 360) -> pd.DataFrame:
    return world.test.frame.iloc[max(0, t0 - minutes):t0]


def events_in(world: World, t0: int, minutes: int = 360) -> pd.DataFrame:
    ev = world.test.events
    if ev.empty:
        return ev
    idx = world.test.frame.index
    lo, hi = idx[max(0, t0 - minutes)], idx[t0 - 1]
    return ev[(ev.timestamp >= lo) & (ev.timestamp <= hi)]


def scenario_at(t0: int) -> str:
    for name, sc in SCENARIOS.items():
        if sc["start"] <= t0 < sc["end"]:
            return name
    return "normal"


def plant_status(world: World, twin: Twin, t0: int) -> dict:
    hist = history_at(world, t0)
    sim_now = twin.engine.simulate(hist, None)
    hidden = twin.model.hidden_disturbances(hist)
    last_hour = hist.iloc[-60:]
    z = (hist.iloc[-30:].mean() - twin.model.stats["mean"]) / twin.model.stats["std"]
    return {
        "time": hist.index[-1],
        "risk_next30": sim_now.risk,
        "risk_curve": sim_now.risk_curve,
        "failures_last_hour": int(last_hour[OUTCOME].sum()),
        "hidden": {v: h for v, h in hidden.items() if h["active"]},
        "abnormal": {v: float(z[v]) for v in twin.model.variables
                     if v not in (OUTCOME, "recipe_B") and abs(z[v]) >= 2},
        "z": {v: float(z[v]) for v in twin.model.variables},
        "current": hist.iloc[-30:].mean().to_dict(),
    }


def why_chain(twin: Twin, status: dict, z_min: float = 1.5) -> dict:
    """Answer 'why is it failing?' by walking BACK from failure along the learned graph,
    each step choosing the most abnormal direct cause, until no cause is abnormal.
    If the first link is abnormal but none of its own causes are, something unmeasured
    is pushing it (hidden-fault detector or diagnosis) and an 'unmeasured cause' is shown.
    Uses only the twin's graph and data, never the simulator's truth."""
    z = status["z"]
    risk = status["risk_next30"]
    chain = [OUTCOME]
    node = OUTCOME
    seen = {OUTCOME}
    while True:
        causes = [p for p, _ in twin.model.nodes[node].parents if p != node and p not in seen]
        causes = [c for c in dict.fromkeys(causes) if c != "recipe_B" and abs(z.get(c, 0)) >= z_min]
        if not causes:
            break
        node = max(causes, key=lambda c: abs(z[c]))
        chain.insert(0, node)
        seen.add(node)
    chain_nodes = [{"var": v, "z": z.get(v, 0.0), "value": status["current"].get(v)} for v in chain]
    unmeasured = len(chain) > 1 and (chain[0] in status["hidden"] or chain[0] not in CONTROLLABLE)
    if len(chain) > 1 and chain[0] in status["hidden"]:
        why = "unmeasured fault pushing it"
    elif unmeasured and chain[0] not in ("humidity", "grid_voltage"):
        why = "not explained by its measured causes"
    else:
        why = ""
        unmeasured = False
    return {"nodes": chain_nodes, "unmeasured": unmeasured, "unmeasured_reason": why,
            "risk": risk, "normal": len(chain) == 1}


def correlated_non_causes(world: World, twin: Twin, min_corr: float = 0.03) -> list[dict]:
    """Settings that move with failures but have no causal path to them (decoys)."""
    roles = node_roles(twin.graph)
    tr = world.train.frame
    nxt = tr[OUTCOME].shift(-1)
    out = []
    for v, role in roles.items():
        if role == "setting, no path to failure":
            corr = float(tr[v].corr(nxt))
            if abs(corr) >= min_corr:
                drivers = [c for c, e in twin.graph.summary_edges() if e == v and c != v]
                out.append({"var": v, "corr": corr, "driven_by": drivers})
    return out


# ------------------------------------------------------------------ what-if
def whatif(world: World, twin: Twin, t0: int, do: dict, with_truth: bool = False) -> dict:
    do = {v: d for v, d in do.items() if abs(d) > 1e-9}
    hist = history_at(world, t0)
    causal = twin.engine.effect(hist, do) if do else _no_change(twin, hist)
    naive = twin.baseline.naive_whatif(hist, do) if do else {"change": 0.0}
    out = {"do": do, "causal": causal, "naive": naive, "truth": None}
    if with_truth:
        out["truth"] = world.sim.true_effect(world.base, t0, do)
    return out


def _no_change(twin: Twin, hist: pd.DataFrame) -> dict:
    r = twin.engine.simulate(hist, None)
    zero = {v: 0.0 for v in twin.model.variables}
    return {"do": {}, "risk_without": r.risk, "risk_with": r.risk, "change": 0.0,
            "change_low": 0.0, "change_high": 0.0, "downstream": zero,
            "curve_without": r.risk_curve, "curve_with": r.risk_curve,
            "paths_without": r.paths, "paths_with": r.paths}


# ------------------------------------------------------------------ recommendations
def recommend(world: World, twin: Twin, t0: int, target: float = 0.05,
              limits: dict | None = None) -> dict:
    hist = history_at(world, t0)
    rec = Recommender(twin.engine, limits=limits or DEFAULT_LIMITS, target=target).recommend(hist)
    return {"rec": rec, "lines": explain(rec, twin.graph, None, OUTCOME)}


def recommend_confidence(world: World, twin: Twin, t0: int, rec, n_boot: int = 20) -> dict | None:
    if rec.best is None:
        return None
    hist = history_at(world, t0)
    conf = assess(world.train.frame, world.train.variables, twin.graph, twin.model, hist,
                  rec.best.do, CONTROLLABLE, twin.stability, rec.best.change, OUTCOME, n_boot=n_boot)
    return {"confidence": conf, "lines": explain(rec, twin.graph, conf, OUTCOME)}


def verify_in_simulator(world: World, t0: int, do: dict) -> dict:
    """Apply the action in the TRUE simulator (only possible because the plant is simulated)."""
    return world.sim.true_effect(world.base, t0, do)


# ------------------------------------------------------------------ graph tables
def edge_table(graph: CausalGraph, stability: pd.DataFrame, truth: dict | None = None) -> pd.DataFrame:
    """One row per discovered cause->effect pair, plus missed true edges if truth is given."""
    stab = {(r.cause, r.effect): r.stability for r in stability.itertuples()}
    real = true_edges(truth, graph.variables) if truth else {}
    rows = []
    for (c, e), link in graph.summary_edges().items():
        rows.append({"cause": c, "effect": e, "lag": link.lag, "strength": link.strength,
                     "stability": stab.get((c, e), np.nan),
                     "status": ("correct" if (c, e) in real else "false") if truth else "found"})
    if truth:
        for (c, e), info in real.items():
            if (c, e) not in graph.summary_edges():
                rows.append({"cause": c, "effect": e, "lag": info["lag"], "strength": 0.0,
                             "stability": stab.get((c, e), np.nan), "status": "missed"})
    return pd.DataFrame(rows, columns=["cause", "effect", "lag", "strength", "stability", "status"])


def node_roles(graph: CausalGraph, outcome: str = OUTCOME) -> dict:
    """Role of each variable as the TWIN sees it (no ground truth used)."""
    import networkx as nx
    G = nx.DiGraph(list(graph.summary_edges()))
    G.add_nodes_from(graph.variables)
    roles = {}
    for v in graph.variables:
        if v == outcome:
            roles[v] = "outcome"
        elif v in CONTROLLABLE:
            roles[v] = "setting" if nx.has_path(G, v, outcome) else "setting, no path to failure"
        else:
            roles[v] = "sensor / outside"
    return roles


def rolling_ends(twin: Twin) -> list:
    return sorted(pd.Timestamp(e) for e in pd.to_datetime(twin.rolling_scores["end"]).unique())


def rolling_edges_at(twin: Twin, end) -> pd.DataFrame:
    return twin.rolling[twin.rolling["end"] == end][["cause", "effect", "lag", "strength"]]


def edge_strength_over_time(twin: Twin, edges: list[str]) -> pd.DataFrame:
    r = twin.rolling.assign(edge=twin.rolling.cause + "→" + twin.rolling.effect)
    wide = r.pivot_table(index="end", columns="edge", values="strength", aggfunc="first")
    wide = wide.reindex(rolling_ends(twin)).fillna(0.0).abs()
    for e in edges:
        if e not in wide:
            wide[e] = 0.0
    return wide[edges]


# ------------------------------------------------------------------ evaluation page
def evaluation_tables() -> dict:
    names = ["discovery_benchmark.csv", "whatif_eval.csv", "causal_vs_naive_summary.csv",
             "causal_vs_naive.csv", "recommender_eval.csv", "edge_stability.csv", "rolling_scores.csv"]
    return {n: _read_csv(n) for n in names}
