"""Synthetic mechanics and blinded-form negative tests only. No inference."""

import json

import pytest

from scripts import geo006_paired as p


def sample():
    answer = {"answer": "甲校", "quote": "甲校在此", "source": "S1"}
    response = {
        "status": "complete",
        "finish": "stop",
        "parsed": answer,
        "raw": json.dumps(answer),
        "seconds": 0.25,
        "usage": {"total_tokens": 50},
    }
    parts = {"S1": "甲校在此", "S2": "乙校在此"}
    prompt, spec = p.prompt_spec("地址？", parts, "test")
    return {
        "q": "地址？",
        "refs": ["甲校"],
        "parts": parts,
        "labels": {"S1": "T0", "S2": "C0"},
        "method": "structured_summary",
        "ranking": ["T0", "C0"],
        "ordinal": 2,
        "family": "R019",
        "response": response,
        "body": "synthetic",
        "used": 6,
        "key": p.fingerprint(spec),
        "prompt": prompt,
        "spec": spec,
        "cached": None,
        "origin": "LOCAL",
    }


def cached(j):
    return {
        "response": j["response"],
        "spec": j["spec"],
        "key": j["key"],
        "digest": p.fingerprint(j["response"]),
    }


def test_locks_and_traversal(tmp_path):
    lock = tmp_path / "lock"
    dep = tmp_path / "policy"
    dep.write_text("old")
    snapshot = {
        "version": "geo006-1",
        "budget": 21,
        "inputs": {"policy": p.digest(dep)},
        "selections": [
            {"family": k, "arm_id": a, "ordinal": 1, "method": "NO_OP", "body_id": "B0"}
            for k in p.IDS
            for a in "ABCD"
        ],
    }

    def check(obj):
        lock.write_text(json.dumps(obj))
        return p.locked(lock, p.digest(lock), root=tmp_path)

    assert check(snapshot) == snapshot
    for bad in (
        {"version": "unbound"},
        {"budget": 22},
        {"selections": snapshot["selections"][:-1]},
        {"inputs": {"../x": "untrusted"}},
    ):
        with pytest.raises(ValueError):
            check(snapshot | bad)
    dep.write_text("updated")
    with pytest.raises(ValueError):
        check(snapshot)


def test_reservations_survive_restart_and_cap(tmp_path):
    keys = [str(n) for n in range(21)]
    for k in keys:
        assert p.reserve(tmp_path, keys, k)
        assert not p.reserve(tmp_path, keys, k)
    for changed, key in (
        (keys + ["extra"], "extra"),
        (keys, "extra"),
        (keys[::-1], "0"),
        (["0", "0"], "0"),
    ):
        with pytest.raises(ValueError):
            p.reserve(tmp_path, changed, key)
    assert len(list(tmp_path.glob("*.attempt"))) == 21


def test_spec_matches_existing_gateway_without_call(tmp_path):
    j = sample()
    p.checkpoint(tmp_path / (j["key"] + ".json"), cached(j))

    def stop():
        pytest.fail("cache miss")

    rec = p.request(
        stop,
        "qwen25_15b",
        "test",
        "ANSWER_GENERATION",
        j["prompt"],
        revision="answer-1",
        limit=320,
        fields=p.FIELDS,
        cache=tmp_path,
    )
    assert rec["cached"]
    assert p.validate_cached(rec, j["spec"]) == j["response"]


def test_no_retry_after_interruption_and_no_false_failure(tmp_path):
    j = sample()
    assert p.reserve(tmp_path, [j["key"]], j["key"])
    p.collect([j], tmp_path, lambda: pytest.fail("retried"))
    row = p.diagnosis(j)
    assert (
        row["status"] == "INTERRUPTED"
        and row["strict"] == p.UNKNOWN
        and row["attempts"] == 1
    )


def test_exact_key_reuse_and_row_recomputation(tmp_path):
    x = sample()
    y = x | {"body": "different"}
    p.reserve(tmp_path, [x["key"]], x["key"])
    p.checkpoint(tmp_path / (x["key"] + ".json"), cached(x))
    p.collect([x, y], tmp_path)
    assert x["origin"] == "LOCAL" and y["origin"] == "REUSED"
    assert sum(p.diagnosis(z)["attempts"] for z in (x, y)) == 1
    with pytest.raises(ValueError):
        p.collect([x | {"prompt": "other"}], tmp_path)


