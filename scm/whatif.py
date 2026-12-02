"""What-if simulator: 'what happens to failure risk if we do X now?'

do(X: -6%) means: from now on, X is held 6% below where it would naturally be.
This CUTS X off from its usual causes (that is what makes it an intervention,
not an observation) and pushes the change down every arrow leaving X.

Method (Monte Carlo):
  1. Start from the plant's real recent history.
  2. Read each variable's current hidden disturbance from that history
     (a significant offset over the last hour persists; minute-level noise fades).
  3. Roll the learned equations forward `horizon` minutes, many times with fresh
     noise, once WITHOUT and once WITH the intervention (same noise in both arms,
     so the only difference between them is the intervention).
  4. Risk = average predicted per-minute failure probability over the horizon.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from scm.model import CausalModel


@dataclass
class RolloutResult:
    risk: float                     # mean per-minute failure probability over the horizon
    risk_per_rollout: np.ndarray    # (n_rollouts,)
    risk_curve: np.ndarray          # (horizon,) mean failure prob per minute
    means: dict                     # var -> mean value over horizon (all rollouts)
    paths: dict | None = None       # var -> (horizon,) mean value per minute


class WhatIfEngine:
    def __init__(self, model: CausalModel, controllable, outcome: str = "failure",
                 horizon: int = 30, n_rollouts: int = 300, seed: int = 0):
        self.m = model
        self.controllable = list(controllable)
        self.outcome = outcome
        self.horizon = horizon
        self.n = n_rollouts
        self.seed = seed

    def simulate(self, history: pd.DataFrame, do: dict | None = None) -> RolloutResult:
        do = do or {}
        bad = set(do) - set(self.controllable)
        if bad:
            raise ValueError(f"Cannot intervene on non-controllable variables: {sorted(bad)}")
        m, H, n, L = self.m, self.horizon, self.n, self.m.max_lag
        if len(history) < L + 1:
            raise ValueError(f"Need at least {L + 1} rows of history.")
        rng = np.random.default_rng(self.seed)
        hist = history[m.variables].iloc[-L:]

        # actual[v][:, k] = value at step k; first L columns are real history.
        actual = {v: np.tile(hist[v].to_numpy(float), (n, 1)) for v in m.variables}
        actual = {v: np.hstack([a, np.zeros((n, H))]) for v, a in actual.items()}
        natural = {v: actual[v].copy() for v in do}  # intervened vars: value before scaling
        hidden = m.hidden_disturbances(history)
        level = {v: hidden[v]["level"] for v in hidden}                     # persists
        dist = {v: np.full(n, hidden[v]["last_resid"] - level[v]) for v in hidden}  # fades
        risk = np.zeros((n, H))

        for h in range(H):
            k = L + h
            # Draw the noise for every node first, in a fixed order, so both arms
            # (with / without do) use identical random numbers.
            shocks = {v: rng.normal(0.0, 1.0, n) for v in m.variables}
            uniforms = rng.random(n)
            for v in m.variables:
                node = m.nodes[v]
                cols = []
                for p, lag in node.parents:
                    src = natural[p] if (p == v and v in natural) else actual[p]
                    cols.append(src[:, k - lag])
                X = np.column_stack(cols) if cols else np.zeros((n, 0))
                if node.kind == "binary":
                    p_fail = m.failure_probability(v, X) if cols else np.full(n, node.intercept)
                    if v == self.outcome:
                        risk[:, h] = p_fail
                    actual[v][:, k] = (uniforms < p_fail).astype(float)
                    continue
                dist[v] = node.rho * dist[v] + node.innov_sd * shocks[v]
                value = (node.intercept + (X @ node.coef if node.coef.size else 0.0)
                         + level[v] + dist[v])
                if v in do:
                    natural[v][:, k] = value
                    value = value * (1.0 + do[v])
                actual[v][:, k] = value

        means = {v: float(actual[v][:, L:].mean()) for v in m.variables}
        paths = {v: actual[v][:, L:].mean(axis=0) for v in m.variables}
        return RolloutResult(float(risk.mean()), risk.mean(axis=1), risk.mean(axis=0), means, paths)

    def effect(self, history: pd.DataFrame, do: dict) -> dict:
        """Compare the plant with and without `do`. Includes an 80% interval for the
        change in risk across rollouts and the downstream change in every variable."""
        base = self.simulate(history, None)
        new = self.simulate(history, do)
        diff = new.risk_per_rollout - base.risk_per_rollout
        return {
            "do": do,
            "risk_without": base.risk,
            "risk_with": new.risk,
            "change": new.risk - base.risk,
            "change_low": float(np.percentile(diff, 10)),
            "change_high": float(np.percentile(diff, 90)),
            "downstream": {v: new.means[v] - base.means[v] for v in self.m.variables},
            "curve_without": base.risk_curve,
            "curve_with": new.risk_curve,
            "paths_without": base.paths,
            "paths_with": new.paths,
        }
