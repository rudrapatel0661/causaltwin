"""PCMCI-lite: find time-lagged causes from data alone.

Idea credit: PCMCI, Runge et al. (2019), Science Advances. This is our own,
simplified implementation (linear partial-correlation tests), written for this project.

The question for every pair:  does X_i at (t - tau) directly drive X_j at t?

Test used everywhere: PARTIAL CORRELATION.
  1. Remove from x and from y everything a set of other variables Z can explain
     (linear regression), keep the leftovers (residuals).
  2. Correlate the two leftovers. If that is ~0, x and y are "independent given Z":
     no direct link. A Fisher z-transform turns the correlation into a p-value.

Step 1 - PC1 (find likely parents of each variable, cheaply):
  start with every lagged variable as a candidate parent of X_j. Test each candidate
  while conditioning on the 0, then 1, then 2, ... strongest OTHER candidates.
  Drop it as soon as it looks independent. Survivors = likely parents.

Step 2 - MCI (Momentary Conditional Independence, the final verdict):
  test X_i(t-tau) -> X_j(t) conditioning on the parents of X_j AND the parents of
  X_i(t-tau). Conditioning on the cause's own parents removes false links that come
  from both series simply drifting/remembering their own past (autocorrelation).

Many tests -> some false alarms by chance, so p-values are corrected with the
Benjamini-Hochberg false-discovery-rate (FDR) procedure.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import norm


@dataclass
class Link:
    cause: str
    effect: str
    lag: int
    strength: float   # partial correlation from the MCI test, -1..1 (sign = direction of effect)
    pvalue: float     # FDR-corrected

    @property
    def is_self(self) -> bool:
        return self.cause == self.effect


@dataclass
class CausalGraph:
    variables: list[str]
    links: list[Link]                 # significant links only
    tau_max: int
    alpha: float
    n_samples: int
    parents_pc1: dict = field(default_factory=dict)   # var -> [(cause, lag)] after step 1
    all_tests: pd.DataFrame | None = None             # every MCI test, for inspection

    def cross_links(self) -> list[Link]:
        """Links between different variables (self-memory links removed)."""
        return [l for l in self.links if not l.is_self]

    def summary_edges(self) -> dict[tuple[str, str], Link]:
        """One edge per (cause, effect) pair: the strongest lag."""
        best: dict[tuple[str, str], Link] = {}
        for l in self.cross_links():
            key = (l.cause, l.effect)
            if key not in best or abs(l.strength) > abs(best[key].strength):
                best[key] = l
        return best

    def parents(self, var: str, include_self: bool = True) -> list[tuple[str, int]]:
        """Final (MCI) parents of `var` as (cause, lag)."""
        return [(l.cause, l.lag) for l in self.links
                if l.effect == var and (include_self or not l.is_self)]

    def to_frame(self) -> pd.DataFrame:
        rows = [vars(l) for l in sorted(self.links, key=lambda l: -abs(l.strength))]
        return pd.DataFrame(rows, columns=["cause", "effect", "lag", "strength", "pvalue"])


def partial_corr_test(x: np.ndarray, y: np.ndarray, Z: np.ndarray | None) -> tuple[float, float]:
    """Partial correlation of x and y given columns of Z, with a two-sided p-value."""
    n = x.shape[0]
    k = 0 if Z is None else Z.shape[1]
    if k:
        design = np.column_stack([np.ones(n), Z])
        both = np.column_stack([x, y])
        coef, *_ = np.linalg.lstsq(design, both, rcond=None)
        res = both - design @ coef
        rx, ry = res[:, 0], res[:, 1]
    else:
        rx, ry = x - x.mean(), y - y.mean()
    denom = np.sqrt((rx @ rx) * (ry @ ry))
    if denom < 1e-12:
        return 0.0, 1.0
    r = float(np.clip((rx @ ry) / denom, -0.999999, 0.999999))
    dof = n - k - 3
    if dof < 1:
        return r, 1.0
    z = np.arctanh(r) * np.sqrt(dof)
    return r, float(2 * norm.sf(abs(z)))


def fdr_bh(p: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values."""
    p = np.asarray(p, dtype=float)
    m = p.size
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    adjusted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(adjusted, 0, 1)
    return out


