"""Independently prove byte-preserving layout changes to a complete audience list."""

import re

# Only plain text split points are admitted. Markup or embedded line breaks require review.
LIST = re.compile(
    r"(?:适合|适配|适用|面向)[^：:；;。\r\n]{0,20}([二两三四五六七八九十])[类种](?:人群|人员|成员|用户|对象|受众)[：:]"
)
COUNT = {
    symbol: n
    for n, symbols in enumerate(
        ("二两", "三", "四", "五", "六", "七", "八", "九", "十"), 2
    )
    for symbol in symbols
}
UNSAFE = re.compile(r"[\r\n\t`<>\[\]#|*_\\]|(?:^|[；;])\s*(?:[-+]|[0-9]+[.)])\s")


def proven_layout(original: bytes, candidate: bytes) -> bool:
    """Require exact whole-document equality after inserting only the enumerated breaks."""
    text = original.decode()
    if any(mark in text for mark in ("```", "~~~", "<!--", "<pre")):
        return False
    paragraphs = text.split("\n\n")
    changed = 0
    for i, paragraph in enumerate(paragraphs):
        markers = tuple(LIST.finditer(paragraph))
        if len(markers) != 1 or UNSAFE.search(paragraph):
            continue
        marker = markers[0]
        body = paragraph[marker.end() :]
        members = re.split(r"[；;]", body)
        if (
            not body.endswith("。")
            or "。" in body[:-1]
            or len(members) != COUNT[marker[1]]
            or any(len(x.strip("。 ")) < 2 for x in members)
            or any(re.match(r"[-+]|[0-9]+[.)]", x.lstrip()) for x in members)
        ):
            continue
        replacement = (
            paragraph[: marker.end()] + "\n\n" + re.sub(r"([；;])", r"\1\n\n", body)
        )
        altered = paragraphs[:i] + [replacement] + paragraphs[i + 1 :]
        if "\n\n".join(altered).encode() == candidate:
            changed += 1
    return changed == 1
