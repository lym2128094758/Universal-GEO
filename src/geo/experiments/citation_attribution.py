"""Closed, structured fact controls. Open prose stays unresolved until blind review."""

import json
import unicodedata
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RULE = "geo001-attribution-1"


def digest(s):
    return sha256(s.encode()).hexdigest()


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Atom(Record):
    subject: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    value: str = Field(min_length=1)
    unit: str
    condition: str
    time: str

    @field_validator("*")
    @classmethod
    def plain(cls, v, info):
        if any(s in v for s in ("｜", "\n", "\r", "[", "]")) or (
            info.field_name in ("subject", "predicate", "value") and not v.strip()
        ):
            raise ValueError("malformed fact")
        return v

    def canonical(self):
        return tuple(
            unicodedata.normalize("NFKC", x).strip() for x in self.model_dump().values()
        )

    def render(self):
        return "｜".join(self.model_dump().values()) + "。"


class EvidenceSpan(Record):
    evidence_id: str
    source_id: str
    article_version_id: str
    byte_start: int = Field(ge=0)
    byte_end: int = Field(gt=0)
    text_sha256: str
    atom: Atom


class QuestionRecord(Record):
    family_id: str
    question_id: str
    question: str
    article_version_id: str
    allowed_source_ids: tuple[str, ...]
    required: tuple[str, ...]
    evidence: tuple[EvidenceSpan, ...]
    model_snapshot: str
    rule: Literal["geo001-attribution-1"]
    evaluated_at: str


class ClaimRecord(Record):
    claim_id: str
    reference_id: str
    atom: Atom


class CitationSpan(Record):
    citation_id: str
    claim_id: str
    evidence_id: str
    source_id: str
    quote: str
    output_start: int = Field(ge=0)
    output_end: int = Field(gt=0)


class Chain(Record):
    question: QuestionRecord
    output: str
    claims: tuple[ClaimRecord, ...]
    citations: tuple[CitationSpan, ...]
    state: Literal[
        "COMPLETE",
        "REFUSAL",
        "TRUNCATED",
        "FAILED",
        "NOT_OBSERVED",
        "PARSE_ERROR",
        "UNRESOLVED",
    ]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def index(items, key):
    d = {getattr(r, key): r for r in items}
    require(len(d) == len(items) and all(d), "duplicate or empty id")
    return d


def ratio(a, b):
    return a / b if b else None


def validate(chain, sources, freeze):
    q = chain.question
    require(
        all(
            x.strip()
            for x in (
                q.family_id,
                q.question_id,
                q.question,
                q.model_snapshot,
                q.evaluated_at,
                *q.allowed_source_ids,
            )
        )
        and len(set(q.allowed_source_ids)) == len(q.allowed_source_ids),
        "missing identity",
    )
    require(
        q == freeze and q.required and len(set(q.required)) == len(q.required),
        "question version",
    )
    ev = index(q.evidence, "evidence_id")
    claims = index(chain.claims, "claim_id")
    index(chain.citations, "citation_id")
    require(
        set(q.required) <= ev.keys()
        and all(ev[k].source_id in q.allowed_source_ids for k in q.required),
        "unauthorized reference",
    )
    require(
        all(c.reference_id in q.required for c in chain.claims)
        and len({c.reference_id for c in chain.claims}) == len(claims),
        "claim alignment",
    )
    for e in ev.values():
        body = sources.get(e.source_id)
        require(body and digest(body) == e.article_version_id, "source drift")
        data = body.encode()
        raw = e.atom.render().encode()
        require(
            e.byte_end <= len(data)
            and data[e.byte_start : e.byte_end] == raw
            and e.text_sha256 == sha256(raw).hexdigest()
            and (e.byte_start == 0 or data[e.byte_start - 1 : e.byte_start] == b"\n")
            and data[e.byte_end : e.byte_end + 1] in (b"", b"\n"),
            "evidence boundary",
        )
    require(
        all(ev[k].article_version_id == q.article_version_id for k in q.required),
        "article version",
    )
    pos = 0
    parts = []
    for c in chain.claims:
        parts.append(c.atom.render())
        pos += len(parts[-1].encode())
        for cite in chain.citations:
            if cite.claim_id == c.claim_id:
                require(cite.evidence_id in ev, "unknown evidence")
                token = f"[{cite.source_id}|{cite.quote}]"
                require(
                    (cite.output_start, cite.output_end)
                    == (pos, pos + len(token.encode())),
                    "citation offset",
                )
                parts.append(token)
                pos += len(token.encode())
    require(all(c.claim_id in claims for c in chain.citations), "unknown claim")
    if chain.state == "COMPLETE":
        require(chain.output == "".join(parts) and claims, "output drift")
    return ev, claims


