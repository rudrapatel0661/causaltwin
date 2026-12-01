"""Load plant data: sensor time-series + an event log -> one clean, regular table.

Works for the simulator's CSVs and for a real plant's CSVs (use `column_map` to
rename columns and `state_events` to say which events switch a state on/off).

Two kinds of events:
  * state events change a lasting condition (recipe A -> B). They become a column
    that holds its value until the next event (e.g. recipe_B = 0 or 1).
  * point events happen at one moment (maintenance, voltage sag). They become 0/1
    marker columns named evt_<type>, used for charts and explanations, not discovery.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

# Default for the simulated line: a "recipe_change" event with detail "A"/"B"
# becomes a column recipe_B (0/1).
DEFAULT_STATE_EVENTS = {"recipe_change": ("recipe_B", {"A": 0, "B": 1})}


@dataclass
class PlantData:
    frame: pd.DataFrame          # regular time index, numeric columns
    variables: list[str]         # columns causal discovery may use
    event_columns: list[str]     # evt_* marker columns (not for discovery)
    events: pd.DataFrame         # the raw event log, cleaned
    report: dict = field(default_factory=dict)  # what was fixed or dropped


def _read(path_or_df, what: str) -> pd.DataFrame:
    if isinstance(path_or_df, pd.DataFrame):
        return path_or_df.copy()
    path = Path(path_or_df)
    if not path.exists():
        raise FileNotFoundError(f"{what} file not found: {path}")
    return pd.read_csv(path)


def _is_binary(s: pd.Series) -> bool:
    vals = pd.unique(s.dropna())
    return len(vals) > 0 and set(np.asarray(vals, dtype=float)) <= {0.0, 1.0}


def load_plant_data(sensors, events=None, freq: str = "1min",
                    column_map: dict | None = None,
                    state_events: dict | None = None,
                    max_gap: int = 5) -> PlantData:
    """sensors / events: file paths or DataFrames.
    freq: target time step. max_gap: longest run of missing steps to fill forward."""
    state_events = DEFAULT_STATE_EVENTS if state_events is None else state_events
    report: dict = {}

    # ---- sensors ---------------------------------------------------------
    df = _read(sensors, "Sensor")
    if column_map:
        df = df.rename(columns=column_map)
    if "timestamp" not in df.columns:
        raise ValueError("Sensor data needs a 'timestamp' column (use column_map to rename).")
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    report["bad_timestamps_dropped"] = int(df["timestamp"].isna().sum())
    df = df.dropna(subset=["timestamp"])
    report["duplicate_timestamps_dropped"] = int(df["timestamp"].duplicated().sum())
    df = df.drop_duplicates("timestamp").sort_values("timestamp").set_index("timestamp")

    value_cols = [c for c in df.columns]
    non_numeric = {}
    for c in value_cols:
        before = df[c].isna().sum()
        df[c] = pd.to_numeric(df[c], errors="coerce")
        bad = int(df[c].isna().sum() - before)
        if bad:
            non_numeric[c] = bad
    report["non_numeric_values_set_missing"] = non_numeric
    empty = [c for c in value_cols if df[c].isna().all()]
    if empty:
        df = df.drop(columns=empty)
    report["empty_columns_dropped"] = empty

    # Resample to a regular grid: average continuous signals, keep any 1 in binary ones.
    binary = [c for c in df.columns if _is_binary(df[c])]
    agg = {c: ("max" if c in binary else "mean") for c in df.columns}
    df = df.resample(freq).agg(agg)
    missing_before = int(df.isna().any(axis=1).sum())
    df = df.ffill(limit=max_gap)
    still_missing = int(df.isna().any(axis=1).sum())
    df = df.dropna()
    report["rows_with_gaps_filled"] = missing_before - still_missing
    report["rows_dropped_long_gaps"] = still_missing
    for c in binary:
        df[c] = df[c].astype(int)

    # ---- events ----------------------------------------------------------
    ev = pd.DataFrame(columns=["timestamp", "event", "detail"])
    event_cols: list[str] = []
    state_cols: list[str] = []
    if events is not None:
        ev = _read(events, "Event")
        missing = {"timestamp", "event"} - set(ev.columns)
        if missing:
            raise ValueError(f"Event log missing columns: {sorted(missing)}")
        if "detail" not in ev.columns:
            ev["detail"] = ""
        ev["timestamp"] = pd.to_datetime(ev["timestamp"], errors="coerce")
        ev = ev.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
        ev["detail"] = ev["detail"].fillna("").astype(str)
        step = ev["timestamp"].dt.floor(freq)

        for etype, (col, mapping) in state_events.items():
            rows = ev[ev["event"] == etype]
            if rows.empty:
                continue
            values = rows["detail"].map(mapping)
            unknown = sorted(set(rows["detail"][values.isna()]))
            if unknown:
                report.setdefault("unknown_state_values", {})[etype] = unknown
            series = pd.Series(values.to_numpy(), index=step[rows.index]).dropna()
            series = series[~series.index.duplicated(keep="last")]
            state = series.reindex(df.index.union(series.index)).ffill().reindex(df.index)
            report.setdefault("state_rows_before_first_event", {})[col] = int(state.isna().sum())
            df[col] = state.fillna(series.iloc[0]).astype(int)
            state_cols.append(col)

        for etype in sorted(set(ev["event"]) - set(state_events)):
            col = f"evt_{etype}"
            hits = step[ev["event"] == etype]
            df[col] = df.index.isin(hits).astype(int)
            event_cols.append(col)
        report["events_loaded"] = int(len(ev))

    variables = [c for c in df.columns if c not in event_cols]
    constant = [c for c in variables if df[c].nunique() <= 1]
    report["constant_columns_excluded"] = constant
    variables = [c for c in variables if c not in constant]

    report["rows"] = int(len(df))
    report["start"], report["end"] = str(df.index.min()), str(df.index.max())
    return PlantData(df, variables, event_cols, ev, report)


if __name__ == "__main__":
    import json
    data = load_plant_data("data/sensors.csv", "data/events.csv")
    print("Variables for discovery:", data.variables)
    print("Event markers:", data.event_columns)
    print(json.dumps(data.report, indent=2))
