"""Read-only risk screen; never authorizes an action. Rebuild from source."""

from geo.build_strategy import fingerprint
from geo.studio.bt3_binding import analyze
from geo.studio.bt3_engine import preview
from geo.studio.bt3_facts import build
from geo.studio.engine_v3_guard import spans


def review_reason(source, questions, selected, bindings):
    if selected["id"] == "noop":
        return "UNCHANGED"
    if not selected["rankable"] or not selected["wp13"] or selected["gate"] != "PASS":
        return "INELIGIBLE"
    if (
        selected.get("restored") is not True
        or selected["qualification"].get("publish") is not False
    ):
        return "INCONSISTENT_PREVIEW"
    if not bindings or len(questions) != len(bindings):
        return "MISSING_QUERY_PROOF"
    if any(x["status"] == "conflict" for x in bindings):
        return "REVIEW_CONFLICT"
    for q, item in zip(questions, bindings, strict=True):
        if item["question"] != q or not item["complete_proof"]:
            return "REVIEW_INCOMPLETE_QUERY"
        if not item["minimal_evidence"] or any(
            selected["text"].count(source[a:b]) != 1
            for a, b in item["minimal_evidence"]
        ):
            return "REVIEW_EVIDENCE_MOVED_OR_LOST"
    return "REVIEW_SCOPE_AND_AUTHORITY"


def screen(source, questions, article_id="local", as_of=None):
    body = preview(source, questions, article_id=article_id, as_of=as_of)
    chosen = next(r for r in body["candidates"] if r["id"] == body["selected_id"])
    graph = build(
        source, article_id, authorized_spans=[] if body["blocked"] else spans(source)
    )
    bindings = analyze(source, body["questions"], graph)
    return {
        "article": fingerprint(source),
        "candidate": fingerprint(chosen["text"]),
        "research_choice": chosen["id"],
        "reason": review_reason(source, body["questions"], chosen, bindings),
        "publish": False,
        "write": False,
    }
