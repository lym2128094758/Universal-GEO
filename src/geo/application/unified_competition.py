"""Read-only competition over reversible Studio proposals. No approval or write port."""

import itertools
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from hashlib import sha256
from time import monotonic
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from geo.strategies.loader import NO_OP, load_seed
from geo.studio.bt3_engine import preview
from geo.studio.bt5_edits import REFERENCE, generate_edits, verify_operation
from geo.studio.bt5_gateway import fingerprint
from geo.studio.bt5_workbench import _check
from geo.studio.engine_v1 import OBJECTIVES, compile_plan
from geo.studio.engine_v3_lab import stops
from geo.studio.review001 import alternatives, verify

VERSION = "geo001-shadow-1"
CONTROLS = ("ORIGINAL", "NO_OP", "FIXED_SHORT", "GEO")
REFERENCES = REFERENCE | {"MOVE": "01A", "FOCUS": "11C"}


@lru_cache(maxsize=1)
def registry():
    return load_seed()


def digest(s):
    return sha256(s.encode()).hexdigest()


@dataclass(frozen=True)
class DefinitionGrant:
    """Trusted fixture author input, never populated from user or model text."""

    article_version_id: str
    fact_id: str
    sentence: str
    active: bool
    tier: str


@dataclass(frozen=True)
class Context:
    source: str
    questions: tuple[str, ...]
    platform: str = "GE-02"
    frozen: tuple = ()
    permitted: bool = True
    chars: int = 120
    paragraphs: int = 6
    tokens: int = 0
    seed: int = 61207
    definition: DefinitionGrant | None = None
    facts: tuple = ()
    expected_version: str | None = None
    strategy_version: str = VERSION


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Budget(Contract):
    characters: int = Field(ge=0)
    paragraphs: int = Field(ge=0)
    model_tokens: int = Field(ge=0)


class Span(Contract):
    block: int
    byte_start: int = Field(ge=0)
    byte_end: int = Field(ge=0)
    before: str
    after: str


class Candidate(Contract):
    article_version_id: str
    query_cluster_id: str
    strategy_id: str
    operation_ids: tuple[str, ...]
    candidate_id: str
    method: str
    target_blocks: tuple[Span, ...]
    authorized_fact_ids: tuple[str, ...]
    preconditions: tuple[str, ...]
    conflicts: tuple[str, ...]
    edit_budget: Budget
    expected_effect: str
    generation_status: Literal["SUCCESS", "NOT_GENERATED", "TIMEOUT", "FAILED"]
    verification_status: Literal[
        "PENDING_REVIEW", "HARD_BLOCKED", "NOT_VERIFIED", "IDENTITY"
    ]
    selection_status: Literal["SELECTED", "REJECTED", "NO_OP", "INCOMPARABLE"]
    fallback_reason: str | None
    trace: tuple[str, ...]
    score: int | None
    cost: int
    output_digest: str
    historical_tokens: int | None


def patch(source, t):
    if source == t:
        return ()
    a = 0
    while a < min(len(source), len(t)) and source[a] == t[a]:
        a += 1
    b, c = len(source), len(t)
    while b > a and c > a and source[b - 1] == t[c - 1]:
        b -= 1
        c -= 1
    return (
        Span(
            block=source[:a].count("\n") + 1,
            byte_start=len(source[:a].encode()),
            byte_end=len(source[:b].encode()),
            before=source[a:b],
            after=t[a:c],
        ),
    )


def replay(text, row, reverse=False):
    start, end = row.article_version_id, row.output_digest
    if reverse:
        start, end = end, start
    if digest(text) != start:
        raise ValueError("VERSION_CONFLICT")
    data = text.encode()
    for change in row.target_blocks:
        a = change.byte_start
        x, y = change.before.encode(), change.after.encode()
        if a + len(x) != change.byte_end:
            raise ValueError("RANGE")
        if reverse:
            x, y = y, x
        if data[a : a + len(x)] != x:
            raise ValueError("PATCH")
        data = data[:a] + y + data[a + len(x) :]
    result = data.decode()
    if digest(result) != end:
        raise ValueError("OUTPUT")
    return result


