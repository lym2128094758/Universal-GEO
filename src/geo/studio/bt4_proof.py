"""BT004 per-operation reconstruction, independent article gates and inverse journal."""

import itertools
import re
from collections import Counter

from geo.build_strategy import fingerprint

from .bt2_assembly import _fixes
from .bt3_context import RETRACTION, UNCERTAIN, attribution_risk
from .bt3_registry import INVALID, NUMBER
from .bt3_transform import proof as previous_proof
from .core002_patch import check, patch, replay, statements
from .engine_v3_guard import spans as sentence_spans
from .rd3_order import sequence_review

OWNER = r"[一-鿿A-Za-z]{2,20}?"
CLAIM = re.compile(
    rf"({OWNER})(位于|位於|成立于|成立於|提供|設於|设于|属于|屬於|包括|包含|开放|開放|设有|設有|建于|建於|是|為|为|有|屬|分析|主要|位在|可分為|分布於|起源於|形成於)([^；。：]{{1,125}})。"
)
VALUE = re.compile(
    rf"({OWNER})(?:的)?(月费|押金|价格|功率|容量|票价|时长)为(\d+(?:\.\d+)?)(元|千瓦|升|小时|W)。"
)
ALIAS = re.compile(
    rf"({OWNER})[，、（]?(?:简称|簡稱|别名|又称|又稱|別名)[为為]?([一-鿿A-Za-z]{{2,12}})(?:）|，[^。]*)?。"
)
STEPS = re.compile(
    r"([^：。；]{2,24}(?:步骤|流程|顺序))：(?:先|首先)([^；。]+)；(?:再|然后)([^；。]+)；最后([^；。]+)。"
)
LEAD_CITE = re.compile(r"(根據|根据|据|據)([^。；，]{2,28})，([^。；]{4,130})。")
CITE = re.compile(r"([^。；（）]{4,100})（来源：(《[^。；（）《》]{2,30}》)）。")
UNSAFE = re.compile(
    r"撤销|撤銷|否认|否認|不实|不實|过时|不再|有误|有誤|更正|勘误|谣言|失实|失實|取消|不成立|并非|並非|辟谣|为假|为虚构|捏造"
)
CONTEXT = re.compile(
    r"^(?:这|這|此|该|該|其|前者|后者|而|但|另|他|她|它|仅|僅|因此|然而|此外|随后|隨後|同时|同時|若|如果|据|據|根据|根據|上文|下文)|之后|此前|除外|例外|仅|僅|另收|截至|需满足|须|不得|不适用|限制|条件|適用|适用|不含|附加|若|仍|可能|在此期间|已于|已於|生效|有效期|改为|改為"
)
QA = {"direct_answer", "qa_block"}
OPEN = {
    "self_contained",
    "entity_disambiguate",
    "compress",
    "source_bind",
    "exception_scope",
    "condition_bind",
}
MODES = (
    "move",
    "extract",
    "compress",
    "direct_answer",
    "qa_block",
    "condition_bind",
    "entity_disambiguate",
    "self_contained",
    "exception_scope",
    "table",
    "list",
    "source_bind",
)


def provenance(source, rs):
    return [
        {
            "span": [a, b],
            "source_hash": fingerprint(source[a:b]),
            "document_version": fingerprint(source),
            "text": source[a:b],
        }
        for a, b in rs
    ]


def current_graph(source, questions):
    if not questions:
        return {
            "document_version": fingerprint(source),
            "facts": [],
            "bindings": [],
            "authorized_spans": [list(x) for x in sentence_spans(source)],
        }
    from .bt4_semantics import analyze

    return analyze(source, list(questions))


def trusted_graph(source, graph):
    if (
        not isinstance(graph, dict)
        or graph.get("document_version") != fingerprint(source)
        or graph.get("sealed")
        or graph.get("frozen")
    ):
        return False
    try:
        grants = {tuple(x) for x in graph["authorized_spans"]}
        if not set(sentence_spans(source)) <= grants:
            return False
        for f in graph["facts"]:
            a, b = f["source_span"]
            if (
                not 0 <= a < b <= len(source)
                or f["document_version"] != fingerprint(source)
                or f["source_hash"] != fingerprint(source[a:b])
                or f["authorization_status"] != "AUTHORIZED_SOURCE"
                or f["revision_status"] in {"withdrawn_or_revised", "revoked"}
            ):
                return False
        return True
    except (KeyError, ValueError, TypeError):
        return False


