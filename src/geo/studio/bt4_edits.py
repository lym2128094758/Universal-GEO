"""Evidence-bound drafts. Only independently qualified rows may enter planning."""

import re
from collections import Counter
from itertools import pairwise

from geo.build_strategy import fingerprint

from .bt3_registry import NUMBER, topic
from .bt4_proof import (
    ALIAS,
    CITE,
    CLAIM,
    CONTEXT,
    LEAD_CITE,
    MODES,
    STEPS,
    VALUE,
    answer_span,
    current_graph,
    provenance,
    sentence_spans,
    trusted_graph,
    verify_edit,
)

VERSION = "BT004-edits.2"


def _relevance(s, qs):
    """A locator, never an answer proof."""
    return sum(len(set(pairwise(q)) & set(pairwise(s))) for q in qs)


def _proposals(source, qs, g):
    rs = sentence_spans(source)
    parts = [source[a:b] for a, b in rs]
    # Independent anchor sentences only. Lexical overlap may locate a draft, not qualify it.
    focus = []
    for i, s in enumerate(parts):
        if CONTEXT.search(s) or not s.endswith("。"):
            continue
        score = _relevance(s, qs)
        explicit = bool(
            re.fullmatch(
                r"[一-鿿A-Za-z0-9]{1,16}(?:记录由档案室保管|(?:甲组|乙组)周[一二三四五六日]值班)。",
                s,
            )
        )
        if explicit or (
            score and (topic(s) or CLAIM.fullmatch(s) or VALUE.fullmatch(s))
        ):
            focus.append((score, i))
    for _, i in sorted((x for x in focus if x[1] > 0), reverse=True)[:3]:
        a, b = rs[i]
        yield "move", source[a:b] + "\n\n" + source[:a] + source[b:], [rs[i]], []
    scored = {i: k for k, i in focus if k}
    for i in sorted(
        (i for i in scored if i > 0 and i + 1 in scored),
        key=lambda i: -(scored[i] + scored[i + 1]),
    )[:2]:
        a, b = rs[i][0], rs[i + 1][1]
        if not source[rs[i][1] : rs[i + 1][0]].strip():
            yield (
                "extract",
                source[a:b] + "\n\n" + source[:a] + source[b:],
                rs[i : i + 2],
                [],
            )
    answers = {}
    for binding in g["bindings"]:
        r = answer_span(source, binding, g)
        if r and r not in answers and binding["question"] in qs:
            answers[r] = binding["question"]
            a, b = r
            yield (
                "direct_answer",
                source[:a]
                + "\n\n问："
                + answers[r]
                + "\n答："
                + source[a:b]
                + "\n\n"
                + source[b:],
                [r],
                [answers[r]],
            )
    if len(answers) >= 2 and source[: min(answers)[0]].strip():
        ranges = sorted(answers)[:4]
        tail = source
        for a, b in reversed(ranges):
            tail = tail[:a] + tail[b:]
        front = "\n\n".join(
            f"问：{answers[r]}\n答：{source[slice(*r)]}" for r in ranges
        )
        yield "qa_block", front + "\n\n" + tail, ranges, [answers[r] for r in ranges]
    for i, (x, y) in enumerate(pairwise(parts)):
        a, b = rs[i]
        c, d = rs[i + 1]
        gap = source[b:c]
        if gap.strip():
            continue
        pair = rs[i : i + 2]
        f = CLAIM.fullmatch(x)
        h = CLAIM.fullmatch(y)
        if f and h and f[1] == h[1] and f[2] != h[2] and not CONTEXT.search(x + y):
            yield (
                "compress",
                source[:a] + x[:-1] + "，" + h[2] + h[3] + "。" + source[d:],
                pair,
                [],
            )
        v = VALUE.fullmatch(x)
        if v and re.fullmatch(re.escape(v[1]) + r"仅限[^，。；]{2,24}。", y):
            yield (
                "condition_bind",
                source[:a] + x[:-1] + "，" + y[len(v[1]) :] + source[d:],
                pair,
                [],
            )
        if f and re.fullmatch(re.escape(f[1]) + r"不适用于[^，。；]{2,24}。", y):
            yield (
                "exception_scope",
                source[:a] + x[:-1] + "，但" + y[len(f[1]) :] + source[d:],
                pair,
                [],
            )
        alias = ALIAS.fullmatch(x)
        if (
            alias
            and alias[1] != alias[2]
            and y.startswith(alias[2])
            and not y.startswith(alias[1])
            and re.match(
                r"位于|位於|在|的|是|为|為|成立|提供|负责|負責|设|設|開|开|有|于|於",
                y[len(alias[2]) :],
            )
        ):
            yield (
                "entity_disambiguate",
                source[:c] + alias[1] + y[len(alias[2]) :] + source[d:],
                pair,
                [],
            )
        if (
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
            and not re.search("和|与|及|、|與|或|馆|館|公司|院|校|站|所", f[3])
            and not re.search("和|与|及|、|與|或", f[1])
        ):
            suffix = "公司" if f[1].endswith("公司") else f[1][-1]
            if y.startswith(("该" + suffix, "該" + suffix)):
                yield (
                    "self_contained",
                    source[:c] + f[1] + y[1 + len(suffix) :] + source[d:],
                    pair,
                    [],
                )
    nums = [NUMBER.fullmatch(x) for x in parts]
    if (
        len(nums) >= 2
        and all(nums)
        and "".join(parts) == source.replace("\n", "")
        and len({(m[1], m[3], m[5]) for m in nums}) == 1
        and len({m[2] for m in nums}) == len(nums)
    ):
        lines = ["|主体|工况|指标|数值|单位|", "|---|---|---|---|---|"]
        yield (
            "table",
            "\n".join(lines + ["|" + "|".join(m.groups()) + "|" for m in nums]),
            rs,
            [],
        )
    for (a, b), x in zip(rs, parts, strict=True):
        if m := STEPS.fullmatch(x):
            steps = "\n".join(
                f"{idx}. {act}。" for idx, act in enumerate(m.groups()[1:], 1)
            )
            yield "list", source[:a] + m[1] + "：\n" + steps + source[b:], [(a, b)], []
        if m := LEAD_CITE.fullmatch(x):
            yield (
                "source_bind",
                source[:a] + m[3] + "（" + m[1] + m[2] + "）。" + source[b:],
                [(a, b)],
                [],
            )
        if m := CITE.fullmatch(x):
            yield (
                "source_bind",
                source[:a] + "据" + m[2] + "，" + m[1] + "。" + source[b:],
                [(a, b)],
                [],
            )


