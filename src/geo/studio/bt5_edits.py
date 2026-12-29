"""Twelve editorial transformations. Local operation checks never confer delivery rights."""

from __future__ import annotations

import re
from difflib import unified_diff

from geo.build_strategy import fingerprint

from .bt2_assembly import _fixes
from .bt4_edits import generate as legacy
from .bt4_proof import provenance, sentence_spans, verify_edit
from .bt5_compiler import validated_grants
from .core002_patch import check, patch, replay

VERSION = "BT005-edits.2"
REFERENCE = {
    "conclusion_lead": "01A",
    "structured_summary": "02B",
    "direct_answer": "03B",
    "faq": "12C",
    "definition": "05A",
    "parameter_table": "04A",
    "term_normalization": "15C",
    "self_contained": "10A",
    "condition_exception": "14A",
    "source_binding": "08A",
    "step_list": "11C",
    "joint_restructure": "02B",
}
MECHANISMS = tuple(REFERENCE)
MAP = {
    "move": "conclusion_lead",
    "extract": "structured_summary",
    "direct_answer": "direct_answer",
    "qa_block": "faq",
    "table": "parameter_table",
    "list": "step_list",
    "source_bind": "source_binding",
    "compress": "structured_summary",
    "condition_bind": "condition_exception",
    "entity_disambiguate": "term_normalization",
    "self_contained": "self_contained",
    "exception_scope": "condition_exception",
}
DEFINITION = re.compile(r"所谓([一-鿿A-Za-z]{2,18})，是指([^。！？；]{2,110})。")
DENY = {"authorized_for_save": False, "publish": False}


def _mapped(source, old):
    mode = MAP[old["mechanism"]]
    return old | {
        "mechanism": mode,
        "operation_reference": "OP_" + REFERENCE[mode],
        "dsl_executed": False,
        "version": VERSION,
        "diff": list(
            unified_diff(source.splitlines(True), old["text"].splitlines(True))
        ),
        **DENY,
    }


def _new(source, t, mode, rs, qs, extra):
    a, b, delta = _fixes(source, t)
    event = patch(source, a, b, delta, "EXTRACTIVE_SUMMARY", "BT005 " + mode)
    restored = replay(source, event) == t and replay(t, event, undo=True) == source
    gate, reason, wp = check(source, t, list(qs))
    row = {
        "version": VERSION,
        "mechanism": mode,
        "operation_reference": "OP_" + REFERENCE.get(mode, "13B"),
        "dsl_executed": False,
        "text": t,
        "questions": list(qs),
        "spans": [list(x) for x in rs],
        "evidence": provenance(source, rs),
        "restored": restored,
        "eligible": False,
        "diff": list(unified_diff(source.splitlines(True), t.splitlines(True))),
        "proof": {
            "journal": event,
            "source_hash": fingerprint(source),
            "candidate_hash": fingerprint(t),
            "gate": gate,
            "gate_reason": reason,
            "wp13": wp,
            "restored": restored,
            "mode": mode,
            **extra,
        },
        **DENY,
    }
    ok = verify_operation(source, row)
    state = (
        "HARD_BLOCK"
        if not ok or gate == "BLOCK" or wp == "BLOCKED"
        else "REVIEW_REQUIRED"
    )
    reasons = [reason, "SEMANTIC_REVIEW" if ok else "OPERATION_DRIFT"]
    row.update(state=state, reasons=reasons)
    row["proof"].update(state=state, reasons=reasons, operation_proved=ok)
    return row


def verify_operation(source, row):
    """Rebuild every edit from source and check both journal directions independently."""
    try:
        t = row["text"]
        m = row["mechanism"]
        p = row["proof"]
        rs = list(map(tuple, row["spans"]))
        if (
            t == source
            or row["evidence"] != provenance(source, rs)
            or p["source_hash"] != fingerprint(source)
            or p["candidate_hash"] != fingerprint(t)
        ):
            return False
        if (
            replay(source, p["journal"]) != t
            or replay(t, p["journal"], undo=True) != source
        ):
            return False
        if m == "definition":
            ((a, b),) = rs
            if (a, b) not in sentence_spans(source):
                return False
            term, meaning = DEFINITION.fullmatch(source[a:b]).groups()
            return t == source[:a] + term + "是指" + meaning + "。" + source[b:]
        if m == "joint_restructure":
            steps = p["steps"]
            if (
                len(steps) != 2
                or len({step["mechanism"] for step in steps}) != 2
                or any(
                    s["mechanism"] in {"joint_restructure", "authorized_quote"}
                    for s in steps
                )
            ):
                return False
            return (
                verify_operation(source, steps[0])
                and verify_operation(steps[0]["text"], steps[1])
                and steps[1]["text"] == t
                and rs == list(map(tuple, steps[0]["spans"]))
            )
        if m == "authorized_quote":
            g = p["grant"]
            return t == source + "\n\n" + _citation(g) and p["citation_position"] == [
                len(source) + 2,
                len(t),
            ]
        if MAP.get(p["mode"]) != m:
            return False
        reconstructed = verify_edit(
            source,
            t,
            mode=p["mode"],
            spans=rs,
            questions=row["questions"],
            evidence=row["evidence"],
        )
        return reconstructed["operation_proved"] and reconstructed["restored"]
    except (AttributeError, KeyError, ValueError, TypeError, IndexError):
        return False


