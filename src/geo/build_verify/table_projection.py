"""Verify a table that exactly restates one existing group of numeric claims."""

import re
from dataclasses import dataclass

_HEADER = "\n\n| 对象 | 参数与条件 |\n|---|---|\n"
_ROW = re.compile(r"\| ([一-鿿A-Za-z0-9-]{2,32}) \| ([^|\r\n]+) \|")
_FIELD = re.compile(
    r"(?P<metric>[一-鿿]{4,40})为[+-]?[0-9]+(?:\.[0-9]+)?(?P<unit>[一-鿿A-Za-z%]{1,8})。"
)


@dataclass(frozen=True)
class TableProjection:
    start: int
    end: int
    source_spans: tuple[tuple[int, int], ...]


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
            rows.append((owner, owner + value, field["metric"], field["unit"]))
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
        for _, claim, _, _ in rows:
            right = left + len(claim)
            spans.append((left, right))
            left = right
        return TableProjection(start, end, tuple(spans))
    return None