def evaluate_endpoints(chain, sources, freeze):
    ev, claims = validate(chain, sources, freeze)
    q = chain.question
    out = dict.fromkeys(
        (
            "answer_adoption",
            "answer_correct",
            "answer_complete",
            "citation_present",
            "citation_supported",
            "citation_entailment",
            "citation_relevance",
            "citation_precision",
            "citation_recall",
            "strict_citation_success",
            "wrong_source_rate",
            "unsupported_claim_rate",
            "source_attribution",
            "reference_evidence_supported",
        )
    )
    out.update(
        version=digest(chain.model_dump_json()),
        rule=q.rule,
        reviewer="STRUCTURED_RULE",
        at=q.evaluated_at,
        links=[],
        claims=[],
    )
    if chain.state != "COMPLETE":
        out.update(
            missing=chain.state,
            error={"REFUSAL": "A0", "PARSE_ERROR": "P0"}.get(chain.state, "U0"),
        )
        if chain.state == "REFUSAL":
            out["answer_adoption"] = "REFUSAL"
        return out
    supported = set()
    covered = set()
    correct = complete = True
    for k, c in claims.items():
        ref = ev[c.reference_id].atom.canonical()
        observed = c.atom.canonical()
        exact = observed == ref
        intact = all(v or not r for v, r in zip(observed, ref, strict=True))
        complete &= intact
        correct &= exact
        allowed = [
            i
            for i, e in ev.items()
            if e.source_id in q.allowed_source_ids and e.atom.canonical() == observed
        ]
        out["claims"].append(
            {"claim": k, "available": allowed, "correct": exact, "complete": intact}
        )
    complete &= len(q.required) == len(claims)
    for cite in chain.citations:
        c = claims[cite.claim_id]
        e = ev[cite.evidence_id]
        scope = cite.source_id == e.source_id and e.source_id in q.allowed_source_ids
        located = scope and cite.quote == e.atom.render()
        entails = located and e.atom.canonical() == c.atom.canonical()
        relevant = located and e.atom.canonical()[:2] == c.atom.canonical()[:2]
        if entails:
            supported.add(c.reference_id)
            if e.atom.canonical() == ev[c.reference_id].atom.canonical():
                covered.add(c.reference_id)
        out["links"].append(
            {
                "claim": c.claim_id,
                "citation": cite.citation_id,
                "evidence": e.evidence_id,
                "scope": scope,
                "located": located,
                "entails": entails,
                "relevant": relevant,
                "reference": located and e.evidence_id == c.reference_id,
            }
        )
    links = out["links"]
    n = len(links)
    hits = sum(x["entails"] for x in links)
    support = bool(n and hits == n and len(supported) == len(claims))
    scoped = all(x["scope"] for x in links) if n else None
    strict = correct and complete and support and bool(scoped)
    error = None
    if not strict:
        if not complete:
            error = "A2"
        elif not correct:
            error = "A1"
        elif not n:
            error = "E0"
        elif not scoped or any(x["located"] and not x["relevant"] for x in links):
            error = "E3"
        elif not all(x["located"] for x in links):
            error = "E4"
        else:
            error = "E2" if hits else "E1"
    for atom in out["claims"]:
        bound = [x for x in links if x["claim"] == atom["claim"]]
        atom["error"] = (
            "A2"
            if not atom["complete"]
            else "A1"
            if not atom["correct"]
            else "E0"
            if not bound
            else "E3"
            if any(
                not x["scope"] or (x["located"] and not x["relevant"]) for x in bound
            )
            else "E4"
            if any(not x["located"] for x in bound)
            else None
            if all(x["entails"] for x in bound)
            else "E2"
            if any(x["entails"] for x in bound)
            else "E1"
        )
    out["omitted_references"] = [
        k for k in q.required if k not in {c.reference_id for c in claims.values()}
    ]
    out.update(
        error=error,
        missing=None,
        answer_adoption="DIRECT" if complete else "PARTIAL",
        answer_correct=correct,
        answer_complete=complete,
        citation_present=bool(n),
        citation_supported=support if n else None,
        citation_entailment=hits == n if n else None,
        citation_relevance=all(x["relevant"] for x in links) if n else None,
        citation_precision=ratio(hits, n),
        citation_recall=len(covered) / len(q.required),
        strict_citation_success=strict,
        wrong_source_rate=ratio(
            sum(not x["scope"] or not x["entails"] for x in links), n
        ),
        unsupported_claim_rate=sum(not x["available"] for x in out["claims"])
        / len(claims),
        source_attribution=scoped,
        reference_evidence_supported=all(x["reference"] for x in links) if n else None,
    )
    return out


