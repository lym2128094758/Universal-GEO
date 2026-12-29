"""Server-side Studio projection for article facts and verified assemblies."""

import re
from datetime import date

from geo.build_lab.mvp_engine import profile, retrieve
from geo.build_strategy import fingerprint
from geo.studio.bt2_binding import analyze
from geo.studio.bt2_facts import build
from geo.studio.bt3_engine import VERSION
from geo.studio.bt3_engine import preview as engine_preview
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import slices
from geo.studio.fix001_api import candidate_view as legacy_candidate_view
from geo.studio.fix001_api import public_view as legacy_public_view
from geo.studio.fix001_eligibility import VERSION as FIX_VERSION
from geo.studio.scope_release import review_reason

COMPONENT_ID = re.compile(r"C(?:0[1-9]|1[0-2])-[A-Z0-9]{1,4}-[0-9]{1,5}")
BODY_FIELDS = {
    "scope_review",
    "relations",
    "semantic_bindings",
    "attempts",
    "legacy_attempts",
    "facts",
    "query_bindings",
    "components",
    "dedup",
    "rankable",
}


def component_ids(value):
    if (
        not isinstance(value, list)
        or not 1 <= len(value) <= 3
        or any(
            not isinstance(key, str) or not COMPONENT_ID.fullmatch(key) for key in value
        )
        or len(set(value)) != len(value)
    ):
        raise ValueError("请选择一至三个不同的有效组件")
    return value


def preview(source, questions, *, article_id, frozen=(), extra=None, components=()):
    as_of = date.today().isoformat()
    body = engine_preview(
        source,
        questions,
        article_id=article_id,
        frozen=frozen,
        extra=extra,
        components=components,
        as_of=as_of,
    )
    choice = next(r for r in body["candidates"] if r["id"] == body["selected_id"])
    note = review_reason(source, body["questions"], choice, body["semantic_bindings"])
    return body | {"proof_date": as_of, "scope_review": note}


def _typed(body, row):
    record = row.get("candidate")
    return bool(
        body.get("selector_version") == VERSION
        and body.get("proof_date") == date.today().isoformat()
        and record
        and record["candidate_id"] == row["id"]
        and record["operation_id"] == row["operation"]
        and record["article_id"] == body["facts"]["source_id"]
        and record["article_version"] == fingerprint(body["original"])
        and record["content_hash"] == fingerprint(row["text"])
        and record["qualification_level"] == row["qualification"]["level"]
        and record["proof_status"] == row["proof"]["state"]
        and record["wp13_status"] == ("PASS" if row["wp13"] else "NOT_PASS")
        and record["delivery_status"] == "UNAPPROVED"
    )


def level(body, row):
    return row["qualification"]["level"] if _typed(body, row) else 0


def permit(body, row, action):
    if (
        action in {"draft", "judge", "simulate", "handoff", "paste"}
        and level(body, row) != 3
    ):
        raise PermissionError("候选没有当前版本资格")


def candidate_view(body, row, *, audited=False):
    valid = _typed(body, row)
    fixture = body | {"selector_version": FIX_VERSION if valid else ""}
    out = legacy_candidate_view(fixture, row, audited=audited)
    if not valid and row["id"] != "noop":
        out["level"] = 0
        out["label"] = "候选血缘已失效"
    out["rankable"] = bool(valid and row.get("rankable"))
    if valid and not out["restricted"]:
        allowed = (
            "candidate_id",
            "candidate_version",
            "article_version",
            "operation_id",
            "operation_version",
            "strategy_id",
            "template_id",
            "edit_type",
            "substantive",
            "delivery_status",
        )
        out["identity"] = {k: row["candidate"][k] for k in allowed}
        out["component_ids"] = row.get("component_ids", [])
        if row.get("instruction"):
            out["instruction"] = row["instruction"]
    return out


def public_view(body, *, metadata_only=False):
    # Existing FIX-001 projection maps the standard fields and never exposes a result
    # body merely because an untrusted payload sets a new qualification flag.
    out = legacy_public_view(body, metadata_only=metadata_only)
    if body.get("selector_version") != VERSION:
        return out
    candidates = [candidate_view(body, r) for r in body["candidates"]]
    if metadata_only:
        safe = (
            "id",
            "name",
            "operation",
            "strategy",
            "level",
            "label",
            "eligible",
            "scores",
            "cost",
            "rankable",
            "authorized_for_save",
            "draft",
        )
        return out | {
            "candidates": [{k: r[k] for k in safe} for r in candidates],
            "dedup": body["dedup"],
        }
    # Each fact and component definition here comes from the authorized original.
    # Candidate proof stacks and generated bodies are projected separately above.
    return out | {key: body[key] for key in BODY_FIELDS} | {"candidates": candidates}


def simulated_answers(source, questions, *, article_id):
    """Show a closed-source answer only when a retrieved slice contains the proven evidence.

    This is a deterministic, visible-question check. It is labelled separately
    from the local model and from the hidden-question evaluation.
    """
    graph = build(
        source,
        article_id,
        authorized_spans=spans(source),
        as_of=date.today().isoformat(),
    )
    facts = {r["fact_id"]: r for r in graph["facts"]}
    docs = slices(source)
    rows = []
    for q in analyze(source, questions, graph):
        snap = retrieve(
            profile("GE-02", budget=256, competitor_count=0), q["question"], docs
        )
        options = [facts[k] for k in q["evidence_ids"]] if q["complete_proof"] else []
        matched = next(
            (
                (f, index)
                for f in options
                for index, chunk in snap["parts"].items()
                if f["text"] in chunk
            ),
            None,
        )
        if matched:
            f, index = matched
            answer = f["text"]
            citation = {"slice": index, "span": f["source_span"], "quote": answer}
            status = "quoted"
        else:
            answer, citation, status = "", None, "abstain"
        rows.append(
            {
                "question": q["question"],
                "binding": q["status"],
                "status": status,
                "answer": answer,
                "citation": citation,
            }
        )
    return rows
