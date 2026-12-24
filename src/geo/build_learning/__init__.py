"""Reproducible synthetic training; no private articles or platform observations."""

import numpy as np

from .methods import attribution, bandit, empirical_bayes, nearest, ope
from .research import compare, discover, replay_model, train
from .warehouse import build_snapshot, training_rows


def synthetic(seed=42):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(36):
        month = 1 + i // 12
        ts = f"2026-{month:02d}-{1 + i % 12:02d}T00:00:00Z"
        family = f"synthetic-{i}"
        offset = rng.normal(scale=0.15)
        for j in range(4):
            x = [float(rng.normal()), float(j - 1.5)]
            rows.append(
                {
                    "id": f"{family}/{j}",
                    "features": x,
                    "space": "synthetic",
                    "query_id": "Q1",
                    "features_at": ts,
                    "decided_at": ts,
                    "available_at": ts,
                    "source_id": family,
                    "source_version": "1",
                    "root_family_id": family,
                    "reward_kind": "SYNTHETIC",
                    "origin": "SYNTHETIC",
                    "feature_version": "demo-v1",
                    "consent_allow_training": True,
                    "self_origin_flag": False,
                    "mechanism": "deterministic_rule",
                    "reward": int(x[0] + 0.9 * x[1] + offset > 0),
                    "exploration_prob": None,
                    "intent": "comparison",
                    "compatible_parent": "STR_CORE_0004",
                    "failure": "跨页参数列错位" if i % 3 == 0 else None,
                }
            )
    return build_snapshot(
        rows,
        space="synthetic",
        train_until="2026-02-01T00:00:00Z",
        dev_until="2026-03-01T00:00:00Z",
        as_of="2026-04-01T00:00:00Z",
    )


def demo(seed=42):
    data = synthetic(seed)
    runs = [
        train(data, "SYNTHETIC", method)
        for method in ("LINEAR", "LOGISTIC", "GBDT", "LTR")
    ]
    training = training_rows(data, "SYNTHETIC")
    x = [r["features"] for r in training]
    y = [r["reward"] for r in training]
    environment = [[v, 1 - v] for v in y]
    rng = np.random.default_rng(seed + 1)
    randomized = []
    for outcomes in environment:
        action = int(rng.integers(2))
        randomized.append(
            {
                "mechanism": "randomized_experiment",
                "origin": "SYNTHETIC",
                "out_of_fold": True,
                "logging": [0.5, 0.5],
                "target": [0.8, 0.2],
                "exploration_prob": 0.5,
                "estimates": [0.5, 0.5],
                "action": action,
                "reward": outcomes[action],
            }
        )
    return {
        "source": "SYNTHETIC",
        "seed": seed,
        "version": data["dataset_version"],
        "quality": data["quality"],
        "models": compare(runs[:3]) + compare(runs[3:]),
        "replay": {r["algorithm"]: replay_model(r, data) for r in runs},
        "empirical_bayes": empirical_bayes([r["root_family_id"] for r in training], y),
        "nearest": nearest(x, [0.2, 0.5]),
        "bandit": {
            name: bandit(name, x, environment, seed)
            for name in ("UCB", "THOMPSON", "LINUCB", "LINEAR_THOMPSON")
        },
        "ope": ope(randomized),
        "attribution": attribution(
            {frozenset(): 0, frozenset("a"): 2, frozenset("b"): 3, frozenset("ab"): 7}
        ),
        "quarantine": discover(training),
        "production": False,
    }
