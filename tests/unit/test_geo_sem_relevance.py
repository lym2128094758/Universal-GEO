import json
from hashlib import sha256

from geo.benchmark.query_challenge import CHALLENGE, challenge
from geo.decision.solver_cpsat import Option
from geo.experiments.query_relevance import (
    Hit,
    Judgment,
    Passage,
    admit,
    calibrate,
    metrics,
    overlap_terms,
    rank_query,
)
from geo.experiments.semantic_shadow import shadow_targets
from geo.generation.semantic_templates import POLICY, overlap


def test_corpus_hash_split_and_answer_support_are_independent():
    lock = json.loads(CHALLENGE.with_suffix(".lock.json").read_text(encoding="utf-8"))
    manifest, cases = challenge()
    assert manifest["sha256"] == lock["sha256"].replace(" ", "")
    assert len(cases) == len({row["query"] for row in cases}) == 200
    for key in ("article_family", "template_family"):
        groups = [
            {r[key] for r in cases if r["split"] == split}
            for split in ("development", "holdout")
        ]
        assert not groups[0] & groups[1]
    external = next(row for row in cases if row["category"] == "外部")
    assert external["article_grades"] and not external["paragraph_grades"]


def test_relevance_rejects_unknown_or_negative_separately_and_reuses_lexical():
    hits = [Hit("A", 0.8, 0.8), Hit("B", 0.1, 0.1)]
    dev = [
        Judgment({"A": 2}, "SUPPORTED", hits),
        Judgment({}, "KEYWORD_DISTRACTOR", [Hit("B", 0.4, 0.4)]),
        Judgment({}, "UNKNOWN", hits),
    ]
    assert calibrate(dev) == 0.8 and admit(hits, 0.8) == hits[:1]
    measured = metrics(dev, 0.8)
    assert measured["correct_rejection"] == measured["precision_at_1"] == 1
    assert measured["unknown_fraction"] == 1 / 3
    query = "画具标签如何用于宇宙射线定标？"
    p = Passage("p", "归还画具时请保留画具标签。")
    again = rank_query(query, [p], None)
    assert (
        again["R0"][0].score
        == overlap(query, p.text)
        == len(overlap_terms(query, p.text))
    )


def test_shadow_rejects_frozen_paragraph_and_run_without_lexical_overlap():
    paragraph = "教研员先确认课程手续。结论：可以开始办理。"
    hit = Hit("a", 0.7, 0.7)
    ids = {"a": sha256(paragraph.encode()).hexdigest()}
    option = Option("STR_CORE_0001", 1, 0, 10000, 200, 1, True)
    defensive = shadow_targets(
        option, [("a", paragraph, True)], 100, POLICY, [hit], ids
    )
    assert defensive.match is None and "FROZEN_RANGE_CONFLICT" in defensive.reasons
    assert (
        shadow_targets(option, [("a", paragraph, False)], 100, POLICY, [hit], ids).match
        is not None
    )
