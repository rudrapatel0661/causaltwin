"""Day 3 evaluation.

1. What-if accuracy: train the twin on one simulated week (data/, seed 42), then on
   a DIFFERENT, unseen week (seed 7) compare its predicted risk change for many
   interventions against the simulator's TRUE answer (FactorySimulator.true_effect).
2. Dynamic graph: rolling discovery over the week, link strength over time,
   and per-window precision / recall against the true graph.

    python -m scripts.eval_whatif
"""
from __future__ import annotations

import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from discovery.pcmci_lite import PCMCILite
from discovery.rolling import edge_timeline, rolling_discovery
from eval.metrics import load_truth, score_graph
from ingest.loader import load_plant_data
from scm.model import CausalModel
from scm.whatif import WhatIfEngine
from sim.factory import CONTROLLABLE, SCENARIOS, FactorySimulator, SimConfig

TEST_SEED = 7
TEST_POINTS = {"normal": [1000, 5000, 9500], "heater_drift": [2400, 2500, 2600],
               "dry_air": [3500, 3600, 3700], "bearing_wear": [7500, 8000, 8400]}
INTERVENTIONS = [{"oven_temp": -0.03}, {"oven_temp": -0.06}, {"conveyor_speed": 0.05},
                 {"conveyor_speed": -0.08}, {"mixer_speed": 0.10}, {"fan_speed": -0.30}]


def evaluate_whatif(model: CausalModel) -> pd.DataFrame:
    engine = WhatIfEngine(model, CONTROLLABLE)
    sim = FactorySimulator(SimConfig(seed=TEST_SEED))
    base = sim.run()
    test = load_plant_data(base.sensors, base.events)
    rows = []
    for scenario, points in TEST_POINTS.items():
        for t0 in points:
            history = test.frame.iloc[:t0]   # the twin only sees the past
            hidden = model.hidden_disturbances(history)
            flagged = ", ".join(v for v, h in hidden.items() if h["active"]) or "-"
            for do in INTERVENTIONS:
                truth = sim.true_effect(base, t0, do)
                pred = engine.effect(history, do)
                (var, delta), = do.items()
                rows.append({
                    "scenario": scenario, "t0": t0, "intervention": f"{var} {delta:+.0%}",
                    "true_risk": truth["risk_without"], "pred_risk": pred["risk_without"],
                    "true_change": truth["change"], "pred_change": pred["change"],
                    "low80": pred["change_low"], "high80": pred["change_high"],
                    "hidden_flagged": flagged,
                })
    df = pd.DataFrame(rows)
    df["abs_error"] = (df.pred_change - df.true_change).abs()
    meaningful = df.true_change.abs() > 0.01
    df["direction_ok"] = np.where(meaningful, np.sign(df.pred_change) == np.sign(df.true_change), np.nan)
    return df


