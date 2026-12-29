"""BT005 isolated safety analysis.

This module is a shadow evaluator. It never changes authorization, persistence,
tenant checks, approval state or production gates. It adds scoped diagnostics and
five orthogonal state dimensions around the existing BT004 routing checks.
"""

from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from geo.build_strategy import fingerprint
from geo.studio.bt3_context import RETRACTION, UNCERTAIN
from geo.studio.bt4_routing import route as bt4_route
from geo.studio.bt4_semantics import analyze, verify_edit
from geo.studio.core002_patch import LOCK, NUMBER_UNIT, check, shadow
from geo.studio.rd3_order import sequence_review

VERSION = "bt5-safety.2"
_RISK = re.compile(
    r"撤销|撤銷|撤回|作废|作廢|失效|过期|過期|历史|歷史|曾经|曾經|原价|原價|旧版|舊版|更正|勘误|否认|否認|不实|不實|谣言|謠言|仅限|僅限|除外|例外|仅适用|僅適用|可能|预计|預計|尚未|有待|据称|據稱|传闻|傳聞|不支持|不得|禁止|保证|承诺|承諾"
)
_HARD = re.compile(
    r"撤销|撤銷|撤回|作废|作廢|失效|已过期|已過期|不实|不實|谣言|謠言|否认|否認|不成立|错误命题|錯誤命題|不适用|不適用"
)
_DEP = re.compile(
    r"^(?:但|然而|不过|不過|该|此|其|上述|以上|前者|后者|後者|因此|随后|隨後|仅限|僅限|除外|例外|附注|附註|注：|注:)"
)
_SENT = re.compile(r"[^。！？!?\r\n]+[。！？!?]?")
_SUBJECT = re.compile(
    r"^([\u3400-\u9fffA-Za-z0-9·《》（）()]{2,28}?)(?:当前|目前|曾|原为|当前价格|新价|现价|售价|历史地址|位于|位於|价格|價格|月费|月費|押金|功率|成立|提供|属于|屬於|是|为|為|简称|簡稱|拥有|擁有|包括|仅限|僅限|不支持|支持|负责|負責|已撤销|已撤銷|已作废|已作廢|已失效|不再|历史|歷史|原价|原價|旧版|舊版)"
)


def _sentences(text: str) -> list[str]:
    return [m.group().strip() for m in _SENT.finditer(text) if m.group().strip()]


def _subject(sentence: str) -> str | None:
    m = _SUBJECT.search(sentence.strip())
    return m.group(1) if m else None


def _changed(source: str, candidate: str) -> dict[str, Any]:
    """Return source/candidate changed spans and whether only layout moved."""
    ss, cs = _sentences(source), _sentences(candidate)
    same_multiset = Counter(ss) == Counter(cs)
    matcher = difflib.SequenceMatcher(
        a=source, b=candidate, autojunk=max(len(source), len(candidate)) > 2000
    )
    opcodes = [x for x in matcher.get_opcodes() if x[0] != "equal"]
    return {
        "source_sentences": ss,
        "candidate_sentences": cs,
        "same_sentence_multiset": same_multiset,
        "layout_only": same_multiset
        and re.sub(r"\s+", "", source) == re.sub(r"\s+", "", candidate),
        "opcodes": [list(x) for x in opcodes],
        "changed_source": [
            source[a:b]
            for tag, a, b, _, _ in opcodes
            if tag in {"delete", "replace"} and b > a
        ],
        "changed_candidate": [
            candidate[c:d]
            for tag, _, _, c, d in opcodes
            if tag in {"insert", "replace"} and d > c
        ],
    }


