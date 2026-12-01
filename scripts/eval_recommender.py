"""Day 4 evaluation (all on the UNSEEN test week, seed 7; twin trained on data/, seed 42).

1. Causal vs ordinary ML: for the 72 interventions of eval_whatif, compare the error of
   CausalTwin and of a predictive model's naive what-if against the simulator's truth.
2. Recommender: at fault moments, recommend the smallest fix, then APPLY it in the
   simulator and report the true resulting risk.
3. Confidence: edge stability (block bootstrap) + full assessment of each recommendation.

    python -m scripts.eval_recommender            (about 2-3 minutes)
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
from eval.baseline import PredictiveBaseline
from explain.confidence import assess, edge_stability
from explain.text import explain
from ingest.loader import load_plant_data
from recommend.search import Recommender
from scm.model import CausalModel
from scm.whatif import WhatIfEngine
from scripts.eval_whatif import INTERVENTIONS, TEST_POINTS, TEST_SEED
from sim.factory import CONTROLLABLE, FactorySimulator, SimConfig

REC_POINTS = {"normal": 1000, "heater_drift": 2500, "dry_air": 3600, "bearing_wear": 8000}
EXPECTED = {"normal": "no action", "heater_drift": "lower oven",
            "dry_air": "lower oven or raise conveyor", "bearing_wear": "maintenance"}


def causal_vs_naive(engine, baseline, sim, base, test) -> pd.DataFrame:
    rows = []
    for scenario, points in TEST_POINTS.items():
        for t0 in points:
            history = test.frame.iloc[:t0]
            for do in INTERVENTIONS:
                (var, delta), = do.items()
                rows.append({"scenario": scenario, "t0": t0, "intervention": f"{var} {delta:+.0%}",
                             "true": sim.true_effect(base, t0, do)["change"],
                             "causaltwin": engine.effect(history, do)["change"],
                             "naive_ml": baseline.naive_whatif(history, do)["change"]})
    return pd.DataFrame(rows)


def score(df: pd.DataFrame, col: str) -> dict:
    meaningful = df.true.abs() > 0.01
    fan = df.intervention.str.startswith("fan")
    return {"method": col,
            "mean_abs_error_pp": (df[col] - df.true).abs().mean() * 100,
            "direction_correct": (np.sign(df[col]) == np.sign(df.true))[meaningful].mean(),
            "fan_max_claimed_pp": df.loc[fan, col].abs().max() * 100}


def plot_comparison(df: pd.DataFrame, corr: pd.Series, out: str):
    sel = df[df.t0 == 3600].set_index("intervention")[["true", "causaltwin", "naive_ml"]] * 100
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [3, 2]})
    x = np.arange(len(sel))
    for i, (col, color, label) in enumerate([("true", "#333333", "TRUE (simulator)"),
                                             ("causaltwin", "#2ca02c", "CausalTwin"),
                                             ("naive_ml", "#d62728", "ordinary ML what-if")]):
        ax1.bar(x + (i - 1) * 0.27, sel[col], width=0.27, color=color, label=label)
    ax1.axhline(0, color="#999", lw=0.8)
    ax1.set_xticks(x); ax1.set_xticklabels(sel.index, rotation=20, fontsize=8)
    ax1.set_ylabel("change in failure rate (percentage points)")
    ax1.set_title("Dry-air fault (unseen week): effect of each action", fontsize=10)
    ax1.legend(fontsize=8)
    top = corr.head(8)[::-1]
    colors = ["#f2a541" if v == "fan_speed" else "#4c78a8" for v in top.index]
    ax2.barh(top.index, top.values, color=colors)
    ax2.set_title("What correlation ranking blames\n(orange = decoy fan: level with oven, above core temp,\n"
                  "the real direct cause of burnt batches)", fontsize=10)
    ax2.set_xlabel("|correlation with next-minute failure|")
    fig.tight_layout(); fig.savefig(out, dpi=120); plt.close(fig)


def main():
    Path("docs").mkdir(exist_ok=True)
    pd.set_option("display.width", 220)
    train = load_plant_data("data/sensors.csv", "data/events.csv")
    sim = FactorySimulator(SimConfig(seed=TEST_SEED))
    base = sim.run()
    test = load_plant_data(base.sensors, base.events)

    graph = PCMCILite().fit(train.frame, train.variables)
    model = CausalModel(graph).fit(train.frame)
    engine = WhatIfEngine(model, CONTROLLABLE)
    baseline = PredictiveBaseline().fit(train.frame, train.variables)

    # 1. causal vs ordinary ML
    t = time.time()
    cmp = causal_vs_naive(engine, baseline, sim, base, test)
    summary = pd.DataFrame([score(cmp, "causaltwin"), score(cmp, "naive_ml")])
    print(f"1) CausalTwin vs ordinary ML on {len(cmp)} interventions ({time.time() - t:.0f}s)")
    print(summary.round(3).to_string(index=False))
    print("\nCorrelation ranking (what 'feature importance by correlation' blames):")
    print(baseline.corr.round(3).to_string())
    print("\nPermutation importance on unseen week (predictive value, NOT causal effect):")
    print(baseline.importance(test.frame, test.variables).round(4).to_string())
    cmp.to_csv("docs/causal_vs_naive.csv", index=False)
    summary.to_csv("docs/causal_vs_naive_summary.csv", index=False)
    plot_comparison(cmp, baseline.corr, "docs/baseline_vs_causal.png")

    # 2 + 3. recommender, verified in the simulator, with confidence
    t = time.time()
    stability = edge_stability(train.frame, train.variables, n_boot=20)
    stability.to_csv("docs/edge_stability.csv", index=False)
    print(f"\n2) Edge stability over 20 block-bootstrap histories ({time.time() - t:.0f}s):")
    print(stability.to_string(index=False))

    rec = Recommender(engine)
    rows, text = [], ["# Sample CausalTwin explanations (unseen test week)\n"]
    for scenario, t0 in REC_POINTS.items():
        history = test.frame.iloc[:t0]
        r = rec.recommend(history)
        conf = None
        row = {"scenario": scenario, "t0": t0, "expected": EXPECTED[scenario], "status": r.status,
               "pred_risk_now": r.risk_now, "true_risk_now": sim.true_effect(base, t0, {})["risk_without"]}
        if r.best:
            truth = sim.true_effect(base, t0, r.best.do)
            conf = assess(train.frame, train.variables, graph, model, history, r.best.do,
                          CONTROLLABLE, stability, r.best.change)
            row.update({"action": r.best.label(), "pred_risk_after": r.best.risk_with,
                        "TRUE_risk_after": truth["risk_with"], "confidence": conf["grade"]})
        row["maintenance_flag"] = bool(r.diagnosis.get("maintenance_suggested"))
        row["hidden_flagged"] = ", ".join(r.hidden) or "-"
        row["negligible"] = ", ".join(r.negligible)
        rows.append(row)
        text.append(f"## {scenario.replace('_', ' ').title()} (minute {t0})\n")
        text += [f"- {line}" for line in explain(r, graph, conf)]
        text.append("")
    recs = pd.DataFrame(rows)
    print("\n3) Recommendations on the unseen week, verified in the simulator:")
    print(recs.round(3).to_string(index=False))
    recs.to_csv("docs/recommender_eval.csv", index=False)
    Path("docs/sample_explanations.md").write_text("\n".join(text), encoding="utf-8")
    print("\nSaved docs/causal_vs_naive*.csv, baseline_vs_causal.png, edge_stability.csv, "
          "recommender_eval.csv, sample_explanations.md")


if __name__ == "__main__":
    main()
