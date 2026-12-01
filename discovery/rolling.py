"""Dynamic causal graph: re-run discovery on a sliding window of recent data.

Real plants change (parts wear, recipes change), so the causal picture is not fixed.
Every `step` minutes we re-learn the graph from the last `window` minutes and record
each link's strength. The history shows links appearing, fading or strengthening,
e.g. vibration -> failure getting stronger as the bearing wears.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from discovery.pcmci_lite import CausalGraph, PCMCILite


@dataclass
class GraphSnapshot:
    end: pd.Timestamp
    graph: CausalGraph


def rolling_discovery(frame: pd.DataFrame, variables, window: int = 2880, step: int = 240,
                      **pcmci_kwargs) -> tuple[list[GraphSnapshot], pd.DataFrame]:
    """Returns the snapshots and a long table: end, cause, effect, lag, strength, present."""
    snapshots, rows = [], []
    for stop in range(window, len(frame) + 1, step):
        sub = frame.iloc[stop - window: stop]
        usable = [v for v in variables if sub[v].nunique() > 1]
        graph = PCMCILite(**pcmci_kwargs).fit(sub, usable)
        end = sub.index[-1]
        snapshots.append(GraphSnapshot(end, graph))
        for (cause, effect), link in graph.summary_edges().items():
            rows.append({"end": end, "cause": cause, "effect": effect, "lag": link.lag,
                         "strength": link.strength, "present": True})
    history = pd.DataFrame(rows, columns=["end", "cause", "effect", "lag", "strength", "present"])
    return snapshots, history


def edge_timeline(history: pd.DataFrame, snapshots: list[GraphSnapshot]) -> pd.DataFrame:
    """Wide table: one row per window end, one column per 'cause->effect', strength
    (0 when the link was not found in that window)."""
    ends = [s.end for s in snapshots]
    if history.empty:
        return pd.DataFrame(index=pd.Index(ends, name="end"))
    hist = history.assign(edge=history["cause"] + "->" + history["effect"])
    wide = hist.pivot_table(index="end", columns="edge", values="strength", aggfunc="first")
    return wide.reindex(ends).fillna(0.0)


def edge_changes(snapshots: list[GraphSnapshot]) -> list[dict]:
    """Links that appeared or disappeared between consecutive windows."""
    changes, prev = [], set()
    for snap in snapshots:
        cur = set(snap.graph.summary_edges())
        for e in sorted(cur - prev):
            changes.append({"end": snap.end, "change": "appeared", "edge": f"{e[0]}->{e[1]}"})
        for e in sorted(prev - cur):
            changes.append({"end": snap.end, "change": "disappeared", "edge": f"{e[0]}->{e[1]}"})
        prev = cur
    return changes