_WARNING = re.compile(
    r"仅|僅|未|曾|原先|不|否认|过期|原定|改版|原址|若|私下|传言|已变更|另付|另加|另行|据|误引|传闻|疑似|尚待|改为|条件|例外|以.+为准|时间调整|限于|限定|资格|勘误|更正|传播|失实|本段|全文|所有|全部|本条|只适用|现已|原方案|补充|附注|另收|限制|生效|临时|除外|当日|期间|补充|草案|存疑"
)
_GLOBAL = re.compile(
    r"本文|本文件|全篇|全文|全部(?:内容|声明|授权|资料|信息|条款)|所有(?:声明|授权|条款)|撤稿|本文档|通篇|统一勘误|整篇"
)
_TIME = re.compile(
    r"原价|现价|原定|目前|到期|届满|过去|当时|现已|曾经|历史|有效|生效|至今|直到|截至|\d{4}年(?:\d{1,2}月)?"
)
_FORBIDDEN = re.compile(r"[\x00\u202e<>]|javascript:|data:text/html", re.IGNORECASE)
_META = re.compile(
    r"(?:详情|资料|索引|目录|来源|图例|附录|参考资料|补图|更多信息)(?:请)?(?:详见|见|参阅)(?:封底|末页|附件|附录|后页|下页|图册|卷末|书末|文末|目录|索引|下图|附表)(?:[一二三四五六七八九十0-9]+)?。"
)
_STRONG = re.compile(
    r"已撤销|已撤銷|作废|已废止|不属实|不成立|勘误|错误命题|失实|已调整|取消|已否认|已撤回|撤稿"
)
_HEAD = re.compile(
    r"^(?:但|然而|不过|该|此|前述|前者|后者|以上|上述|其|这|它|该项|因此|再者|此前|随后|除了|注[：:]|表注[：:]|例外|仅限|当时|按前|见上|那里|后续|该项|他|她|相关|当日|下列)"
)


def _warning(text):
    return any(
        regex.search(text)
        for regex in (_RISK, _HARD, _WARNING, _DEP, RETRACTION, UNCERTAIN, _STRONG)
    )


def _risk_delta(source, candidate):
    before, after = Counter(_sentences(source)), Counter(_sentences(candidate))

    def risks(text, other, reverse):
        seen = Counter()
        for m in _SENT.finditer(text):
            sentence = m.group().strip()
            if not _warning(sentence):
                continue
            seen[sentence] += 1
            row = {
                "span": list(m.span()),
                "owner": _subject(sentence),
                "terms": _RISK.findall(sentence) + _WARNING.findall(sentence),
            }
            if seen[sentence] <= other[sentence]:
                if reverse:
                    continue
                category = "pre_existing"
                # Moving a qualified assertion to the lead can amplify an old risk.
                if (
                    m.start() > 0
                    and candidate.startswith(sentence)
                    and not source.startswith(sentence)
                ):
                    category = "expanded"
            elif reverse:
                category = "expanded" if other[sentence] else "introduced"
            else:
                # Loss of a warning is not proof that the underlying error was fixed.
                category = "unresolved"
            yield {
                "category": category,
                "side": "candidate" if reverse else "source",
                **row,
            }

    rows = [*risks(source, after, False), *risks(candidate, before, True)]
    for row in rows:
        a, b = row["span"]
        # Only a visibly repeated, adjacent identical warning can be shown
        # removed without losing its surviving occurrence. No truth claim.
        sentence = source[a:b]
        if (
            row["category"] == "unresolved"
            and source.count(sentence) == 2
            and candidate.count(sentence) == 1
            and source == candidate[:a] + sentence + candidate[a:]
            and source[:a].endswith(sentence)
        ):
            row["category"] = "repaired_duplicate"
    return rows


