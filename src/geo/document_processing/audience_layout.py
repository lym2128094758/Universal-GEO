"""Versioned source-only audience display transform for one unambiguous paragraph."""

import re

POLICY = "source-audience-layout-r3-v1"
STRATEGY = "STR_CORE_0014"
OPERATION = "ISO_AUDIENCE_LAYOUT_001"
OPERATION_VERSION = "1.0.0"
INSTRUCTION = "在已绑定的适用对象段落内按原文分号分段，保留全部字节与顺序。"
MARKER = re.compile(
    r"(?:适合|适配|适用|面向)[^：:；;。\r\n]{0,20}[二两三四五六七八九十][类种](?:人群|人员|成员|用户|对象|受众)[：:]"
)
COUNTS = dict(zip("二两三四五六七八九十", (2, 2, 3, 4, 5, 6, 7, 8, 9, 10), strict=True))
LIST_OR_RULE = re.compile(r"^\s*(?:[-+]\s|\d+[.)]\s|(?:-{3,}|={3,})\s*$)")
CONTROLS = re.compile(r"[`<>\[\]#|*_\\\t\x00-\x1f]")


def structure_audience(body: str) -> dict | None:
    if len(body) > 4096 or CONTROLS.search(body):
        return None
    matches = list(MARKER.finditer(body))
    if len(matches) != 1:
        return None
    marker = matches[0]
    count = next((COUNTS[c] for c in reversed(marker[0]) if c in COUNTS), 0)
    # Limit the transform to a terminal explicitly enumerated sentence; no unrelated
    # following prose may be pulled into the final audience item.
    listed = body[marker.end() :]
    if not listed.endswith(("。", ".", "！", "!")) or re.search(
        r"[。！？]", listed[:-1]
    ):
        return None
    pieces = re.split(r"[；;]", listed)
    if len(pieces) != count or any(
        len(p.strip("。.!！ ")) < 2 or LIST_OR_RULE.match(p) for p in pieces
    ):
        return None
    points = [marker.end() + m.end() for m in re.finditer(r"[；;]", listed)]
    points.insert(0, marker.end())
    out = body
    for i in reversed(points):
        out = out[:i] + "\n\n" + out[i:]
    return {
        "display": out,
        "offsets": [p + 2 * i for i, p in enumerate(points)],
        "source_byte_offsets": [len(body[:p].encode()) for p in points],
        "inserted_chars": 2 * len(points),
    }
