import json

import pytest

from geo.experiments.citation_attribution import (
    RULE,
    Atom,
    Chain,
    CitationSpan,
    ClaimRecord,
    EvidenceSpan,
    QuestionRecord,
    Vote,
    ballot,
    digest,
    evaluate_endpoints,
    reconcile,
)
from scripts.geo001_recount import OUT, public_recount, read, rows, write
from scripts.run_geo001_round1 import interval, pair


def example(case):
    ref = Atom(
        subject="东园",
        predicate="票价",
        value="18",
        unit="元",
        condition="周末",
        time="2026",
    )
    other = ref.model_copy(update={"subject": "西园"})
    alt = ref.model_copy(update={"value": "19"})
    sources = {
        "S": ref.render() + "\n" + other.render() + "\n" + alt.render(),
        "C": ref.render(),
    }

    def evidence(source, atom, key):
        b = sources[source]
        start = b.encode().index(atom.render().encode())
        return EvidenceSpan(
            evidence_id=key,
            source_id=source,
            article_version_id=digest(b),
            byte_start=start,
            byte_end=start + len(atom.render().encode()),
            text_sha256=digest(atom.render()),
            atom=atom,
        )

    e = (
        evidence("S", ref, "r"),
        evidence("S", other, "o"),
        evidence("S", alt, "a"),
        evidence("C", ref, "c"),
    )
    q = QuestionRecord(
        family_id="anon",
        question_id="q",
        question="东园周末票价？",
        article_version_id=digest(sources["S"]),
        allowed_source_ids=("S",),
        required=("r", "o") if case == "partial" else ("r",),
        evidence=e,
        model_snapshot="snapshot",
        rule=RULE,
        evaluated_at="2026-12-30",
    )
    a = ref.model_copy(
        update={
            "wrong": {"value": "19"},
            "other": {"subject": "西园"},
            "year": {"time": "2024"},
            "condition": {"condition": ""},
            "unit": {"unit": "角"},
            "supported_wrong": {"value": "19"},
            "nfkc": {"value": "１８"},
        }.get(case, {})
    )
    c = ClaimRecord(claim_id="k", reference_id="r", atom=a)
    text = a.render()
    spans = []
    for j, i in enumerate(
        {
            "absent": [],
            "competitor": [3],
            "wrong_subject": [1],
            "wrong_quote": [2],
            "supported_wrong": [2],
            "mixed": [0, 2],
        }.get(case, [0])
    ):
        item = e[i]
        quote = "错位" if case == "unlocated" else item.atom.render()
        token = f"[{item.source_id}|{quote}]"
        spans.append(
            CitationSpan(
                citation_id=f"z{j}",
                claim_id="k",
                evidence_id=item.evidence_id,
                source_id=item.source_id,
                quote=quote,
                output_start=len(text.encode()),
                output_end=len((text + token).encode()),
            )
        )
        text += token
    return Chain(
        question=q, output=text, claims=(c,), citations=tuple(spans), state="COMPLETE"
    ), sources


@pytest.mark.parametrize(
    "case,correct,complete,support,code",
    [
        ("good", True, True, True, None),
        ("nfkc", True, True, True, None),
        ("wrong", False, True, False, "A1"),
        ("other", False, True, False, "A1"),
        ("unit", False, True, False, "A1"),
        ("condition", False, False, False, "A2"),
        ("year", False, True, False, "A1"),
        ("supported_wrong", False, True, True, "A1"),
        ("wrong_subject", True, True, False, "E3"),
        ("wrong_quote", True, True, False, "E1"),
        ("competitor", True, True, False, "E3"),
        ("unlocated", True, True, False, "E4"),
        ("absent", True, True, None, "E0"),
        ("mixed", True, True, False, "E2"),
        ("partial", True, False, True, "A2"),
    ],
)
def test_endpoints(case, correct, complete, support, code):
    c, s = example(case)
    result = evaluate_endpoints(c, s, c.question)
    assert (
        result["answer_correct"],
        result["answer_complete"],
        result["citation_supported"],
        result["error"],
    ) == (correct, complete, support, code)
    assert result["strict_citation_success"] == (code is None)
    if case == "wrong":
        assert result["reference_evidence_supported"]
    if case == "mixed":
        assert result["citation_precision"] == 0.5
    assert result["citation_present"] == (case != "absent")


@pytest.mark.parametrize(
    "state",
    ["REFUSAL", "TRUNCATED", "FAILED", "NOT_OBSERVED", "PARSE_ERROR", "UNRESOLVED"],
)
def test_preserve_missing(state):
    c, s = example("good")
    r = evaluate_endpoints(
        c.model_copy(
            update={"state": state, "claims": (), "citations": (), "output": ""}
        ),
        s,
        c.question,
    )
    assert (
        r["missing"] == state
        and r["strict_citation_success"] is r["answer_correct"] is None
    )