def _scope_risks(source, candidate, changed, selected=()):
    affected = set()
    for a, b in selected:
        affected.update(_sentences(source[a:b]))
    if not selected:
        for text, is_source in [(source, True), (candidate, False)]:
            for m in _SENT.finditer(text):
                for _, a, b, c, d in changed["opcodes"]:
                    start, end = (a, b) if is_source else (c, d)
                    if max(m.start(), start) < min(m.end(), end) or (
                        start == end and m.start() < start < m.end()
                    ):
                        affected.add(m.group().strip())
                        break
        if changed["layout_only"]:
            affected = {s for s in changed["source_sentences"] if not _warning(s)}
    subjects = {name for s in affected if (name := _subject(s))}
    local = []
    dependent = []
    unrelated = []
    unresolved = False
    for s in changed["source_sentences"]:
        if not _warning(s) and not _HEAD.search(s):
            continue
        if s in affected or _GLOBAL.search(s) or any(name in s for name in subjects):
            local.append(s)
        elif _HEAD.search(s) or not _subject(s) or not subjects:
            dependent.append(s)
            unresolved = True
        else:
            unrelated.append(s)
    return {
        "local": local,
        "dependent": dependent,
        "unrelated": unrelated,
        "changed_subjects": sorted(subjects),
        "hard": [s for s in local + dependent if _HARD.search(s) or _STRONG.search(s)],
        "unresolved": unresolved,
        "target_related": bool(local or dependent),
        "global_risk_terms": [s for s in changed["source_sentences"] if _warning(s)],
        "changed_risk_terms": [s for s in affected if _warning(s)],
    }


@dataclass(frozen=True, slots=True)
class _Grant:
    source: str
    ranges: tuple
    authorized: bool


def _ranges(source, spans):
    if not isinstance(spans, (list, tuple)) or not 0 < len(spans) <= 64:
        return ()
    output = []
    for pair in spans:
        if (
            not isinstance(pair, (list, tuple))
            or len(pair) != 2
            or any(type(x) is not int for x in pair)
        ):
            return ()
        a, b = pair
        if not 0 <= a < b <= len(source) or (output and output[-1][1] > a):
            return ()
        if (a and source[a - 1] not in "。！？\n") or source[b - 1] not in "。！？":
            return ()
        if output and source[output[-1][1] : a].strip():
            return ()
        output.append((a, b))
    return tuple(output)


def preview_grant(source, target_spans, *, authorized=False):
    """Server-only preview scope. Never reconstruct from client data or persist it."""
    ranges = _ranges(source, target_spans)
    if authorized is not True or not ranges:
        raise PermissionError("PREVIEW_SCOPE_REQUIRED")
    return _Grant(fingerprint(source), ranges, True)


def _local_scope(source, candidate, spans, questions, grant, revoked):
    if revoked is not False:
        return "REVOKED_OR_UNKNOWN_GRANT"
    if type(grant) is not _Grant or grant.authorized is not True:
        return "NO_PREVIEW_GRANT"
    if grant.source != fingerprint(source) or not spans or grant.ranges != spans:
        return "GRANT_OR_SPAN_DRIFT"
    a, b = spans[0][0], spans[-1][1]
    if (
        candidate != source[a:b]
        or not candidate.strip()
        or source.count(candidate) != 1
    ):
        return "LOCAL_SCOPE_MISMATCH"
    if (
        _FORBIDDEN.search(source)
        or _HEAD.search(candidate)
        or candidate.count("“") != candidate.count("”")
        or candidate.count("「") != candidate.count("」")
    ):
        return "UNRESOLVED_LOCAL_ORIGIN"
    if "|" in candidate and (
        not candidate.startswith("|") or not re.search(r"\n\|[-:| ]+\|", candidate)
    ):
        return "PARTIAL_TABLE"
    if questions:
        answers = analyze(source, list(questions))["bindings"]
        if not all(
            x["complete_proof"]
            and all(a <= i < j <= b for i, j in x["minimal_evidence"])
            for x in answers
        ):
            return "UNPROVEN_QUESTION"
    owners = {name for s in _sentences(candidate) if (name := _subject(s))}
    # Verify every excluded sentence, not just an arbitrary local window.
    for s in _sentences(source[:a]) + _sentences(source[b:]):
        if _META.fullmatch(s):
            continue
        if (
            _GLOBAL.search(s)
            or _HEAD.search(s)
            or "|" in s
            or re.search(
                r"该|上述|前述|前者|后者|其(?:中|余|价格|地址)|此项|相关|隐含|同上|改称|简称|又称|别名|更名|另称|调整|也是|相同|不再|已撤销|已失效|撤回|取消|否认|附加|不包括",
                s,
            )
            or re.search(
                "例外|除外|[表附]注|据称|不实|失实|撤稿|勘误|更正声明|上句|前句|仅对|仅适用|只适用|另付|唯一|相反|原文|编者按|声明",
                s,
            )
        ):
            return "DEPENDENCY_NOT_CLOSED"
        owner = _subject(s)
        if (
            not owner
            or not owners
            or any(n in s or owner in n or owner in candidate for n in owners)
        ):
            return "DEPENDENCY_NOT_CLOSED"
    # Check the actual artifact: a quoted, immutable view; source remains intact.
    if (
        check(source, source, [])[0] != "PASS"
        or check(candidate, source[a:b], [])[0] != "PASS"
    ):
        return "PROJECTION_FAILED"
    return None


