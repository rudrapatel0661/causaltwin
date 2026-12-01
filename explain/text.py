"""Turn numbers into sentences an operator can act on."""
from __future__ import annotations

import networkx as nx

from discovery.pcmci_lite import CausalGraph
from recommend.search import Recommendation

UNITS = {"oven_temp": "°C", "conveyor_speed": "m/min", "mixer_speed": "rpm", "fan_speed": "%",
         "humidity": "%", "grid_voltage": "V", "dough_moisture": "%", "motor_current": "A",
         "vibration": "mm/s", "core_temp": "°C"}

ACTIONS = {"oven_temp": "oven temperature", "conveyor_speed": "conveyor speed",
           "mixer_speed": "mixer speed", "fan_speed": "exhaust fan speed"}


def nice(var: str) -> str:
    return ACTIONS.get(var, var.replace("_", " "))


def pct(x: float) -> str:
    return f"{x * 100:.0f}%" if x >= 0.095 else f"{x * 100:.1f}%"


def action_text(do: dict) -> str:
    parts = [f"{'raise' if d > 0 else 'lower'} {nice(v)} by {abs(d):.0%}" for v, d in do.items()]
    s = " and ".join(parts)
    return s[0].upper() + s[1:]


def why_negligible(var: str, graph: CausalGraph, outcome: str = "failure") -> str:
    G = nx.DiGraph(list(graph.summary_edges()))
    causes = [c for c, e in graph.summary_edges() if e == var and c != var]
    if var not in G or not nx.has_path(G, var, outcome):
        if causes:
            return (f"{nice(var).capitalize()} is driven by {', '.join(nice(c) for c in causes)}, "
                    f"but has no causal path to {outcome}. Its correlation with {outcome} comes "
                    f"from that shared cause, so changing it does nothing.")
        return f"{nice(var).capitalize()} has no causal path to {outcome}."
    return f"Changing {nice(var)} has only a tiny effect on {outcome} right now."


def explain(rec: Recommendation, graph: CausalGraph, confidence: dict | None = None,
            outcome: str = "failure") -> list[str]:
    lines = [f"Predicted {outcome} rate over the next 30 min: {pct(rec.risk_now)} of minutes. "
             f"Target: {pct(rec.target)} or less."]

    for var, h in rec.hidden.items():
        unit = UNITS.get(var, "")
        direction = "above" if h["level"] > 0 else "below"
        lines.append(f"Hidden cause detected: {nice(var)} has been running about "
                     f"{abs(h['long_run_shift']):.1f} {unit} {direction} what its known causes explain "
                     f"for the last hour (z = {h['z']:.1f}). Something not measured is pushing it "
                     f"(e.g. a controller or sensor fault). The twin assumes it continues.")

    if rec.status == "no_action":
        lines.append("No action needed: risk is already at or below target.")
    elif rec.best is not None:
        b = rec.best
        verb = "Recommended" if rec.status == "fix" else "Best available mitigation"
        lines.append(f"{verb}: {action_text(b.do)}. Predicted risk {pct(rec.risk_now)} → "
                     f"{pct(b.risk_with)} ({b.change * 100:+.1f} percentage points).")
        if rec.status == "fix" and rec.alternatives:
            alts = "; ".join(f"{action_text(o.do)} → {pct(o.risk_with)}" for o in rec.alternatives[:2])
            lines.append(f"Alternatives (more effort): {alts}.")

    if rec.status == "partial":
        lines.append(f"No combination of settings within safe limits reaches the target.")
        d = rec.diagnosis
        top = next((x for x in d.get("drivers", []) if x["abnormal"]), None)
        if top:
            if d.get("unexplained"):
                known = ", ".join(nice(k) for k in top["known_causes"]) or "none"
                lines.append(f"Root cause: {nice(top['variable'])} is abnormal (z = {top['z']:+.1f}) while "
                             f"its known causes ({known}) are normal. The problem is outside the "
                             f"controllable settings, most likely equipment condition. "
                             f"Recommend inspection/maintenance of the {nice(top['variable'])} source; "
                             f"use the mitigation above only as a stop-gap.")
            else:
                causes = ", ".join(nice(k) for k in top["abnormal_known_causes"])
                lines.append(f"Root cause: {nice(top['variable'])} is abnormal (z = {top['z']:+.1f}), "
                             f"driven by {causes}. Larger changes than the safe limits would be needed.")

    for var in rec.negligible:
        lines.append(f"Not worth changing: {why_negligible(var, graph, outcome)}")

    if confidence:
        er = confidence["effect_range"]
        paths = "; ".join(" → ".join(nice(p) for p in v["path"]) for v in confidence["paths"].values()
                          if v["path"])
        checks = ", ".join(f"{k}: {'yes' if ok else 'NO'}" for k, ok in confidence["checks"].items())
        lines.append(f"Confidence: {confidence['grade']}. Causal path: {paths} "
                     f"(weakest link found in {confidence['path_stability']:.0%} of resampled histories). "
                     f"Effect range across refitted models: {er['low'] * 100:+.1f} to "
                     f"{er['high'] * 100:+.1f} pp. Placebo test: "
                     f"{'passed' if confidence['placebo']['passed'] else 'FAILED'}. ({checks})")
    return lines
