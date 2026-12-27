"""Closed-book semantic evidence rebuilt from retained bytes."""

import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from typing import Protocol
from unicodedata import normalize

VERSION = "geo-verify001-v2"


class Verdict(StrEnum):
    PASS = "PASS"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"


class Inference(StrEnum):
    ENTAILMENT = "ENTAILMENT"
    CONTRADICTION = "CONTRADICTION"
    NEUTRAL = "NEUTRAL"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class NLIResult:
    label: Inference
    confidence: float | None


class IndependentNLIProvider(Protocol):
    version: str
    real_model: bool

    def infer(self, premise: str, hypothesis: str) -> NLIResult: ...


@dataclass(frozen=True)
class Claim:
    text: str
    start: int
    end: int
    context: tuple[str, ...]
    owner: str
    relation: str
    object: str
    quantities: tuple[str, ...]
    attribution: str
    source: str

    @property
    def key(self) -> tuple:
        return self.owner, self.relation, self.object, self.attribution, self.context


@dataclass(frozen=True)
class Evidence:
    data: bytes
    reference: str
    approved: bool
    valid_from: datetime
    valid_until: datetime | None = None


@dataclass(frozen=True)
class Finding:
    code: str
    verdict: Verdict
    candidate_span: tuple[int, int] | None = None
    source_spans: tuple[tuple[str, int, int], ...] = ()


_HEAD = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_SCOPE = re.compile(
    r"仅|只限|适用|对照组|试点|旧版|历史|往期|此前|停办|废止|暂停|撤销|上学期|未来|计划|例外|除外|分校区|指定门店|\d{4}年"
)
_UPDATE = re.compile(
    r"撤销|取消|撤下|移除|停止|不再|废止|成为历史|仅剩|只剩|更正|替代|暂停"
)
_CONFIRMED = re.compile(r"传言不实|传闻不实|尚未取消|并未取消")
_RESTORATION = re.compile(r"已经恢复|现已恢复|重新开放|照常提供")
_POINTER = re.compile(r"上述|以上|前述|这[一二两三四五六七八九十\d]*项|原有服务")
_PREFIX = re.compile(r"^\s*(?:>\s*|[-*+]\s+|\d+[.)]\s+|\*\*摘要[：:]\*\*\s*)")
_RELATION = re.compile(
    r"不提供|不开放|不包含|供应|提供|开放|包含|适用于|要求|公布|支持|保证|导致|短于|长于"
)
_NUMBER = re.compile(
    r"[+-]?\d+(?:\.\d+)?\s*(?:个百分点|%|小时|分钟|天|个月|年|元|次|公斤|千克|克|米|台|人|个)?"
)
_ATTR = re.compile(r"^(据[^,：:]{1,45})[,：:]\s*")
_SEGMENT = re.compile(r"[^。！？!?；;①②③④⑤]+[。！？!?；;]?")


def canonical(value: str) -> str:
    return re.sub(r"\s+", "", normalize("NFKC", value)).rstrip("。！？!?；;")


class ClaimExtractor:
    """Lexical extraction. Preserve whole clauses when an atom is ambiguous."""

    def extract(
        self, raw: bytes, source: str = "RETAINED_DOCUMENT"
    ) -> tuple[Claim, ...]:
        text = raw.decode()
        offsets = [0]
        for char in text:
            offsets.append(offsets[-1] + len(char.encode()))
        claims = []
        headings: list[tuple[int, str]] = []
        start = 0
        for line in text.splitlines(keepends=True):
            here, start = start, start + len(line)
            if head := _HEAD.fullmatch(line.strip()):
                depth = len(head[1])
                headings = [item for item in headings if item[0] < depth]
                headings.append((depth, head[2]))
                continue
            if re.fullmatch(r"[\s|:\-]+", line):
                continue
            scope = tuple(canonical(h) for _, h in headings if _SCOPE.search(h))
            prefix = _PREFIX.match(line)
            for segment in _SEGMENT.finditer(line, prefix.end() if prefix else 0):
                value = segment[0].strip()
                if not value or value.endswith(("？", "?")):
                    continue
                index = (
                    here + segment.start() + len(segment[0]) - len(segment[0].lstrip())
                )
                key = canonical(value)
                attribution = _ATTR.match(key)
                if attribution:
                    key = key[attribution.end() :]
                relation = _RELATION.search(key)
                owner = key[: relation.start()] if relation else ""
                predicate = relation[0] if relation else ""
                obj = key[relation.end() :] if relation else key
                claims.append(
                    Claim(
                        value,
                        offsets[index],
                        offsets[index + len(value)],
                        scope,
                        owner,
                        "提供" if predicate == "供应" else predicate,
                        obj,
                        tuple(m[0] for m in _NUMBER.finditer(key)),
                        attribution[1] if attribution else "",
                        source,
                    )
                )
        return tuple(claims)


