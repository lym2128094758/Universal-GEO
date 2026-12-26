"""Standalone research verifier. Byte-aware WP13 records and editor code-point offsets."""

import re
from collections import Counter
from dataclasses import asdict, replace
from datetime import UTC, datetime
from hashlib import sha256

from geo.build_strategy.extractive_summary import TITLE, summary_points
from geo.build_verify.table_projection import (
    independently_match_note,
    independently_project,
    independently_project_matrix,
)
from geo.verification.evidence_alignment import (
    compare_evidence,
    lexical_form,
    propositions,
    query_grounding_failures,
)
from geo.verification.independent_shadow import ClaimExtractor, Evidence

VERSION = "geo-verify-build-106"
SCOPE = re.compile(
    r"仅限|只限|仅|前提|如果|必须|否则|不得|不含|不提供|未|不|除外|例外|除非|禁止|须|限于|适用|截至|有效至|到期|撤销"
)
PROMISE = re.compile(
    r"保过|绝对安全|百分之百|100[%％]|零风险|保证(?:通过|录取|盈利|收益)|全国第一|永久有效|必然成功"
)
CITATION = re.compile(r"https?://[^\s)）。，]+|\[\^?\d+\]|据[^，。]{1,40}[，：]")
NUMBER = re.compile(
    r"\d+(?:\.\d+)?(?:摄氏度|小时|分钟|个月|天|年|月|日|次|岁|人|元|千克|克|台|%|℃)?"
)
DUPLICATE = re.compile(r"([\u3400-\u9fffA-Za-z0-9]{2,24})(?:[、，\s]*\1){3,}")


def _i(value):
    return type(value) is int


def _range(a, b, n):
    return _i(a) and _i(b) and 0 <= a <= b <= n


def _locks(body, frozen):
    result = []
    for value in frozen:
        if isinstance(value, str):
            if (
                not value
                or body.find(value) < 0
                or body.find(value, body.find(value) + 1) >= 0
            ):
                raise ValueError(
                    "Provide explicit coordinates for ambiguous or absent freezes"
                )
            i = body.index(value)
            result.append((i, i + len(value)))
        elif (
            isinstance(value, (list, tuple))
            and len(value) == 2
            and _range(*value, len(body))
            and value[0] < value[1]
        ):
            result.append(tuple(value))
        else:
            raise ValueError("Invalid freeze")
    return sorted(result)


def _edits(source, candidate, locks, patches):
    cursor = 0
    parts = []
    if patches is None:
        last = 0
        for left, right in locks:
            text = source[left:right]
            if source.find(text) != source.rfind(text) or candidate.find(
                text
            ) != candidate.rfind(text):
                return "FROZEN_ANCHOR_AMBIGUOUS"
            pos = candidate.find(text)
            if pos < last:
                return "FROZEN_REGION_CHANGED"
            last = pos + len(text)
        return None
    if not isinstance(patches, (list, tuple)):
        return "INVALID_PATCH"
    previous = None
    for patch in patches:
        if not isinstance(patch, dict):
            return "INVALID_PATCH"
        a, b = patch.get("start"), patch.get("end")
        if (
            not _range(a, b, len(source))
            or a < cursor
            or a == previous
            or patch.get("before") != source[a:b]
            or not isinstance(patch.get("after"), str)
        ):
            return "INVALID_PATCH"
        if any((a == b and lo <= a <= hi) or (a < hi and b > lo) for lo, hi in locks):
            return "PATCH_TOUCHES_FROZEN"
        parts.extend([source[cursor:a], patch["after"]])
        cursor = b
        previous = a
    return (
        None
        if "".join(parts) + source[cursor:] == candidate
        else "PATCH_REPLAY_MISMATCH"
    )


def _facts(body, origin):
    return [asdict(c) for c in ClaimExtractor().extract(body.encode(), origin)]


def _index(body):
    offsets = {0: 0}
    size = 0
    for i, ch in enumerate(body):
        size += len(ch.encode())
        offsets[size] = i + 1
    return offsets


def _dated_fact(item, at):
    if isinstance(item, Evidence):
        return item
    if not isinstance(item, str) or not item.strip():
        raise ValueError("Authorized evidence must be server-resolved")
    return Evidence(
        item.encode(), "AUTHORIZED:" + sha256(item.encode()).hexdigest(), True, at
    )


