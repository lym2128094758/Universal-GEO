"""Verify a table that exactly restates one existing group of numeric claims."""

import re
from dataclasses import dataclass

from geo.build_strategy.parameter_matrix import conditioned_headings, parse_matrix

_HEADER = "\n\n| 对象 | 参数与条件 |\n|---|---|\n"
_ROW = re.compile(r"\| ([一-鿿A-Za-z0-9-]{2,32}) \| ([^|\r\n]+) \|")
_FIELD = re.compile(
    r"(?:在(?P<condition>[一-鿿A-Za-z0-9 -]{2,48}?)下)?"
    r"(?P<metric>[一-鿿]{4,40})为[+-]?[0-9]+(?:\.[0-9]+)?(?P<unit>[一-鿿A-Za-z%]{1,8})。"
)


@dataclass(frozen=True)
class TableProjection:
    start: int
    end: int
    source_spans: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class MatrixProjection(TableProjection):
    dimensions: tuple[int, int]
    unspecified_count: int


def independently_project_matrix(original, patch, authorized_quotes):
    """Independently compare the candidate's cells to authorized source coordinates."""
    start, end = patch["start"], patch["end"]
    paragraph = original[start:end]
    prefix = paragraph + "\n\n"
    if (
        not patch["after"].startswith(prefix)
        or (start and not original[:start].endswith("\n\n"))
        or (end < len(original) and not original[end:].startswith("\n\n"))
        or original.startswith("---\n")
        or re.search(r"(?m)^[ \t]*(?:\x60{3}|~{3}|<)", original)
        or not any(
            quote.endswith("参数对比：" + paragraph)
            and quote.split("参数对比：", 1)[0].isalnum()
            for quote in authorized_quotes
        )
    ):
        return None
    matrix = parse_matrix(paragraph)
    if matrix is None:
        return None
    addition = patch["after"][len(prefix) :]
    if addition in original:
        return None
    rows = []
    for line in addition.split("\n"):
        if not line.startswith("| ") or not line.endswith(" |"):
            return None
        rows.append(tuple(line[2:-2].split(" | ")))
    if (
        len(rows) != len(matrix.owners) + 2
        or rows[0] != ("对象", *matrix.headings)
        or rows[1] != ("---",) * len(rows[0])
    ):
        return None
    for row, owner, observed in zip(rows[2:], matrix.owners, matrix.cells, strict=True):
        if row != (owner, *(value or "—" for value in observed)):
            return None
    return MatrixProjection(
        end,
        end + len(addition) + 2,
        tuple((start + a, start + b) for a, b in matrix.claims),
        (len(matrix.owners), len(matrix.headings)),
        matrix.unspecified_count,
    )


def independently_project(original, candidate, authorized_quotes):
    """Require a single appended table, exact source order and like-for-like rows."""
    extra = len(candidate) - len(original)
    if (
        extra <= len(_HEADER)
        or original.startswith("---\n")
        or re.search(r"(?m)^[ \t]*(?:`{3}|~{3}|<)", original)
    ):
        return None
    allowed = set(authorized_quotes)
    for occurrence in re.finditer(re.escape(_HEADER), candidate):
        start = occurrence.start()
        end = start + extra
        if (
            candidate[:start] + candidate[end:] != original
            or candidate[occurrence.start() : end] in original
        ):
            continue
        if end < len(candidate) and not candidate.startswith("\n\n", end):
            continue
        lines = candidate[occurrence.end() : end].split("\n")
        if not 2 <= len(lines) <= 6:
            continue
        rows = []
        for line in lines:
            match = _ROW.fullmatch(line)
            if not match or not (field := _FIELD.fullmatch(match[2])):
                break
            owner, value = match.groups()
            rows.append(
                (
                    owner,
                    owner + value,
                    field["condition"],
                    field["metric"],
                    field["unit"],
                )
            )
        if (
            len(rows) != len(lines)
            or len({row[0] for row in rows}) != len(rows)
            or len({row[2:] for row in rows}) != 1
            or any(row[1] not in allowed for row in rows)
        ):
            continue
        left = original.rfind("\n\n", 0, start)
        left = left + 2 if left >= 0 else 0
        if original[left:start] != "".join(row[1] for row in rows):
            continue
        spans = []
        for _, claim, *_ in rows:
            right = left + len(claim)
            spans.append((left, right))
            left = right
        return TableProjection(start, end, tuple(spans))
    return None