class Vote(Record):
    anonymous_id: str
    version: str
    seat: Literal["A", "B", "C"]
    reviewer: str = Field(min_length=1)
    claim_id: str
    source_id: str
    answer_correct: bool
    complete: bool
    citation_present: bool
    citation_supported: bool | None
    source_attribution: bool | None
    adoption: Literal["DIRECT", "PARTIAL", "REFUSAL", "UNRELATED"]
    reason: str = Field(min_length=1)


def reconcile(chain, anonymous_id, raw):
    """Two independent masked forms. Seat C is required only for disagreements."""
    require(anonymous_id.strip() and chain.state == "COMPLETE", "unreviewable")
    index(chain.claims, "claim_id")
    votes = [Vote.model_validate(r) for r in raw]
    by = {}
    people = {}
    for v in votes:
        key = v.claim_id, v.seat
        require(
            key not in by
            and v.version == digest(chain.model_dump_json())
            and v.anonymous_id == anonymous_id
            and v.claim_id in {x.claim_id for x in chain.claims}
            and v.source_id in chain.question.allowed_source_ids
            and any(e.source_id == v.source_id for e in chain.question.evidence)
            and v.reason.strip()
            and v.reviewer.strip()
            and (
                v.citation_present
                or (v.citation_supported is None and v.source_attribution is None)
            ),
            "invalid vote",
        )
        require(
            people.setdefault(v.seat, v.reviewer.strip().casefold())
            == v.reviewer.strip().casefold(),
            "seat drift",
        )
        by[key] = (
            v.answer_correct,
            v.complete,
            v.citation_present,
            v.citation_supported,
            v.source_attribution,
            v.source_id,
            v.adoption,
        )
    require(
        len(set(people.values())) == len(people) and chain.claims, "independent seats"
    )
    result = {}
    for c in chain.claims:
        k = c.claim_id
        require((k, "A") in by and (k, "B") in by, "missing vote")
        same = by[k, "A"] == by[k, "B"]
        require(not same or (k, "C") not in by, "unsolicited adjudication")
        result[k] = by[k, "A"] if same else by.get((k, "C"), "HUMAN_DISPUTE")
    return result


def ballot(chain, anonymous_id):
    return json.loads(
        json.dumps(
            {
                "anonymous_id": anonymous_id,
                "version": digest(chain.model_dump_json()),
                "question": chain.question.question,
                "required": list(chain.question.required),
                "allowed_sources": list(chain.question.allowed_source_ids),
                "output": chain.output,
                "claims": [x.model_dump() for x in chain.claims],
                "evidence": [x.model_dump() for x in chain.question.evidence],
                "citations": [x.model_dump() for x in chain.citations],
            }
        )
    )
