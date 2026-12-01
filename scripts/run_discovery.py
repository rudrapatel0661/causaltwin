"""Run causal discovery on the simulated week, score it, and draw the graph.

    python -m scripts.run_discovery               # data/ -> score + docs/discovered_graph.png
    python -m scripts.run_discovery --benchmark   # also test 10 fresh simulator seeds
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

from discovery.pcmci_lite import CausalGraph, PCMCILite
from eval.metrics import format_score, load_truth, score_graph, true_edges
from ingest.loader import load_plant_data
from sim.factory import FactorySimulator, SimConfig, truth_dict

# Fixed layout: causes on the left, failure on the right.
POS = {
    "humidity": (0, 4.6), "mixer_speed": (0, 3.4), "recipe_B": (0.7, 2.3),
    "oven_temp": (0, 1), "conveyor_speed": (0, -0.6), "grid_voltage": (0, -2.2),
    "dough_moisture": (1.8, 3.4), "fan_speed": (1.5, 2.0), "motor_current": (1.6, -1.4),
    "core_temp": (3.2, 1.6), "vibration": (3.2, -1.2),
    "failure": (4.6, 0.2),
}


def node_color(v, truth):
    if v == "failure":
        return "#e45756"
    if v == truth.get("decoy"):
        return "#f2a541"
    if v in truth.get("controllable", []):
        return "#4c78a8"
    return "#bab0ac"


def draw_graph(graph: CausalGraph, truth: dict, out: str, title: str):
    real = true_edges(truth, graph.variables)
    found = graph.summary_edges()
    G = nx.DiGraph()
    G.add_nodes_from(graph.variables)
    pos = {v: POS.get(v, (2.4, -3)) for v in graph.variables}

    fig, ax = plt.subplots(figsize=(12, 7))
    nx.draw_networkx_nodes(G, pos, node_color=[node_color(v, truth) for v in G],
                           node_size=2300, ax=ax)
    nx.draw_networkx_labels(G, pos, labels={v: v.replace("_", "\n") for v in G},
                            font_size=8, ax=ax)

    def edges(keys, color, style, width):
        if not keys:
            return
        nx.draw_networkx_edges(G, pos, edgelist=keys, edge_color=color, style=style,
                               width=width, arrowsize=18, node_size=2300,
                               connectionstyle="arc3,rad=0.08", ax=ax)

    tp = [e for e in found if e in real]
    fp = [e for e in found if e not in real]
    fn = [e for e in real if e not in found]
    edges(tp, "#2ca02c", "solid", [1 + 5 * abs(found[e].strength) for e in tp])
    edges(fp, "#d62728", "solid", 2)
    edges(fn, "#999999", "dashed", 1.5)
    labels = {e: f"{found[e].lag}m  {found[e].strength:+.2f}" for e in found}
    nx.draw_networkx_edge_labels(G, pos, edge_labels=labels, font_size=7, ax=ax,
                                 label_pos=0.55, connectionstyle="arc3,rad=0.08")

    handles = [
        plt.Line2D([], [], color="#2ca02c", lw=3, label="found & real (width = strength)"),
        plt.Line2D([], [], color="#d62728", lw=2, label="found but NOT real"),
        plt.Line2D([], [], color="#999999", lw=1.5, ls="--", label="real but missed"),
        plt.Line2D([], [], marker="o", ls="", color="#4c78a8", ms=10, label="controllable"),
        plt.Line2D([], [], marker="o", ls="", color="#f2a541", ms=10, label="decoy"),
        plt.Line2D([], [], marker="o", ls="", color="#e45756", ms=10, label="outcome"),
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=8)
    ax.set_title(title, fontsize=11)
    ax.axis("off")
    fig.tight_layout()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=120)
    plt.close(fig)


def benchmark(seeds=range(1, 11)) -> pd.DataFrame:
    truth = truth_dict()
    rows = []
    for seed in seeds:
        res = FactorySimulator(SimConfig(seed=seed)).run()
        data = load_plant_data(res.sensors, res.events)
        s = score_graph(PCMCILite().fit(data.frame, data.variables), truth)
        rows.append({"seed": seed, **{k: s[k] for k in
                     ("precision", "recall", "f1", "shd", "lag_accuracy", "sign_accuracy",
                      "decoy_causes_something")},
                     "false_links": "; ".join(f"{c}->{e}" for c, e in s["false_positives"]),
                     "missed_links": "; ".join(f"{c}->{e}" for c, e in s["missed"])})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--benchmark", action="store_true", help="also score 10 fresh simulator seeds")
    args = ap.parse_args()

    data = load_plant_data("data/sensors.csv", "data/events.csv")
    truth = load_truth("data/truth.json")
    t = time.time()
    graph = PCMCILite().fit(data.frame, data.variables)
    secs = time.time() - t

    print(f"Discovery on {graph.n_samples} minutes x {len(graph.variables)} variables "
          f"took {secs:.1f}s\n")
    links = graph.to_frame()
    print(links[links.cause != links.effect].to_string(index=False))
    score = score_graph(graph, truth)
    print("\n" + format_score(score))
    draw_graph(graph, truth, "docs/discovered_graph.png",
               f"CausalTwin: causal graph discovered from 7 days of sensor data "
               f"(precision {score['precision']:.2f}, recall {score['recall']:.2f})")
    print("\nSaved docs/discovered_graph.png")

    if args.benchmark:
        print("\nBenchmark on 10 fresh simulator seeds:")
        df = benchmark()
        print(df.to_string(index=False))
        print(f"\nMean precision {df.precision.mean():.3f} | mean recall {df.recall.mean():.3f} | "
              f"decoy blamed in {int(df.decoy_causes_something.sum())}/10 runs")
        df.to_csv("docs/discovery_benchmark.csv", index=False)
        print("Saved docs/discovery_benchmark.csv")


if __name__ == "__main__":
    main()
