"""Presentation and action rules for the new comparison path."""

from geo.studio.fix001_eligibility import VERSION
from geo.studio.fix001_pool import explain, profile_pool
from geo.studio.fix001_select import select

LABELS = ("仅审计", "隔离研究", "待项目审核", "可推荐与申请草稿", "已准交付")
ACTIONS_WITH_TEXT = {"judge", "simulate", "handoff", "paste", "draft"}


def preview(source, questions, *, frozen=(), extra=None):
    body = profile_pool(source, questions, frozen=frozen, extra=extra)
    choices, _ = select(body)
    body["selected_id"] = choices["B8"]
    winner = next(r for r in body["candidates"] if r["id"] == body["selected_id"])
    body["reason"] = explain(body, winner)
    return body


def level(body, row):
    if body.get("selector_version") != VERSION:
        return 1
    return row["qualification"]["level"]


def permit(body, row, action):
    if action in ACTIONS_WITH_TEXT and level(body, row) != 3:
        raise PermissionError("当前候选不可执行此操作")


def candidate_view(body, row, *, audited=False):
    n = level(body, row)
    readable = n == 3 or (n == 2 and audited) or row["id"] == "noop"
    v = {
        k: row[k]
        for k in (
            "id",
            "name",
            "operation",
            "strategy",
            "wp13",
            "gate",
            "gate_reason",
            "scores",
            "cost",
            "risk",
        )
    }
    v.update(
        label=LABELS[n],
        level=n,
        restricted=not readable,
        eligible=n == 3,
        external=n == 3 and row.get("external", False),
        authorized_for_save=False,
        draft=n == 3 and row.get("qualification", {}).get("draft", False),
        changed=row["id"] != "noop",
        failures=row.get("qualification", {}).get("failures", {}),
    )
    if readable:
        v.update({k: row[k] for k in ("text", "diff", "proof", "ranges", "search")})
        if row.get("derived_question"):
            v["derived_question"] = row["derived_question"]
    else:
        v["proof"] = {
            "state": row["proof"]["state"],
            "reasons": row["proof"]["reasons"],
        }
    return v


def public_view(body, *, metadata_only=False):
    visible = {
        k: body[k]
        for k in (
            "selector_version",
            "method",
            "reason",
            "selected_id",
            "training",
            "blocked",
        )
        if k in body
    }
    visible["candidates"] = [candidate_view(body, r) for r in body["candidates"]]
    if metadata_only:
        for r in visible["candidates"]:
            for k in ("text", "diff", "proof", "ranges", "search", "derived_question"):
                r.pop(k, None)
        return visible
    return visible | {k: body[k] for k in ("original", "questions", "diagnosis")}
