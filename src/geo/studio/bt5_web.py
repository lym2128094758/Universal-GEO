"""BT005 webpage handoff parser and item-level review gate."""

from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from typing import Any

from geo.build_strategy import fingerprint
from geo.studio.bt4_routing import route

VERSION = "BT005-web.1"


def parse_response(raw: str, *, max_chars: int = 125000) -> dict[str, Any]:
    if (
        not isinstance(raw, str)
        or not raw.strip()
        or len(raw) > max_chars
        or "\x00" in raw
    ):
        raise ValueError("INVALID_WEB_RESPONSE")
    text = raw.strip()
    if text.startswith("```"):
        match = re.fullmatch(
            r"```(?:json|markdown|md|text)?[ \t]*\r?\n([\s\S]+?)\r?\n```",
            text,
            re.IGNORECASE,
        )
        if not match:
            raise ValueError("INVALID_CODE_FENCE")
        text = match.group(1).strip()
    if text.startswith(("{", "[")):

        def unique(pairs):
            if len({key for key, _ in pairs}) != len(pairs):
                raise ValueError("DUPLICATE_JSON_KEY")
            return dict(pairs)

        try:
            data = json.loads(text, object_pairs_hook=unique)
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError("INVALID_JSON") from exc
        if (
            not isinstance(data, dict)
            or set(data) != {"text"}
            or not isinstance(data["text"], str)
        ):
            raise ValueError("TEXT_FIELD_REQUIRED")
        text = data["text"].strip()
    if (
        not text
        or "\x00" in text
        or "<script" in text.lower()
        or "javascript:" in text.lower()
    ):
        raise ValueError("UNSAFE_WEB_TEXT")
    return {
        "text": text,
        "format": "text",
        "response_hash": fingerprint(text),
        "version": VERSION,
    }


def inspect_candidate(
    source: str, candidate: str, questions=(), *, plan=None, revoked=False
) -> dict[str, Any]:
    if not isinstance(source, str) or not isinstance(candidate, str):
        raise TypeError("TEXT_REQUIRED")
    if plan is not None and plan.get("source_hash") != fingerprint(source):
        return {
            "version": VERSION,
            "status": "HARD_BLOCK",
            "reasons": ["SOURCE_VERSION_DRIFT"],
            "approved": False,
            "save": False,
            "publish": False,
        }
    verdict = route(source, candidate, list(questions), revoked=revoked)
    status = verdict.get("state", "REVIEW_REQUIRED")
    return {
        "version": VERSION,
        "source_hash": fingerprint(source),
        "candidate_hash": fingerprint(candidate),
        "status": status,
        "reasons": verdict.get("reasons", []),
        "verdict": verdict,
        "approved": False,
        "save": False,
        "publish": False,
    }


def review_candidate(
    source: str,
    candidate: str,
    questions=(),
    *,
    decision="hold",
    plan=None,
    revoked=False,
) -> dict[str, Any]:
    if decision not in {"hold", "accept", "reject"}:
        raise ValueError("INVALID_DECISION")
    result = inspect_candidate(source, candidate, questions, plan=plan, revoked=revoked)
    if decision == "reject":
        result.update(decision="reject", status="REJECTED")
    elif decision == "accept" and result["status"] not in {"HARD_BLOCK", "BLOCKED"}:
        result.update(decision="accept", status="ACCEPTED_REVIEW_ONLY")
    else:
        result.update(decision="hold")
    # Acceptance is a review decision and never authorizes persistence or release.
    result.update(approved=False, save=False, publish=False)
    return result


def change_items(source, candidate):
    """Opaque change IDs are bound to these exact versions and offsets."""
    if not source or not candidate or max(len(source), len(candidate)) > 60000:
        raise ValueError("INVALID_CHANGE_INPUT")
    version = fingerprint(source) + fingerprint(candidate)
    out = []
    for tag, a, b, c, d in SequenceMatcher(
        None, source, candidate, autojunk=max(len(source), len(candidate)) > 5000
    ).get_opcodes():
        if tag == "equal":
            continue
        out.append(
            {
                "id": fingerprint(version + str((a, b, c, d)))[:24],
                "source_span": [a, b],
                "candidate_span": [c, d],
                "source_text": source[a:b],
                "candidate_text": candidate[c:d],
            }
        )
    return out


def review_items(source, candidate, items, questions=(), *, plan=None, revoked=False):
    whole = inspect_candidate(source, candidate, questions, plan=plan, revoked=revoked)
    changes = change_items(source, candidate)
    known = {r["id"]: r for r in changes}
    choices = {}
    if not changes:
        return {
            "version": VERSION,
            "text": source,
            "whole": whole,
            "items": [
                {"id": x.get("id"), "accepted": False, "status": "UNCHANGED"}
                for x in items
            ],
            "recheck": whole,
            "approved": False,
            "save": False,
            "publish": False,
        }
    for item in items:
        k = item.get("id")
        d = item.get("decision", "hold")
        if k not in known or k in choices or d not in {"accept", "reject", "hold"}:
            raise ValueError("UNKNOWN_STALE_OR_DUPLICATE_CHANGE")
        if any(item.get(field, value) != value for field, value in known[k].items()):
            raise ValueError("UNBOUND_EDIT_RANGE")
        choices[k] = d
    proposed = source
    for row in reversed(changes):
        row["decision"] = choices.get(row["id"], "hold")
        a, b = row["source_span"]
        if row["decision"] == "accept":
            proposed = proposed[:a] + row["candidate_text"] + proposed[b:]
    recheck = inspect_candidate(source, proposed, questions, plan=plan, revoked=revoked)
    blocked = recheck["status"] in {"HARD_BLOCK", "BLOCKED"} or whole["status"] in {
        "HARD_BLOCK",
        "BLOCKED",
    }
    for r in changes:
        r["accepted"] = not blocked and r["decision"] == "accept"
        r["status"] = (
            "ACCEPTED_REVIEW_ONLY"
            if r["accepted"]
            else "REJECTED"
            if r["decision"] == "reject"
            else "BLOCKED"
            if blocked
            else "HOLD"
        )
    return {
        "version": VERSION,
        "text": source if blocked else proposed,
        "proposed": proposed,
        "items": changes,
        "whole": whole,
        "recheck": recheck,
        "approved": False,
        "save": False,
        "publish": False,
    }


parse = parse_response
