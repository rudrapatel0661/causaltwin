import numpy as np
import pytest

from discovery.pcmci_lite import PCMCILite
from discovery.rolling import edge_changes, edge_timeline, rolling_discovery
from ingest.loader import load_plant_data
from scm.model import CausalModel, NoisyOrModel
from scm.whatif import WhatIfEngine
from sim.factory import CONTROLLABLE, FactorySimulator, SimConfig


@pytest.fixture(scope="module")
def twin():
    res = FactorySimulator(SimConfig(days=7, seed=42)).run()
    data = load_plant_data(res.sensors, res.events)
    graph = PCMCILite().fit(data.frame, data.variables)
    model = CausalModel(graph).fit(data.frame)
    return data, model, WhatIfEngine(model, CONTROLLABLE, n_rollouts=200)


def test_learned_coefficients_match_simulator(twin):
    _, model, _ = twin
    core = model.nodes["core_temp"]
    coef = dict(zip(core.parents, core.coef))
    assert coef[("oven_temp", 2)] == pytest.approx(0.5, abs=0.05)       # true 0.5
    assert coef[("conveyor_speed", 1)] == pytest.approx(-3.0, abs=0.3)  # true -3.0
    assert coef[("dough_moisture", 1)] == pytest.approx(-1.0, abs=0.1)  # true -1.0


def test_failure_model_picked_by_cross_validation(twin):
    _, model, _ = twin
    node = model.nodes["failure"]
    assert set(node.cv_scores) == {"noisy_or", "logistic", "boosted"}
    assert node.clf_kind == min(node.cv_scores, key=node.cv_scores.get)


def test_noisy_or_respects_sign():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(4000, 2))
    p = 1 - (1 - 1 / (1 + np.exp(-(-3 + 2 * X[:, 0])))) * (1 - 1 / (1 + np.exp(-(-3 - 2 * X[:, 1]))))
    y = (rng.random(4000) < p).astype(int)
    m = NoisyOrModel([1, -1]).fit(X, y)
    k = 2
    assert m.theta[k] > 0 and m.theta[k + 1] < 0


def test_decoy_intervention_does_nothing(twin):
    data, _, engine = twin
    eff = engine.effect(data.frame.iloc[:2500], {"fan_speed": -0.3})
    assert eff["change"] == pytest.approx(0.0, abs=1e-12)


def test_lowering_oven_during_heater_fault_cuts_risk(twin):
    data, _, engine = twin
    eff = engine.effect(data.frame.iloc[:2500], {"oven_temp": -0.05})
    assert eff["change"] < -0.1
    assert eff["downstream"]["core_temp"] < 0          # pushed down the arrows
    assert eff["downstream"]["fan_speed"] < 0          # fan follows the oven...
    assert eff["downstream"]["humidity"] == pytest.approx(0, abs=1e-9)  # ...weather doesn't


def test_hidden_heater_fault_is_detected(twin):
    data, model, _ = twin
    during = model.hidden_disturbances(data.frame.iloc[:2500])
    normal = model.hidden_disturbances(data.frame.iloc[:1000])
    assert during["oven_temp"]["active"] and during["oven_temp"]["level"] > 0
    assert not normal["oven_temp"]["active"]


def test_cannot_intervene_on_weather(twin):
    data, _, engine = twin
    with pytest.raises(ValueError):
        engine.effect(data.frame.iloc[:2500], {"humidity": -0.1})


def test_rolling_discovery_tracks_changes():
    res = FactorySimulator(SimConfig(days=3, seed=1)).run()
    data = load_plant_data(res.sensors, res.events)
    snaps, history = rolling_discovery(data.frame, data.variables, window=1440, step=720)
    assert len(snaps) == 5
    wide = edge_timeline(history, snaps)
    assert len(wide) == 5 and "oven_temp->fan_speed" in wide
    assert isinstance(edge_changes(snaps), list)