def _citation(g):
    return f"{g['quote']}（来源：{g['source']}，适用于{g['subject']}，自{g['valid_from']}起至{g['valid_until']}前。）"


def _simple(source, qs, mode):
    for old in legacy(source, qs)[1:]:
        if old["mechanism"] == "compress" and mode == "faithful":
            continue
        if old["mechanism"] in MAP:
            yield _mapped(source, old)
    for a, b in sentence_spans(source):
        if match := DEFINITION.fullmatch(source[a:b]):
            t = source[:a] + match[1] + "是指" + match[2] + "。" + source[b:]
            yield _new(source, t, "definition", [(a, b)], [], {})


def _joint(source, qs, rows, mode):
    # Only compose independently replayed, non-blocked edits with different effects.
    for first in rows:
        if first["state"] == "HARD_BLOCK" or not first["proof"]["operation_proved"]:
            continue
        for second in _simple(first["text"], qs, mode):
            if (
                second["mechanism"] == first["mechanism"]
                or second["state"] == "HARD_BLOCK"
                or not second["proof"]["operation_proved"]
            ):
                continue
            if second["text"] == source or second["text"] in {x["text"] for x in rows}:
                continue
            if (
                first["mechanism"] == "direct_answer"
                and "问："
                + first["questions"][0]
                + "\n答："
                + first["evidence"][0]["text"]
                not in second["text"]
            ):
                continue
            return _new(
                source,
                second["text"],
                "joint_restructure",
                first["spans"],
                list(dict.fromkeys(first["questions"] + second["questions"])),
                {"steps": [first, second]},
            )


def generate_edits(
    source,
    questions=(),
    analysis=None,
    *,
    mode="faithful",
    strategies=(),
    budget=3,
    frozen=(),
    external_evidence=(),
    as_of=None,
):
    if not isinstance(source, str) or not source.strip():
        raise ValueError("SOURCE_REQUIRED")
    if (
        mode not in {"faithful", "deep", "authorized"}
        or type(budget) is not int
        or budget < 0
    ):
        raise ValueError("INVALID_MODE_OR_BUDGET")
    qs = list(dict.fromkeys(questions))
    base = {
        "id": "NO_OP",
        "mechanism": "noop",
        "text": source,
        "spans": [],
        "questions": qs,
        "evidence": [],
        "state": "AUTO_PASS",
        "reasons": [],
        "eligible": True,
        "restored": None,
        "proof": {"state": "UNCHANGED", "source_hash": fingerprint(source)},
        **DENY,
    }
    if frozen or not budget:
        return [base]
    if analysis:
        # Strip only advisory extension. Do not hand the old gate stale semantic data.
        clean = {
            k: v for k, v in analysis.items() if k not in {"objects", "structure"}
        } | {
            "bindings": [
                {k: v for k, v in b.items() if k != "bt5"} for b in analysis["bindings"]
            ]
        }
        if legacy(source, qs, clean)[0]["reasons"]:
            return [base | {"reasons": ["STALE_OR_REVOKED_GRAPH"]}]
    requested = [
        str(x) for x in ([strategies] if isinstance(strategies, str) else strategies)
    ]

    def matches(m):
        return (
            any(
                x
                in {
                    m,
                    "auto",
                    "OP_" + REFERENCE.get(m, "13B"),
                    "STR_CORE_" + REFERENCE.get(m, "13B")[:2].zfill(4),
                }
                or MAP.get(x) == m
                for x in requested
            )
            or not requested
        )

    candidates = list(_simple(source, qs, mode))
    if mode == "deep" and matches("joint_restructure"):
        joint = _joint(source, qs, candidates, mode)
        if joint:
            candidates.append(joint)
    if mode == "authorized":
        for g in validated_grants(source, external_evidence, as_of):
            t = source + "\n\n" + _citation(g)
            candidates.append(
                _new(
                    source,
                    t,
                    "authorized_quote",
                    [],
                    [],
                    {"grant": g, "citation_position": [len(source) + 2, len(t)]},
                )
            )
    preferred = [
        "authorized_quote",
        "joint_restructure",
        "direct_answer",
        "faq",
        *MECHANISMS,
    ]
    if mode == "deep":
        preferred.insert(1, "definition")
    candidates.sort(
        key=lambda r: (r["state"] == "HARD_BLOCK", preferred.index(r["mechanism"]))
    )
    seen = {source}
    out = [base]
    for row in candidates:
        if not matches(row["mechanism"]) or row["text"] in seen:
            continue
        seen.add(row["text"])
        out.append(row | {"id": f"BT005-{len(out):02d}-{row['mechanism'].upper()}"})
        if len(out) > budget:
            break
    return out


def apply_mechanism(
    source, mechanism, questions=(), analysis=None, *, budget=3, **kwargs
):
    if mechanism not in MECHANISMS and mechanism != "authorized_quote":
        raise ValueError("UNKNOWN_MECHANISM")
    kwargs.setdefault(
        "mode", "authorized" if mechanism == "authorized_quote" else "deep"
    )
    rows = generate_edits(
        source, questions, analysis, strategies=[mechanism], budget=budget, **kwargs
    )
    return (
        rows[1]
        if len(rows) > 1
        else rows[0]
        | {
            "id": "NO_CANDIDATE",
            "mechanism": mechanism,
            "eligible": False,
            "state": "REVIEW_REQUIRED",
            "reasons": ["NO_STRICT_SOURCE_PATTERN"],
        }
    )


generate = generate_edits
