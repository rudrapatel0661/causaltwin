"""Plot the simulated week with the three failure scenarios shaded.

    python -m scripts.plot_week            # saves docs/week_overview.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from ingest.loader import load_plant_data
from sim.factory import SCENARIOS

COLORS = {"heater_drift": "#e45756", "dry_air": "#f2a541", "bearing_wear": "#4c78a8"}
PANELS = [
    ("oven_temp", "Oven temp (°C)"),
    ("fan_speed", "Fan speed (%) - decoy"),
    ("humidity", "Humidity (%)"),
    ("core_temp", "Core temp (°C)"),
    ("vibration", "Vibration (mm/s)"),
]


def main(out="docs/week_overview.png"):
    data = load_plant_data("data/sensors.csv", "data/events.csv")
    df = data.frame
    hourly = df.resample("1h").mean()
    t0 = df.index[0]

    fig, axes = plt.subplots(len(PANELS) + 1, 1, figsize=(12, 11), sharex=True)
    for ax, (col, label) in zip(axes, PANELS):
        ax.plot(hourly.index, hourly[col], lw=1.2, color="#333")
        ax.set_ylabel(label, fontsize=9)
    axes[-1].plot(hourly.index, hourly["failure"] * 100, lw=1.2, color="#b2182b")
    axes[-1].set_ylabel("Failures (% of minutes)", fontsize=9)

    for name, sc in SCENARIOS.items():
        a = t0 + pd.Timedelta(minutes=sc["start"])
        b = t0 + pd.Timedelta(minutes=sc["end"])
        for i, ax in enumerate(axes):
            ax.axvspan(a, b, color=COLORS[name], alpha=0.15,
                       label=name.replace("_", " ") if i == 0 else None)
    for ts in df.index[df["evt_maintenance"] == 1]:
        for ax in axes:
            ax.axvline(ts, color="green", ls="--", lw=1)
    axes[0].legend(loc="upper right", fontsize=8)
    axes[0].set_title("CausalTwin - simulated biscuit line, 7 days (hourly averages). "
                      "Green dashed = maintenance.", fontsize=11)
    fig.tight_layout()
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=120)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
