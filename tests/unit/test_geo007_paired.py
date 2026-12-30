"""Fictional paired receipts and independent negative checks. No inference or panel."""

import json
from copy import deepcopy

import pytest

from geo.studio.bt5_gateway import fingerprint
from scripts import geo007_paired as runner
from scripts import geo007_pairs as calc
from scripts.autonomous_models192 import SECOND_PIN


def job(i=0, section="T0", passage="苍岭市设有青林馆。"):
    q = "苍岭市有哪些展馆？"
    parts = {"S1": passage}
    prompt, spec = runner.legacy.prompt_spec(q, parts, SECOND_PIN)
    item = {
        "family": "R001",
        "ordinal": i,
        "slot": calc.ARMS[i],
        "body": fingerprint(["toy", i]),
        "q": q,
        "refs": ["青林馆"],
        "parts": parts,
        "labels": {"S1": section},
        "used": 12,
        "ranking": [section],
        "packed": [section],
        "prompt": prompt,
        "spec": spec,
        "parser": runner.PARSER,
        "key": fingerprint(spec),
    }
    item["binding"] = runner.binding(item)
    return item


def receipt(j):
    fields = {"answer": "青林馆", "source": "S1", "quote": "青林馆"}
    r = {
        "status": "complete",
        "finish": "stop",
        "raw": json.dumps(fields, ensure_ascii=False),
        "parsed": fields,
        "usage": {"total_tokens": 23},
        "seconds": 0.25,
    }
    return {
        "key": j["key"],
        "spec": deepcopy(j["spec"]),
        "response": r,
        "digest": fingerprint(r),
    }


def group():
    family = calc.checked_table(calc.OUT / "families.csv")
    family[0].update(
        original=0,
        lead=1,
        index=2,
        opportunity=1,
        sampled=1,
        status="LOCKED",
        qualified=2,
        parents=2,
        distinct_qualified=2,
        generated=2,
        generated_parents=2,
        distinct_edits=2,
    )
    return family


def trio():
    return [job(), job(1, "C0"), job(2, "T1", "青林馆是苍岭市的展馆。")]


def slots():
    jobs = trio()
    return runner.project(
        jobs, {j["key"]: ("LOCAL", receipt(j)["response"]) for j in jobs}
    )


def test_empty_real_roster_has_no_invocation_or_claim_of_a_tie():
    assert runner.attest()["slots"] == 0
    stats = calc.check()
    assert stats["panel"] == stats["identity_fallbacks"] == 160
    assert (
        stats["new_attempts"]
        == stats["unique_requests"]
        == stats["sampled"]
        == stats["slots"]
        == 0
    )
    assert stats["human_semantics"] == stats["causal_use"] == "UNKNOWN"
    for c in ("lead_minus_index", "lead_minus_original", "index_minus_original"):
        for m in calc.METRICS:
            observed = stats["contrasts"]["opportunity"][c][m]
            assert observed["observed"] == observed["ties"] == 0
            assert observed["mean_delta"] == observed["net_count_bounds"] == calc.NA
            assert stats["contrasts"]["all_potential"][c][m]["net_count_bounds"] == [
                -160,
                160,
            ]


def test_empty_batch_never_reads_held_or_cache_or_starts_a_session(
    tmp_path, monkeypatch
):
    def forbidden(*args, **kwargs):
        pytest.fail("access outside empty roster")

    monkeypatch.setattr(runner, "unique_read", forbidden)
    monkeypatch.setattr(runner, "request", forbidden)
    assert runner.jobs_for(None, None, []) == []
    (tmp_path / "selection.json").write_text("{}", encoding="utf8")
    assert runner.resolve([], tmp_path, None, None, None, tmp_path / "absent") == []
    assert not list((tmp_path / "paired").glob("*.attempt"))
    assert json.loads((tmp_path / "paired" / "requests.json").read_text()) == []


def test_empty_roster_rejects_injected_job_before_work(tmp_path):
    with pytest.raises(ValueError, match="locked job count"):
        runner.resolve([job()], tmp_path, None, None, None)
    assert not list(tmp_path.iterdir())
    with pytest.raises(ValueError, match="outside selected"):
        runner.jobs_for(
            None, None, [("R001", i, s, "toy") for i, s in enumerate(calc.ARMS)]
        )


def test_orphan_attempt_fails_closed_without_call(tmp_path):
    (tmp_path / "selection.json").write_text("{}", encoding="utf8")
    folder = tmp_path / "paired"
    folder.mkdir()
    (folder / "0.attempt").write_text("unbound")
    with pytest.raises(ValueError, match="orphan attempt"):
        runner.resolve([], tmp_path, None, None, None)