def guard(c):
    if c.permitted is not True or c.frozen or c.facts:
        return "PERMISSION_FROZEN_OR_FACT"
    if c.expected_version is not None and c.expected_version != digest(c.source):
        return "VERSION_CONFLICT"
    if c.definition is not None:
        grant = c.definition
        if (
            not isinstance(grant, DefinitionGrant)
            or grant.active is not True
            or grant.tier != "A"
            or not grant.fact_id
            or grant.article_version_id != digest(c.source)
            or c.source.count(grant.sentence) != 1
            or not re.fullmatch(
                r"所谓[一-鿿A-Za-z]{2,18}，是指[^。！？；]{2,110}。", grant.sentence
            )
        ):
            return "FACT_CONFLICT"
    if c.strategy_version != VERSION:
        return "STRATEGY_DRIFT"
    if (
        not c.source.strip()
        or len(c.source) > 12000
        or any(x in c.source for x in "<>\0")
        or not 2 <= len(c.questions) <= 6
        or len(set(c.questions)) != len(c.questions)
        or any(not q.strip() or len(q) > 300 or "\0" in q for q in c.questions)
    ):
        return "INPUT"
    plan = compile_plan(
        {"text": c.source, "format": "markdown", "frozen": []},
        {
            "queries": list(c.questions),
            "paused": False,
            "revision": 1,
            "stamp": "shadow",
            "scope": "preview",
            "name": "shadow",
        },
        [],
        OBJECTIVES[0],
        False,
    )
    return "PLAN_STOP" if stops(plan) else None


def recall_candidates(c, geo=None):
    """Only called after scope validation. Keep blocked and duplicate-text alternatives."""
    if guard(c):
        raise PermissionError("SOURCE_SCOPE")
    s, qs = c.source, list(c.questions)
    edits = generate_edits(s, qs, mode="faithful", budget=1000)
    vetoes = {
        "".join(r["text"].split()): r["reasons"]
        for r in generate_edits(s, qs, mode="deep", budget=1000)
        if r["state"] == "HARD_BLOCK"
    }
    fixed = next(
        (
            x
            for x in preview(s, qs, article_id=digest(s), as_of="2026-12-29")[
                "candidates"
            ]
            if x["id"] == "E06"
        ),
        None,
    )
    yield (
        "FIXED_SHORT",
        fixed and fixed["text"],
        None
        if not fixed
        or (
            fixed["eligible"]
            and fixed["wp13"]
            and fixed["gate"] == "PASS"
            and fixed["qualification"]["recommend"]
            and fixed["proof"]["state"] == "AUTO_PASS"
        )
        else "FIXED_GATE",
        vetoes,
    )
    yield (
        "GEO",
        geo and geo.get("text"),
        None if geo and geo.get("status") == "complete" else "NO_COMPLETE_CACHE",
        vetoes,
    )
    for m, r in alternatives(s, qs).items():
        if m in REFERENCES:
            yield m, r["text"], None if verify(s, qs, r) else "BINDING", vetoes
    for r in edits[1:]:
        ok = r["state"] != "HARD_BLOCK" and verify_operation(s, r)
        yield r["mechanism"], r["text"], None if ok else "OPERATION_VETO", vetoes


def score_candidates(c, t, cost):
    # Only visible questions. Positive gain in early bigrams without another query losing.
    def counts(body):
        def terms(x):
            return set(itertools.pairwise(x))

        prefix = terms(re.sub(r"\s", "", body)[:96])
        return [len(terms(q) & prefix) for q in c.questions]

    changes = [a - b for a, b in zip(counts(t), counts(c.source), strict=True)]
    return 100 * sum(changes) - cost if min(changes) >= 0 else -cost


def verify_candidate(c, t, vetoes):
    proof = _check(c.source, t, list(c.questions), vetoes)
    if proof["state"] != "REVIEW_REQUIRED" or any(
        proof[x] for x in ("approved", "authorized_for_save", "publish", "training")
    ):
        return "WHOLE_DOCUMENT_VETO"
    return None


