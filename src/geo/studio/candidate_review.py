"""Read-only comparisons over real document versions. No feedback or publication path."""

import re
from collections import Counter

from geo.build_planning.local_evaluation import LocalEvidence, better_checkpoint
from geo.build_strategy import fingerprint
from geo.build_strategy.engine import PROTECTED
from geo.build_verify import verify
from geo.generation.local_layout_candidates import variants
from geo.studio.article import parse_snapshot
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from geo.studio.parallel_facts import inventory, shadow_order
from geo.studio.section_scope import resolve_section

FENCE = re.compile(r"(?m)^ {0,3}(\x60{3,}|~{3,})([^\n]*)$")
HTML = re.compile(r"(?m)<(?:/?[A-Za-z][^>]*|![-\[]|[?])")
DEPENDENCY = re.compile(
    r"先后|按顺序|依次|分别|次序|下列顺序|前者|后者|上述|因此|从左到右|排名|先于|随后|其中"
)


def ranges(text, ir, frozen):
    """Whitelist exact IR paragraphs. Reject unresolved wrappers, even outside a slot."""
    locked = list(frozen)
    for a, b in locked:
        if not 0 <= a < b <= len(text):
            raise ValueError("Invalid frozen interval")
    if PROTECTED.search(text):
        return [], "PROTECTED_DOCUMENT"
    if ir.input_format != "markdown":
        return [], "MARKDOWN_REQUIRED"
    code = []
    for b in ir.blocks:
        if b.source_start is None or b.source_end is None:
            return [], "UNLOCATED_BLOCK"
        if b.block_type == "CODE":
            a, z = b.source_start, b.source_end
            lines = text[a:z].rstrip().splitlines()
            first = FENCE.match(lines[0]) if lines else None
            if (
                len(lines) < 2
                or not first
                or not re.fullmatch(
                    r" {0,3}"
                    + re.escape(first[1][0])
                    + "{"
                    + str(len(first[1]))
                    + r",}\s*",
                    lines[-1],
                )
            ):
                return [], "OPEN_OR_UNKNOWN_CODE"
            code.append((a, z))
        if b.block_type != "PARAGRAPH":
            locked.append((b.source_start, b.source_end))
    if any(not any(a <= m.start() < z for a, z in code) for m in FENCE.finditer(text)):
        return [], "UNRESOLVED_FENCE"
    if any(not any(a <= m.start() < z for a, z in code) for m in HTML.finditer(text)):
        return [], "UNRESOLVED_HTML"
    result = []
    raw = text.encode()
    for b in ir.blocks:
        if b.block_type != "PARAGRAPH":
            continue
        a, z = b.source_start, b.source_end
        if any(a < hi and lo < z for lo, hi in locked):
            continue
        fragment = text[a:z]
        if re.search(
            r"(?m)^\s*(?:>|[#|]|\x60|~{3}|[-+*] |\d+[.)] )|[|<>\x60\[\]{}]", fragment
        ):
            continue
        if raw[b.source_byte_start : b.source_byte_end] != fragment.encode():
            raise ValueError("Source bytes mismatch")
        result.append((a, z, str(b.block_id)))
    return result, None