_NOTE = re.compile(
    r"\n\n注：(?P<claim>[一-鿿A-Za-z0-9 -]{4,80}为"
    r"[+-]?[0-9]+(?:\.[0-9]+)?[一-鿿A-Za-z%]{1,8}，"
    r"(?:仅限|适用于)[一-鿿A-Za-z0-9 -]{2,48}，来源：[一-鿿A-Za-z0-9 -]{2,40}。)"
)


def independently_match_note(original, patch, binding):
    """Identify one canonical table row for a complete neighboring note."""
    start, end = patch["start"], patch["end"]
    table = original[start:end]
    if (
        not patch["after"].startswith(table)
        or (start and not original[:start].endswith("\n\n"))
        or (end < len(original) and not original[end:].startswith("\n\n"))
        or re.search(r"(?m)^[ \t]*(?:\x60{3}|~{3}|<)", original)
    ):
        return None
    addition = patch["after"][len(table) :]
    note = _NOTE.fullmatch(addition)
    if (
        note is None
        or addition.strip() in original
        or re.match(r"\n\n[ \t]*(?:表注|注)[：:]", original[end:])
    ):
        return None
    lines = table.splitlines(keepends=True)
    if len(lines) < 3:
        return None

    def parse(line):
        raw = line.removesuffix("\n")
        if not raw.startswith("|") or not raw.endswith("|") or "\r" in raw:
            return ()
        return tuple(part.strip() for part in raw[1:-1].split("|"))

    header, delimiter = map(parse, lines[:2])
    if not 2 <= len(header) <= 5 or header[0] not in ("对象", "场地"):
        return None
    if len(delimiter) != len(header) or any(
        not re.fullmatch(r":?-{3,}:?", field) for field in delimiter
    ):
        return None
    expected_owner, metric = binding
    projected = len(header) == 2 and header[1] == "参数与条件"
    matrix = len(header) > 2
    column = 1
    bounds = None
    if matrix:
        fields = conditioned_headings(header[1:])
        matching = [
            (i, condition)
            for i, (field, condition) in enumerate(fields, 1)
            if field == metric
        ]
        if header[0] != "对象" or len(matching) != 1:
            return None
        [(column, bounds)] = matching
    elif not projected and header[1] != metric:
        return None
    claim = note["claim"]
    subjects = set()
    matches = []
    offset = start + len(lines[0]) + len(lines[1])
    for line in lines[2:]:
        row = parse(line)
        if len(row) != len(header) or not all(row):
            return None
        owner, reading = row[0], row[column]
        if owner in subjects:
            return None
        subjects.add(owner)
        if owner == expected_owner:
            if projected:
                field = re.fullmatch(
                    r"在([一-鿿A-Za-z0-9 -]{2,48}?)下"
                    + re.escape(metric)
                    + r"为([+-]?[0-9]+(?:\.[0-9]+)?[一-鿿A-Za-z%]{1,8})。",
                    reading,
                )
                matched = field and any(
                    claim.startswith(
                        f"{owner}{metric}为{field[2]}，{prefix}{field[1]}，"
                    )
                    for prefix in ("仅限", "适用于")
                )
            elif matrix:
                matched = re.fullmatch(
                    r"[+-]?[0-9]+(?:\.[0-9]+)?[一-鿿A-Za-z%]{1,8}", reading
                ) and any(
                    claim.startswith(f"{owner}{metric}为{reading}，{prefix}{bounds}，")
                    for prefix in ("仅限", "适用于")
                )
            else:
                matched = claim.startswith(f"{owner}{metric}为{reading}，")
            if matched:
                matches.append([offset, offset + len(line.rstrip("\n"))])
        offset += len(line)
    if len(matches) != 1:
        return None
    return {
        "original_row": matches[0],
        "candidate_note": [end + 2, end + len(addition)],
        "authorized_claim": claim,
        **({"table_column": column + 1, "metric": metric} if matrix else {}),
    }