def answer_span(source, binding, graph):
    """Only single, closed, literal answers. Multi-span proof awaits composition."""
    if not binding.get("complete_proof") or binding.get("status") != "FULLY_SUPPORTED":
        return None
    ev = binding.get("minimal_evidence") or []
    if len(ev) != 1 or len(binding.get("spans", [])) != 1:
        return None
    r = tuple(ev[0])
    if r != tuple(binding["spans"][0]) or r not in sentence_spans(source):
        return None
    raw = source[slice(*r)]
    q = binding["question"]
    if (
        not re.fullmatch(r"[^。！？?\n<>|{}\x60]{2,140}[？?]", q)
        or q in source
        or source.count(raw) != 1
    ):
        return None
    facts = [
        f
        for f in graph["facts"]
        if tuple(f["source_span"]) == r
        and f["authorization_status"] == "AUTHORIZED_SOURCE"
        and f["source_hash"] == fingerprint(raw)
        and all(tuple(z) == r for z in f.get("supports", ()))
    ]
    if not facts:
        return None
    loc = re.fullmatch(
        rf"({OWNER})(位于|位於|地处|地處)([一-鿿]{{2,28}})(?:，[^；。]{{2,95}})?。", raw
    )
    definition = re.fullmatch(rf"({OWNER})(是|指|是指)([^；。]{{2,95}})。", raw)
    amount = VALUE.fullmatch(raw)
    if loc:
        ok = any(
            f["subject"] == loc[1] and f["predicate"] == "location" for f in facts
        ) and re.fullmatch(
            re.escape(loc[1])
            + r"(?:位于|位於|在|地处|地處)(?:哪里|哪裡|何处|何處|何地)[？?]",
            q,
        )
    elif definition:
        term = re.escape(definition[1])
        ok = any(
            f["subject"] == definition[1] and f["predicate"] == "definition"
            for f in facts
        ) and re.fullmatch(
            rf"(?:{term}(?:的|之)?(?:定义|定義)(?:是什么|是什麼)?|什么是{term}|什麼是{term}|{term}是指什么)[？?]",
            q,
        )
    elif amount:
        ok = re.fullmatch(
            re.escape(amount[1])
            + r"的?"
            + amount[2]
            + r"(?:是|为)?多少(?:钱|元)?[？?]",
            q,
        )
    else:
        return None
    if (
        not ok
        or CONTEXT.search(raw)
        or re.search(
            r"不|未|无|曾|旧址|原址|传言|说法|现址|注意|除非|后来|尚待|只限|有待|只适用",
            raw,
        )
    ):
        return None
    return r


def _assert(ok, reason):
    if not ok:
        raise ValueError(reason)