class PCMCILite:
    """
    tau_max   : longest delay (minutes) to look for.
    pc_alpha  : how easily PC1 keeps a candidate (looser = keeps more).
    alpha     : final significance level after FDR correction.
    max_conds : cap on conditioning-set size in PC1 (speed).
    min_effect: ignore links weaker than this |partial correlation|, even if
                "significant". With thousands of samples tiny effects become
                significant; this keeps the graph readable for operators.
    """

    def __init__(self, tau_max: int = 3, pc_alpha: float = 0.05, alpha: float = 0.01,
                 max_conds: int = 6, min_effect: float = 0.05):
        self.tau_max = tau_max
        self.pc_alpha = pc_alpha
        self.alpha = alpha
        self.max_conds = max_conds
        self.min_effect = min_effect

    # -------------------------------------------------------------- data access
    def _prepare(self, data: pd.DataFrame, variables, segments=None):
        self.vars = list(variables) if variables is not None else list(data.columns)
        X = data[self.vars].to_numpy(dtype=float)
        if np.isnan(X).any():
            raise ValueError("Data contains missing values; clean it with ingest.loader first.")
        sd = X.std(axis=0)
        sd[sd == 0] = 1.0
        self.X = (X - X.mean(axis=0)) / sd
        self.T, self.N = self.X.shape
        # MCI looks back up to 2 * tau_max (parents of a lagged cause).
        self.start = 2 * self.tau_max
        # If the data is stitched from separate pieces (bootstrap), only keep rows whose
        # whole look-back window lies inside one piece: never compare across a join.
        if segments is None:
            self.mask = slice(None)
        else:
            seg = np.asarray(segments)
            self.mask = seg[self.start:] == seg[:self.T - self.start]
        if len(self._series(0, 0)) < 50:
            raise ValueError("Not enough rows for this tau_max.")

    def _series(self, i: int, lag: int) -> np.ndarray:
        """Variable i shifted back by `lag`, aligned so row r means time start + r."""
        return self.X[self.start - lag: self.T - lag, i][self.mask]

    def _matrix(self, nodes) -> np.ndarray | None:
        if not nodes:
            return None
        return np.column_stack([self._series(i, lag) for i, lag in nodes])

    # -------------------------------------------------------------- step 1: PC1
    def _pc1(self, j: int) -> list[tuple[int, int]]:
        y = self._series(j, 0)
        candidates = [(i, tau) for i in range(self.N) for tau in range(1, self.tau_max + 1)]
        strength = {c: np.inf for c in candidates}
        parents = candidates
        p = 0
        while p <= min(len(parents) - 1, self.max_conds):
            survivors = []
            for c in parents:
                conds = [q for q in parents if q != c][:p]
                r, pval = partial_corr_test(self._series(*c), y, self._matrix(conds))
                strength[c] = min(strength[c], abs(r))
                if pval <= self.pc_alpha:
                    survivors.append(c)
            parents = sorted(survivors, key=lambda c: -strength[c])
            p += 1
        return parents

    # -------------------------------------------------------------- step 2: MCI
    def fit(self, data: pd.DataFrame, variables=None, segments=None) -> CausalGraph:
        """segments: optional piece id per row (for stitched/bootstrapped data)."""
        self._prepare(data, variables, segments)
        pc_parents = {j: self._pc1(j) for j in range(self.N)}

        rows = []
        for j in range(self.N):
            y = self._series(j, 0)
            for i in range(self.N):
                for tau in range(1, self.tau_max + 1):
                    cond_j = [c for c in pc_parents[j] if c != (i, tau)]
                    cond_i = [(k, lag + tau) for k, lag in pc_parents[i]]
                    conds = list(dict.fromkeys(cond_j + cond_i))  # unique, keep order
                    r, pval = partial_corr_test(self._series(i, tau), y, self._matrix(conds))
                    rows.append((self.vars[i], self.vars[j], tau, r, pval))

        tests = pd.DataFrame(rows, columns=["cause", "effect", "lag", "strength", "pvalue_raw"])
        tests["pvalue"] = fdr_bh(tests["pvalue_raw"].to_numpy())
        tests["significant"] = (tests["pvalue"] <= self.alpha) & (tests["strength"].abs() >= self.min_effect)

        links = [Link(r.cause, r.effect, int(r.lag), float(r.strength), float(r.pvalue))
                 for r in tests[tests["significant"]].itertuples()]
        named_pc = {self.vars[j]: [(self.vars[i], lag) for i, lag in ps] for j, ps in pc_parents.items()}
        return CausalGraph(self.vars, links, self.tau_max, self.alpha,
                           len(self._series(0, 0)), named_pc, tests)
