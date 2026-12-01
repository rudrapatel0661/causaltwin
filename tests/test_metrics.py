from discovery.pcmci_lite import CausalGraph, Link
from eval.metrics import score_graph

TRUTH = {
    "edges": [
        {"cause": "a", "effect": "b", "lag": 1, "sign": 1},
        {"cause": "b", "effect": "c", "lag": 2, "sign": -1},
    ],
    "decoy": "d",
}


def graph(links):
    return CausalGraph(["a", "b", "c", "d"], links, tau_max=3, alpha=0.01, n_samples=100)


def test_perfect_graph():
    s = score_graph(graph([Link("a", "b", 1, 0.5, 0.0), Link("b", "c", 2, -0.4, 0.0)]), TRUTH)
    assert (s["precision"], s["recall"], s["shd"]) == (1.0, 1.0, 0)
    assert s["lag_accuracy"] == 1.0 and s["sign_accuracy"] == 1.0


def test_false_link_missed_link_wrong_sign_and_decoy():
    s = score_graph(graph([Link("a", "b", 3, -0.5, 0.0), Link("d", "c", 1, 0.3, 0.0)]), TRUTH)
    assert s["false_positives"] == [("d", "c")]
    assert s["missed"] == [("b", "c")]
    assert s["precision"] == 0.5 and s["recall"] == 0.5 and s["shd"] == 2
    assert s["lag_accuracy"] == 0.0 and s["sign_accuracy"] == 0.0
    assert s["decoy_causes_something"]


def test_self_links_are_not_scored():
    s = score_graph(graph([Link("a", "a", 1, 0.9, 0.0), Link("a", "b", 1, 0.5, 0.0)]), TRUTH)
    assert s["found_edges"] == 1
