"""Structural causal model (SCM) learned on top of the discovered graph.

For every variable we learn ONE small equation that uses only its discovered causes:

    value(t) = intercept + sum(coef * parent(t - lag)) + disturbance(t)

Continuous variables -> linear regression on their parents.

Binary outcome (failure) -> three candidate models, and the one that predicts
UNSEEN time blocks best (blocked cross-validation, log-loss) is kept:
  * logistic    : one straight-line risk score
  * noisy_or    : each cause is its own failure mechanism (e.g. "burn" and "trip"),
                  failure happens if ANY mechanism fires. Classic causal-modelling
                  assumption (independence of causal influence).
  * boosted     : gradient-boosted trees with monotonic constraints from the graph.
All three respect the graph's signs (hotter core may only RAISE risk if the
discovered link is positive).

Hidden causes (a drifting heater, a wearing bearing) are invisible, but leave a
fingerprint: a variable keeps coming out above (or below) what its equation predicts.
If the average leftover over the last hour is statistically significant (|z| > 3),
the twin treats it as an active HIDDEN DISTURBANCE and assumes it persists over the
short prediction horizon, instead of assuming the plant instantly returns to normal.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from discovery.pcmci_lite import CausalGraph

LEVEL_WINDOW = 60      # minutes used to detect a hidden disturbance
LEVEL_Z = 3.0          # how significant the offset must be to count


# --------------------------------------------------------------------- failure models
class NoisyOrModel:
    """P(fail) = 1 - prod_k (1 - sigmoid(a_k + b_k * x_k)); b_k sign fixed by the graph."""

    def __init__(self, signs):
        self.signs = list(signs)

    def fit(self, X, y):
        self.mu, self.sd = X.mean(0), X.std(0) + 1e-9
        Z = (X - self.mu) / self.sd
        k = Z.shape[1]
        base = np.clip(y.mean(), 1e-4, 0.5)
        a0 = np.log((base / k) / (1 - base / k))
        x0 = np.concatenate([np.full(k, a0), np.array([s if s else 0.5 for s in self.signs], float)])
        bounds = [(None, None)] * k + [(0, None) if s > 0 else (None, 0) if s < 0 else (None, None)
                                       for s in self.signs]

        def nll(theta):
            p = self._p(Z, theta)
            return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))

        self.theta = minimize(nll, x0, method="L-BFGS-B", bounds=bounds).x
        return self

    def _p(self, Z, theta):
        k = Z.shape[1]
        q = expit(theta[:k] + theta[k:] * Z)
        return np.clip(1 - np.prod(1 - q, axis=1), 1e-6, 1 - 1e-6)

    def predict_proba(self, X):
        p = self._p((X - self.mu) / self.sd, self.theta)
        return np.column_stack([1 - p, p])


class SignedLogistic:
    """Logistic regression; a coefficient that contradicts the graph's sign is dropped."""

    def __init__(self, signs):
        self.signs = list(signs)

    def fit(self, X, y):
        self.keep = list(range(X.shape[1]))
        for _ in range(X.shape[1]):
            self.lr = LogisticRegression(C=10.0, max_iter=1000).fit(X[:, self.keep], y)
            bad = [i for i, c in zip(self.keep, self.lr.coef_[0]) if self.signs[i] and np.sign(c) != self.signs[i]]
            if not bad:
                break
            self.keep = [i for i in self.keep if i not in bad]
        return self

    def predict_proba(self, X):
        return self.lr.predict_proba(X[:, self.keep])


def make_failure_model(kind, signs):
    if kind == "noisy_or":
        return NoisyOrModel(signs)
    if kind == "logistic":
        return SignedLogistic(signs)
    return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=15,
                                          min_samples_leaf=40, monotonic_cst=[int(s) for s in signs],
                                          random_state=0)


def log_loss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# --------------------------------------------------------------------- node + model
@dataclass
class NodeModel:
    name: str
    parents: list[tuple[str, int]]          # (cause, lag)
    kind: str                               # "linear" or "binary"
    intercept: float = 0.0
    coef: np.ndarray = field(default_factory=lambda: np.zeros(0))
    resid_sd: float = 0.0
    rho: float = 0.0                        # persistence of minute-to-minute leftovers
    innov_sd: float = 0.0
    self_sum: float = 0.0                   # sum of own-past coefficients (memory)
    clf: object = None
    clf_kind: str = ""
    cv_scores: dict = field(default_factory=dict)
    r2: float = float("nan")

    def describe(self) -> str:
        if self.kind == "binary":
            ps = ", ".join(f"{p}[t-{l}]" for p, l in self.parents)
            return f"{self.name} ~ {self.clf_kind}({ps})  CV log-loss {self.cv_scores}"
        terms = " ".join(f"{c:+.3f}*{p}[t-{l}]" for (p, l), c in zip(self.parents, self.coef))
        return f"{self.name} = {self.intercept:.3f} {terms}  (R2={self.r2:.2f})"


def lagged_matrix(frame: pd.DataFrame, parents, start: int) -> np.ndarray:
    """Rows t = start..end; one column per (parent, lag) holding parent(t - lag)."""
    T = len(frame)
    if not parents:
        return np.zeros((T - start, 0))
    return np.column_stack([frame[p].to_numpy(float)[start - lag: T - lag] for p, lag in parents])