def test_one_answer_is_reparsed_per_source_without_extra_charge():
    s = slots()
    assert [x["origin"] for x in s] == ["LOCAL", "REUSED", "LOCAL"]
    assert [x["strict"] for x in s] == [1, 0, 1]
    assert [x["source_target"] for x in s] == [1, 0, 1]
    families, changes, counts = calc.summarize(group(), s)
    assert [x["strict"] for x in changes] == [-1, 0, -1]
    assert (
        counts["new_attempts"] == 2
        and counts["tokens"] == 46
        and counts["seconds"] == 0.5
    )
    assert (
        counts["body_changed_same_prompt"] == counts["changed_prompt_same_answer"] == 1
    )
    assert counts["match_without_strict"] == 1
    assert (
        families[0]["different_parent_inputs"] == 1
        and families[0]["all_three_different"] == 0
    )
    assert (
        counts["contrasts"]["sampled"]["lead_minus_original"]["strict"]["losses"] == 1
    )


@pytest.mark.parametrize(
    "field",
    [
        "q",
        "prompt",
        "parser",
        "body",
        "key",
        "refs",
        "labels",
        "ranking",
        "parts",
        "used",
        "ordinal",
        "family",
        "slot",
    ],
)
def test_job_detachment(field):
    j = job()
    if field == "labels":
        j[field] = {"S1": "C0"}
    elif field == "parts":
        j[field] = {"S1": "句子被换了。"}
    elif field in ("used", "ordinal"):
        j[field] += 1
    elif field in ("refs", "ranking"):
        j[field] = ["other"]
    else:
        j[field] = "other"
    with pytest.raises(ValueError):
        runner.verify_job(j)


@pytest.mark.parametrize(
    "field",
    ["model", "version", "task", "revision", "gateway", "context", "input", "params"],
)
def test_same_passage_wrong_request_is_not_reused(field):
    j = job()
    record = receipt(j)
    record["spec"][field] = None
    record["key"] = fingerprint(record["spec"])
    with pytest.raises(ValueError):
        runner.checked_response(record, j, runner.PARSER)


@pytest.mark.parametrize(
    "change",
    ["version", "metadata", "finish", "response", "parsed", "duplicate", "partial"],
)
def test_untrusted_legacy_record_cannot_replace_unknown(change):
    j = job()
    rec = receipt(j)
    version = runner.PARSER
    if change == "version":
        version = "old-parser"
    elif change == "metadata":
        rec["parser"] = "future"
    elif change == "finish":
        rec["response"]["finish"] = "length"
    elif change == "response":
        rec["digest"] = "changed"
    elif change == "duplicate":
        rec["response"]["raw"] = '{"source":"S1","source":"S2","answer":"","quote":""}'
    elif change == "partial":
        rec["response"]["status"] = "incomplete"
    else:
        rec["response"]["parsed"]["quote"] = "tamper"
    if change != "response":
        rec["digest"] = fingerprint(rec["response"])
    with pytest.raises((ValueError, TypeError)):
        runner.checked_response(rec, j, version)


def test_duplicate_json_key_rejected(tmp_path):
    path = tmp_path / "entry.json"
    path.write_text('{"parser":"a","parser":"b"}')
    with pytest.raises(ValueError, match="duplicate"):
        runner.unique_read(path)


def test_quarantine_inconsistent_caches(tmp_path):
    j = job()
    a, b = tmp_path / "old", tmp_path / "other"
    a.mkdir()
    b.mkdir()
    key = j["key"]
    rec = receipt(j)
    anchors = {key: {"parser": runner.PARSER, "response": rec["digest"]}}
    assert runner.old_cache(j, [a, b], {}) == ("NEW", None)
    assert runner.old_cache(j, [a, b], anchors) == ("QUARANTINED", None)
    for folder in (a, b):
        (folder / (key + ".json")).write_text(json.dumps(rec), encoding="utf8")
    assert runner.old_cache(j, [a, b], {}) == ("QUARANTINED", None)
    assert runner.old_cache(j, [a, b], anchors) == ("HISTORICAL", rec["response"])
    rec["response"]["seconds"] = 1.0
    rec["digest"] = fingerprint(rec["response"])
    (b / (key + ".json")).write_text(json.dumps(rec), encoding="utf8")
    assert runner.old_cache(j, [a, b], anchors) == ("QUARANTINED", None)


