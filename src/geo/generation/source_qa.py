"""Create a local diagnostic FAQ candidate from one complete, explicit location paragraph."""

import re

from geo.build_strategy import fingerprint
from geo.build_strategy.engine import PROTECTED
from geo.build_verify import verify
from geo.generation.local_layout_candidates import DEPENDENT, SENSITIVE
from geo.studio.article import parse_snapshot

LOCATION_QUERY = re.compile(
    r"(?P<owner>[一-鿿A-Za-z0-9-]{2,32})(?:在哪里|在哪儿|在哪)[？?]"
)
LOCATION_RELATION = re.compile(r"位于|地点为|办公地点|地址|迁至|设在")
RESTRICTED = re.compile(
    r"原址|旧址|临时|暂时|计划|拟于|预计|撤销|迁至|迁往|不在|仅供|须经|失效|试行"
)


def local_location_qa(text, fmt, query, *, frozen=()):
    """Report a bound review candidate with an independent verdict and no save authority."""
    if fmt not in {"text", "markdown"}:
        return {"status": "UNSUPPORTED_FORMAT"}
    question = LOCATION_QUERY.fullmatch(query)
    if not question:
        return {"status": "NOT_EXPLICIT_LOCATION_QUERY"}
    if query in text or PROTECTED.search(text):
        return {"status": "QUESTION_ALREADY_PRESENT_OR_PROTECTED"}
    owner = question["owner"]
    exact = re.compile(re.escape(owner) + r"(?:位于|的地点为)[一-鿿A-Za-z0-9-]{2,32}。")
    ir = parse_snapshot(text, fmt)
    paragraphs = []
    for block in ir.blocks:
        if block.block_type != "PARAGRAPH" or block.source_start is None:
            continue
        a, b = block.source_start, block.source_end
        paragraph = text[a:b]
        paragraphs.append((a, b, paragraph, str(block.block_id)))
    named = [row for row in paragraphs if owner in row[2]]
    matches = [r for r in named if exact.fullmatch(r[2])]
    if len(matches) != 1 or text.count(matches[0][2]) != 1:
        return {"status": "NO_UNIQUE_STANDALONE_SOURCE_ANSWER"}
    a, b, answer, block = matches[0]
    index = paragraphs.index(matches[0])
    adjacent = [r[2] for r in paragraphs[max(index - 1, 0) : index + 2] if r[0] != a]
    if (
        SENSITIVE.search(answer)
        or DEPENDENT.match(answer)
        or any(
            RESTRICTED.search(paragraph) or SENSITIVE.search(paragraph)
            for _, _, paragraph, _ in named
        )
        or any(
            DEPENDENT.match(paragraph) or RESTRICTED.search(paragraph)
            for paragraph in adjacent
        )
        or any(a < hi and lo < b for lo, hi in frozen)
    ):
        return {"status": "CONTEXT_RESTRICTION_OR_FROZEN"}
    if any(exact.search(paragraph) for start, _, paragraph, _ in named if start != a):
        return {"status": "COMPETING_LOCATION_STATEMENT"}
    newline = "\r\n" if "\r\n" in text else "\n"
    replacement = f"问：{query}{newline}答：{answer}"
    candidate = text[:a] + replacement + text[b:]
    patch = {"start": a, "end": b, "before": answer, "after": replacement}
    base = verify(
        text,
        candidate,
        source_sha256=fingerprint(text),
        frozen=frozen,
        patches=[patch],
        queries=[query],
    )
    return {
        "status": base["status"],
        "source_block_id": block,
        "candidate": candidate,
        "patch": patch,
        "findings": [item["code"] for item in base["findings"]],
        "independent_wp13": base,
        "production_write": False,
    }
