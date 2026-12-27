"""Conservative independent evidence alignment for experiment and R1 WP13."""

import re
from collections import Counter
from datetime import datetime
from typing import Literal
from unicodedata import normalize

from geo.verification.independent_shadow import Evidence, audit
from geo.verification.numeric_normalizer import normalize as normalize_units

Grade = Literal["EXACT", "RULE_EQUIVALENT", "CONFLICT", "UNRESOLVED"]
_END = re.compile(r"[^。！？；!?;\r\n]+[。！？；!?;]?")
_PREFIX = re.compile(r"^(?:结论|摘要|答|办理结论|执行结论|要点)[：:]")
_MARKUP = re.compile(r"^\s*#{1,6}\s+|\s+")
_QUESTION_PREFIX = re.compile(r"^问[：:]")
_ANSWER_PREFIX = re.compile(r"^答[：:]")
_VALUE = re.compile(
    r"[+−-]?\d+(?:\.\d+)?\s*(?:个百分点|%|分钟|小时|天|年|元|摄氏度|℃|克|台|次|人|份)?"
)
_GUARDS = re.compile(
    r"仅|只限|须|必须|如果|否则|除外|但|禁止|不得|不支持|不提供|不包含|已撤销"
)
_SIMPLIFICATIONS = (
    ("不少于", "至少"),
    ("不低于", "至少"),
    ("不多于", "至多"),
    ("不超过", "至多"),
    ("仅限于", "仅限"),
    ("只限于", "仅限"),
    ("只限", "仅限"),
    ("不允许", "禁止"),
    ("严禁", "禁止"),
    ("不含", "不包含"),
)


def propositions(body: str) -> tuple[str, ...]:
    return tuple(
        sentence
        for match in _END.finditer(body)
        if (sentence := match[0].strip())
        and not sentence.startswith(("#", "|", ">", chr(96)))
        and not sentence.endswith(("？", "?"))
    )


def lexical_form(clause: str) -> str:
    value = _MARKUP.sub("", normalize_units(normalize("NFKC", clause)))
    value = _PREFIX.sub("", value).rstrip("。！？!?；;")
    # Apply in one pass so a replacement cannot trigger a second alias rewrite.
    aliases = dict(_SIMPLIFICATIONS)
    return re.sub("|".join(aliases), lambda match: aliases[match[0]], value)


_LOCATION_QUESTION = re.compile(
    r"(?P<owner>[一-鿿A-Za-z0-9-]{2,32}?)(?:在哪里|在哪儿|在哪)"
    r"(?P<action>[一-鿿]{2,12})?\?"
)
_LOCATION = (
    r"[一-鿿A-Za-z0-9-]{1,30}(?:窗口|服务台|柜台|前台|大厅|楼|层|门店|"
    r"入口|会议室|校区|房间|区域|场地|站点)"
)


def _location_matches(question, claims):
    """Recognize explicit same-owner and same-action locations in bounded QA."""
    intent = _LOCATION_QUESTION.fullmatch(question)
    if intent is None:
        return True
    owner = re.escape(intent["owner"])
    action = intent["action"]
    if not action:
        pattern = rf"{owner}(?:位于|的地点为){_LOCATION}"
    else:
        action = re.escape(action)
        pattern = (
            rf"{owner}(?:在{_LOCATION}(?:办理|进行|完成)?{action}|"
            rf"的{action}地点为{_LOCATION})"
        )
    return any(re.fullmatch(pattern, claim) for claim in claims)


def query_grounding_failures(original, candidate, queries, approved=()):
    """Count additional query echoes and explicit QA pairs lacking scoped evidence."""

    def claim_keys(document):
        return {key for part in propositions(document) if (key := lexical_form(part))}

    def question_key(text):
        return normalize("NFKC", text.strip())

    def unbound(document, allowed):
        hits = Counter()
        lines = document.splitlines()
        for index, line in enumerate(lines):
            clean = re.sub(r"^#{1,6}[ \t]+", "", line.strip())
            question = question_key(_QUESTION_PREFIX.sub("", clean))
            if question not in interrogatives:
                continue
            next_line = lines[index + 1].strip() if index + 1 < len(lines) else ""
            answer = _ANSWER_PREFIX.sub("", next_line).strip()
            claims = claim_keys(answer)
            if not (
                _QUESTION_PREFIX.match(clean)
                and _ANSWER_PREFIX.match(next_line)
                and claims
                and claims <= allowed
            ):
                hits["UNBOUND_QUERY_ECHO", question, ""] += 1
            elif not _location_matches(question, claims):
                hits[
                    "QUERY_ANSWER_SCOPE_UNPROVEN", question, tuple(sorted(claims))
                ] += 1
        return hits

    if candidate == original:
        return {}
    interrogatives = {
        question_key(query) for query in queries if query.strip().endswith(("？", "?"))
    }
    if not interrogatives:
        return {}
    supported = set().union(*(claim_keys(body) for body in (original, *approved)))
    failures = Counter()
    for (code, _, _), count in (
        unbound(candidate, supported) - unbound(original, supported)
    ).items():
        failures[code] += count
    return dict(failures)


def unbound_query_insertions(original, candidate, queries, approved=()):
    return sum(
        query_grounding_failures(original, candidate, queries, approved).values()
    )


def _looks_numeric_conflict(left: str, right: str) -> bool:
    if not (_VALUE.search(left) and _VALUE.search(right)):
        return False
    return left != right and _VALUE.sub("□", left) == _VALUE.sub("□", right)


def classify(reference: str, candidate: str) -> Grade:
    # Match a complete assertion. Raw substrings can match inside a denial.
    normalized = lexical_form(reference)
    for item in propositions(candidate):
        if item == reference.strip():
            return "EXACT"
        if normalized and lexical_form(item) == normalized:
            return "RULE_EQUIVALENT"
    if any(
        _looks_numeric_conflict(normalized, lexical_form(item))
        for item in propositions(candidate)
    ):
        return "CONFLICT"
    return "UNRESOLVED"


