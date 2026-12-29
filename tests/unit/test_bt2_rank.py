from pathlib import Path

import pytest

from geo.studio import bt2_rank, v4_reward
from geo.studio.fix001_pool import profile_pool
from scripts.bt2_rank_audit import exact


def preview():
    source = "青云套餐价格为30元。红枫套餐价格为350元。"
    questions = ["青云套餐价格是多少元？", "红枫套餐价格是多少元？"]
    return profile_pool(source, questions)


def test_short_lookup_uses_operation_and_preserves_qualification(monkeypatch):
    p = preview()
    orig, *rows = p["candidates"]
    selected = next(x for x in rows if x["eligible"] and x["operation"] == "E06")
    selected["id"] = "bizarre-candidate-value"
    blocked = selected | {
        "id": "E06",
        "text": selected["text"] + "篡改。",
        "proof": selected["proof"] | {"state": "REVIEW_REQUIRED"},
    }
    p["candidates"] = [orig, blocked, selected]
    monkeypatch.delenv("GEO_V4_REWARD_PATH", raising=False)
    choices, diag = bt2_rank.select(p, family_id="example", ablations=True)
    assert diag["eligible"] == ["noop", "bizarre-candidate-value"]
    assert diag["short"] == ["bizarre-candidate-value"]
    assert choices["E06_ALWAYS"] == "bizarre-candidate-value"
    assert choices["B9_FIXED"] == choices["B9_ORIGINAL"] == "noop"
    assert set(choices.values()) <= set(diag["eligible"])
    assert not diag["authorized_for_save"]


def mock_model(monkeypatch):
    n = len(v4_reward.COLUMNS)
    coeff = [0.0] * (n + 1)
    coeff[v4_reward.COLUMNS.index("is_qa")] = 10.0
    m = {k: [0.0] * (n + 1) for k in v4_reward.TERMS}
    m.update(mean=[0.0] * n, scale=[1.0] * n, rank=coeff)
    monkeypatch.setattr(bt2_rank, "_model", lambda *_: (m, None))


def test_supported_mapping_and_ablation(monkeypatch):
    mock_model(monkeypatch)
    p = preview()
    orig, *rows = p["candidates"]
    a = next(x for x in rows if x["eligible"] and x["operation"] == "E06")
    p["candidates"] = [orig, a | {"id": "local-instance", "operation": "equivalent"}]
    choices, diag = bt2_rank.select(p, family_id="example", ablations=True)
    assert choices["B9_FIXED"] == "noop"
    assert diag["predictions"]["local-instance"]["state"] == "ABSTAIN"
    choices, diag = bt2_rank.select(
        p, family_id="example", operation_map={"equivalent": "E06"}, ablations=True
    )
    assert choices["B9_ORIGINAL"] == "noop"
    assert choices["B9_FIXED"] == choices["B9_SHORT_ONLY"] == "local-instance"
    assert choices["B9_WITHOUT_OPERATION"] == choices["B9_ZERO"] == "noop"
    assert choices["B9_WITHOUT_HISTORICAL_REWARD"] == "local-instance"
    assert diag["supported_original"] == ["noop"]
    assert diag["supported_fixed"] == ["noop", "local-instance"]
    with pytest.raises(ValueError, match="frozen category"):
        bt2_rank.select(p, family_id="example", operation_map={"E06": "lead"})


def test_blob_binding_and_duplicate_identity():
    p = preview()
    index = next(
        i
        for i, row in enumerate(p["candidates"])
        if row["eligible"] and row["operation"] == "E06"
    )
    r = p["candidates"][index]
    p["candidates"][index] = r | {"text": r["text"] + "篡改。"}
    assert all(a["id"] != r["id"] for a in bt2_rank.pool(p))
    p["candidates"].append(p["candidates"][0])
    with pytest.raises(ValueError, match="duplicate candidate identity"):
        bt2_rank.pool(p)


def test_oracle_missing_is_explicit():
    assert bt2_rank.oracle(["noop", "y", "z"], {"noop": 0, "y": None}) == {
        "eligible": 3,
        "measured": 1,
        "best": 0,
    }
    assert bt2_rank.oracle(["y"], {"y": None})["best"] is None
    assert exact(0, 0) == exact(4, 4) == 1.0
    assert exact(6, 21) == pytest.approx(0.005924612283706665)


def test_locked_summary_preserves_cohort_boundary():
    path = Path("research/review/core-breakthrough002/bt02-audit.json")
    import json

    summary = json.loads(path.read_text(encoding="utf-8"))
    assert summary["formal_new_holdout"] == "PENDING_BT12"
    assert not summary["production_enabled"]
    natural, opportunity = summary["domains"]
    assert [natural["families"], opportunity["families"]] == [200, 100]
    assert natural["e06_b9_selected"] == 9
    assert [natural["e06_b9_original_strict"], natural["e06_b9_edited_strict"]] == [
        1,
        5,
    ]
    assert natural["families_competing_short"] == 0