def test_exclusive_budget_all_60_and_resume_without_retry(tmp_path):
    keys = [fingerprint(["toy", i]) for i in range(60)]
    for key in keys:
        assert runner.reserve(tmp_path, keys, key) is True
        assert not runner.reserve(tmp_path, keys, key)
    assert len(list(tmp_path.glob("*.attempt"))) == 60
    extra = fingerprint("other")
    for altered, key in (
        (keys + [extra], extra),
        (keys, extra),
        (keys[:2] * 2, keys[0]),
        (keys[::-1], keys[-1]),
    ):
        with pytest.raises(ValueError):
            runner.reserve(tmp_path, altered, key)
    (tmp_path / "0.attempt").write_text("torn", encoding="ascii")
    with pytest.raises(ValueError, match="reservation drift"):
        runner.reserve(tmp_path, keys, keys[0])


@pytest.mark.parametrize(
    "change",
    [
        {"origin": "LOCAL"},
        {"mapping": "S1=T1"},
        {"request": "Q3"},
        {"attempts": 1},
        {"tokens": 23},
        {"strict": 1},
        {"source_target": 1},
        {"answer": "A1"},
        {"mapping": "S2=C0"},
        {"mapping": "S1=C0|S2=T1"},
        {"ordinal": 0},
        {"reply": "invalid"},
        {"used": 257},
        {"extra": "not_public"},
    ],
)
def test_public_tables_reject_detached_or_impossible_rows(change):
    data = slots()
    data[1].update(change)
    with pytest.raises(ValueError):
        calc.summarize(group(), data)


def test_shared_label_must_explain_all_source_maps():
    data = slots()
    data[0]["mapping"] = "S1=T0|S2=C0"
    data[1]["mapping"] = "S1=T1|S2=C1"
    with pytest.raises(ValueError, match="mapped source"):
        calc.summarize(group(), data)
    data[1]["mapping"] = "S1=C1|S2=T1"
    calc.summarize(group(), data)


def test_repeat_or_omitted_slot_fails():
    for data in (slots()[:-1], slots() + slots()[0:1], slots()[::-1]):
        with pytest.raises(ValueError):
            calc.summarize(group(), data)


def test_incomplete_request_is_not_scored_twice_or_as_a_loss():
    jobs = trio()
    a, c = jobs[0], jobs[2]
    s = runner.project(
        jobs,
        {
            a["key"]: ("RESERVED", None),
            c["key"]: ("HISTORICAL", receipt(c)["response"]),
        },
    )
    _, _, res = calc.summarize(group(), s)
    assert res["new_attempts"] == 1 and res["tokens"] == res["seconds"] == calc.NA
    pair = res["contrasts"]["sampled"]["lead_minus_original"]
    assert pair["answer_match"]["net_count_bounds"] == [0, 0]
    assert pair["strict"]["net_count_bounds"] == [-1, 1]
    assert pair["strict"]["observed"] == pair["strict"]["ties"] == 0
    assert res["contrasts"]["sampled"]["index_minus_original"]["strict"][
        "net_count_bounds"
    ] == [0, 1]
    assert res["contrasts"]["sampled"]["lead_minus_index"]["strict"][
        "net_count_bounds"
    ] == [-1, 0]


def test_missing_identical_request_and_map_link_only_within_pair():
    j = trio()
    j[1] = job(1, "T0")
    _, _, res = calc.summarize(
        group(), runner.project(j, {x["key"]: ("QUARANTINED", None) for x in j})
    )
    pair = res["contrasts"]["sampled"]
    assert pair["lead_minus_original"]["strict"]["net_count_bounds"] == [0, 0]
    assert pair["index_minus_original"]["strict"]["net_count_bounds"] == [-1, 1]
    assert res["new_attempts"] == 0


def test_fractional_effect_and_unsampled_bounds():
    counts = calc.bounds([(1, 1, 1), (0, 0, 0), (calc.NA, -1, 0)], 5)
    assert counts["mean_delta"] == "1/2" and counts["mean_bounds"] == ["-2/5", "3/5"]
    assert [counts[k] for k in ("observed", "missing", "wins", "losses", "ties")] == [
        2,
        3,
        1,
        0,
        1,
    ]


@pytest.mark.parametrize("bad", [None, [], 7, "other", {"response": None}])
def test_bad_record_envelope_is_quarantined(tmp_path, bad):
    j = job()
    p = tmp_path / (j["key"] + ".json")
    p.write_text(json.dumps(bad))
    anchors = {j["key"]: {"parser": runner.PARSER, "response": receipt(j)["digest"]}}
    assert runner.old_cache(j, [tmp_path], anchors) == ("QUARANTINED", None)


