"""Parse a bounded parameter matrix from complete, ordered source clauses."""

import re
from dataclasses import dataclass

PUBLIC_COMPARISON_SPEC = "public_comparison_spec"

_CLAUSE = re.compile(
    r"(?P<owner>[一-鿿A-Za-z0-9-]{2,24}?)在"
    r"(?P<condition>[一-鿿A-Za-z0-9 -]{2,32}?)下"
    r"(?P<metric>[一-鿿]{2,22}?)(?:"
    r"为(?P<amount>[+-]?[0-9]{1,12}(?:\.[0-9]{1,6})?)(?P<unit>[一-鿿A-Za-z%]{1,8})"
    r"|(?P<declared>未提供|不适用))。"
)


_HEADING = re.compile(r"([一-鿿]{2,22})（([一-鿿A-Za-z0-9 -]{2,32})）")


_UNITS = frozenset(
    [
        "元",
        "万元",
        "人",
        "人次",
        "个",
        "台",
        "次",
        "课时",
        "小时",
        "分钟",
        "天",
        "年",
        "千克",
        "克",
        "千瓦",
        "瓦",
        "伏",
        "公里",
        "米",
        "兆字节",
        "GB",
        "MB",
        "Gbps",
        "Mbps",
        "%",
        "MPG",
    ]
)


@dataclass(frozen=True)
class ParameterMatrix:
    owners: tuple[str, ...]
    headings: tuple[str, ...]
    cells: tuple[tuple[str, ...], ...]
    claims: tuple[tuple[int, int], ...]
    unspecified_count: int


def matches_comparison_source(fact, paragraph):
    """Match a complete projection grant without changing exclusive-fact semantics."""
    if fact.get("kind") == PUBLIC_COMPARISON_SPEC:
        if fact.get("exclusive") or not fact.get("source_version"):
            return False
    elif fact.get("kind") != "tier_AB_unique_fact" or fact.get("exclusive") is not True:
        return False
    subject = fact.get("subject", "")
    return (
        bool(subject and subject.isalnum())
        and not fact.get("fragment")
        and fact.get("value") == fact.get("quote") == subject + "参数对比：" + paragraph
    )


def parse_matrix(paragraph):
    """Keep absent coordinates blank and reject incomparable or conflicting fields."""
    if not 12 <= len(paragraph) <= 2000:
        return None
    owners = {}
    metrics = {}
    observed = {}
    spans = []
    cursor = 0
    for row in _CLAUSE.finditer(paragraph):
        if row.start() != cursor or len(spans) == 24:
            return None
        owner, metric, condition = row["owner"], row["metric"], row["condition"]
        key = owner, metric
        if key in observed:
            return None
        owners.setdefault(owner, len(owners))
        bounds = metrics.setdefault(metric, (condition, set()))
        if bounds[0] != condition:
            return None
        if row["unit"]:
            if row["unit"] not in _UNITS:
                return None
            bounds[1].add(row["unit"])
        if len(bounds[1]) > 1:
            return None
        observed[key] = row["declared"] or row["amount"] + row["unit"]
        spans.append(row.span())
        cursor = row.end()
    if (
        cursor != len(paragraph)
        or not 2 <= len(owners) <= 6
        or not 2 <= len(metrics) <= 4
        or any(not unit for _, unit in metrics.values())
    ):
        return None
    return ParameterMatrix(
        tuple(owners),
        tuple(f"{metric}（{condition}）" for metric, (condition, _) in metrics.items()),
        tuple(
            tuple(observed.get((owner, metric), "") for metric in metrics)
            for owner in owners
        ),
        tuple(spans),
        len(owners) * len(metrics) - len(observed),
    )


def conditioned_headings(headings):
    """Read canonical matrix headings, in column order, with no duplicate metrics."""
    fields = tuple(_HEADING.fullmatch(heading) for heading in headings)
    if not 2 <= len(fields) <= 4 or any(field is None for field in fields):
        return ()
    result = tuple(field.groups() for field in fields)
    return result if len({metric for metric, _ in result}) == len(fields) else ()


def render_matrix(matrix):
    """Render only attested readings and place a dash in unstated coordinates."""
    rows = [
        ("对象", *matrix.headings),
        ("---",) * (len(matrix.headings) + 1),
        *[
            (owner, *(value or "—" for value in cells))
            for owner, cells in zip(matrix.owners, matrix.cells, strict=True)
        ],
    ]
    return "\n".join("| " + " | ".join(row) + " |" for row in rows)
