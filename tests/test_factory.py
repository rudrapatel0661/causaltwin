import numpy as np
import pytest

from sim.factory import (CONTROLLABLE, OBSERVED, SCENARIOS, TRUE_EDGES,
                         FactorySimulator, SimConfig)


@pytest.fixture(scope="module")
def world():
    sim = FactorySimulator(SimConfig(days=7, seed=42))
    return sim, sim.run()


def test_same_seed_same_data():
    a = FactorySimulator(SimConfig(days=1, seed=7)).run().sensors
    b = FactorySimulator(SimConfig(days=1, seed=7)).run().sensors
    assert a.equals(b)


def test_columns_and_length(world):
    sim, res = world
    assert len(res.sensors) == 7 * 1440
    expected = ["timestamp"] + [c for c in OBSERVED if c != "recipe_B"]
    assert list(res.sensors.columns) == expected
    assert "recipe_B" not in res.sensors.columns  # only available via the event log


def test_edges_use_known_variables():
    for cause, effect, lag, sign in TRUE_EDGES:
        assert cause in OBSERVED and effect in OBSERVED
        assert lag >= 1 and sign in (-1, 1)


def test_scenarios_raise_failure_rate(world):
    _, res = world
    f = res.sensors["failure"].to_numpy()
    normal = f[8640:].mean()  # after maintenance, no active scenario
    for name in ("heater_drift", "dry_air"):
        s, e = SCENARIOS[name]["start"], SCENARIOS[name]["end"]
        assert f[s:e].mean() > 3 * normal, name
    assert f[7200:8640].mean() > 10 * normal  # late bearing wear


def test_decoy_has_no_effect(world):
    sim, base = world
    r = sim.true_effect(base, t0=2500, do={"fan_speed": -0.3})
    assert abs(r["change"]) < 1e-9


def test_lowering_oven_fixes_heater_drift(world):
    sim, base = world
    r = sim.true_effect(base, t0=2500, do={"oven_temp": -0.05})
    assert r["risk_with"] < 0.5 * r["risk_without"]


def test_oven_cannot_fix_worn_bearing(world):
    sim, base = world
    r = sim.true_effect(base, t0=8200, do={"oven_temp": -0.05})
    assert abs(r["change"]) < 0.02


def test_rejects_uncontrollable_intervention(world):
    sim, base = world
    with pytest.raises(ValueError):
        sim.rollout(base, t0=100, do={"humidity": 0.1})


def test_rollout_without_do_matches_base_risk(world):
    sim, base = world
    t0 = 5000
    roll = sim.rollout(base, t0, horizon=1, n_rollouts=50)
    assert np.allclose(roll[0], base.state_trace["failure_prob"][t0])