@pytest.mark.parametrize(
    "field,value",
    [
        ("seconds", float("inf")),
        ("seconds", float("nan")),
        ("seconds", True),
        ("usage", {"total_tokens": -1}),
        ("usage", {"total_tokens": None}),
        ("usage", {"total_tokens": "23"}),
        ("usage", {"total_tokens": False}),
        ("usage", {"total_tokens": float("nan")}),
        ("usage", []),
    ],
)
def test_invalid_cost_is_quarantined(field, value, tmp_path):
    j = job()
    rec = receipt(j)
    rec["response"][field] = value
    rec["digest"] = fingerprint(rec["response"])
    (tmp_path / (j["key"] + ".json")).write_text(json.dumps(rec))
    anchors = {j["key"]: {"parser": runner.PARSER, "response": rec["digest"]}}
    assert runner.old_cache(j, [tmp_path], anchors) == ("QUARANTINED", None)


@pytest.mark.parametrize("label", ["C2", "T01", "Invalid", "Z9", "C-1", "T0|S2=T1"])
def test_resealed_invalid_source_role_is_denied(label):
    with pytest.raises(ValueError):
        runner.verify_job(job(section=label))


def test_packed_order_is_a_subsequence_after_duplicate_text_elision():
    j = job()
    j["ranking"] = ["C0", "T0", "C1", "T1"]
    j["parts"] = {"S1": "晨星市博物馆。", "S2": "苍岭市青林馆。", "S3": "西湖公园。"}
    j["labels"] = {"S1": "C0", "S2": "C1", "S3": "T1"}
    j["packed"] = list(j["labels"].values())
    j["prompt"], j["spec"] = runner.legacy.prompt_spec(j["q"], j["parts"], SECOND_PIN)
    j["key"] = fingerprint(j["spec"])
    j["binding"] = runner.binding(j)
    runner.verify_job(j)
    for seq in (["C0", "C0", "T1"], ["C0", "T1", "C1"]):
        j["packed"] = seq
        j["labels"] = dict(zip(j["parts"], seq, strict=True))
        j["binding"] = runner.binding(j)
        with pytest.raises(ValueError):
            runner.verify_job(j)


def test_real_ge02_dedup_order_on_fiction():
    pytest.importorskip("tokenizers")
    from scripts.bt5_env import tokenizer_units

    try:
        tokenizer_units()
    except FileNotFoundError:
        pytest.skip("offline tokenizer unavailable")
    j = runner.build_job(
        "SYN",
        0,
        "original",
        "青林馆位于苍岭市。\n苍岭市设有林海馆。",
        "苍岭市的青林馆位于哪里？",
        ["苍岭市"],
        ["青林馆位于苍岭市。\n", "青林馆位于圆木市。"],
    )
    runner.verify_job(j)
    assert j["ranking"] == ["C0", "T0", "C1", "T1"]
    assert j["packed"] == ["C0", "C1", "T1"]


def synthetic_indices():
    def mark(n):
        return {
            "receipt": fingerprint(["key", n]),
            "model": SECOND_PIN,
            "response": fingerprint(["reply", n]),
        }

    cells = []
    for i, r in enumerate(runner.rows(runner.HUB / "ledger.csv")):
        c = {"family": r["id"], "arm": r["arm"], "view": r["view"]}
        if r["reply"] != "missing":
            c.update(mark(i % 527))
        cells.append(c)
    previous = [
        {"family": r["family"], "ordinal": int(r["ordinal"])}
        for r in runner.rows(runner.legacy.DEST / "paired.csv")
    ]
    previous.extend(
        {"family": r["family"], "ordinal": -1}
        for r in runner.rows(runner.legacy.OUT / "pick_failures.csv")
    )
    for i, item in enumerate(previous):
        item.update(mark(527 + i % 30))
    return cells, previous


def test_only_exact_historical_missing_cells_may_have_no_receipt():
    cells, previous = synthetic_indices()
    assert sum("receipt" not in c for c in cells) == 2
    assert len(runner.anchors_for(cells, previous)) == 557
    empty = next(c for c in cells if "receipt" not in c)
    empty.update(receipt=cells[0]["receipt"], response=cells[0]["response"])
    with pytest.raises(ValueError, match="absent draft"):
        runner.anchors_for(cells, previous)


@pytest.mark.parametrize(
    "defect", ["model", "missing", "duplicate", "conflict", "bad_key", "detached"]
)
def test_old_cache_index_is_not_a_bag_of_receipts(defect):
    cells, previous = synthetic_indices()
    if defect == "model":
        cells[0]["model"] = "another"
    elif defect == "missing":
        cells.pop()
    elif defect == "duplicate":
        cells[1] = cells[0]
    elif defect == "conflict":
        cells[527]["response"] = fingerprint("other")
    elif defect == "bad_key":
        cells[0]["receipt"] = "bad"
    else:
        previous[2] = previous[0]
    with pytest.raises(ValueError):
        runner.anchors_for(cells, previous)
