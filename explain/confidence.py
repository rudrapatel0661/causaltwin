"""How much should an operator trust a recommendation? Three independent checks.

1. EDGE STABILITY (block bootstrap): cut the history into 4-hour blocks, rebuild
   many alternative histories by drawing blocks at random, re-run discovery on each.
   A link found in 19/20 versions is solid; one found in 6/20 is shaky.
   A recommendation is only as stable as the weakest link on its path to failure.

2. EFFECT RANGE (model uncertainty): refit the causal equations on each resampled
   history and re-run the what-if. The spread of answers shows how much the
   prediction depends on the particular data we happened to see.

3. PLACEBO TEST: break the real timing of the recommended setting (shift its whole
   series by a random day-plus offset), re-learn everything, and ask again.
   A trustworthy pipeline must now report ~no effect. If it still claims a big
   effect, the original result may be an artefact.
"""
from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd

from discovery.pcmci_lite import CausalGraph, PCMCILite
from scm.model import CausalModel
from scm.whatif import WhatIfEngine


def block_resample(frame: pd.DataFrame, block: int, rng: np.random.Generator):
    """Random 'alternative history' made of real blocks. Returns (data, piece id per row);
    discovery and fitting use the ids to never compare values across a join."""
    n = len(frame)
    starts = rng.integers(0, n - block, size=int(np.ceil(n / block)))
    parts = [frame.iloc[s:s + block] for s in starts]
    seg = np.repeat(np.arange(len(parts)), block)[:n]
    return pd.concat(parts).iloc[:n].reset_index(drop=True), seg


def edge_stability(frame: pd.DataFrame, variables, n_boot: int = 20, block: int = 240,
                   seed: int = 0, **pcmci_kwargs) -> pd.DataFrame:
    """Fraction of bootstrap histories in which each cause->effect link is found."""
    rng = np.random.default_rng(seed)
    counts: dict[tuple[str, str], int] = {}
    for _ in range(n_boot):
        sample, seg = block_resample(frame[list(variables)], block, rng)
        usable = [v for v in variables if sample[v].nunique() > 1]
        g = PCMCILite(**pcmci_kwargs).fit(sample, usable, segments=seg)
        for edge in g.summary_edges():
            counts[edge] = counts.get(edge, 0) + 1
    rows = [{"cause": c, "effect": e, "stability": k / n_boot} for (c, e), k in counts.items()]
    return pd.DataFrame(rows, columns=["cause", "effect", "stability"]).sort_values(
        "stability", ascending=False, ignore_index=True)


def path_stability(graph: CausalGraph, stability: pd.DataFrame, source: str, outcome: str) -> dict:
    """Best causal path source -> ... -> outcome, scored by its weakest link."""
    G = nx.DiGraph(list(graph.summary_edges()))
    if source not in G or outcome not in G:
        return {"path": None, "stability": 0.0}
    stab = {(r.cause, r.effect): r.stability for r in stability.itertuples()}
    best = {"path": None, "stability": 0.0}
    for path in nx.all_simple_paths(G, source, outcome, cutoff=5):
        weakest = min(stab.get((a, b), 0.0) for a, b in zip(path, path[1:]))
        if weakest > best["stability"]:
            best = {"path": path, "stability": weakest}
    return best


def effect_range(frame: pd.DataFrame, model: CausalModel, history: pd.DataFrame, do: dict,
                 controllable, n_boot: int = 20, block: int = 240, seed: int = 0,
                 outcome: str = "failure") -> dict:
    """Refit the equations on resampled histories (graph fixed) and redo the what-if."""
    rng = np.random.default_rng(seed)
    kind = model.nodes[outcome].clf_kind if outcome in model.nodes else "noisy_or"
    changes = []
    for _ in range(n_boot):
        sample, seg = block_resample(frame[model.variables], block, rng)
        boot = CausalModel(model.graph, failure_model=kind).fit(sample, segments=seg)
        eng = WhatIfEngine(boot, controllable, outcome=outcome, n_rollouts=150, seed=1)
        changes.append(eng.effect(history, do)["change"])
    changes = np.array(changes)
    return {"low": float(np.percentile(changes, 10)), "high": float(np.percentile(changes, 90)),
            "median": float(np.median(changes)), "samples": changes}


def placebo_test(frame: pd.DataFrame, variables, model: CausalModel, history: pd.DataFrame,
                 do: dict, controllable, real_change: float, seed: int = 0,
                 outcome: str = "failure") -> dict:
    """Shift each intervened series by a random >1-day offset, re-learn, re-ask."""
    rng = np.random.default_rng(seed)
    fake = frame[list(variables)].copy()
    n = len(fake)
    for var in do:
        offset = int(rng.integers(1440, max(1441, n - 1440)))
        fake[var] = np.roll(fake[var].to_numpy(), offset)
    g = PCMCILite().fit(fake, variables)
    kind = model.nodes[outcome].clf_kind if outcome in model.nodes else "noisy_or"
    placebo_model = CausalModel(g, failure_model=kind).fit(fake)
    eng = WhatIfEngine(placebo_model, controllable, outcome=outcome, n_rollouts=150, seed=1)
    change = eng.effect(history, do)["change"]
    passed = abs(change) <= max(0.2 * abs(real_change), 0.01)
    return {"placebo_change": float(change), "real_change": float(real_change), "passed": bool(passed)}


def confidence_grade(path_stab: float, low: float, high: float, placebo_passed: bool) -> dict:
    """Combine the three checks into High / Medium / Low with reasons."""
    excludes_zero = high < 0 or low > 0
    checks = {
        "causal path stable (>= 80% of resamples)": path_stab >= 0.8,
        "effect range excludes zero": excludes_zero,
        "placebo test passed": placebo_passed,
    }
    passed = sum(checks.values())
    grade = "High" if passed == 3 else "Medium" if passed == 2 else "Low"
    return {"grade": grade, "checks": checks}


def assess(frame, variables, graph, model, history, do, controllable, stability,
           real_change, outcome="failure", n_boot=20) -> dict:
    """All three checks for one recommended intervention."""
    paths = {v: path_stability(graph, stability, v, outcome) for v in do}
    weakest = min(p["stability"] for p in paths.values())
    rng_ = effect_range(frame, model, history, do, controllable, n_boot=n_boot, outcome=outcome)
    placebo = placebo_test(frame, variables, model, history, do, controllable, real_change,
                           outcome=outcome)
    grade = confidence_grade(weakest, rng_["low"], rng_["high"], placebo["passed"])
    return {"paths": paths, "path_stability": weakest, "effect_range": rng_,
            "placebo": placebo, **grade}