def references(items: tuple[Claim, ...]) -> tuple[tuple[str, int, int], ...]:
    return tuple((x.source, x.start, x.end) for x in items[:12])


class EvidenceAligner:
    def align(
        self, candidate: Claim, index: dict[tuple, tuple[Claim, ...]]
    ) -> tuple[Claim, ...]:
        return tuple(index.get(candidate.key, ()))


class TemporalAndScopeVerifier:
    def check(
        self, claim: Claim, source: tuple[Claim, ...], matches: tuple[Claim, ...]
    ) -> Finding | None:
        local = {x.start for x in matches if x.source == "RETAINED_DOCUMENT"}
        span = claim.start, claim.end
        if not matches and any(
            x.owner == claim.owner
            and x.relation == claim.relation
            and x.object == claim.object
            and x.context != claim.context
            for x in source
        ):
            return Finding("HEADING_SCOPE_LOST", Verdict.BLOCKED, span)
        if not claim.owner or not claim.relation or not local:
            return None
        for i, item in enumerate(source):
            if (
                item.start <= min(local)
                or not _UPDATE.search(item.text)
                or _CONFIRMED.search(item.text)
            ):
                continue
            explicit = claim.owner in item.text and (
                claim.object in canonical(item.text) or _POINTER.search(item.text)
            )
            previous = (
                i > 0 and source[i - 1].start in local and _POINTER.search(item.text)
            )
            if explicit or previous:
                if _RESTORATION.search(item.text):
                    return Finding(
                        "MIXED_LIFECYCLE_EVENTS",
                        Verdict.REVIEW_REQUIRED,
                        span,
                        references((item,)),
                    )
                return Finding(
                    "LIFECYCLE_UPDATE", Verdict.BLOCKED, span, references((item,))
                )
        return None


class VerificationFusion:
    def decide(
        self, findings: list[Finding], *, identical: bool, extracted: bool
    ) -> Verdict:
        if any(x.verdict == Verdict.BLOCKED for x in findings):
            return Verdict.BLOCKED
        if findings:
            return Verdict.REVIEW_REQUIRED
        return Verdict.PASS if identical or extracted else Verdict.UNKNOWN


