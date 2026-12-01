import pandas as pd
import pytest

from ingest.loader import load_plant_data
from sim.factory import FactorySimulator, SimConfig


@pytest.fixture(scope="module")
def sim_result():
    return FactorySimulator(SimConfig(days=2, seed=3)).run()


def test_recipe_rebuilt_from_events(sim_result):
    data = load_plant_data(sim_result.sensors, sim_result.events)
    truth = sim_result.hidden["recipe_B"].to_numpy()
    assert (data.frame["recipe_B"].to_numpy() == truth).all()
    assert "recipe_B" in data.variables


def test_point_events_are_markers_not_variables(sim_result):
    data = load_plant_data(sim_result.sensors, sim_result.events)
    assert "evt_maintenance" in data.event_columns
    assert not any(v.startswith("evt_") for v in data.variables)


def test_messy_real_world_csv():
    raw = pd.DataFrame({
        "time": ["2026-01-01 00:00", "2026-01-01 00:01", "2026-01-01 00:01",
                 "2026-01-01 00:04", "not a date", "2026-01-01 00:05"],
        "temp": [1.0, 2.0, 2.0, "bad", 5.0, 6.0],
        "alarm": [0, 1, 1, 0, 0, 0],
    })
    data = load_plant_data(raw, column_map={"time": "timestamp"})
    r = data.report
    assert r["bad_timestamps_dropped"] == 1
    assert r["duplicate_timestamps_dropped"] == 1
    assert r["non_numeric_values_set_missing"] == {"temp": 1}
    assert len(data.frame) == 6  # 00:00..00:05 on a regular 1-min grid
    assert data.frame["alarm"].dtype.kind == "i"


def test_missing_timestamp_column_is_clear_error():
    with pytest.raises(ValueError, match="timestamp"):
        load_plant_data(pd.DataFrame({"x": [1, 2]}))