def generate(source, questions=(), analysis=None, *, frozen=()):
    if not isinstance(source, str) or not source.strip():
        raise ValueError("SOURCE_REQUIRED")
    qs = list(dict.fromkeys(questions))
    base = {"version": VERSION, "authorized_for_save": False, "publish": False}
    rows = [
        dict(
            base,
            id="NO_OP",
            mechanism="noop",
            text=source,
            spans=[],
            questions=qs,
            evidence=[],
            state="AUTO_PASS",
            reasons=[],
            eligible=True,
            restored=None,
            proof={"state": "UNCHANGED", "source_hash": fingerprint(source)},
        )
    ]
    if frozen:
        return rows
    if analysis is not None and not trusted_graph(source, analysis):
        rows[0]["reasons"].append("STALE_OR_REVOKED_GRAPH")
        return rows
    g = current_graph(source, qs)
    if not trusted_graph(source, g):
        rows[0]["reasons"].append("SOURCE_GRANT_OR_VERSION")
        return rows
    if analysis is not None and analysis.get("bindings") != g["bindings"]:
        rows[0]["reasons"].append("BINDING_DRIFT")
        return rows
    seen = {re.sub(r"\s+", "", source)}
    serial = Counter()
    for mode, t, rs, q in _proposals(source, qs, g):
        key = re.sub(r"\s+", "", t)
        if key in seen:
            continue
        seen.add(key)
        ev = provenance(source, rs)
        result = verify_edit(source, t, mode=mode, spans=rs, questions=q, evidence=ev)
        serial[mode] += 1
        rows.append(
            dict(
                base,
                id=f"BT004-{MODES.index(mode) + 1:02d}-{mode.upper()}-{serial[mode]}",
                mechanism=mode,
                text=t,
                spans=list(map(list, rs)),
                questions=q,
                evidence=ev,
                state=result["state"],
                reasons=result["reasons"],
                eligible=result["state"] == "AUTO_PASS",
                restored=result["restored"],
                proof=result,
            )
        )
    return rows