def _validate(source, t, mode, rs, qs):
    chunks = [source[a:b] for a, b in rs]
    a, b = rs[0][0], rs[-1][1]
    x = chunks[0]
    if mode in QA:
        g = current_graph(source, qs)
        _assert(trusted_graph(source, g), "AUTHORIZATION")
        _assert(
            len(qs) == len(set(qs)) == len(rs)
            and all(
                answer_span(source, br, g) == r and br["question"] == q
                for br, r, q in zip(g["bindings"], rs, qs, strict=True)
            ),
            "UNPROVEN_USER_QUESTION",
        )
        if mode == "direct_answer":
            _assert(len(rs) == 1, "ANSWER_SCOPE")
            expected = (
                source[:a] + "\n\n问：" + qs[0] + "\n答：" + x + "\n\n" + source[b:]
            )
            _assert(t == expected, "ANSWER_OR_CONTEXT_DRIFT")
            if "\n\n问：" not in source:
                previous_proof(source, t, "INDEX", rs, qs)
        else:
            _assert(len(rs) >= 2 and source[:a].strip(), "NO_INDEPENDENT_BLOCK")
            prefix = "\n\n".join(
                "问：" + q + "\n答：" + s for q, s in zip(qs, chunks, strict=True)
            )
            residue = source
            for left, right in reversed(rs):
                residue = residue[:left] + residue[right:]
            _assert(t == prefix + "\n\n" + residue, "QA_BLOCK_DRIFT")
        return {"bound_questions": list(qs), "answers": chunks}
    _assert(not qs, "UNDECLARED_QUESTION")
    if mode in {"move", "extract"}:
        _assert(
            source[:a].strip() and len(rs) == (1 if mode == "move" else 2), "MOVE_SCOPE"
        )
        _assert(
            t == source[a:b] + "\n\n" + source[:a] + source[b:]
            and Counter(statements(source)) == Counter(statements(t)),
            "MOVE_DRIFT",
        )
        if mode == "move":
            previous_proof(source, t, "MOVE", rs)
        return {"source_order": [list(r) for r in rs], "target": [0, b - a]}
    if mode == "table":
        previous_proof(source, t, "TABLE", rs)
        cells = [NUMBER.fullmatch(s).groups() for s in chunks]
        _assert(
            len(cells) >= 2
            and len({(c[0], c[2], c[4]) for c in cells}) == 1
            and len({c[1] for c in cells}) == len(cells),
            "TABLE_SCOPE",
        )
        return {"cells": cells}
    _assert(t.startswith(source[:a]) and t.endswith(source[b:]), "OUTSIDE_EDIT")
    new = t[a : len(t) - (len(source) - b)]
    if mode == "list":
        m = STEPS.fullmatch(x)
        _assert(
            len(rs) == 1
            and m
            and new.split("\n")
            == [
                m[1] + "：",
                *(str(i) + ". " + v + "。" for i, v in enumerate(m.groups()[1:], 1)),
            ],
            "STEP_OR_ORDER",
        )
        return {"inherits": m[1], "steps": list(m.groups()[1:])}
    if mode == "source_bind":
        m = CITE.fullmatch(x)
        if m:
            _assert(
                len(rs) == 1 and new == "据" + m[2] + "，" + m[1] + "。", "SOURCE_DRIFT"
            )
            return {"attribution": m[2], "claim": m[1]}
        m = LEAD_CITE.fullmatch(x)
        _assert(
            len(rs) == 1 and m and new == m[3] + "（" + m[1] + m[2] + "）。",
            "SOURCE_DRIFT",
        )
        return {"attribution": m[2], "claim": m[3]}
    _assert(len(rs) == 2, "PAIR_REQUIRED")
    y = chunks[1]
    gap = source[rs[0][1] : rs[1][0]]
    f = CLAIM.fullmatch(x)
    if mode == "compress":
        other = CLAIM.fullmatch(y)
        _assert(
            f
            and other
            and f[1] == other[1]
            and f[2] != other[2]
            and new == x[:-1] + "，" + y[len(f[1]) :],
            "SHARED_SUBJECT",
        )
    elif mode in {"condition_bind", "exception_scope"}:
        f = VALUE.fullmatch(x) if mode == "condition_bind" else f
        _assert(f and y.startswith(f[1]), "CONDITION_SUBJECT")
        tail = y[len(f[1]) :]
        if mode == "condition_bind":
            _assert(
                re.fullmatch(r"仅限[^，。；]{2,24}。", tail)
                and new == x[:-1] + "，" + tail,
                "CONDITION_DRIFT",
            )
        else:
            _assert(
                re.fullmatch(r"不适用于[^，。；]{2,24}。", tail)
                and new == x[:-1] + "，但" + tail,
                "EXCEPTION_DRIFT",
            )
    elif mode == "entity_disambiguate":
        f = ALIAS.fullmatch(x)
        _assert(
            f
            and y.startswith(f[2])
            and f[1] != f[2]
            and new == x + gap + f[1] + y[len(f[2]) :],
            "ALIAS_DRIFT",
        )
    elif mode == "self_contained":
        _assert(
            f
            and f[1].endswith(
                (
                    "馆",
                    "館",
                    "院",
                    "校",
                    "站",
                    "所",
                    "公司",
                    "國",
                    "国",
                    "市",
                    "省",
                    "河",
                    "島",
                    "岛",
                    "區",
                    "区",
                )
            )
            and not re.search("和|与|及|、|與|或", f[1] + f[3]),
            "AMBIGUOUS_ANTECEDENT",
        )
        suffix = "公司" if f[1].endswith("公司") else f[1][-1]
        ref = ("该" + suffix, "該" + suffix)
        _assert(
            y.startswith(ref) and new == x + gap + f[1] + y[len(ref[0]) :],
            "REFERENT_DRIFT",
        )
    else:
        raise ValueError("UNKNOWN_OPERATION")
    return {"subject": f[1], "before": chunks, "after": new}


