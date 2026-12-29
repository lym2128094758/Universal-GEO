from pathlib import Path

import pytest

from scripts.bt2_learning import partitions, relative_strata, substantive_pairs
from scripts.bt2_rank_audit import read
from scripts.bt2_rank_verify import table

HUB = Path("research/review/core-breakthrough002")


def test_relative_prior_only_uses_measured_within_family_delta():
    sample = {
        "f1": [
            {"arm": "A3", "operation": "E06", "y": 0.5},
            {"arm": "Z", "operation": "qa", "y": 1.0},
            {"arm": "N", "operation": "lead", "y": None},
        ],
        "f2": [
            {"arm": "A3", "operation": "E06", "y": None},
            {"arm": "Z", "operation": "qa", "y": -1.0},
        ],
    }
    x = relative_strata(sample)
    assert x == {"qa": {"family_count": 1, "shrunk": 0.5}}


def test_split_guard_rejects_cross_family_train_and_test():
    bad = [{"family": "A", "split": "train"}, {"family": "A", "split": "test"}]
    with pytest.raises(ValueError, match="crosses"):
        partitions(bad)


def test_substantive_metrics_skip_layout_and_same_variant():
    def sample(variant, arm, role="0", cite="0", substantive="1"):
        return {
            "cohort": "natural",
            "family": "N002",
            "variant_id": variant,
            "arm": arm,
            "role": role,
            "adopted": cite,
            "correct": cite,
            "substantive": substantive,
            "recommendable": "1",
            "changed": "1",
            "parsed": "1",
        }

    a = sample("1", "direct")
    pool = [
        a,
        a | {"arm": "other_alias"},
        sample("2", "short", cite="1"),
        sample("3", "layout", substantive="0"),
        sample("2", "short", role="1"),
    ]
    (row,) = substantive_pairs(pool)
    assert (
        row["competing_families"]
        == row["measurable_pairs"]
        == row["unequal_pairs"]
        == 1
    )
    assert row["cross_query_pairs"] == row["new_training_rows"] == 0
    with pytest.raises(ValueError, match="conflicting"):
        substantive_pairs([a, a | {"adopted": "1"}])


def test_public_rollback_and_inventories_are_anchored():
    inventory = table(HUB / "bt13-model-inventory.csv")
    assert {r["model"] for r in inventory} == {f"M0{i}" for i in range(1, 6)}
    assert all(r["verified"] == "1" and r["state"] == "SHADOW" for r in inventory)
    versions = table(HUB / "bt13-rollback.csv")
    assert [r["restore_equal"] for r in versions if r["tag"] == "initial"] == ["80"] * 3
    assert all(r["production"] == "0" for r in versions)
    summary = read(HUB / "bt13-learning.json")
    assert summary["new_training_rows"] == summary["production_updates"] == 0
    assert summary["feedback_status"]["old_pairs"] == 146
    assert summary["feedback_status"]["additional_pairs"] == 21
    assert summary["feedback_status"]["rollback_predictions_equal"]


def test_feedback_route_records_observation_without_label(monkeypatch):
    from contextlib import nullcontext

    from geo.studio import flow
    from geo.studio.engine_feedback import feedback

    class Ledger:
        def __init__(self):
            self.engine = self
            self.events = {}
            self.plan = {
                "name": "示例原稿",
                "state": "OPEN",
                "revision": 2,
                "stamp": "stamp",
                "scope": "",
                "source": "source",
                "retained": "示例原稿。",
            }

        def begin(self):
            return nullcontext(self)

        def execute(self, _statement):
            return None

        def bind(self, _db):
            return self

        def read(self, _space, kind, key, *, history=False):
            if kind == "engine_plan":
                return [{"body": self.plan}]
            if kind == "engine_step":
                assert history
                return [
                    {
                        "revision": 1,
                        "body": {
                            "options": [{"text": "示例候选。", "method": "原句分段"}]
                        },
                    }
                ]
            assert kind == "engine_feedback"
            return [self.events[key]] if key in self.events else []

        def save(self, _space, kind, key, row):
            assert kind == "engine_feedback" and key not in self.events
            self.events[key] = row

    monkeypatch.setattr(flow, "document", lambda *_: {"text": "示例原稿。"})
    monkeypatch.setattr(flow, "resources", lambda *_: ([], [], "stamp"))
    store = Ledger()
    event = {
        "space": "隔离研究",
        "task": "fixture",
        "name": "示例原稿",
        "kind": "平台反馈",
        "note": "已记录历史观测",
        "revision": 2,
        "step": 1,
        "index": 0,
    }
    first = feedback(store, event)
    duplicate = feedback(store, event)
    assert len(store.events) == 1 and duplicate["duplicate"]
    assert not first["training"] and not store.events[first["id"]]["authorized"]
    assert store.events[first["id"]]["class_name"] == "UNVERIFIED_OBSERVATION"
    store.plan["state"] = "REVOKED"
    with pytest.raises(PermissionError):
        feedback(store, event | {"note": "撤销后的观察"})
