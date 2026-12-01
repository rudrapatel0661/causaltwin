import numpy as np
import pandas as pd
import pytest

from discovery.pcmci_lite import PCMCILite, fdr_bh, partial_corr_test
from eval.metrics import score_graph
from ingest.loader import load_plant_data
from sim.factory import FactorySimulator, SimConfig, truth_dict


def chain_data(T=3000, seed=0):
    """A(t-1) -> B(t) -> C(t+2); D is pure noise."""
    rng = np.random.default_rng(seed)
    A, B, C = np.zeros(T), np.zeros(T), np.zeros(T)
    for t in range(2, T):
        A[t] = 0.7 * A[t - 1] + rng.normal()
        B[t] = 0.6 * A[t - 1] + rng.normal()
        C[t] = 0.6 * B[t - 2] + rng.normal()
    return pd.DataFrame({"A": A, "B": B, "C": C, "D": rng.normal(size=T)})


def test_partial_corr_removes_common_cause():
    rng = np.random.default_rng(1)
    z = rng.normal(size=5000)
    x = z + 0.5 * rng.normal(size=5000)
    y = z + 0.5 * rng.normal(size=5000)
    r_raw, p_raw = partial_corr_test(x, y, None)
    r_given_z, p_given_z = partial_corr_test(x, y, z[:, None])
    assert r_raw > 0.7 and p_raw < 1e-10      # strongly correlated...
    assert abs(r_given_z) < 0.05              # ...but not once z is accounted for
    assert p_given_z > 0.01


def test_fdr_bh_is_monotone_and_bounded():
    p = np.array([0.001, 0.04, 0.03, 0.5])
    q = fdr_bh(p)
    assert np.all(q >= p) and np.all(q <= 1)
    assert q[0] == pytest.approx(0.004)


def test_finds_chain_with_right_lags_and_no_shortcut():
    g = PCMCILite(tau_max=3).fit(chain_data())
    edges = {(l.cause, l.effect, l.lag) for l in g.cross_links()}
    assert ("A", "B", 1) in edges
    assert ("B", "C", 2) in edges
    assert not any(c == "A" and e == "C" for c, e, _ in edges)  # indirect, not direct
    assert not any("D" in (c, e) for c, e, _ in edges)          # noise links to nothing


def test_rejects_missing_values():
    df = chain_data(300)
    df.iloc[5, 0] = np.nan
    with pytest.raises(ValueError):
        PCMCILite().fit(df)


def test_recovers_factory_graph_and_ignores_decoy():
    res = FactorySimulator(SimConfig(days=7, seed=42)).run()
    data = load_plant_data(res.sensors, res.events)
    score = score_graph(PCMCILite().fit(data.frame, data.variables), truth_dict())
    assert score["precision"] >= 0.9
    assert score["recall"] >= 0.9
    assert not score["decoy_causes_something"]
