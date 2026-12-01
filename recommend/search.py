"""Recommend the SMALLEST intervention that brings failure risk below a target.

1. Measure current risk (no action) with the what-if engine.
2. For every controllable setting, both directions, try growing changes
   (1%, 2%, 3% ... up to its safe operating limit). Keep the risk curve.
3. Best single fix = the reachable option with the least EFFORT, where
   effort = |change| / safe limit (so 5% of a 10% range counts more than
   5% of a 50% range).
4. No single setting enough?  Try PAIRS of settings in their helpful directions.
5. Still not enough?  Say so honestly, offer the best partial mitigation, and
   DIAGNOSE why: which cause of failure is abnormal, and whether its own known
   causes explain it. If not, the problem is outside the controllable settings
   (e.g. equipment wear) -> maintenance.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd

from scm.whatif import WhatIfEngine

# Safe operating range for each knob (fraction of the current value).
DEFAULT_LIMITS = {"oven_temp": 0.10, "conveyor_speed": 0.15, "mixer_speed": 0.15, "fan_speed": 0.50}
STEPS = [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10, 0.12, 0.15, 0.20, 0.30, 0.40, 0.50]


@dataclass
class Option:
    do: dict
    risk_with: float
    change: float
    effort: float
    reaches_target: bool

    def label(self) -> str:
        return " + ".join(f"{v} {d:+.0%}" for v, d in self.do.items())


@dataclass
class Recommendation:
    status: str                      # "no_action" | "fix" | "partial"
    risk_now: float
    target: float
    best: Option | None
    alternatives: list[Option]       # other reachable fixes, by effort
    curves: dict                     # var -> DataFrame(change, risk)
    negligible: list[str]            # knobs that barely matter right now
    diagnosis: dict = field(default_factory=dict)
    hidden: dict = field(default_factory=dict)


class Recommender:
    def __init__(self, engine: WhatIfEngine, limits: dict | None = None,
                 target: float = 0.05, negligible_pp: float = 0.01):
        self.engine = engine
        self.limits = {v: (limits or DEFAULT_LIMITS).get(v, 0.10) for v in engine.controllable}
        self.target = target
        self.negligible_pp = negligible_pp

    def _risk(self, history, do) -> float:
        return self.engine.simulate(history, do).risk

    def recommend(self, history: pd.DataFrame) -> Recommendation:
        risk_now = self._risk(history, None)
        hidden = {v: h for v, h in self.engine.m.hidden_disturbances(history).items() if h["active"]}

        # ---- single settings: full risk curve in both directions
        curves, singles, best_dir = {}, [], {}
        for var, limit in self.limits.items():
            rows = [{"change": 0.0, "risk": risk_now}]
            for sign in (-1, 1):
                for step in [s for s in STEPS if s <= limit + 1e-9]:
                    d = sign * step
                    r = self._risk(history, {var: d})
                    rows.append({"change": d, "risk": r})
                    singles.append(Option({var: d}, r, r - risk_now, step / limit, r <= self.target))
            curve = pd.DataFrame(rows).sort_values("change").reset_index(drop=True)
            curves[var] = curve
            best_dir[var] = float(np.sign(curve.loc[curve.risk.idxmin(), "change"]) or 1.0)

        span = {v: c.risk.max() - c.risk.min() for v, c in curves.items()}
        negligible = [v for v, s in span.items() if s < self.negligible_pp]

        if risk_now <= self.target:
            return Recommendation("no_action", risk_now, self.target, None, [], curves,
                                  negligible, {}, hidden)

        reachable = sorted([o for o in singles if o.reaches_target], key=lambda o: (o.effort, o.risk_with))
        if reachable:
            best_per_var = {}
            for o in reachable:
                best_per_var.setdefault(next(iter(o.do)), o)
            ranked = sorted(best_per_var.values(), key=lambda o: (o.effort, o.risk_with))
            return Recommendation("fix", risk_now, self.target, ranked[0], ranked[1:], curves,
                                  negligible, {}, hidden)

        # ---- pairs of useful settings, each pushed in its helpful direction
        useful = [v for v in self.limits if v not in negligible]
        pairs = []
        for a, b in combinations(useful, 2):
            for sa in [s for s in STEPS if s <= self.limits[a] + 1e-9]:
                for sb in [s for s in STEPS if s <= self.limits[b] + 1e-9]:
                    do = {a: best_dir[a] * sa, b: best_dir[b] * sb}
                    r = self._risk(history, do)
                    pairs.append(Option(do, r, r - risk_now,
                                        sa / self.limits[a] + sb / self.limits[b], r <= self.target))
        reachable = sorted([o for o in pairs if o.reaches_target], key=lambda o: (o.effort, o.risk_with))
        if reachable:
            return Recommendation("fix", risk_now, self.target, reachable[0], reachable[1:4], curves,
                                  negligible, {}, hidden)

        # ---- nothing controllable is enough: best mitigation + diagnosis
        best = min(singles + pairs, key=lambda o: (o.risk_with, o.effort))
        return Recommendation("partial", risk_now, self.target, best, [], curves, negligible,
                              self.diagnose(history), hidden)

    def diagnose(self, history: pd.DataFrame, z_alarm: float = 2.0) -> dict:
        """Which direct cause of failure is abnormal right now, and is it explained
        by ITS known causes? Unexplained -> problem outside the controllable settings."""
        m = self.engine.m
        out_node = m.nodes[self.engine.outcome]
        now = history[m.variables].iloc[-30:].mean()       # last 30 minutes
        z = (now - m.stats["mean"]) / m.stats["std"]
        drivers = []
        for parent, _ in out_node.parents:
            upstream = list(dict.fromkeys(p for p, _ in m.nodes[parent].parents if p != parent))
            explained_by = [p for p in upstream if abs(z[p]) >= z_alarm]
            drivers.append({"variable": parent, "z": float(z[parent]),
                            "abnormal": abs(z[parent]) >= z_alarm,
                            "known_causes": upstream,
                            "abnormal_known_causes": explained_by})
        drivers.sort(key=lambda d: -abs(d["z"]))
        top = drivers[0] if drivers else None
        unexplained = bool(top and top["abnormal"] and not top["abnormal_known_causes"])
        return {"drivers": drivers, "top_driver": top["variable"] if top else None,
                "unexplained": unexplained,
                "maintenance_suggested": unexplained}
