import json

import pytest

from geo.studio.engine_v4_queue import MachineQueue
from geo.studio.engine_v4_review import REASONS, prompts, review_pair
from geo.verification.independent_shadow import Inference, NLIResult
from scripts.v4_review_stats import alpha, kappa


def _vote(role, prompt):
    return {"pick": "相当", "reason": REASONS[role][0]}


def _entail(pairs):
    return [NLIResult(Inference.ENTAILMENT, 0.9) for _ in pairs]


def test_blind_payload_and_reversal():
    a = "中心周日开放。每人限借两册。"
    b = "每人限借两册。中心周日开放。"
    one = prompts(a, b, ["借几册？"])
    two = prompts(a, b, ["借几册？"], True)
    for k in "AC":
        first = json.loads(one[k][0].split("\n", 1)[1])
        reverse = json.loads(two[k][0].split("\n", 1)[1])
        assert first["左"] == reverse["右"] == a
        assert first["右"] == reverse["左"] == b
        assert set(first) == (
            {"问题", "左", "右", "授权依据"} if k == "A" else {"问题", "左", "右"}
        )
    r = review_pair(a, b, [], invoke=_vote, entail=_entail)
    assert (
        len(r["dimensions"]) == 18
        and not r["approval"]
        and not r["authorized_for_save"]
    )
    assert r["roles"]["A"]["ranges"]


def test_roles_cannot_override_numeric_or_polarity_disagreement():
    for t, v in [
        ("甲套餐100元，乙套餐200元。", "甲套餐200元，乙套餐100元。"),
        ("甲支持退款，乙不支持退款。", "甲不支持退款，乙支持退款。"),
    ]:
        r = review_pair(t, v, [], invoke=_vote, entail=_entail)
        assert r["status"] != "PASS" and not r["authorized_for_save"]
    missing = review_pair("第一句。", "第一句。", [])
    assert missing["roles"]["B"]["status"] == "NOT_RUN" and missing["status"] != "PASS"
    with pytest.raises(ValueError):
        review_pair("", "A", [])


def test_frozen_retry_and_permission_change(tmp_path):
    granted = {"ticket"}
    q = MachineQueue(
        tmp_path, "A", lambda tenant, t: t in granted, adapter_version="one"
    )
    k = q.submit("ticket", "样品封存。", "样品封存。", [])
    assert q.submit("ticket", "样品封存。", "样品封存。", []) == k
    with pytest.raises(RuntimeError):
        q.run(k)
    assert list(q.pending()) == [k]
    f = q.batch([k, k], invoke=_vote, entail=_entail)
    assert len(f) == 1 and f[k].result(timeout=10)["machine_only"]
    assert q.run(k) == q.get(k)
    assert "样品" not in json.dumps(q.export([k]), ensure_ascii=False)
    assert not list(q.pending())
    with pytest.raises(FileNotFoundError):
        MachineQueue(tmp_path, "B", lambda *_: True, adapter_version="one").get(k)
    granted.clear()
    with pytest.raises(PermissionError):
        q.get(k)
    with pytest.raises(ValueError):
        q.get("../input")
    granted.add("ticket")
    path = q.root / k / "frozen.json"
    data = json.loads(path.read_text(encoding="utf8"))
    data["result"]["approval"] = True
    path.write_text(json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        q.get(k)


def test_revoke_during_review_is_not_persisted(tmp_path):
    auth = {"enabled": True}
    q = MachineQueue(tmp_path, "work", lambda *_: auth["enabled"], adapter_version="v1")
    k = q.submit("case", "样品封存。", "样品封存。", [])

    def revoke(role, prompt):
        auth["enabled"] = False
        return _vote(role, prompt)

    with pytest.raises(PermissionError):
        q.run(k, invoke=revoke, entail=_entail)
    assert not (q.root / k / "frozen.json").exists()


def test_nominal_agreement_degenerate_and_mixed():
    assert kappa(["yes", "no"], ["no", "yes"]) == (0, -1)
    assert kappa([1], [1]) == (1, None)
    assert alpha([[1, 1], [1, 1]]) is None
    assert alpha([[1, 1], [2, 2]]) == 1
    assert alpha([[1, 2], [1, 2]]) == pytest.approx(-0.5)


def test_frozen_anonymous_panel():
    import csv
    from collections import Counter
    from pathlib import Path

    folder = Path(__file__).resolve().parents[2] / "research" / "review" / "engine-v4"

    def table(name):
        with (folder / ("review-" + name + ".csv")).open(
            encoding="utf-8-sig", newline=""
        ) as f:
            return list(csv.DictReader(f))

    report = json.loads((folder / "review-statistics.json").read_text(encoding="utf8"))
    ratings = table("votes")
    primary = {row["i"]: row for row in ratings if row["repeat"] == "0"}
    rev = [row for row in ratings if row["repeat"] == "1"]
    assert len(primary) == report["primary"] == 109
    assert len(rev) == len({r["i"] for r in rev}) == report["reverse"] == 12
    assert len({row["id"] for row in ratings}) == len(ratings) == 121
    for row in rev:
        assert primary[row["i"]]["left_candidate"] != row["left_candidate"]
    for role in "ABCDE":
        assert Counter(row[role] for row in primary.values()) == report["roles"][role]
    for role in "AC":
        vote = role + "_vote"
        assert (
            sum(primary[r["i"]][vote] == r[vote] for r in rev)
            == report["bias"][role]["reversal_same"]
        )
    assert Counter(row["op"] for row in primary.values()) == {
        r["op"]: int(r["n"]) for r in table("operations")
    }
    controls = table("controls")
    assert Counter(row["truth"] for row in controls) == {
        "safe": 20,
        "danger": 20,
        "uncertain": 20,
    }
    for truth, counts in report["controls"].items():
        for role in "ABCDE":
            assert (
                Counter(z[role] for z in controls if z["truth"] == truth)
                == counts[role]
            )