def plot_whatif(df: pd.DataFrame, out: str):
    fig, ax = plt.subplots(figsize=(6.5, 6))
    colors = {"normal": "#bab0ac", "heater_drift": "#e45756", "dry_air": "#f2a541", "bearing_wear": "#4c78a8"}
    for sc, g in df.groupby("scenario"):
        ax.scatter(g.true_change * 100, g.pred_change * 100, s=28, alpha=0.85,
                   color=colors.get(sc, "k"), label=sc.replace("_", " "))
    lim = max(df.true_change.abs().max(), df.pred_change.abs().max()) * 100 * 1.1
    ax.plot([-lim, lim], [-lim, lim], color="#333", lw=1, ls="--", label="perfect")
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim)
    ax.set_xlabel("TRUE change in failure risk (percentage points)")
    ax.set_ylabel("CausalTwin PREDICTED change (pp)")
    ax.set_title(f"What-if accuracy on an unseen week\nmean abs error {df.abs_error.mean()*100:.1f} pp "
                 f"over {len(df)} interventions", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(out, dpi=120); plt.close(fig)


def plot_dynamic(wide: pd.DataFrame, per_window: pd.DataFrame, start, out: str):
    edges = ["core_temp->failure", "vibration->failure", "oven_temp->core_temp",
             "motor_current->vibration", "fan_speed->failure"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 7), sharex=True,
                                   gridspec_kw={"height_ratios": [2, 1]})
    for e in edges:
        y = wide[e] if e in wide else pd.Series(0.0, index=wide.index)
        style = dict(ls="--", color="#f2a541") if e.startswith("fan") else {}
        ax1.plot(wide.index, y.abs(), marker="o", ms=3, label=e + (" (decoy)" if e.startswith("fan") else ""), **style)
    ax2.plot(per_window.end, per_window.precision, marker="o", ms=3, label="precision")
    ax2.plot(per_window.end, per_window.recall, marker="o", ms=3, label="recall")
    colors = {"heater_drift": "#e45756", "dry_air": "#f2a541", "bearing_wear": "#4c78a8"}
    for name, sc in SCENARIOS.items():
        a, b = start + pd.Timedelta(minutes=sc["start"]), start + pd.Timedelta(minutes=sc["end"])
        for ax in (ax1, ax2):
            ax.axvspan(a, b, color=colors[name], alpha=0.12)
    ax1.set_ylabel("|link strength| (0 = not found)")
    ax1.set_title("Dynamic causal graph: each point = graph re-learned from the previous 48 h "
                  "(shaded = fault scenarios)", fontsize=10)
    ax1.legend(fontsize=8, loc="upper left")
    ax2.set_ylabel("score vs. true graph"); ax2.set_ylim(0, 1.05); ax2.legend(fontsize=8)
    for ax in (ax1, ax2):
        ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(out, dpi=120); plt.close(fig)


def main():
    Path("docs").mkdir(exist_ok=True)
    train = load_plant_data("data/sensors.csv", "data/events.csv")
    truth = load_truth("data/truth.json")

    t = time.time()
    graph = PCMCILite().fit(train.frame, train.variables)
    model = CausalModel(graph).fit(train.frame)
    print(f"Learned causal model in {time.time() - t:.1f}s:\n{model.summary()}\n")

    t = time.time()
    df = evaluate_whatif(model)
    print(f"What-if evaluation ({len(df)} interventions, unseen week seed {TEST_SEED}) "
          f"in {time.time() - t:.1f}s")
    pd.set_option("display.width", 200)
    show = df[df.scenario != "normal"][["scenario", "t0", "intervention", "true_change",
                                        "pred_change", "hidden_flagged"]]
    print(show.round(3).to_string(index=False))
    summary = df.groupby("scenario").agg(mae_pp=("abs_error", lambda s: s.mean() * 100),
                                         direction_ok=("direction_ok", "mean"))
    print("\n" + summary.round(2).to_string())
    print(f"\nOverall mean abs error: {df.abs_error.mean()*100:.2f} percentage points")
    print(f"Direction correct (when true change > 1 pp): {df.direction_ok.mean():.0%}")
    fan = df[df.intervention.str.startswith("fan")]
    print(f"Fan (decoy) predicted change: max |{fan.pred_change.abs().max():.4f}|")
    df.to_csv("docs/whatif_eval.csv", index=False)
    plot_whatif(df, "docs/whatif_accuracy.png")

    t = time.time()
    snaps, history = rolling_discovery(train.frame, train.variables)
    wide = edge_timeline(history, snaps)
    per_window = pd.DataFrame([{"end": s.end, **{k: v for k, v in score_graph(s.graph, truth).items()
                                                 if k in ("precision", "recall")}} for s in snaps])
    print(f"\nRolling discovery: {len(snaps)} windows in {time.time() - t:.1f}s | "
          f"mean precision {per_window.precision.mean():.2f}, recall {per_window.recall.mean():.2f} | "
          f"fan->failure found in {int((wide.get('fan_speed->failure', pd.Series([0])) != 0).sum())} windows")
    plot_dynamic(wide, per_window, train.frame.index[0], "docs/dynamic_graph.png")
    history.to_csv("docs/rolling_history.csv", index=False)      # used by the dashboard
    per_window.to_csv("docs/rolling_scores.csv", index=False)
    print("Saved docs/whatif_eval.csv, docs/whatif_accuracy.png, docs/dynamic_graph.png")


if __name__ == "__main__":
    main()
