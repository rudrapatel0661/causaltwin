"""Run the whole dashboard script under stand-in Streamlit/Plotly for many user choices."""
import runpy
import sys
from pathlib import Path

import pytest

from tests import ui_stub

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")

CASES = [
    {},                                                         # defaults: normal running
    {"Moment to inspect": "Heater fault", "Show the simulator's true answers": True,
     "Oven temperature": -6, "Check how far to trust this": True},
    {"Moment to inspect": "Heater fault", "Exhaust fan": -30},
    {"Moment to inspect": "Dry air", "View": "How it changed over the week",
     "Conveyor speed": 5, "Show the simulator's true answers": True},
    {"Moment to inspect": "Bearing wear", "Show the simulator's true answers": True,
     "Check how far to trust this": True, "Signals": [], "Look back": 24},
    {"Moment to inspect": "Choose a time", "Minute of the week": 6000,
     "Acceptable failure rate": 2, "Mixer speed": 10},
]


@pytest.fixture(scope="module")
def stubbed():
    saved = {k: sys.modules.get(k) for k in ("streamlit", "plotly", "plotly.graph_objects", "plotly.subplots")}
    ui_stub.install()
    yield
    for k, v in saved.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v


@pytest.mark.parametrize("case", CASES, ids=[str(i) for i in range(len(CASES))])
def test_dashboard_runs(stubbed, case):
    ui_stub.CONFIG.clear()
    ui_stub.CONFIG.update(case)
    ui_stub.CALLS.clear()
    runpy.run_path(APP, run_name="__main__")
    kinds = {name for name, _ in ui_stub.CALLS}
    assert {"markdown", "plotly_chart", "dataframe"} <= kinds or {"markdown", "plotly_chart"} <= kinds