def test_chain_corruption():
    c, s = example("good")
    span = c.citations[0]
    for update in (
        {"output": "tampered"},
        {"claims": c.claims * 2},
        {"citations": (span.model_copy(update={"output_start": 0}),)},
        {"citations": (span.model_copy(update={"claim_id": "wrong"}),)},
        {"question": c.question.model_copy(update={"model_snapshot": "new"})},
    ):
        with pytest.raises(ValueError):
            evaluate_endpoints(c.model_copy(update=update), s, c.question)
    with pytest.raises(ValueError):
        evaluate_endpoints(c, s | {"S": s["S"] + "!"}, c.question)
    q = c.question.model_copy(
        update={
            "evidence": (c.question.evidence[0].model_copy(update={"byte_start": 1}),)
        }
    )
    with pytest.raises(ValueError):
        evaluate_endpoints(c.model_copy(update={"question": q}), s, q)


def test_votes():
    c, _ = example("good")
    form = ballot(c, "masked")
    assert all(k not in json.dumps(form) for k in ("snapshot", "strategy", "route"))
    a = {
        "anonymous_id": "masked",
        "version": form["version"],
        "seat": "A",
        "reviewer": "first",
        "claim_id": "k",
        "source_id": "S",
        "answer_correct": True,
        "complete": True,
        "citation_present": True,
        "citation_supported": True,
        "source_attribution": True,
        "adoption": "DIRECT",
        "reason": "checked",
    }
    b = a | {"reviewer": "second", "seat": "B"}
    dispute = b | {"answer_correct": False}
    third = b | {"seat": "C", "reviewer": "third"}
    assert reconcile(c, "masked", [a, dispute]) == {"k": "HUMAN_DISPUTE"}
    assert reconcile(c, "masked", [a, dispute, third]) == reconcile(c, "masked", [a, b])
    for group in (
        [a],
        [a, a, b],
        [a, b, third],
        [a, b | {"version": "old"}],
        [a, b | {"source_id": "C"}],
        [a, b | {"reviewer": " FIRST "}],
        [a, b | {"reason": " "}],
        [a, b | {"claim_id": "x"}],
        [a, {k: v for k, v in b.items() if k != "complete"}],
    ):
        with pytest.raises(ValueError):
            reconcile(c, "masked", group)
    assert read(OUT / "blind_vote_v1.schema.json") == Vote.model_json_schema()
    assert (
        read(OUT / "citation_evidence_chain_v1.schema.json")
        == Chain.model_json_schema()
    )


def test_public_recount_and_missing(tmp_path):
    data = public_recount()
    assert len(data) == 960 and not any(
        x["answer_correct"] or x["citation_supported"] for x in data.values()
    )
    flags = rows(OUT / "quote_bits.csv")
    for change in (
        flags[:-1],
        flags + [flags[0]],
        [flags[1], *flags[1:]],
        [flags[0] | {"marker": "2"}, *flags[1:]],
    ):
        write(tmp_path / "quote_bits.csv", change)
        with pytest.raises(ValueError):
            public_recount(tmp_path)
    assert interval(0, 0) is None and interval(1, 1) == [0.025, 1]
    assert pair(["UNKNOWN", 1], [1, 0])["net_bounds"] == [0, 1]


def test_exchange_frozen_question_and_coverage(tmp_path):
    from scripts.geo001_ballot import review

    c, s = example("supported_wrong")
    assert evaluate_endpoints(c, s, c.question)["citation_recall"] == 0
    files = [tmp_path / k for k in ("chain", "q", "s")]
    for f, v in zip(
        files,
        [c.model_dump_json(), c.question.model_dump_json(), json.dumps(s)],
        strict=True,
    ):
        f.write_text(v, encoding="utf8")
    assert review(*files, "anon") == ballot(c, "anon")
    files[1].write_text(
        c.question.model_copy(update={"question": "modified"}).model_dump_json(),
        encoding="utf8",
    )
    with pytest.raises(ValueError):
        review(*files, "anon")


def test_bindings_must_match_all_views(tmp_path):
    data = rows(OUT / "quote_bits.csv")
    assert len(data) == 2880
    hit = next(
        r
        for r in data
        if r["arm"] == "ORIGINAL" and r["view"] == "technical" and r["marker"] == "1"
    )
    hit["marker"] = "0"
    write(tmp_path / "quote_bits.csv", data)
    with pytest.raises(ValueError):
        public_recount(tmp_path)
