"""Reconstruct allowed edits independently, down to the source and target spans."""

import itertools
import re
from collections import Counter

from geo.build_strategy import fingerprint
from geo.studio.bt3_registry import NUMBER
from geo.studio.core002_patch import LOCK, facts, statements
from geo.studio.engine_v3_guard import spans
from geo.studio.rd3_order import sequence_review

GRADES = dict.fromkeys(
    ["MOVE", "COPY", "EXTRACT", "REORDER", "SPLIT", "MERGE", "LIST", "LABEL", "INDEX"],
    "A",
)
GRADES.update(dict.fromkeys(["TABLE", "BIND", "COMPRESS", "COMPOSE"], "B"))
GRADES["PARAPHRASE"] = "C"
PAIR = re.compile(r"\n\n问：([^\n？?]{1,180}[？?])\n答：")
ALIASES = {
    "不少于": "至少",
    "不低于": "至少",
    "不超过": "至多",
    "仅限于": "仅限",
    "不允许": "禁止",
}


def edge_keys(text):
    return Counter(
        (
            f["text"],
            f["subject"],
            str(f["source"]),
            tuple(f["conditions"]),
            tuple(f["negation"]),
            tuple(LOCK.findall(f["text"])),
        )
        for f in facts(text)
    )


def table_rows(text, ranges):
    rows = []
    for a, b in ranges:
        m = NUMBER.fullmatch(text[a:b])
        if not m:
            raise ValueError("TABLE_CELL_UNBOUND")
        rows.append(tuple(m.groups()))
    return rows


def proof(source, candidate, op, ranges, questions=()):
    if op not in GRADES:
        raise ValueError("UNKNOWN_TRANSFORM")
    rs = list(map(tuple, ranges))
    legal = set(spans(source))
    if not rs or rs != sorted(set(rs)) or any(r not in legal for r in rs):
        raise ValueError("NON_SENTENCE_RANGE")
    original = [source[a:b] for a, b in rs]
    if any(source.count(item) != 1 for item in original):
        raise ValueError("AMBIGUOUS_ORIGIN")
    if any(
        x in candidate and x not in source
        for x in ("\x00", "<", ">", chr(96), "\u202e")
    ):
        raise ValueError("INJECTION")
    if op == "PARAPHRASE":
        return {"grade": "C", "state": "REVIEW_REQUIRED", "reason": "OPEN_SEMANTICS"}
    if op in ("INDEX", "BIND", "COMPOSE") or (op == "EXTRACT" and questions):
        starts = [s.start() for s in PAIR.finditer(candidate)]
        if not starts or len(starts) != len(questions) or PAIR.search(source):
            raise ValueError("QUESTION_COUNT")
        if op == "EXTRACT":
            if any(source[b:c].strip() for (_, b), (c, _) in itertools.pairwise(rs)):
                raise ValueError("SUMMARY_GAP")
            rr = [(rs[0][0], rs[-1][1])]
        else:
            rr = rs
        cursor = offset = 0
        for (a, b), q, at in zip(rr, questions, starts, strict=True):
            marker = PAIR.match(candidate, at)
            if marker[1] != q or candidate[cursor:at] != source[offset:a]:
                raise ValueError("QUESTION_SCOPE")
            end = marker.end() + b - a
            if (
                candidate[marker.end() : end] != source[a:b]
                or candidate[end : end + 2] != "\n\n"
            ):
                raise ValueError("ANSWER_OR_QUALIFIER")
            cursor = end + 2
            offset = b
        if candidate[cursor:] != source[offset:]:
            raise ValueError("UNAUTHORIZED_TAIL")
        recovered = PAIR.sub("", candidate).replace("\n", "")
        if recovered != source.replace("\n", ""):
            raise ValueError("CONTENT_DRIFT")
    elif op in ("SPLIT", "MERGE"):
        if source.replace("\n", "") != candidate.replace("\n", "") or statements(
            source
        ) != statements(candidate):
            raise ValueError("SENTENCE_SPLIT")
        if (candidate.count("\n") - source.count("\n")) * (
            1 if op == "SPLIT" else -1
        ) <= 0:
            raise ValueError("DIRECTION")
    elif op in ("MOVE", "REORDER"):
        if Counter(statements(source)) != Counter(statements(candidate)) or edge_keys(
            source
        ) != edge_keys(candidate):
            raise ValueError("RELATION_DRIFT")
        if sequence_review(source, candidate) or re.search(
            r"^(其|该|此|因此|然而|其次|前者|他|它|她)|除外|例外|之后|此前|前述|但是|若|仅|须|指出|根据",
            source,
            re.MULTILINE,
        ):
            raise ValueError("CROSS_SCOPE")
        if op == "MOVE":
            ((a, b),) = rs
            if candidate != source[a:b] + "\n\n" + source[:a] + source[b:]:
                raise ValueError("MOVE_TARGET")
        elif candidate != "\n\n".join(reversed(original)) or source != "\n\n".join(
            original
        ):
            raise ValueError("REORDER_SCOPE")
    elif op == "TABLE":
        data = table_rows(source, rs)
        rows = candidate.splitlines()
        if source.replace("\n", "") != "".join(original) or rows[:2] != [
            "|主体|工况|指标|数值|单位|",
            "|---|---|---|---|---|",
        ]:
            raise ValueError("TABLE_HEADER_OR_CONTEXT")
        if rows[2:] != ["|" + "|".join(row) + "|" for row in data]:
            raise ValueError("TABLE_CELL_MISMATCH")
    elif op == "COMPRESS":
        ((a, b),) = rs
        matches = list(re.finditer("|".join(ALIASES), source[a:b]))
        if len(matches) != 1:
            raise ValueError("OPEN_COMPRESSION")
        m = matches[0]
        if candidate != source[: a + m.start()] + ALIASES[m[0]] + source[a + m.end() :]:
            raise ValueError("CONDITION_DRIFT")
    else:
        front = {
            "COPY": "".join(original),
            "EXTRACT": "".join(original),
            "LIST": "\n".join("- " + s for s in original),
            "LABEL": "要点：",
        }[op]
        if candidate != front + "\n\n" + source:
            raise ValueError("DISPLAY_DRIFT")
    targets = []
    for s in original:
        pos = candidate.find(s)
        if pos >= 0:
            targets.append((pos, pos + len(s)))
    return {
        "grade": GRADES[op],
        "state": "EXACT_REPLAY",
        "transform": op,
        "ranges": rs,
        "targets": targets,
        "source_version": fingerprint(source),
        "candidate_version": fingerprint(candidate),
        "duplicate": op in ("COPY", "LIST", "EXTRACT") and not questions,
        "sentence_multiset": Counter(statements(source))
        == Counter(statements(candidate)),
    }