class CausalModel:
    def __init__(self, graph: CausalGraph, binary_vars=("failure",), failure_model: str = "auto"):
        self.graph = graph
        self.variables = list(graph.variables)
        self.binary_vars = set(binary_vars) & set(self.variables)
        self.failure_model = failure_model
        self.nodes: dict[str, NodeModel] = {}
        self.max_lag = 1

    def fit(self, frame: pd.DataFrame, segments=None) -> "CausalModel":
        """segments: optional piece id per row (stitched/bootstrapped data); rows whose
        look-back crosses a join are skipped."""
        frame = frame[self.variables]
        self.stats = {"mean": frame.mean(), "std": frame.std().replace(0, 1.0)}  # for diagnosis
        signs = {(l.cause, l.effect, l.lag): np.sign(l.strength) for l in self.graph.links}
        all_parents = {v: self.graph.parents(v) for v in self.variables}
        self.max_lag = max([lag for ps in all_parents.values() for _, lag in ps] + [1])
        start = self.max_lag
        if segments is None:
            keep = np.ones(len(frame) - start, dtype=bool)
        else:
            seg = np.asarray(segments)
            keep = seg[start:] == seg[:len(frame) - start]

        for v in self.variables:
            y = frame[v].to_numpy(float)[start:][keep]
            if v in self.binary_vars:
                self.nodes[v] = self._fit_binary(v, frame, all_parents[v], signs, y, start, keep)
                continue
            parents = all_parents[v]
            X = lagged_matrix(frame, parents, start)[keep]
            design = np.column_stack([np.ones(len(y)), X])
            beta, *_ = np.linalg.lstsq(design, y, rcond=None)
            resid = y - design @ beta
            sd = float(resid.std())
            rho = float(np.clip(np.corrcoef(resid[1:], resid[:-1])[0, 1], 0, 0.995)) if sd > 1e-12 else 0.0
            self_sum = float(sum(c for (p, _), c in zip(parents, beta[1:]) if p == v))
            self.nodes[v] = NodeModel(v, parents, "linear", float(beta[0]), beta[1:], sd, rho,
                                      sd * np.sqrt(1 - rho ** 2), self_sum,
                                      r2=float(1 - resid.var() / y.var()) if y.var() > 0 else 1.0)
        return self

    def _fit_binary(self, v, frame, parents, signs, y, start, keep) -> NodeModel:
        parents = [(p, l) for p, l in parents if p != v]   # failures don't cause failures
        node = NodeModel(v, parents, "binary", intercept=float(y.mean()))
        if not parents or not 0 < y.mean() < 1:
            node.clf_kind = "constant"
            return node
        X = lagged_matrix(frame, parents, start)[keep]
        sgn = [signs.get((p, v, l), 0) for p, l in parents]
        kinds = ["noisy_or", "logistic", "boosted"] if self.failure_model == "auto" else [self.failure_model]
        if len(kinds) > 1:
            folds = np.array_split(np.arange(len(y)), 5)       # contiguous time blocks
            for kind in kinds:
                losses = []
                for test_idx in folds:
                    train_idx = np.setdiff1d(np.arange(len(y)), test_idx)
                    if y[train_idx].min() == y[train_idx].max():
                        continue
                    mdl = make_failure_model(kind, sgn).fit(X[train_idx], y[train_idx].astype(int))
                    losses.append(log_loss(y[test_idx], mdl.predict_proba(X[test_idx])[:, 1]))
                node.cv_scores[kind] = round(float(np.mean(losses)), 4)
            best = min(node.cv_scores, key=node.cv_scores.get)
        else:
            best = kinds[0]
        node.clf = make_failure_model(best, sgn).fit(X, y.astype(int))
        node.clf_kind = best
        return node

    # ------------------------------------------------------------------ helpers
    def failure_probability(self, var: str, parent_values: np.ndarray) -> np.ndarray:
        node = self.nodes[var]
        if node.clf is None:
            return np.full(parent_values.shape[0], node.intercept)
        return node.clf.predict_proba(parent_values)[:, 1]

    def residuals(self, history: pd.DataFrame, var: str, last: int) -> np.ndarray:
        """Actual minus predicted for the last `last` minutes of history."""
        node = self.nodes[var]
        h = history[self.variables]
        start = max(self.max_lag, len(h) - last)
        X = lagged_matrix(h, node.parents, start)
        pred = node.intercept + (X @ node.coef if node.coef.size else 0.0)
        return h[var].to_numpy(float)[start:] - pred

    def hidden_disturbances(self, history: pd.DataFrame) -> dict:
        """For each continuous variable: is something unseen pushing it right now?
        Returns var -> {level, z, active, long_run_shift}."""
        out = {}
        for v, node in self.nodes.items():
            if node.kind != "linear" or len(history) <= self.max_lag + 5:
                continue
            r = self.residuals(history, v, LEVEL_WINDOW)
            se = node.resid_sd / np.sqrt(len(r)) if node.resid_sd > 0 else np.inf
            z = float(r.mean() / se) if np.isfinite(se) else 0.0
            active = abs(z) > LEVEL_Z
            level = float(r.mean()) if active else 0.0
            memory = 1 - node.self_sum if node.self_sum < 0.999 else 1e-3
            out[v] = {"level": level, "z": z, "active": active,
                      "long_run_shift": level / memory, "last_resid": float(r[-1])}
        return out

    def summary(self) -> str:
        return "\n".join(self.nodes[v].describe() for v in self.variables)
