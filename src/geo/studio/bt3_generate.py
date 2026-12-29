"""Deterministic, evidence-locked authoring programs; the model has no grant."""

import re
from itertools import pairwise

from geo.build_strategy import fingerprint
from geo.studio.bt2_binding import relation
from geo.studio.bt2_components import BY_ID
from geo.studio.bt3_registry import ALIAS, NUMBER, PATTERNS, QUESTIONS, reading, topic
from geo.studio.bt3_transform import ALIASES
from geo.studio.engine_v3_lab import grams


def catalog(source, visible, grants):
    rows = []

    def add(code, mode, rr, qs, operation="BIND"):
        recipe = BY_ID[code]
        identifier = f"{code}-V{len(rows) + 1}-{rr[0][0]}"
        rows.append(
            {
                "id": identifier,
                "component": code,
                "mode": mode,
                "template": operation,
                "label": recipe.label,
                "parent": recipe.parent,
                "atom": recipe.atom,
                "ranges": list(rr),
                "questions": list(qs),
                "source_version": fingerprint(source),
                "evidence": [f"{a}:{b}" for a, b in rr],
                "instruction": "原位保留完整证据、时效和归属，逐处比对原文。",
                "generation": "B" if operation == "COMPRESS" or qs else "A",
            }
        )

    features = [grams(q) for q in visible]

    def salience(r):
        terms = grams(source[slice(*r)])
        return (-sum(len(terms & f) for f in features), r[0])

    ordered = sorted(grants, key=salience)
    direct = []
    for q in visible:
        supported = [
            r for r in ordered if relation(source, *r, q)["status"] == "SUPPORTED"
        ]
        if len(supported) == 1:
            add("C01", "qa", supported, [q])
            direct.append((supported[0], q))
    if len({r for r, q in direct}) >= 2:
        pair = sorted(direct[:2])
        add("C05", "joint", [r for r, q in pair], [q for r, q in pair], "COMPOSE")
    entries = {}
    for r in ordered:
        quote = source[slice(*r)]
        reading_q = reading(quote)
        if (
            reading_q
            and (salience(r)[0] < 0 or r[0] == 0)
            and (
                r[0] == 0
                or source.count(topic(quote)[0]) >= 2
                or any(topic(quote)[0] in q for q in visible)
            )
            and reading_q not in entries.values()
        ):
            entries[r] = reading_q
    for r, q in list(entries.items())[:4]:
        code = "C12" if ALIAS.search(topic(source[slice(*r)])[1]) else "C04"
        add(code, "derived", [r], [q])
    if len(entries) > 1:
        rr = sorted(list(entries)[:3])
        add("C06", "index", rr, [entries[r] for r in rr], "INDEX")
    for first, second in pairwise(grants):
        if first not in entries or second not in entries:
            continue
        if source[first[1] : second[0]].strip() or second[1] - first[0] > 420:
            continue
        subjects = dict.fromkeys(topic(source[slice(*r)])[0] for r in (first, second))
        q = "原文怎样概括" + "、".join(f"「{s}」" for s in subjects) + "？"
        add("C03", "summary", [first, second], [q], "EXTRACT")
        break
    for code, pattern in PATTERNS.items():
        found = next(
            (r for r in ordered if re.search(pattern, source[slice(*r)])), None
        )
        if found:
            add(code, "source_bound", [found], [QUESTIONS[code]])
    if len(grants) > 1:
        r = next(r for r in ordered if r[0] > 0)
        add("C02", "lead", [r], [], "MOVE")
        if all(NUMBER.fullmatch(source[a:b]) for a, b in grants):
            add("C09", "table", grants, [], "TABLE")
    compress = next(
        (r for r in ordered if any(k in source[slice(*r)] for k in ALIASES)), None
    )
    if compress:
        add("C10", "compression", [compress], [], "COMPRESS")
    return rows


def render(source, edit):
    if edit["source_version"] != fingerprint(source):
        raise ValueError("STALE_SOURCE")
    ranges = edit["ranges"]
    op = edit["template"]
    a, b = ranges[0]
    if op == "MOVE":
        return source[a:b] + "\n\n" + source[:a] + source[b:]
    if op == "TABLE":
        lines = ["|主体|工况|指标|数值|单位|", "|---|---|---|---|---|"]
        for lo, hi in ranges:
            match = NUMBER.fullmatch(source[lo:hi])
            if not match:
                raise ValueError("CELL_MISMATCH")
            lines.append("|" + "|".join(match.groups()) + "|")
        return "\n".join(lines)
    if op == "COMPRESS":
        text = re.sub("|".join(ALIASES), lambda m: ALIASES[m[0]], source[a:b], count=1)
        return source[:a] + text + source[b:]
    if op == "EXTRACT":
        ranges = [(a, ranges[-1][1])]
    result = source
    for (start, end), question in reversed(
        list(zip(ranges, edit["questions"], strict=True))
    ):
        result = (
            result[:start]
            + f"\n\n问：{question}\n答："
            + source[start:end]
            + "\n\n"
            + result[end:]
        )
    return result