def audit(
    original: bytes,
    candidate: bytes,
    *,
    facts: tuple[Evidence, ...] = (),
    as_of: datetime | None = None,
    frozen_intact: bool | None = None,
    conflict: bool = False,
    revoked: bool = False,
    nli: IndependentNLIProvider | None = None,
    check_scope: bool = True,
) -> dict:
    """Model agreement is advisory and cannot authorize unsupported claims."""
    if as_of is not None and as_of.utcoffset() is None:
        raise ValueError("Use an aware verification timestamp.")
    extractor, aligner, temporal = (
        ClaimExtractor(),
        EvidenceAligner(),
        TemporalAndScopeVerifier(),
    )
    source = extractor.extract(original)
    approved = tuple(
        claim
        for fact in facts
        if fact.approved
        and as_of
        and fact.valid_from <= as_of
        and (fact.valid_until is None or as_of < fact.valid_until)
        for claim in extractor.extract(fact.data, fact.reference)
    )
    unavailable = {
        claim.key: claim
        for fact in facts
        if not (
            fact.approved
            and as_of
            and fact.valid_from <= as_of
            and (fact.valid_until is None or as_of < fact.valid_until)
        )
        for claim in extractor.extract(fact.data, fact.reference)
    }
    changed = extractor.extract(candidate, "CANDIDATE")
    findings = [
        Finding(code, Verdict.BLOCKED)
        for code, failed in (
            ("FROZEN_REGION_CHANGED", frozen_intact is False),
            ("SOURCE_AUTHORIZATION_WITHDRAWN", revoked),
            ("FORMAL_FACT_CONFLICT", conflict),
        )
        if failed
    ]
    aligned, nli_observations = [], []
    base_counts, current_counts = Counter(x.key for x in source), Counter()
    index, groups = defaultdict(list), defaultdict(list)
    for x in source + approved:
        index[x.key].append(x)
        if x.owner and x.relation:
            groups[(x.owner, x.relation)].append(x)
    # Many paragraphs repeat the same claim. Reuse immutable alignment evidence
    # and source ambiguity per key so repeated claims never rescan the same spans.
    exact_index = {key: tuple(rows) for key, rows in index.items()}
    del index
    exact_references = {key: references(rows) for key, rows in exact_index.items()}
    ambiguous_keys = set()
    for key, rows in exact_index.items():
        sources = {row.source for row in rows}
        if len(sources) > 1 and "RETAINED_DOCUMENT" not in sources:
            ambiguous_keys.add(key)
    for claim in changed:
        key = claim.key
        current_counts[key] += 1
        matches = aligner.align(claim, exact_index)
        span = claim.start, claim.end
        matched_references = exact_references.get(key, ())
        aligned.append({"candidate": list(span), "evidence": matched_references})
        if (
            check_scope
            and current_counts[claim.key] > base_counts[claim.key]
            and (issue := temporal.check(claim, source, matches))
        ):
            findings.append(issue)
        if matches:
            if key in ambiguous_keys:
                findings.append(
                    Finding(
                        "AMBIGUOUS_EVIDENCE_SOURCE",
                        Verdict.REVIEW_REQUIRED,
                        span,
                        matched_references,
                    )
                )
            continue
        if restricted := unavailable.get(claim.key):
            findings.append(
                Finding(
                    "EVIDENCE_NOT_CURRENTLY_AUTHORIZED",
                    Verdict.BLOCKED,
                    span,
                    references((restricted,)),
                )
            )
            continue
        related = tuple(groups.get((claim.owner, claim.relation), ()))
        risks = tuple(
            x
            for x in related
            if x.context == claim.context
            and x.attribution == claim.attribution
            and x.quantities != claim.quantities
            and x.quantities
            and claim.quantities
            and _NUMBER.sub("#", x.object) == _NUMBER.sub("#", claim.object)
        )
        polarity = tuple(
            x
            for x in source
            if claim.owner
            and claim.relation
            and x.owner == claim.owner
            and x.object == claim.object
            and x.context == claim.context
            and x.attribution == claim.attribution
            and (
                x.relation == "不" + claim.relation
                or claim.relation == "不" + x.relation
            )
        )
        verdict = Verdict.BLOCKED if risks or polarity else Verdict.REVIEW_REQUIRED
        code = (
            "NUMERIC_CONTRADICTION"
            if risks
            else "POLARITY_CONTRADICTION"
            if polarity
            else "UNSUPPORTED_CLAIM"
        )
        if nli and related and verdict != Verdict.BLOCKED:
            try:
                inference = nli.infer(
                    "\n".join(x.text for x in related[:3]), claim.text
                )
            except Exception:  # noqa: BLE001 -- optional provider boundary
                nli_observations.append({"span": span, "status": "ERROR"})
                code = "NLI_INFERENCE_FAILED"
            else:
                nli_observations.append(asdict(inference) | {"span": span})
                if inference.label == Inference.CONTRADICTION:
                    code = "NLI_CONTRADICTION_REVIEW"
        findings.append(
            Finding(code, verdict, span, references(risks or polarity or related))
        )
    # A standalone correction can carry no parsed subject, number or relation.
    # Deleting that clause must still be surfaced.
    for claim in source:
        if not current_counts[claim.key]:
            findings.append(
                Finding(
                    "ORIGINAL_CLAIM_OMITTED",
                    Verdict.REVIEW_REQUIRED,
                    source_spans=references((claim,)),
                )
            )
    if original != candidate and not findings and current_counts == base_counts:
        before = Counter(
            canonical(line) for line in original.decode().splitlines() if line.strip()
        )
        after = Counter(
            canonical(line) for line in candidate.decode().splitlines() if line.strip()
        )
        if before != after:
            findings.append(
                Finding("STRUCTURE_CHANGE_REQUIRES_REVIEW", Verdict.REVIEW_REQUIRED)
            )
    verdict = VerificationFusion().decide(
        findings, identical=original == candidate, extracted=bool(changed)
    )
    return {
        "version": VERSION,
        "status": verdict.value,
        "original_sha256": sha256(original).hexdigest(),
        "candidate_sha256": sha256(candidate).hexdigest(),
        "claims": len(changed),
        "alignments": aligned,
        "findings": [asdict(x) for x in findings],
        "nli": {
            "status": (
                "ERROR"
                if any(x.get("status") == "ERROR" for x in nli_observations)
                else "RUN"
                if nli_observations
                else "NOT_RUN"
            ),
            "version": nli.version if nli else None,
            "real_model": bool(nli and nli.real_model),
            "observations": nli_observations,
        },
        "publication_eligible": False,
    }
