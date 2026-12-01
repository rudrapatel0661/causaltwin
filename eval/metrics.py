"""Score a discovered causal graph against the simulator's true graph.

Edges are compared as (cause -> effect) pairs, ignoring the exact lag.
Lag and sign are then checked separately on the edges that were found.
Self-memory links (a variable on its own past) are not scored.
"""
from __future__ import annotations

import json
from pathlib import Path

from discovery.pcmci_lite import CausalGraph


def load_truth(truth="data/truth.json") -> dict:
    if isinstance(truth, dict):
        return truth
    return json.loads(Path(truth).read_text())


def true_edges(truth: dict, variables=None) -> dict[tuple[str, str], dict]:
    """(cause, effect) -> {"lag": .., "sign": ..} for edges between the given variables."""
    out = {}
    for e in truth["edges"]:
        if variables is None or (e["cause"] in variables and e["effect"] in variables):
            out[(e["cause"], e["effect"])] = {"lag": e["lag"], "sign": e["sign"]}
    return out


def score_graph(graph: CausalGraph, truth) -> dict:
    truth = load_truth(truth)
    real = true_edges(truth, graph.variables)
    found = graph.summary_edges()

    tp = sorted(set(found) & set(real))
    fp = sorted(set(found) - set(real))
    fn = sorted(set(real) - set(found))

    precision = len(tp) / len(found) if found else 0.0
    recall = len(tp) / len(real) if real else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    # Was the true lag among the significant lags for that pair? Was the sign right?
    lags_found = {}
    for l in graph.cross_links():
        lags_found.setdefault((l.cause, l.effect), set()).add(l.lag)
    lag_ok = sum(real[e]["lag"] in lags_found[e] for e in tp)
    sign_ok = sum((found[e].strength > 0) == (real[e]["sign"] > 0) for e in tp)

    decoy = truth.get("decoy")
    decoy_edges = [e for e in found if decoy and e[0] == decoy]

    return {
        "true_edges": len(real),
        "found_edges": len(found),
        "true_positives": tp,
        "false_positives": fp,
        "missed": fn,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "shd": len(fp) + len(fn),  # structural Hamming distance (edge mistakes)
        "lag_accuracy": round(lag_ok / len(tp), 3) if tp else 0.0,
        "sign_accuracy": round(sign_ok / len(tp), 3) if tp else 0.0,
        "decoy_causes_something": bool(decoy_edges),
        "decoy_edges": decoy_edges,
    }


def format_score(s: dict) -> str:
    lines = [
        f"Edges: {s['found_edges']} found / {s['true_edges']} true",
        f"Precision {s['precision']:.2f} | Recall {s['recall']:.2f} | F1 {s['f1']:.2f} | SHD {s['shd']}",
        f"Lag accuracy {s['lag_accuracy']:.2f} | Sign accuracy {s['sign_accuracy']:.2f}",
        f"Decoy (fan_speed) wrongly blamed: {'YES ' + str(s['decoy_edges']) if s['decoy_causes_something'] else 'no'}",
    ]
    if s["false_positives"]:
        lines.append("False links: " + ", ".join(f"{c}->{e}" for c, e in s["false_positives"]))
    if s["missed"]:
        lines.append("Missed links: " + ", ".join(f"{c}->{e}" for c, e in s["missed"]))
    return "\n".join(lines)
