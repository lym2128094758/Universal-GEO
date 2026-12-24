import numpy as np
import pytest

from geo.build_learning import demo, synthetic
from geo.build_learning.methods import (
    attribution,
    bandit,
    empirical_bayes,
    linear,
    nearest,
    ope,
)
from geo.build_learning.research import compare, replay_model, train
from geo.build_learning.warehouse import build_snapshot, export_local, training_rows


def test_estimators_and_attribution():
    assert np.allclose(linear([[1], [2], [3]], [5, 7, 9]), [3, 2])
    design = {
        "mechanism": "randomized_experiment",
        "origin": "SYNTHETIC",
        "out_of_fold": True,
        "logging": [0.5, 0.5],
        "target": [0.75, 0.25],
        "exploration_prob": 0.5,
        "estimates": [1.0, 0.0],
    }
    assert ope(
        [{**design, "action": 0, "reward": 1}, {**design, "action": 1, "reward": 0}]
    ) == {"IPS": 0.75, "SNIPS": 0.75, "DR": 0.75, "ESS": 1.6}
    for patch in (
        {"exploration_prob": None},
        {"logging": [1, 0]},
        {"out_of_fold": False},
        {"mechanism": "deterministic_rule"},
    ):
        with pytest.raises(ValueError):
            ope([{**design, **patch, "action": 0, "reward": 1}])
    assert attribution(
        {frozenset(): 0, frozenset("a"): 2, frozenset("b"): 3, frozenset("ab"): 7}
    ) == {"shapley": {"a": 3, "b": 4}, "interaction": {"a×b": 2}}
    assert nearest([[0, 1], [1, 0]], [1, 0], 1) == [(1, 1.0)]
    assert empirical_bayes(["x", "x", "y", "y"], [1, 0, 0, 1])["posterior"]["x"] == 0.5
    for method in ("UCB", "THOMPSON", "LINUCB", "LINEAR_THOMPSON"):
        assert bandit(method, [[1], [1]], [[1, 1], [1, 1]])["mean_reward"] == 1


def test_time_family_guard_and_warehouse(tmp_path):
    ds = synthetic()
    assert export_local(ds, tmp_path)["verified_rows"] == 144
    kw = {k: ds[k] for k in ("space", "as_of", "train_until", "dev_until")}
    a = training_rows(ds, "SYNTHETIC")[0]
    dev = training_rows(ds, "SYNTHETIC", "dev")[0]
    cleaned = build_snapshot(
        [
            a,
            a,
            {**dev, "root_family_id": a["root_family_id"]},
            {**a, "features_at": ds["as_of"]},
            {**a, "exploration_prob": 1},
            {**a, "consent_allow_training": False},
        ],
        **kw,
    )
    assert cleaned["quality"]["rejected"] == {
        "FAMILY_LEAKAGE": 2,
        "FUTURE_INFORMATION": 1,
        "DUPLICATE": 1,
        "DETERMINISTIC_MUST_BE_NULL": 1,
        "CONSENT_BLOCKED": 1,
    }
    assert not cleaned["rows"]
    assert not build_snapshot([a, {**a, "revoked": True}], **kw)["rows"]
    lr = train(ds, "SYNTHETIC", "LINEAR")
    with pytest.raises(ValueError):
        compare([lr, train(ds, "SYNTHETIC", "LTR")])
    with pytest.raises(ValueError):
        replay_model({**lr, "parameters": [0, 0, 0]}, ds)


def test_offline_demo_repeats_and_never_publishes():
    report = demo()
    assert report == demo() and not report["production"]
    assert (
        len(report["models"]) == 4
        and report["replay"]["LTR"]["pairwise_accuracy"] > 0.8
    )
    assert report["quarantine"] and all(not x["enabled"] for x in report["quarantine"])
