import numpy as np
import pandas as pd
import pytest

from discovery.pcmci_lite import PCMCILite
from eval.baseline import PredictiveBaseline
from explain.confidence import block_resample, confidence_grade, placebo_test
from explain.text import explain
from ingest.loader import load_plant_data
from recommend.search import Recommender
from scm.model import CausalModel
from scm.whatif import WhatIfEngine
from sim.factory import CONTROLLABLE, FactorySimulator, SimConfig


@pytest.fixture(scope="module")
def setup():
    train_res = FactorySimulator(SimConfig(days=7, seed=42)).run()
    train = load_plant_data(train_res.sensors, train_res.events)
    graph = PCMCILite().fit(train.frame, train.variables)
    model = CausalModel(graph).fit(train.frame)
    engine = WhatIfEngine(model, CONTROLLABLE, n_rollouts=150)
    sim = FactorySimulator(SimConfig(days=7, seed=7))
    base = sim.run()
    test = load_plant_data(base.sensors, base.events)
    return train, graph, model, engine, sim, base, test


def test_heater_fault_gets_oven_fix_that_truly_works(setup):
    _, _, _, engine, sim, base, test = setup
    rec = Recommender(engine).recommend(test.frame.iloc[:2500])
    assert rec.status == "fix"
    assert list(rec.best.do) == ["oven_temp"] and rec.best.do["oven_temp"] < 0
    truth = sim.true_effect(base, 2500, rec.best.do)
    assert truth["risk_with"] < 0.08                     # really fixes it in the simulator
    assert "fan_speed" in rec.negligible and "oven_temp" in rec.hidden


def test_worn_bearing_says_maintenance(setup):
    _, _, _, engine, _, _, test = setup
    rec = Recommender(engine).recommend(test.frame.iloc[:8000])
    assert rec.status == "partial"
    assert rec.diagnosis["top_driver"] == "vibration"
    assert rec.diagnosis["maintenance_suggested"]


def test_normal_running_needs_no_action(setup):
    _, _, _, engine, _, _, test = setup
    assert Recommender(engine).recommend(test.frame.iloc[:1000]).status == "no_action"


def test_explanation_mentions_decoy_and_hidden_cause(setup):
    _, graph, _, engine, _, _, test = setup
    rec = Recommender(engine).recommend(test.frame.iloc[:2500])
    text = " ".join(explain(rec, graph))
    assert "Hidden cause detected" in text and "no causal path to failure" in text


def test_block_resample_marks_joins():
    df = pd.DataFrame({"x": np.arange(1000.0)})
    sample, seg = block_resample(df, 100, np.random.default_rng(0))
    assert len(sample) == len(seg) == 1000
    assert len(set(seg)) == 10
    jumps = np.diff(sample["x"].to_numpy()) != 1
    assert np.all(np.diff(seg)[jumps] != 0)              # every jump is a marked join


def test_placebo_kills_effect(setup):
    train, _, model, engine, _, _, test = setup
    history = test.frame.iloc[:2500]
    real = engine.effect(history, {"oven_temp": -0.06})["change"]
    p = placebo_test(train.frame, train.variables, model, history, {"oven_temp": -0.06},
                     CONTROLLABLE, real)
    assert p["passed"] and abs(p["placebo_change"]) < 0.2 * abs(real)


def test_confidence_grade_rules():
    assert confidence_grade(0.9, -0.3, -0.2, True)["grade"] == "High"
    assert confidence_grade(0.5, -0.3, -0.2, True)["grade"] == "Medium"
    assert confidence_grade(0.5, -0.1, 0.1, False)["grade"] == "Low"


def test_naive_ml_gets_oven_wrong_but_causal_right(setup):
    train, _, _, engine, sim, base, test = setup
    history = test.frame.iloc[:2500]
    do = {"oven_temp": -0.06}
    truth = sim.true_effect(base, 2500, do)["change"]
    naive = PredictiveBaseline().fit(train.frame, train.variables).naive_whatif(history, do)["change"]
    causal = engine.effect(history, do)["change"]
    assert truth < -0.2 and causal < -0.2
    assert abs(naive - truth) > abs(causal - truth)