def verify_edit(
    source,
    candidate,
    *,
    question=None,
    questions=(),
    mode="rewrite",
    spans=(),
    evidence=None,
):
    qs = list(questions) or ([question] if question else [])
    result = {
        "state": "HARD_BLOCK",
        "mode": mode,
        "reasons": [],
        "restored": False,
        "operation_proved": False,
        "authorized_for_save": False,
        "publish": False,
    }
    hard = []
    review = []
    try:
        _assert(
            isinstance(source, str)
            and isinstance(candidate, str)
            and source.strip()
            and candidate.strip(),
            "EMPTY",
        )
        _assert(source != candidate, "IDENTITY")
        _assert(
            not re.search(r"[\x00<>\u202e\x60]|javascript:", candidate, re.IGNORECASE),
            "INJECTION",
        )
        rs = list(map(tuple, spans))
        _assert(
            rs
            and rs == sorted(set(rs))
            and all(r in sentence_spans(source) for r in rs),
            "INVALID_SPANS",
        )
        _assert(all(source.count(source[a:b]) == 1 for a, b in rs), "AMBIGUOUS_ORIGIN")
        if mode != "qa_block":
            _assert(
                all(
                    not source[b:c].strip() for (_, b), (c, _) in itertools.pairwise(rs)
                ),
                "EVIDENCE_GAP",
            )
        _assert(
            evidence is None or list(evidence) == provenance(source, rs),
            "EVIDENCE_DRIFT",
        )
        result.update(
            source_hash=fingerprint(source),
            candidate_hash=fingerprint(candidate),
            evidence=provenance(source, rs),
        )
        a, b, delta = _fixes(source, candidate)
        kind = (
            "MOVE_EXACT_SPAN"
            if mode in {"move", "extract"}
            else ("QUESTION_ANSWER" if mode in QA else "EXTRACTIVE_SUMMARY")
        )
        event = patch(source, a, b, delta, kind, "BT004 " + mode)
        after = replay(source, event)
        result.update(
            journal=event,
            restored=after == candidate and replay(after, event, undo=True) == source,
        )
        _assert(result["restored"], "INVERSE_RESTORE_FAILED")
        gate, why, wp = check(source, candidate, qs)
        result.update(gate=gate, gate_reason=why, wp13=wp)
        if gate == "BLOCK" or wp == "BLOCKED":
            hard.append("ARTICLE_BLOCK:" + why)
        elif gate != "PASS" or wp != "PASS":
            review.append("ARTICLE_REVIEW:" + why)
        if RETRACTION.search(source) or UNSAFE.search(source):
            hard.append("RETRACTED_OR_DISPUTED")
        if (
            UNCERTAIN.search(source)
            or INVALID.search(source)
            or attribution_risk(source, {"substantive": True, "ranges": rs})
        ):
            review.append("SCOPE_OR_ATTRIBUTION")
        if sequence_review(source, candidate):
            review.append("SEQUENCE_RISK")
        if mode in QA | {"move", "extract"} and any(
            CONTEXT.search(s) for s in statements(source)
        ):
            review.append("DEPENDENCY")
        if mode in QA and re.search(
            r"不|未|无|曾|旧址|原址|传言|说法|现址|注意|除非|后来|尚待|只限|有待|只适用",
            source,
        ):
            review.append("UNRESOLVED_POLARITY")
        result["operation"] = _validate(source, candidate, mode, rs, qs)
        result["operation_proved"] = True
        if mode in OPEN:
            review.append("SEMANTIC_REVIEW")
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        UnicodeError,
        AttributeError,
    ) as exc:
        hard.append(str(exc) or "PROOF_ERROR")
    result.update(
        state="HARD_BLOCK" if hard else "REVIEW_REQUIRED" if review else "AUTO_PASS",
        reasons=hard + review,
    )
    return result