def compare_evidence(
    source: str,
    candidate: str,
    *,
    evidence: tuple[Evidence, ...] = (),
    as_of: datetime | None = None,
    frozen_intact: bool | None = None,
    formal_conflict: bool = False,
) -> dict:
    """Run original WP13 logic, plus bounded wording equivalence with explicit evidence grade."""
    raw = audit(
        source.encode(),
        candidate.encode(),
        facts=evidence,
        as_of=as_of,
        frozen_intact=frozen_intact,
        conflict=formal_conflict,
    )

    # The prose extractor ignores Markdown rows and quoted text. Protect those
    # bytes independently, including code, images and their source links.
    def protected_lines(body):
        return [
            line
            for line in body.splitlines()
            if line.lstrip().startswith(("|", ">", "`", "!["))
            or "](" in line
            or "http://" in line
            or "https://" in line
        ]

    protected_changed = protected_lines(source) != protected_lines(candidate)
    initial = propositions(source)
    terminal = propositions(candidate)
    evidence_texts = [
        item.data.decode()
        for item in evidence
        if item.approved
        and as_of is not None
        and item.valid_from <= as_of
        and (item.valid_until is None or as_of < item.valid_until)
    ]
    normalized = {
        line: lexical_form(line) for line in dict.fromkeys((*initial, *terminal))
    }
    original_counts = Counter(normalized[line] for line in initial)
    current = Counter(normalized[line] for line in terminal)
    accepted = set(original_counts)
    for text in evidence_texts:
        accepted.update(map(lexical_form, propositions(text)))
    # An authenticated claim can still be a copied lead. Only compare complete
    # propositions, preserve existing repetitions, and permit one-for-one moves.
    lead_forms = {
        normalized[line]
        for line in normalized
        if re.match(r"^(?:结论|办理结论|执行结论|选用结论|摘要)[：:]", line)
    }
    duplicate_leads = {
        key: current[key] - original_counts[key]
        for key in sorted(lead_forms)
        if key and current[key] > max(1, original_counts[key])
    }
    # A first summary may restate a body assertion. Keep it on review even
    # when every claim is supported. Copying an existing lead is a hard stop.
    summary_only = {
        key
        for key in duplicate_leads
        if sum(
            line.startswith(("摘要：", "摘要:")) and normalized[line] == key
            for line in terminal
        )
        == 1
        and not any(
            line.startswith(("摘要：", "摘要:")) and normalized[line] == key
            for line in initial
        )
        and current[key] == original_counts[key] + 1
    }
    missing_repetitions = original_counts - current
    missing = [item for item in initial if normalized[item] not in current]
    additions = [item for item in terminal if normalized[item] not in accepted]

    # Missing source claims and unsupported candidate claims have disjoint forms.
    # Equal forms after masking quantities therefore imply a quantity conflict.
    def numeric_templates(lines):
        return {
            _VALUE.sub("□", text)
            for text in {normalized[line] for line in lines}
            if _VALUE.search(text)
        }

    contradiction = not numeric_templates(missing).isdisjoint(
        numeric_templates(additions)
    )
    # A changed numeric expression is blocked when even its value/unit is unsupported.
    supplied_numbers = set(
        _VALUE.findall(lexical_form(source + "\n" + "\n".join(evidence_texts)))
    )
    unsupported_numbers = sorted(
        {
            qty
            for clause in additions
            for qty in _VALUE.findall(normalized[clause])
            if qty not in supplied_numbers
        }
    )
    lexical_pass = (
        bool(initial)
        and not missing_repetitions
        and not additions
        and all(
            finding["code"]
            in {
                "UNSUPPORTED_CLAIM",
                "ORIGINAL_CLAIM_OMITTED",
                "STRUCTURE_CHANGE_REQUIRES_REVIEW",
            }
            for finding in raw["findings"]
        )
    )
    source_guards = Counter(
        guard for item in initial for guard in _GUARDS.findall(normalized[item])
    )
    output_guards = Counter(
        guard for item in terminal for guard in _GUARDS.findall(normalized[item])
    )
    old_markup = {line.strip() for line in source.splitlines() if line.startswith("#")}
    added_headings = [
        _MARKUP.sub("", line).strip()
        for line in candidate.splitlines()
        if line.startswith("#") and line.strip() not in old_markup
    ]
    unbound_headings = [
        line
        for line in added_headings
        if not line or lexical_form(line) not in lexical_form(source)
    ]
    if (
        protected_changed
        or raw["status"] == "BLOCKED"
        or duplicate_leads.keys() - summary_only
        or contradiction
        or unsupported_numbers
    ):
        status = "BLOCKED"
    elif summary_only:
        status = "REVIEW_REQUIRED"
    elif (
        source == candidate
        or lexical_pass
        and not (source_guards - output_guards or unbound_headings)
    ):
        status = "PASS"
    else:
        status = "REVIEW_REQUIRED"
    return {
        **raw,
        "status": status,
        "original_shadow_status": raw["status"],
        "evidence_grade": "INDEPENDENT_CONSERVATIVE_RULES",
        "missing_source_claims": missing,
        "missing_occurrences": dict(missing_repetitions),
        "duplicate_leads": duplicate_leads,
        "unsupported_candidate_claims": additions,
        "unsupported_quantities": unsupported_numbers,
        "explicit_numeric_conflict": contradiction,
        "unbound_heading_review": unbound_headings,
        "protected_markup_changed": protected_changed,
        "qualifiers_unresolved": sorted((source_guards - output_guards).elements()),
    }
