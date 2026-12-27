"""Observe held-back evidence losses without modifying any production policy."""

import argparse
from collections import Counter
from pathlib import Path
from uuid import UUID

from geo.build_learning.methods import bandit, empirical_bayes, nearest, ope
from geo.build_lifecycle.drift import monitor
from geo.build_strategy import fingerprint
from geo.domain.state_machines import (
    TRANSITIONS,
    StrategyLifecycle,
    TransitionEvidence,
    validate_transition,
)
from scripts.rd2_audit225 import read, store


def governance():
    valid = denied = 0
    for src in StrategyLifecycle:
        for dst in StrategyLifecycle:
            try:
                validate_transition(
                    src, dst, TransitionEvidence(decision_id=UUID(int=287))
                )
            except ValueError:
                denied += 1
                continue
            if dst not in TRANSITIONS[src]:
                raise ValueError("Unexpected transition")
            valid += 1
    try:
        ope([{"mechanism": "deterministic", "exploration_prob": None}])
    except ValueError:
        return {
            "states": len(StrategyLifecycle),
            "edges": sum(map(len, TRANSITIONS.values())),
            "without_evidence": valid,
            "denied_without_evidence": denied,
            "ope": "NOT_IDENTIFIED",
        }
    raise RuntimeError("Unlogged assignment accepted")


def shadow(rows):
    if len({r["family"] for r in rows}) != len(rows):
        raise ValueError("Duplicate family")
    contexts = []
    rewards = []
    sectors = sorted({r["sector"] for r in rows})
    ordered = sorted(rows, key=lambda r: fingerprint("287:" + r["family"]))
    for row in ordered:
        o = row["observations"]
        pair = [o[k]["union"] for k in ("O", "M")]
        if any(v not in (0, 1) for v in pair):
            raise ValueError("Incomplete pair")
        contexts.append(
            [1, int(o["O"]["used"] == 256)] + [int(row["sector"] == k) for k in sectors]
        )
        rewards.append(pair)
    cut = len(rows) // 2
    losses = [int(x > y) for x, y in rewards]
    groups = [r["sector"] for r in ordered]
    prior = empirical_bayes(groups[:cut], losses[:cut])
    cards = []
    for i in range(cut, len(rows)):
        ids = nearest(contexts[:cut], contexts[i], k=5)
        cards.append(
            {
                "family": ordered[i]["family"],
                "sector": groups[i],
                "examples": [ordered[j]["family"] for j, _ in ids],
                "similar_losses": sum(losses[j] for j, _ in ids),
                "prior_loss": prior["posterior"].get(groups[i], prior["prior_mean"]),
                "recommendation": "KEEP_ORIGINAL",
                "reason": "No validated incremental benefit; layout may separate evidence",
                "mode": "RESEARCH_ONLY",
                "actual_loss": losses[i],
            }
        )
    alerts = monitor(losses[:cut], losses[cut:]) if len(set(losses[:cut])) > 1 else {}
    summary = {
        "split": "sha256 family order, development replay, not temporal",
        "train": cut,
        "replay": len(cards),
        "training_losses": sum(losses[:cut]),
        "observed_losses": sum(losses[cut:]),
        "prior": prior,
        "review_losses_by_sector": dict(
            Counter(c["sector"] for c in cards if c["actual_loss"])
        ),
        "order_sensitivity": {k: alerts.get(k) for k in ("EWMA", "CUSUM")},
        "simulated": {},
        "governance": governance(),
        "business_training": 0,
        "promotions": 0,
        "production_weight_updates": 0,
    }
    for method in ("UCB", "LINUCB", "THOMPSON", "LINEAR_THOMPSON"):
        result = bandit(method, contexts, rewards, seed=287)
        summary["simulated"][method] = {k: result[k] for k in ("counts", "mean_reward")}
    return cards, summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    root = p.parse_args().root
    out = root / "BUILD-287"
    out.mkdir(exist_ok=True)
    cards, stats = shadow(read(root / "BUILD-279/replay-private-local.json"))
    store(out / "cards-private-local.json", cards)
    store(out / "aggregate.json", stats)
    print(stats)
