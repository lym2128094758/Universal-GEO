import json

from scripts.probe_answer077 import BASE, REFLOW, REQUIRED, contexts, score


def test_citation_claim_checks_reject_wrong_source_and_score_only_unique_support():
    sources = [("peer", REQUIRED), ("target", REQUIRED)]

    def observe(claims):
        return score(json.dumps({"claims": claims}, ensure_ascii=False), sources)

    assert score(None, sources)["supported_target_adoption"] is None
    assert observe([])["supported_target_adoption"] is False
    claim = {"quote": REQUIRED, "source": 1}
    assert observe([claim])["supported_target_adoption"] is False
    assert observe([claim | {"source": 3}])["invalid_citations"] == 1
    assert (
        observe([{"quote": "另有午餐服务。", "source": 2}])["unsupported_citations"]
        == 1
    )
    duplicate = observe([claim | {"source": 2}] * 2)
    assert duplicate["claims"] == 2
    assert duplicate["supported_target_adoption"] is True
    assert duplicate["supported_target_owner_mentioned"] is True


def test_fixed_sources_balanced_and_real_retrieval_uses_unchanged_competitors():
    variants = list(contexts())
    fixed = [
        (branch, sources) for name, branch, _, sources in variants if name == "fixed"
    ]
    assert len(fixed) == 6
    for branch, article in (("original", BASE), ("candidate", REFLOW)):
        choices = [sources for label, sources in fixed if branch == label]
        assert {sources.index(("target", article)) for sources in choices} == {0, 1, 2}
    assert {
        branch: any(key.startswith("target/") for key, _ in sources)
        for name, branch, _, sources in variants
        if name == "reretrieved"
    } == {"original": False, "candidate": True}
