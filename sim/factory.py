"""Ground-truth simulator of a biscuit production line.

This file is the only place where the *true* causes of failure are written down.
CausalTwin never reads TRUE_EDGES or the hidden columns. They exist only so we
can score how well the AI rediscovers them from the sensor data alone.

Time step = 1 minute. Every causal effect takes at least 1 minute to arrive.

Run from the repo root:
    python -m sim.factory --days 7 --seed 42 --out data
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

MINUTES_PER_DAY = 1440

# Columns the AI is allowed to see (recipe_B comes from the event log, see ingest/).
OBSERVED = [
    "humidity", "grid_voltage", "recipe_B", "oven_temp", "conveyor_speed",
    "mixer_speed", "fan_speed", "dough_moisture", "motor_current",
    "vibration", "core_temp", "failure",
]
# Knobs an operator can actually turn. fan_speed is the decoy: turnable, but useless.
CONTROLLABLE = ["oven_temp", "conveyor_speed", "mixer_speed", "fan_speed"]
# Real causes the AI never sees.
HIDDEN = ["bearing_wear", "heater_drift"]

# The true causal graph: (cause, effect, lag in minutes, sign).
# Self-dependence (a variable on its own past) is not listed; it is not a cross-variable cause.
TRUE_EDGES = [
    ("recipe_B", "oven_temp", 1, +1),
    ("recipe_B", "dough_moisture", 1, +1),
    ("humidity", "dough_moisture", 1, +1),
    ("mixer_speed", "dough_moisture", 1, -1),
    ("oven_temp", "fan_speed", 1, +1),          # decoy is an EFFECT of oven, not a cause of failure
    ("oven_temp", "core_temp", 2, +1),
    ("conveyor_speed", "core_temp", 1, -1),     # faster belt = less time in oven = cooler core
    ("dough_moisture", "core_temp", 1, -1),     # wetter dough heats slower
    ("conveyor_speed", "motor_current", 1, +1),
    ("grid_voltage", "motor_current", 1, -1),   # voltage sag = motor draws more current
    ("motor_current", "vibration", 1, +1),
    ("core_temp", "failure", 1, +1),            # burnt batch
    ("vibration", "failure", 1, +1),            # motor trip
]

# When each built-in failure scenario happens (minutes from start).
SCENARIOS = {
    "heater_drift": {"start": 2040, "end": 2640, "fix": "lower oven_temp",
                     "story": "Oven heater controller drifts hot on day 2; batches burn."},
    "dry_air": {"start": 3300, "end": 3900, "fix": "lower oven_temp or raise conveyor_speed",
                "story": "Very dry air on day 3 dries the dough, so the core over-bakes."},
    "bearing_wear": {"start": 4320, "end": 8640, "fix": "maintenance (no single knob is enough)",
                     "story": "Conveyor bearing wears out over days 4-6; vibration trips the motor."},
}


@dataclass
class SimConfig:
    days: int = 7
    seed: int = 42
    heater_drift: bool = True
    dry_air: bool = True
    bearing_wear: bool = True
    start: str = "2026-11-01 00:00"


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


class FactorySimulator:
    """Simulates the line. Build once, then call run() or rollout()."""

    def __init__(self, config: SimConfig | None = None):
        self.cfg = config or SimConfig()
        self.n_steps = self.cfg.days * MINUTES_PER_DAY
        seeds = np.random.SeedSequence(self.cfg.seed).spawn(2)
        self._schedule_rng = np.random.default_rng(seeds[0])
        self._noise_seed = seeds[1]
        self.index = pd.date_range(self.cfg.start, periods=self.n_steps, freq="1min")
        self._build_schedule()

    # ------------------------------------------------------------------ schedule
    def _build_schedule(self):
        """Things that are planned or happen to the plant: recipes, shifts, weather,
        power sags, faults. Fixed for a given seed, so every rollout sees the same world."""
        n, rng = self.n_steps, self._schedule_rng
        t = np.arange(n)
        self.events: list[dict] = []

        # Recipe A/B alternates at irregular times (4-10 h), logged as events.
        recipe = np.zeros(n, dtype=int)
        pos, current = 0, 0
        while pos < n:
            self.events.append({"t": pos, "event": "recipe_change", "detail": "AB"[current]})
            length = int(rng.integers(240, 601))
            recipe[pos:pos + length] = current
            pos += length
            current = 1 - current
        self.recipe_B = recipe

        # Shift change every 8 h: operators pick new conveyor and mixer setpoints.
        sp_conv, sp_mix = np.empty(n), np.empty(n)
        for start in range(0, n, 480):
            c = float(rng.choice([11.4, 12.0, 12.6]))
            m = float(rng.choice([54.0, 60.0, 66.0]))
            sp_conv[start:start + 480], sp_mix[start:start + 480] = c, m
            self.events.append({"t": start, "event": "shift_change",
                                "detail": f"conveyor_sp={c} mixer_sp={m}"})
        self.sp_conveyor, self.sp_mixer = sp_conv, sp_mix

        # Weather: daily humidity cycle, plus the dry-air scenario.
        humid = 60 + 8 * np.sin(2 * np.pi * (t - 360) / MINUTES_PER_DAY)
        if self.cfg.dry_air:
            s, e = SCENARIOS["dry_air"]["start"], SCENARIOS["dry_air"]["end"]
            ramp = np.clip(np.minimum(t - s, e - t) / 60.0, 0, 1)  # 60-min smooth edges
            humid = humid - 28 * ramp
        self.humidity_base = humid

        # Power: random voltage sags (about 4 per day, 3-12 min long).
        sag = np.zeros(n)
        for _ in range(int(rng.poisson(4 * self.cfg.days))):
            s = int(rng.integers(0, n))
            d = int(rng.integers(3, 13))
            depth = float(rng.uniform(10, 20))
            sag[s:s + d] = depth
            self.events.append({"t": s, "event": "voltage_sag", "detail": f"depth_V={depth:.1f}"})
        self.sag_depth = sag

        # Hidden fault 1: heater drift (ramps to +14 °C, then repaired).
        drift = np.zeros(n)
        if self.cfg.heater_drift and SCENARIOS["heater_drift"]["end"] <= n:
            s, e = SCENARIOS["heater_drift"]["start"], SCENARIOS["heater_drift"]["end"]
            drift[s:e] = np.clip((t[s:e] - s) / 400.0, 0, 1) * 14.0
            self.events.append({"t": e, "event": "heater_repair", "detail": "controller recalibrated"})
        self.heater_drift = drift

        # Hidden fault 2: bearing wear (accelerates on days 4-6, reset by maintenance).
        wear = 0.05 * t / n
        self.events.append({"t": 0, "event": "maintenance", "detail": "bearing replaced"})
        if self.cfg.bearing_wear and SCENARIOS["bearing_wear"]["end"] <= n:
            s, e = SCENARIOS["bearing_wear"]["start"], SCENARIOS["bearing_wear"]["end"]
            wear = wear + np.where((t >= s) & (t < e), 0.95 * ((t - s) / (e - s)) ** 2, 0.0)
            wear[e:] = 0.05 * (t[e:] - e) / n
            self.events.append({"t": e, "event": "maintenance", "detail": "bearing replaced"})
        self.bearing_wear = wear

        self.events.sort(key=lambda ev: ev["t"])

    # ------------------------------------------------------------------ dynamics
    def _initial_state(self, n_rollouts: int) -> dict:
        z = np.zeros(n_rollouts)
        return {
            "h_dev": z.copy(), "T_dev": z.copy(), "S_dev": z.copy(), "M_dev": z.copy(),
            "humidity": z + self.humidity_base[0], "grid_voltage": z + 230.0,
            "recipe_B": z.copy(), "oven_temp": z + 180.0, "oven_temp_lag2": z + 180.0,
            "conveyor_speed": z + self.sp_conveyor[0], "mixer_speed": z + self.sp_mixer[0],
            "fan_speed": z + 50.0, "dough_moisture": z + 30.0, "motor_current": z + 5.0,
            "vibration": z + 1.0, "core_temp": z + 95.0, "failure": z.copy(),
        }

    def _step(self, t: int, prev: dict, rng: np.random.Generator, do: dict) -> dict:
        """One minute of the plant. `prev` holds last minute's values (vectors, one per rollout).
        `do` maps a controllable variable to a fractional change, e.g. {"oven_temp": -0.06}."""
        n = prev["humidity"].shape[0]
        noise = lambda sd: rng.normal(0.0, sd, n)
        s = {}

        # Slow random wander of each driver around its setpoint (AR(1)).
        s["h_dev"] = 0.97 * prev["h_dev"] + noise(0.6)
        s["T_dev"] = 0.85 * prev["T_dev"] + noise(1.0)
        s["S_dev"] = 0.90 * prev["S_dev"] + noise(0.12)
        s["M_dev"] = 0.90 * prev["M_dev"] + noise(1.0)

        # Outside world (not controllable).
        s["humidity"] = self.humidity_base[t] + s["h_dev"]
        s["grid_voltage"] = 230.0 - self.sag_depth[t] + noise(1.2)
        s["recipe_B"] = np.full(n, float(self.recipe_B[t]))

        # Controllable settings. An intervention scales the natural value.
        oven_sp = 180.0 + 5.0 * prev["recipe_B"]
        s["oven_temp"] = (oven_sp + s["T_dev"] + self.heater_drift[t]) * (1 + do.get("oven_temp", 0.0))
        s["conveyor_speed"] = (self.sp_conveyor[t] + s["S_dev"]) * (1 + do.get("conveyor_speed", 0.0))
        s["mixer_speed"] = (self.sp_mixer[t] + s["M_dev"]) * (1 + do.get("mixer_speed", 0.0))
        # Exhaust fan follows the oven automatically: the DECOY.
        s["fan_speed"] = (50.0 + 2.0 * (prev["oven_temp"] - 180.0) + noise(2.0)) * (1 + do.get("fan_speed", 0.0))

        # Sensors: each one is driven only by last minute's causes (+ noise).
        s["dough_moisture"] = (30.0 + 0.25 * (prev["humidity"] - 60.0)
                               - 0.08 * (prev["mixer_speed"] - 60.0)
                               + 2.0 * prev["recipe_B"] + noise(0.5))
        s["motor_current"] = (5.0 + 0.8 * (prev["conveyor_speed"] - 12.0)
                              - 0.05 * (prev["grid_voltage"] - 230.0) + noise(0.12))
        s["vibration"] = (1.0 + 0.6 * (prev["motor_current"] - 5.0)
                          + 2.5 * self.bearing_wear[t] + noise(0.12))
        s["core_temp"] = (95.0 + 0.5 * (prev["oven_temp_lag2"] - 180.0)
                          - 3.0 * (prev["conveyor_speed"] - 12.0)
                          - 1.0 * (prev["dough_moisture"] - 30.0) + noise(0.8))

        # Failure = burnt batch OR motor trip. Two separate risks, so a cooler oven
        # cannot cancel out a shaking motor (and vice versa).
        p_burn = _sigmoid(-6.0 + 0.8 * (prev["core_temp"] - 95.0))
        p_trip = _sigmoid(-6.0 + 3.0 * (prev["vibration"] - 1.0))
        p = 1.0 - (1.0 - p_burn) * (1.0 - p_trip)
        s["failure_prob"] = p
        s["failure"] = (rng.random(n) < p).astype(float)

        s["oven_temp_lag2"] = prev["oven_temp"]  # remember oven temp from 2 minutes ago
        return s

    def _simulate(self, t_start, t_end, state, rng, do):
        trace = {k: np.empty((t_end - t_start, state[k].shape[0])) for k in state}
        trace["failure_prob"] = np.empty((t_end - t_start, state["humidity"].shape[0]))
        for i, t in enumerate(range(t_start, t_end)):
            state = self._step(t, state, rng, do)
            for k in trace:
                trace[k][i] = state[k]
        return trace

    # ------------------------------------------------------------------ public API
    def run(self, do: dict | None = None) -> "SimResult":
        """Simulate the whole period once. Returns sensors, events and hidden truth."""
        rng = np.random.default_rng(self._noise_seed)
        trace = self._simulate(0, self.n_steps, self._initial_state(1), rng, do or {})
        flat = {k: v[:, 0] for k, v in trace.items()}

        sensors = pd.DataFrame({"timestamp": self.index})
        for col in OBSERVED:
            if col != "recipe_B":  # recipe is only available through the event log
                sensors[col] = flat[col].round(4)
        sensors["failure"] = sensors["failure"].astype(int)

        events = pd.DataFrame(self.events)
        events.insert(0, "timestamp", self.index[events["t"].to_numpy()])
        events = events.drop(columns="t")

        hidden = pd.DataFrame({
            "timestamp": self.index,
            "bearing_wear": self.bearing_wear,
            "heater_drift": self.heater_drift,
            "sag_depth": self.sag_depth,
            "recipe_B": self.recipe_B,
            "failure_prob": flat["failure_prob"],
        })
        return SimResult(sensors, events, hidden, flat)

    def rollout(self, base: "SimResult", t0: int, horizon: int = 30,
                do: dict | None = None, n_rollouts: int = 300, seed: int = 0) -> np.ndarray:
        """TRUE what-if: restart the plant from its real state just before minute t0,
        apply `do` for `horizon` minutes, many times with fresh noise.
        Returns the per-minute failure probability, shape (horizon, n_rollouts)."""
        if not 1 <= t0 <= self.n_steps - horizon:
            raise ValueError("t0 must leave room for the horizon")
        bad = set(do or {}) - set(CONTROLLABLE)
        if bad:
            raise ValueError(f"Not controllable: {sorted(bad)}")
        state = {k: np.full(n_rollouts, base.state_trace[k][t0 - 1])
                 for k in self._initial_state(1)}
        rng = np.random.default_rng(seed)
        trace = self._simulate(t0, t0 + horizon, state, rng, do or {})
        return trace["failure_prob"]

    def true_effect(self, base: "SimResult", t0: int, do: dict, horizon: int = 30,
                    n_rollouts: int = 300, seed: int = 0) -> dict:
        """Ground-truth answer to 'what happens to failure risk if we do X at minute t0?'.
        Risk = average per-minute failure probability over the horizon.
        Same seed for both arms, so the only difference is the intervention."""
        before = self.rollout(base, t0, horizon, None, n_rollouts, seed).mean()
        after = self.rollout(base, t0, horizon, do, n_rollouts, seed).mean()
        return {"risk_without": float(before), "risk_with": float(after),
                "change": float(after - before)}


@dataclass
class SimResult:
    sensors: pd.DataFrame   # what the AI gets (plus events)
    events: pd.DataFrame
    hidden: pd.DataFrame    # truth, for scoring only
    state_trace: dict       # full internal state, used by rollout()


def truth_dict() -> dict:
    return {
        "edges": [{"cause": c, "effect": e, "lag": l, "sign": s} for c, e, l, s in TRUE_EDGES],
        "observed": OBSERVED,
        "controllable": CONTROLLABLE,
        "hidden": HIDDEN,
        "decoy": "fan_speed",
        "scenarios": SCENARIOS,
        "note": "Simulated data. Self-lags excluded from edges. Hidden causes: "
                "bearing_wear -> vibration, heater_drift -> oven_temp.",
    }


def main():
    ap = argparse.ArgumentParser(description="Generate simulated biscuit-line data.")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data")
    args = ap.parse_args()

    sim = FactorySimulator(SimConfig(days=args.days, seed=args.seed))
    res = sim.run()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    res.sensors.to_csv(out / "sensors.csv", index=False)
    res.events.to_csv(out / "events.csv", index=False)
    res.hidden.to_csv(out / "hidden_truth.csv", index=False)
    (out / "truth.json").write_text(json.dumps(truth_dict(), indent=2))
    print(f"Wrote {len(res.sensors)} minutes, {len(res.events)} events, "
          f"{int(res.sensors['failure'].sum())} failures -> {out}/")


if __name__ == "__main__":
    main()
