"""Lossless source coordinates for Studio document and sentence evidence."""

import re
from hashlib import sha256

LINE_END = re.compile(r"\r\n|\n|\r")
SENTENCE_END = re.compile(r"[。！？；]+|\.(?=\s|$)|\r\n|[\r\n]")
CONTENT_KINDS = {
    "TITLE",
    "HEADING",
    "PARAGRAPH",
    "LIST_ITEM",
    "QUOTE",
    "FAQ",
    "CAPTION",
    "IMAGE_CAPTION",
}


def structure(text, ir):
    """Retain all physical gaps, including CRLF, after splitting source units."""
    byte_offsets = [0]
    for char in text:
        byte_offsets.append(byte_offsets[-1] + len(char.encode("utf-8")))
    if ir.content_sha256 != sha256(text.encode()).hexdigest():
        raise ValueError("structure cannot bind a different source version")
    blocks, sentences, projections = [], [], []
    for row in ir.blocks:
        key = str(row.block_id)
        start, end = row.source_start, row.source_end
        source_bound = (
            start is not None and end is not None and 0 <= start <= end <= len(text)
        )
        blocks.append(
            {
                "id": key,
                "parent": str(row.parent_block_id) if row.parent_block_id else None,
                "kind": row.block_type,
                "heading_level": row.heading_level,
                "codepoints": [start, end] if source_bound else None,
                "bytes": [byte_offsets[start], byte_offsets[end]]
                if source_bound
                else None,
                "position_status": row.position_status,
            }
        )
        if not source_bound:
            continue
        if (
            row.source_byte_start != byte_offsets[start]
            or row.source_byte_end != byte_offsets[end]
        ):
            raise ValueError("IR coordinates disagree with raw Unicode bytes")
        projections.append((start, end))
        if row.block_type not in CONTENT_KINDS:
            continue
        fragment = text[start:end]
        boundary = 0
        for match in SENTENCE_END.finditer(fragment):
            stop = match.end()
            if fragment[boundary:stop].strip():
                sentences.append((key, start + boundary, start + stop))
            boundary = stop
        if fragment[boundary:].strip():
            sentences.append((key, start + boundary, end))
    gaps = []
    cursor = 0
    for a, b in sorted(projections):
        if cursor < a:
            gaps.append([cursor, a])
        cursor = max(cursor, b)
    if cursor < len(text):
        gaps.append([cursor, len(text)])
    return {
        "version": "studio-source-layout-v1",
        "article_id": str(ir.article_version_id),
        "source_sha256": ir.content_sha256,
        "format": ir.input_format,
        "line_count": 1 + sum(1 for _ in LINE_END.finditer(text)),
        "blocks": blocks,
        "sentences": [
            {
                "id": f"{key}/{a}:{b}",
                "block_id": key,
                "codepoints": [a, b],
                "bytes": [byte_offsets[a], byte_offsets[b]],
            }
            for key, a, b in sentences
        ],
        "unclaimed_codepoints": gaps,
        "parser_warnings": list(ir.warnings),
    }