def verify(
    original: str,
    candidate: str,
    *,
    frozen=(),
    authorized=(),
    source_sha256=None,
    patches=None,
    as_of=None,
    nli=None,
    allow_parameter_table=False,
    parameter_note_binding=None,
    allow_extractive_summary=False,
    queries=(),
):
    """Evaluate authorized claims only. Caller supplies server-resolved evidence.

    Editor offsets and findings use Python Unicode code points. Fact records and
    evidence use half-open UTF-8 byte offsets just like the original WP13.
    The optional note binding is the server-resolved (owner, metric) pair.
    Optional queries come from the trusted task or source revision. New,
    ungrounded literal questions require review when the query scope is known.
    """
    if (
        not isinstance(original, str)
        or not isinstance(candidate, str)
        or not original.strip()
    ):
        raise ValueError("Nonempty UTF-8 source and text candidate required")
    if isinstance(frozen, str) or isinstance(authorized, str):
        raise TypeError("Pass sequences of freezes and authorized evidence")
    if not isinstance(queries, (list, tuple)) or any(
        not isinstance(query, str) for query in queries
    ):
        raise TypeError("Pass a sequence of trusted query strings")
    now = as_of or datetime.now(UTC)
    if now.utcoffset() is None:
        raise ValueError("Aware decision time required")
    evidence = tuple(_dated_fact(v, now) for v in authorized)
    items = []

    def finding(
        code, detail, start=None, end=None, severity="BLOCKED", document="candidate"
    ):
        items.append(
            {
                "code": code,
                "detail": detail,
                "start": start,
                "end": end,
                "severity": severity,
                "document": document,
            }
        )

    actual = sha256(original.encode()).hexdigest()
    if source_sha256 is not None and source_sha256 != actual:
        finding("SOURCE_HASH_MISMATCH", "原文字节摘要与指定版本不符", document="source")
    if not candidate.strip():
        finding("EMPTY_CANDIDATE", "候选正文为空")
    try:
        locks = _locks(original, frozen)
    except ValueError:
        failure = "CONTINUATION_FROZEN_RANGE_UNRESOLVED"
    else:
        failure = _edits(original, candidate, locks, patches)
    if failure:
        finding(failure, "冻结位置或补丁无法按原文精确复原")
    projection = None
    if allow_parameter_table and not items and source_sha256 == actual and patches:
        quotes = [
            item.data.decode()
            for item in evidence
            if item.approved
            and item.valid_from <= now
            and (item.valid_until is None or now < item.valid_until)
        ]
        projection = independently_project(original, candidate, quotes)
        if projection is None and len(patches) == 1:
            projection = independently_project_matrix(original, patches[0], quotes)
        if projection is not None:
            start = projection.source_spans[0][0]
            end = projection.start
            if not (
                len(patches) == 1
                and patches[0]["start"] == start
                and patches[0]["end"] == end
                and patches[0]["after"] == candidate[start : projection.end]
            ):
                projection = None
    note = None
    if (
        isinstance(parameter_note_binding, (tuple, list))
        and len(parameter_note_binding) == 2
        and projection is None
        and not items
        and source_sha256 == actual
        and patches
        and len(patches) == 1
    ):
        proof = independently_match_note(original, patches[0], parameter_note_binding)
        if proof is not None:
            raw = proof["authorized_claim"].encode()
            matching = [
                item
                for item in evidence
                if item.data == raw
                and item.approved
                and item.valid_from <= now
                and (item.valid_until is None or now < item.valid_until)
            ]
            if len(matching) == 1:
                evidence += (replace(matching[0], data="注：".encode() + raw),)
                note = {**proof, "evidence_reference": matching[0].reference}
    summary = None
    if (
        allow_extractive_summary
        and not items
        and source_sha256 == actual
        and patches
        and len(patches) == 1
        and (title := TITLE.match(original))
    ):
        (patch,) = patches
        points = summary_points(original)
        prefix = "摘要：" + "".join(quote for _, _, quote in points)
        if (
            points
            and patch["start"] == title.end()
            and patch["end"] == original.find("\n\n", title.end())
            and patch["after"] == prefix + "\n\n" + patch["before"]
            and not any(lo < b and a < hi for a, b, _ in points for lo, hi in locks)
            and not re.search(r"(?m)^[#* \t]*(?:摘要|要点|概述)[：: ]", original)
        ):
            summary = {
                "start": patch["start"],
                "end": patch["start"] + len(prefix) + 2,
                "source_spans": [[a, b] for a, b, _ in points],
            }
    # Only the independently proven insertion is removed from the prose view.
    # The original candidate has already undergone byte binding and freeze replay.
    removed = (
        (projection.start, projection.end)
        if projection
        else ((summary["start"], summary["end"]) if summary else None)
    )
    audited_prose = (
        candidate[: removed[0]] + candidate[removed[1] :] if removed else candidate
    )
    audit = compare_evidence(
        original, audited_prose, evidence=evidence, as_of=now, frozen_intact=not failure
    )
    offsets = _index(audited_prose)
    for raw in audit["findings"]:
        if audit["status"] == "PASS" and raw["verdict"] != "BLOCKED":
            continue
        span = raw.get("candidate_span")
        start, end = (offsets[v] for v in span) if span else (None, None)
        if removed and start is not None:
            begin, finish = removed
            if start >= begin:
                start += finish - begin
            if end > begin:
                end += finish - begin
        finding(
            raw["code"], "原文与授权证据比对发现差异", start, end, str(raw["verdict"])
        )
    if audit["duplicate_leads"]:
        finding("DUPLICATE_LEAD", "结论或摘要重复出现")
    if audit["protected_markup_changed"]:
        finding("TABLE_OR_CITATION_CHANGED", "表格、引用、图片或代码等受保护内容变化")
    if audit["unsupported_quantities"] or audit["explicit_numeric_conflict"]:
        finding("NUMERIC_OR_UNIT_CONFLICT", "数值、日期、单位或适用对象缺少相符证据")
    before, after = propositions(original), propositions(audited_prose)
    old = [lexical_form(s) for s in before]
    new = [lexical_form(s) for s in after]
    added = Counter(new) - Counter(old)
    diff = Counter(old) - Counter(new)
    if any(SCOPE.search(x) or NUMBER.search(x) for x in diff):
        finding(
            "SCOPED_FACT_LOST", "原有数值、适用对象、否定、时效或例外条件无法完整对齐"
        )
    if diff and added:
        old_numbers = Counter(n for x in diff for n in NUMBER.findall(x))
        new_numbers = Counter(n for x in added for n in NUMBER.findall(x))
        if old_numbers and old_numbers == new_numbers:
            finding("OWNER_OR_RELATION_CHANGED", "数值相同但归属或关系发生变化")
    if (
        old != new
        and Counter(old) == Counter(new)
        and any(SCOPE.search(s) for s in old)
    ):
        finding(
            "CROSS_PARAGRAPH_ORDER",
            "相同事实重新排序后需要复核跨段限定",
            severity="REVIEW_REQUIRED",
        )
    if any(x in added for x in old):
        finding("DUPLICATE_CLAIM", "一条原有断言被重复复制")
    if Counter(CITATION.findall(candidate)) - Counter(CITATION.findall(original)):
        finding("CITATION_UNVERIFIED", "新增来源或引文尚未核实")
    for rule, code, detail in [
        (PROMISE, "UNSUPPORTED_PROMISE", "新增保证或绝对化承诺"),
        (DUPLICATE, "KEYWORD_STUFFING", "连续重复词组"),
    ]:
        existing = Counter(m[0] for m in rule.finditer(original))
        for m in rule.finditer(candidate):
            if existing[m[0]]:
                existing[m[0]] -= 1
            else:
                finding(code, detail, m.start(), m.end())
    if audit["unbound_heading_review"]:
        finding(
            "HEADING_UNBOUND", "新增标题未在正文中完整定位", severity="REVIEW_REQUIRED"
        )
    if audit["status"] != "PASS" and not any(
        x["severity"] == audit["status"] for x in items
    ):
        finding(
            "WP13_R1_OPEN_EVIDENCE",
            "存在未解决的语义或证据差异",
            severity=audit["status"],
        )
    if queries:
        scoped_failures = query_grounding_failures(
            original,
            candidate,
            queries,
            (
                item.data.decode()
                for item in evidence
                if item.approved
                and item.valid_from <= now
                and (item.valid_until is None or now < item.valid_until)
            ),
        )
        details = {
            "UNBOUND_QUERY_ECHO": "新加入的目标问句缺少同段且有证据支持的回答",
            "QUERY_ANSWER_SCOPE_UNPROVEN": "答句未在原文或有效证据中明确回答同主体和事项的地点",
        }
        for code in scoped_failures:
            finding(code, details[code], severity="REVIEW_REQUIRED")
    nli_result = {"status": "NOT_RUN"}
    if nli and audit["unsupported_candidate_claims"]:
        hypotheses = audit["unsupported_candidate_claims"]
        predictions = [asdict(nli.infer(original, x)) for x in hypotheses]
        nli_result = {
            "status": "RUN",
            "real_model": nli.real_model,
            "version": nli.version,
            "predictions": predictions,
        }
        if any(x["label"] == "CONTRADICTION" for x in predictions):
            finding(
                "NLI_CONTRADICTION",
                "语义模型提示潜在矛盾，需要人工核对",
                severity="REVIEW_REQUIRED",
            )
    status = (
        "BLOCKED"
        if any(i["severity"] == "BLOCKED" for i in items)
        else "REVIEW_REQUIRED"
        if items
        else "PASS"
    )
    return {
        "version": VERSION,
        "status": status,
        "findings": items,
        "nli": nli_result,
        "source_sha256": actual,
        "candidate_sha256": sha256(candidate.encode()).hexdigest(),
        **({"table_projection": asdict(projection)} if projection is not None else {}),
        **({"parameter_note": note} if note is not None else {}),
        **({"extractive_summary": summary} if summary is not None else {}),
        "source_facts": _facts(original, "SOURCE"),
        "candidate_facts": _facts(candidate, "CANDIDATE"),
        "alignment": audit["alignments"],
        "rule_status": audit["status"],
        "patch_status": "NOT_PROVIDED"
        if patches is None
        else "REJECTED"
        if failure
        else "MATCH",
        "publication_eligible": False,
    }
