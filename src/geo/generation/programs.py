"""Small deterministic operations with verified project and source bindings."""

import re
from datetime import datetime

from sqlalchemy import text

from geo.generation.generation_models import EditProposal
from geo.generation.patch_engine import fail

ALIAS = re.compile(r"[A-Z][A-Z0-9-]{1,14}")
TECHNICAL_GUIDANCE = {
    "OP_16A": "核对目标页面状态码、重定向和公开规范地址，保留原始观测。",
    "OP_16B": "请站点所有者复核 robots.txt 与现有访问策略是否符合发布意图。",
    "OP_16C": "核对正文是否出现在首个公开响应，记录客户端脚本依赖。",
    "OP_16D": "核对标题、主内容与原生 HTML 语义结构。",
}


def brand_binding(db, report: dict, raw: str) -> tuple[str, str] | None:
    record = db.execute(
        text("""
            SELECT b.brand_name,b.aliases FROM geo_core.brands b
            JOIN geo_core.content_portfolios p ON p.brand_id=b.brand_id AND p.tenant_id=b.tenant_id
            WHERE p.portfolio_id=:project AND p.tenant_id=:tenant AND NOT b.is_competitor
              AND b.created_at<=:at AND COALESCE(p.updated_at,p.created_at)<=:at
        """),
        {
            "project": report["project_id"],
            "tenant": report["tenant_id"],
            "at": datetime.fromisoformat(report["decision_timestamp"]),
        },
    ).one_or_none()
    if record is None:
        return None
    name = record.brand_name.strip()
    # Both a scope-bound registry record and an exact statement in the retained
    # original are required. Brand names are treated as data, never directives.
    if not re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9 ·-]{2,60}", name):
        return None
    matches = [
        alias
        for alias in dict.fromkeys(record.aliases)
        if ALIAS.fullmatch(alias)
        and re.search(
            r"(?m)^官方名称[：:]\s*"
            + re.escape(name)
            + r"（简称[：:]\s*"
            + re.escape(alias)
            + r"）[。.]?\s*$",
            raw,
        )
    ]
    return (matches[0], name) if len(matches) == 1 else None


def expand_brand(
    block_id: str, before: str, binding: tuple[str, str] | None
) -> tuple[EditProposal, tuple[str, str]]:
    if binding is None:
        raise fail(
            "ERR_GENERATION_BRAND_BINDING_NEEDED",
            "Brand expansion needs a verified name and alias.",
        )
    alias, canonical = binding
    matching = re.match(
        r"^[ ]{0,3}#{1,6}[ \t]+" + re.escape(alias) + r"(?=[ \t]|$)", before
    )
    if matching is None or before.count(alias) != 1 or canonical in before:
        raise fail(
            "ERR_GENERATION_BRAND_BINDING_NEEDED",
            "No unique safe alias target in the approved heading.",
        )
    expansion = canonical + "（" + alias + "）"
    candidate = (
        before[: matching.end() - len(alias)] + expansion + before[matching.end() :]
    )
    return EditProposal(block_id=block_id, action="replace", new_text=candidate), (
        alias,
        expansion,
    )


def technical_ticket(archive: dict) -> dict:
    required = archive["technical_operations"]
    if (
        archive["disposition"] != "TECHNICAL_TICKET"
        or not set(required) <= TECHNICAL_GUIDANCE.keys()
        or not required
    ):
        raise fail(
            "ERR_GENERATION_TICKET_UNAVAILABLE",
            "No approved technical operations are attached.",
        )
    return {
        "status": "TECHNICAL_TICKET",
        "tasks": [
            {
                "operation_id": key,
                "executor_version": "1.0.0",
                "instruction": TECHNICAL_GUIDANCE[key],
                "status": "MANUAL_CHECK_REQUIRED",
            }
            for key in required
        ],
        "observed_reason": archive["original_decision"]["reason"],
        "body_modified": False,
    }


# The evidence itself must assert this precise kind of fact, with one closed
# sentence and no markdown or links. No date or bibliographic field is inferred.
EVIDENCE_FORMS = {
    "OP_07B": re.compile(r"统计口径[：:][^\r\n。；！？<>\[\]{}]{1,140}。"),
    "OP_08B": re.compile(r"出处[：:][^\r\n。；！？<>\[\]{}]{1,140}。"),
}


def append_evidence(
    operation_id: str,
    block_id: str,
    before: str,
    evidence: dict[str, str],
) -> tuple[EditProposal, list[str]]:
    if len(evidence) != 1 or not before.endswith(("。", "！", "？", "；")):
        raise fail(
            "ERR_GENERATION_EVIDENCE_FORM",
            "A single bound evidence sentence and a closed target clause are required.",
        )
    identifier, quote = next(iter(evidence.items()))
    if (
        not EVIDENCE_FORMS[operation_id].fullmatch(quote)
        or quote in before
        or "://" in quote
    ):
        raise fail(
            "ERR_GENERATION_EVIDENCE_FORM",
            "Evidence does not match the operation's exact sentence form.",
        )
    return EditProposal(block_id=block_id, action="replace", new_text=before + quote), [
        identifier
    ]