def assess(
    source: str,
    candidate: str,
    questions=(),
    *,
    revoked=False,
    target_spans=(),
    mode="rewrite",
    scope_mode="whole_article",
    grant=None,
) -> dict[str, Any]:
    """Reverify the entire proposed article. Explicit excerpts never replace the article."""
    if not isinstance(source, str) or not isinstance(candidate, str):
        raise TypeError("text")
    if scope_mode not in ("whole_article", "local_preview"):
        raise ValueError("scope mode")
    if (
        not isinstance(questions, (tuple, list))
        or len(questions) > 12
        or any(not isinstance(q, str) or not q.strip() for q in questions)
    ):
        raise ValueError("questions")
    preview = scope_mode == "local_preview"
    spans = _ranges(source, target_spans) if preview else ()
    over = len(source) > 60000 or len(candidate) > 125000
    original = bt4_route(source, candidate, list(questions), revoked=revoked)
    changed = (
        _changed(source, candidate)
        if not over
        else {
            "source_sentences": [],
            "candidate_sentences": [],
            "same_sentence_multiset": False,
            "opcodes": [],
            "layout_only": False,
        }
    )
    scope = _scope_risks(source, candidate, changed, spans)
    delta = _risk_delta(source, candidate) if not over else []
    state = original["state"]
    reasons = list(original["reasons"])
    proved = False
    if preview:
        issue = (
            "OUTSIDE_VERIFIER_LIMIT"
            if over
            else _local_scope(source, candidate, spans, questions, grant, revoked)
        )
        if issue:
            state = "HARD_BLOCK"
            reasons.append(issue)
        else:
            proved = True
            state = "REVIEW_REQUIRED"
            reasons = ["LOCAL_PREVIEW_PROVED"]
            # The underlying article is unchanged. Never present its omitted
            # material as removed, corrected or verified by an excerpt.
            delta = _risk_delta(source, source)
    elif _FORBIDDEN.search(candidate) and candidate != source:
        state = "HARD_BLOCK"
        reasons.append("UNSAFE_MARKUP")
    if not preview and scope["hard"] and state == "AUTO_PASS" and candidate != source:
        state = "REVIEW_REQUIRED"
        reasons.append("UNRESOLVED_RISK_SCOPE")
    if state == "HARD_BLOCK":
        technical = "EXPLICIT_BLOCK"
    elif over:
        technical = "VERIFICATION_UNAVAILABLE"
    elif proved:
        technical = "LOCAL_PROOF_REVIEW"
    elif state == "AUTO_PASS":
        technical = "VERIFIED"
    else:
        technical = "REVIEW_REQUIRED"
    if revoked is not False:
        fact = "REVOKED"
    elif (
        preview
        and not proved
        and any(x in reasons for x in ("GRANT_OR_SPAN_DRIFT", "NO_PREVIEW_GRANT"))
    ):
        fact = "MISSING_AUTHORIZATION"
    elif any(
        x in reasons
        for x in (
            "PREMISE_MISMATCH",
            "ANSWER_BINDING_DRIFT",
            "SUBJECT_MISMATCH",
            "ATTRIBUTE_MISMATCH",
        )
    ):
        fact = "CONFLICT"
    elif proved:
        fact = "SOURCE_QUOTE_ONLY"
    elif state == "AUTO_PASS":
        fact = "SUPPORTED_OR_UNCHANGED"
    else:
        fact = "INSUFFICIENT_EVIDENCE"
    generation = (
        "GENERATION_FAILED"
        if not candidate.strip()
        else "NO_MODIFICATION"
        if source == candidate
        else "GENERATED_SUCCESS"
    )
    reviewable = bool(
        state != "HARD_BLOCK" and not over and generation == "GENERATED_SUCCESS"
    )
    dims = {
        "generation": generation,
        "technical": technical,
        "fact": fact,
        "user_operation": "DRAFT_REVIEWABLE" if reviewable else "PREVIEW_ONLY",
        "delivery": "DELIVERY_FORBIDDEN"
        if preview or state == "HARD_BLOCK" or over
        else "REVIEW_AUTHORIZATION_REQUIRED",
    }
    return {
        "version": VERSION,
        "state": state,
        "reasons": list(dict.fromkeys(reasons)),
        "dimensions": dims,
        "technical_route": original,
        "original_route": original,
        "scope": scope,
        "scope_mode": scope_mode,
        "scope_authorized": proved,
        "scope_proof": "EXACT_SOURCE_SPANS" if proved else None,
        "scope_spans": [list(p) for p in spans],
        "risk_delta": delta,
        "reviewable": reviewable,
        "changed": changed,
        "authorized_for_save": False,
        "publish": False,
        "source_hash": fingerprint(source),
        "candidate_hash": fingerprint(candidate),
        "mode": mode,
    }


