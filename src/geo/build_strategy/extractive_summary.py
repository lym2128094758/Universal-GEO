"""Closed source format for a first extractive summary of scoped numeric specs."""

import re

TITLE = re.compile(
    r"^# (?P<owner>[一-鿿A-Za-z0-9-]{2,30})(?:使用指南|办理指南|操作指南)\n\n"
)
CONTEXT_RISK = re.compile(
    r"改为|更正|冲突|废止|撤销|免责声明|例外|除外|以下情况|前述|须经|"
    r"另有|另行|不适用|不得|截至|失效|试行|新旧|仅供参考|(?:^|\n)[ \t]*(?:<|[~]{3}|[\x60]{3})"
)


def summary_points(source):
    """Return unique full paragraphs of explicit, same-owner conditional readings."""
    title = TITLE.match(source)
    if not title or CONTEXT_RISK.search(source):
        return ()
    owner = title["owner"]
    pattern = re.compile(
        re.escape(owner) + r"在[一-鿿A-Za-z0-9 -]{2,30}下(?P<metric>[一-鿿]{2,20})为"
        r"[+-]?[0-9]{1,10}(?:\.[0-9]{1,4})?(?:个|人|课时|小时|分钟|台|千瓦|伏|GB|MB)。"
    )
    points = []
    seen_metrics = set()
    start = title.end()
    for paragraph in source[start:].split("\n\n"):
        if (match := pattern.fullmatch(paragraph)) and source.count(paragraph) == 1:
            metric = match["metric"]
            if metric in seen_metrics:
                return ()
            seen_metrics.add(metric)
            points.append((start, start + len(paragraph), paragraph))
        start += len(paragraph) + 2
    if not 2 <= len(points) <= 4:
        return ()
    remainder = source
    for a, b, _ in reversed(points):
        remainder = remainder[:a] + remainder[b:]
    if any(metric in remainder for metric in seen_metrics):
        return ()
    return tuple(points)
