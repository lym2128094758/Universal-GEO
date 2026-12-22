import json

from test_sem002_r1_repro import audit_article

from geo.benchmark.sem002_r1_corpus import ASSET, challenge
from geo.experiments.sentence_evidence import Support, assess
from geo.experiments.subject_identity import SubjectMatch


def test_frozen_adversarial_families_do_not_overlap():
    meta, cases = challenge()
    assert len(cases) >= 120
    assert len({row["family"] for row in cases}) == 30
    assert len({row["industry"] for row in cases}) >= 7
    lock = json.loads(ASSET.with_suffix(".lock.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == lock["sha256"].replace(" ", "")
    for key in ("family", "template_family"):
        assert not (
            {r[key] for r in cases if r["split"] == "development"}
            & {r[key] for r in cases if r["split"] == "holdout"}
        )


def test_dated_price_references_contain_only_matching_year():
    ir, evidence = audit_article(
        "# 历年记录\n\n青谷同步台在2025年价格为130元。青谷同步台在2026年价格为200元。\n",
        "dates",
    )
    blocks = [b.block_id for b in ir.blocks]
    reply = assess("青谷同步台在2025年的价格是多少？", evidence, blocks)
    assert reply.status == Support.SUPPORTED
    emitted = {
        e.numeric_value
        for e in evidence
        if e.evidence_id in reply.subquestions[0].support_ids
    }
    assert emitted == {"130"}
    assert (
        assess("青谷同步台在2027年的价格是多少？", evidence, blocks).status
        == Support.EXTERNAL_FACT_REQUIRED
    )
    assert assess("青谷同步台价格是多少？", evidence, blocks).status == Support.UNKNOWN


def test_only_approved_unique_alias_and_verified_omission():
    ir, evidence = audit_article(
        "# 两个项目\n\n青谷同步台价格为130元。青谷统计台价格为215元。\n",
        "aliases",
    )
    blocks = [b.block_id for b in ir.blocks]
    assert assess("青谷价格是多少？", evidence, blocks).status == Support.IRRELEVANT
    unique = assess(
        "青谷价格是多少？", evidence, blocks, approved_aliases={"青谷同步台": ["青谷"]}
    )
    assert (
        unique.status == Support.SUPPORTED
        and unique.subquestions[0].subject_match == SubjectMatch.APPROVED_ALIAS
    )
    conflict = assess(
        "青谷价格是多少？",
        evidence,
        blocks,
        approved_aliases={"青谷同步台": ["青谷"], "青谷统计台": ["青谷"]},
    )
    assert conflict.status == Support.UNKNOWN
    assert assess("价格是多少？", evidence, blocks).status == Support.UNKNOWN
    scoped = assess("价格是多少？", evidence, blocks, context_subject="青谷统计台")
    assert (
        scoped.status == Support.SUPPORTED
        and scoped.subquestions[0].query_subject == "青谷统计台"
    )


def test_premise_scope_and_context_apply_per_fact():
    ir, evidence = audit_article(
        "# 业务说明\n\n青谷同步台不含住宿。青谷统计台包含住宿。\n\n"
        "青谷同步台仅适用于以下对象：有工单的审阅员；签过协议的管理员。\n",
        "premises",
    )
    ids = [b.block_id for b in ir.blocks]
    assert (
        assess("青谷同步台包含住宿是真的吗？", evidence, ids).status
        == Support.CONTRADICTED
    )
    assert assess("青谷同步台适合小学访客吗？", evidence, ids).status == Support.UNKNOWN
    assert assess("青谷统计台适合哪些人？", evidence, ids).status == Support.UNKNOWN
    assert (
        assess("青谷同步台和青谷统计台适合哪些人？", evidence, ids).status
        == Support.UNKNOWN
    )
    found = assess("青谷同步台适合哪些人？", evidence, ())
    assert found.status == Support.SUPPORTED
    assert found.subquestions[0].reason.endswith("_DOCUMENT_STRUCTURE_FALLBACK")