def compile_candidate(c, m, t, reason=None, vetoes=None, tokens=0):
    if m not in CONTROLS and m not in REFERENCES:
        raise ValueError("UNKNOWN_OPERATION")
    if m in CONTROLS[:2] and t != c.source:
        raise ValueError("CONTROL_DRIFT")
    if t and t != c.source and guard(c):
        raise PermissionError("SOURCE_SCOPE")
    seed = registry()
    op = ("OP_" + REFERENCES[m],) if m in REFERENCES else ()
    sid = seed.operations[op[0]].parent_strategy_id if op else NO_OP
    definition = seed.cards[sid]["definition"]
    rel = definition["graph_relations"]
    s = c.source
    identity = m in CONTROLS[:2]
    status = "SUCCESS" if t else "NOT_GENERATED"
    if reason == "TIMEOUT":
        status = "TIMEOUT"
    if m == "GEO" and reason == "NO_COMPLETE_CACHE" and tokens is not None:
        status = "FAILED"
    t = t or s
    changes = patch(s, t)
    cost = 0
    checks = []
    used = ()
    if changes:
        cost = sum(
            b - a + d - z
            for tag, a, b, z, d in SequenceMatcher(
                None, s, t, autojunk=False
            ).get_opcodes()
            if tag != "equal"
        )
        limit = c.chars
        if op:
            limit = min(
                limit, int(len(s) * definition["hard_constraints"]["max_edit_ratio"])
            )
            checks.extend(seed.graph.combine([sid], {}).issues)
            for fact in definition["fact_requirements"]["required_fact_types"]:
                if (
                    fact == "official_definition"
                    and m == "definition"
                    and c.definition
                    and t
                    == s.replace(
                        c.definition.sentence,
                        c.definition.sentence[2:].replace("，是指", "是指", 1),
                    )
                ):
                    used = (c.definition.fact_id,)
                else:
                    checks.append("MISSING_FACT:" + fact)
        if (
            cost > limit
            or max(changes[0].before.count("\n"), changes[0].after.count("\n")) + 1
            > c.paragraphs
        ):
            checks.append("EDIT_BUDGET")
        gate = verify_candidate(c, t, vetoes)
        if gate:
            checks.append(gate)
    elif not identity:
        checks.append("NO_CHANGE" if status == "SUCCESS" else "NO_SLOT")
    if reason:
        checks.insert(0, reason)
    binding = (
        digest(s),
        fingerprint(c.questions),
        c.platform,
        c.seed,
        VERSION,
        definition["version"],
        sid,
        m,
        op,
        digest(t),
        used,
        c.chars,
        c.paragraphs,
        c.tokens,
    )
    row = Candidate(
        article_version_id=binding[0],
        query_cluster_id=binding[1],
        strategy_id=sid,
        operation_ids=op,
        candidate_id=fingerprint(binding),
        method=m,
        target_blocks=changes,
        authorized_fact_ids=used,
        preconditions=tuple(checks),
        conflicts=tuple(rel["conflicts_with"]),
        edit_budget=Budget(
            characters=c.chars, paragraphs=c.paragraphs, model_tokens=c.tokens
        ),
        expected_effect="EARLY_QUERY_COVERAGE_UNCALIBRATED",
        generation_status=status,
        verification_status="IDENTITY"
        if identity
        else "NOT_VERIFIED"
        if not changes
        else "HARD_BLOCKED"
        if checks
        else "PENDING_REVIEW",
        selection_status="INCOMPARABLE" if checks else "REJECTED",
        fallback_reason="|".join(checks) or None,
        trace=(
            VERSION,
            definition["version"],
            c.platform,
            "studio-extractive",
            "BT005+REVIEW001",
            "single-draft",
            "preview-only",
        ),
        cost=cost,
        score=None if checks else score_candidates(c, t, cost),
        output_digest=digest(t),
        historical_tokens=tokens,
    )
    if replay(s, row) != t or replay(t, row, True) != s:
        raise ValueError("REPLAY")
    return row