def review(text, fmt, queries, frozen, *, maximum=4):
    if not 1 <= maximum <= 8:
        raise ValueError("Invalid comparison limit")
    ir = parse_snapshot(text, fmt)
    scope = resolve_section(ir.blocks, queries, len(text))
    blocks, hold = ranges(text, ir, frozen)
    allowed = {key: (a, b) for a, b, key in blocks if scope.allows(a, b)}
    report = diagnose(text, queries, fmt, extended=True)
    issues = []
    for signal, op in zip(
        report["signals"], opportunities(report, frozen=frozen), strict=True
    ):
        reasons = list(op["blocking_reasons"])
        if signal["target_block_id"] not in allowed:
            reasons.append(hold or "OUTSIDE_LOCAL_PARAGRAPH")
        issues.append(
            {
                k: signal[k]
                for k in (
                    "problem_type",
                    "position",
                    "severity",
                    "evidence",
                    "queries",
                    "strategy",
                )
            }
            | {
                "strategy_operations": op["candidate_operations"],
                "candidate_actions": [],
                "risk": op["risk"],
                "benefit": None,
                "limitations": reasons,
            }
        )
    evaluator = LocalEvidence(text, queries)
    original = evaluator.compare(text, verdict="PASS")
    choices = [
        {
            "action": "NO_OP",
            "text": text,
            "verdict": "PASS",
            "evaluation": original,
            "patch": None,
            "scope": None,
        }
    ]
    winner = 0
    seen = {fingerprint(text)}

    def add(action, block, a, b, after, proof=None):
        nonlocal winner
        lo, hi = allowed[block]
        if not lo <= a <= b <= hi or len(choices) > maximum:
            return
        candidate = text[:a] + after + text[b:]
        key = fingerprint(candidate)
        if key in seen:
            return
        seen.add(key)
        patch = {"start": a, "end": b, "before": text[a:b], "after": after}
        audit = verify(
            text,
            candidate,
            queries=queries,
            frozen=frozen,
            source_sha256=ir.content_sha256,
            patches=[patch],
        )
        verdict = audit["status"]
        cost = len(after) + b - a
        score = evaluator.compare(
            candidate,
            verdict=verdict,
            edit_characters=cost,
            attempted_edit_characters=cost,
        )
        entry = {
            "action": action,
            "scope": [lo, hi],
            "target_block_id": block,
            "evidence_id": fingerprint(ir.content_sha256 + block + text[lo:hi]),
            "text": candidate,
            "patch": patch,
            "verdict": verdict,
            "evaluation": score,
            "issues": dict(Counter(x["code"] for x in audit["findings"])),
            "shadow": proof,
        }
        choices.append(entry)
        for issue in issues:
            if issue["position"] == [lo, hi]:
                issue["candidate_actions"].append(action)
        if proof is None and better_checkpoint(score, choices[winner]["evaluation"]):
            winner = len(choices) - 1

    if not hold and allowed:
        dependent = bool(DEPENDENCY.search(text))
        for key, (a, b) in allowed.items():
            paragraph = text[a:b]
            parts = inventory(paragraph)
            if not parts or dependent or len(queries) != 1:
                continue
            matched = [p for p in parts if p["subject"] in queries[0]]
            if len(matched) != 1 or matched[0] == parts[0]:
                continue
            reordered = [matched[0]] + [p for p in parts if p != matched[0]]
            after = "，".join(paragraph[p["start"] : p["end"]] for p in reordered) + (
                "。" if paragraph.endswith("。") else ""
            )
            proof = shadow_order(paragraph, after)
            if proof["decision"] == "PROVEN_PERMUTATION":
                add("INVENTORY_FOCUS_SHADOW", key, a, b, after, proof)
        for option in variants(text, fmt=fmt, frozen=frozen, maximum=30):
            if option.block_id not in allowed:
                continue
            a, b = allowed[option.block_id]
            if scope.status == "UNSCOPED" and not any(
                q.strip("？?") in text[a:b] for q in queries
            ):
                continue
            add(
                option.operation,
                option.block_id,
                option.start,
                option.end,
                option.after,
            )
            if len(choices) > maximum:
                break
    return {
        "source_sha256": ir.content_sha256,
        "article_version_id": str(ir.article_version_id),
        "section": scope.status,
        "hold": hold,
        "eligible_paragraphs": len(allowed),
        "diagnostics": issues,
        "candidates": choices,
        "recommended": winner,
        "reason": "VERIFIED_LOCAL_GAIN"
        if winner
        else "NO_PROVEN_IMPROVEMENT"
        if len(choices) > 1
        else "NO_ELIGIBLE_EDIT",
        "retained": text,
        "publication": False,
        "authorized_for_save": False,
    }