@pytest.mark.parametrize(
    "change", ["seed", "version", "parse", "raw", "digest", "key", "insertion_order"]
)
def test_cache_mismatch(change):
    j = sample()
    rec = cached(j)
    spec = json.loads(json.dumps(j["spec"]))
    if change == "seed":
        spec["params"]["seed"] = 9
    elif change == "version":
        spec["version"] = "another"
    elif change == "insertion_order":
        _, spec = p.prompt_spec(
            j["q"], dict(reversed(list(j["parts"].items()))), "test"
        )
    elif change in ("parse", "raw"):
        rec["response"]["parsed" if change == "parse" else "raw"] = {}
        if change == "raw":
            rec["response"]["raw"] = json.dumps(
                {"answer": "x", "source": "S1", "quote": "x"}
            )
        rec["digest"] = p.fingerprint(rec["response"])
    else:
        rec[change] = "bad"
    with pytest.raises(ValueError):
        p.validate_cached(rec, spec)


def test_proxies_and_target_scope_separate():
    j = sample()
    d = p.diagnosis(j)
    assert d["strict"] == 1 and d["source_target"] == 1
    assert (
        d["causal_contribution"]
        == d["supports_claim"]
        == d["answer_correct"]
        == p.UNKNOWN
    )
    rival = p.diagnosis(j | {"labels": {"S1": "C0", "S2": "T0"}})
    assert (
        rival["answer_match"] == rival["citation_located"] == 1
        and rival["strict"] == rival["source_target"] == 0
    )
    missing = p.diagnosis(
        j | {"response": {"status": "incomplete"}, "origin": "HISTORICAL"}
    )
    assert missing["strict"] == missing["citation_located"] == p.UNKNOWN


def test_anonymous_cases_and_arbitration():
    j = sample()
    cases, join = p.blinded([j, j | {"method": "PICK"}], "salt")
    assert len(cases) == 1 and len(join) == 2
    assert all(
        s not in json.dumps(cases)
        for s in ("R019", "structured_summary", "PICK", "qwen")
    )

    def ballot(seat):
        b = p.form(cases, seat)
        b["reviewer"] = "judge" + seat
        b["rows"][0].update(
            {k: "YES" for k in p.JUDGMENTS}, note="checked", source_id="S1"
        )
        return b

    a, b, c = [ballot(s) for s in "ABC"]
    assert p.reconcile(cases, a, b)["disputes"] == 0
    with pytest.raises(ValueError):
        p.reconcile(cases, a, b, c)
    b["rows"][0]["supports_claim"] = "NO"
    assert p.reconcile(cases, a, b)["disputes"] == 1
    assert p.reconcile(cases, a, b, c)["records"][cases[0]["id"]] == ["YES"] * 8 + [
        "S1"
    ]
    for bad in (
        {"reviewer": "judgeA"},
        {"version": "stale"},
        {"rows": b["rows"] * 2},
        {"rows": [b["rows"][0] | {"source_id": "S8"}]},
        {"rows": [b["rows"][0] | {"binding": "tampered"}]},
        {"rows": [b["rows"][0] | {"supports_claim": ""}]},
    ):
        with pytest.raises(ValueError):
            p.reconcile(cases, a, b | bad)
    with pytest.raises(ValueError):
        p.reconcile([cases[0] | {"question": "changed"}], a, b)


def test_frozen_recount_and_no_double_credit():
    summary = p.public_check()
    assert summary["families"] == 9 and summary["rows"] == 21
    assert summary["new_attempts"] == 9 and summary["origin"] == {
        "HISTORICAL": 12,
        "LOCAL": 9,
    }
    data = p.rows(p.DEST / "paired.csv")
    groups = p.rows(p.DEST / "paired_requests.csv")
    assert len({(x["family"], x["request_class"]) for x in groups}) == 18
    assert {x["request_class"] for x in groups if x["family"] == "R125"} == {"0"}
    assert len({x["request_class"] for x in groups if x["family"] == "R019"}) == 3
    for field in ("answer_match", "strict"):
        stats = summary["comparison"][field]
        assert (
            stats["family_wins"] == stats["family_losses"] == 1
            and stats["family_ties"] == 7
        )
    with pytest.raises(ValueError):
        p.summarize([data[0] | {"attempts": "1"}, *data[1:]])
    with pytest.raises(ValueError):
        p.summarize([data[0] | {"answer_correct": "1"}, *data[1:]])
    with pytest.raises(ValueError):
        p.summarize([data[0] | {"strict": "1"}, *data[1:]])
    with pytest.raises(ValueError):
        p.summarize(data[:-1] + [data[0]])


def test_partial_pairs_not_zero_imputed():
    data = p.rows(p.DEST / "paired.csv")
    row = next(
        x for x in data if x["family"] == "R019" and x["method"] == "structured_summary"
    )
    row.update(dict.fromkeys(p.TARGETS, p.UNKNOWN), status="incomplete")
    changes, summary = p.summarize(data)
    assert summary["comparison"]["strict"]["families_complete"] == 8
    assert (
        next(x for x in changes if x["method"] == "structured_summary")["strict"]
        == p.UNKNOWN
    )