def select_candidate_set(pool, context):
    if any(not isinstance(r, Candidate) for r in pool):
        raise ValueError("INCOMPLETE")
    if not all(sum(r.method == m for r in pool) == 1 for m in CONTROLS[:2]):
        raise ValueError("CONTROL_SET")
    for row in pool:
        Candidate.model_validate_json(row.model_dump_json())
        if row.method in CONTROLS:
            if row.method in CONTROLS[:2] and row != compile_candidate(
                context, row.method, context.source
            ):
                raise ValueError("CONTROL_DRIFT")
            continue
        if row.method not in REFERENCES:
            raise ValueError("UNKNOWN_OPERATION")
        if row.score is not None:
            if (
                row.preconditions
                or row.verification_status != "PENDING_REVIEW"
                or row.generation_status != "SUCCESS"
            ):
                raise ValueError("GATE")
            if row != compile_candidate(
                context, row.method, replay(context.source, row)
            ):
                raise ValueError("BINDING")
    # All alternatives replace the same article. At most one full draft is feasible.
    if (
        not pool
        or len(
            {
                (r.article_version_id, r.query_cluster_id, r.trace, r.edit_budget)
                for r in pool
            }
        )
        != 1
    ):
        raise ValueError("CONTEXT_DRIFT")
    if len({r.candidate_id for r in pool}) != len(pool):
        raise ValueError("DUPLICATE")
    ranked = sorted(
        pool, key=lambda r: (r.score is None, -(r.score or 0), r.cost, r.candidate_id)
    )
    pick = next(
        (
            r
            for r in ranked
            if r.method not in CONTROLS
            and r.verification_status == "PENDING_REVIEW"
            and r.score > 0
        ),
        None,
    )
    return ranked, pick


def explain_decision(c, *, geo=None, timeout=30):
    deadline = monotonic() + timeout
    pool = [compile_candidate(c, m, c.source) for m in CONTROLS[:2]]
    reason = None
    try:
        reason = guard(c)
        if not reason:
            if monotonic() >= deadline:
                raise TimeoutError
            for m, t, why, vetoes in recall_candidates(c, geo):
                if monotonic() >= deadline:
                    raise TimeoutError
                pool.append(
                    compile_candidate(
                        c,
                        m,
                        t,
                        why,
                        vetoes,
                        (geo or {}).get("tokens") if m == "GEO" else 0,
                    )
                )
            if monotonic() >= deadline:
                raise TimeoutError
        ranked, pick = select_candidate_set(pool, c)
        if not reason and monotonic() >= deadline:
            raise TimeoutError
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        TimeoutError,
        PermissionError,
    ) as exc:
        reason = "TIMEOUT" if isinstance(exc, TimeoutError) else "INVALID_POOL"
        ranked, pick = pool, None
    for m in CONTROLS[2:]:
        if not any(x.method == m for x in ranked):
            ranked.append(
                compile_candidate(c, m, None, reason or "NO_SLOT", tokens=None)
            )
    ranked.sort(
        key=lambda r: (r.score is None, -(r.score or 0), r.cost, r.candidate_id)
    )
    winner = pick or pool[1]
    receipt = []
    for r in ranked:
        chosen = r is winner
        why = (
            r.fallback_reason
            or reason
            or (
                "CONTROL_ONLY"
                if r.method in CONTROLS
                else "NON_POSITIVE"
                if not r.score or r.score < 0
                else "LOWER_RANK"
            )
        )
        receipt.append(
            r.model_copy(
                update={
                    "selection_status": ("SELECTED" if pick else "NO_OP")
                    if chosen
                    else r.selection_status,
                    "fallback_reason": None
                    if chosen and pick
                    else (reason or "NO_POSITIVE_ELIGIBLE")
                    if chosen
                    else why,
                }
            )
        )
    return {
        "candidates": receipt,
        "selected": winner.candidate_id,
        "method": winner.method,
        "reason": reason or ("POSITIVE_PROXY" if pick else "NO_POSITIVE_ELIGIBLE"),
        "preview": replay(c.source, winner),
        "approved": False,
        "authorized_for_save": False,
        "publish": False,
        "training": False,
    }
