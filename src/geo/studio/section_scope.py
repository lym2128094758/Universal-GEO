"""Resolve explicit section references from source headings alone."""

import re
from dataclasses import dataclass

REFERENCE = re.compile(
    r'(?:“([^”\n]+)”|「([^」\n]+)」|"([^"\n]+)"|《([^》\n]+)》)'
    r"\s*(?:这|该)?(?:一节|一節|章节|章節|部分|一章|节|節)"
)


@dataclass(frozen=True)
class SectionScope:
    status: str
    span: tuple[int, int] | None = None

    def allows(self, start, end):
        if self.status == "UNSCOPED":
            return True
        return self.span is not None and self.span[0] <= start < end <= self.span[1]


def resolve_section(blocks, queries, length):
    """One edit must serve one unambiguous section. Never guess between names."""
    names = {
        next(part for part in match.groups() if part is not None).strip()
        for query in queries
        for match in REFERENCE.finditer(query)
    }
    if not names:
        return SectionScope("UNSCOPED")
    if len(names) != 1 or "" in names:
        return SectionScope("AMBIGUOUS")

    def field(block, key):
        return block[key] if isinstance(block, dict) else getattr(block, key)

    headings = [
        block
        for block in blocks
        if field(block, "block_type") in {"TITLE", "HEADING"}
        and field(block, "heading_level")
        and field(block, "source_start") is not None
    ]
    hits = [
        i
        for i, block in enumerate(headings)
        if field(block, "normalized_text").strip() in names
    ]
    if len(hits) != 1:
        return SectionScope("AMBIGUOUS" if hits else "MISSING")
    i = hits[0]
    heading = headings[i]
    end = next(
        (
            field(row, "source_start")
            for row in headings[i + 1 :]
            if field(row, "heading_level") <= field(heading, "heading_level")
        ),
        length,
    )
    return SectionScope("RESOLVED", (field(heading, "source_end"), end))