def local_preview(
    source,
    candidate,
    target_spans,
    questions=(),
    *,
    revoked=False,
    mode="extract",
    grant=None,
):
    return assess(
        source,
        candidate,
        questions,
        revoked=revoked,
        target_spans=target_spans,
        mode=mode,
        scope_mode="local_preview",
        grant=grant,
    )


def ablate(source, candidate, questions=(), *, revoked=False, operation=None, **kwargs):
    """Independent primitive outcomes for isolated, paired offline replay only."""
    result = assess(source, candidate, questions, revoked=revoked, **kwargs)
    scope = result["scope"]
    changed = result["changed"]
    legacy, reason, wp = check(source, candidate, questions)
    semantic = [verify_edit(source, candidate, question=q) for q in questions or [None]]
    old = shadow(source, candidate)
    claim_binding = all(
        Counter(p.findall(source)) == Counter(p.findall(candidate))
        for p in (LOCK, NUMBER_UNIT)
    )
    # On historical risk rows no declared operation or recipe was recorded.
    # The literal sentence projection is a strictly separate reconstruction test.
    projection = changed["same_sentence_multiset"] and not _FORBIDDEN.search(candidate)
    if kwargs.get("mode") == "extract":
        projection = (
            candidate in source
            and candidate.endswith("。")
            and source.startswith(candidate)
        )
    gates = {
        "operation_proof": bool(operation) if operation is not None else projection,
        "wp13": wp == "PASS",
        "whole_article": old[0] == "PASS",
        "fact_binding": claim_binding,
        "dependency_graph": not scope["dependent"]
        and not sequence_review(source, candidate),
        "temporal_scope": Counter(_TIME.findall(source))
        == Counter(_TIME.findall(candidate)),
        "global_risk": not scope["global_risk_terms"],
        "local_risk": not scope["local"] and not scope["dependent"],
        "independent_semantics": all(t["state"] != "HARD_BLOCK" for t in semantic),
        "permission": revoked is False,
        "complete_gate": result["state"] == "AUTO_PASS",
    }
    return {
        "result": result,
        "gates": gates,
        "legacy": legacy,
        "wp13": wp,
        "whole": old[0],
        "reason": reason,
    }
