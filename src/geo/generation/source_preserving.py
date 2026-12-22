"""Shadow-only OP_11A for a single unambiguous ATX heading skip."""

import itertools
import re
from dataclasses import asdict
from uuid import NAMESPACE_URL, uuid5

from geo.document_processing.ir import DocumentIR, parse_document
from geo.generation.diff import markdown_diff
from geo.generation.generation_models import EditProposal
from geo.generation.patch_engine import PatchBook, fail, sha

ATX = re.compile(r"^( {0,3})(#{1,6})([ \t]+[^\r\n]+)(\r?\n)?$")


def preview_heading(raw: bytes, ir: DocumentIR, blocks: list[dict], max_changes: int):
    if ir.input_format != "markdown" or sha(raw) != ir.content_sha256:
        raise fail("ERR_GENERATION_SOURCE_STALE", "Verified Markdown is required.")
    headings = [b for b in ir.blocks if b.heading_level is not None]
    skips = [
        (parent, target)
        for parent, target in itertools.pairwise(headings)
        if target.heading_level > parent.heading_level + 1
    ]
    # Changing a non-leaf heading may silently change downstream scope.
    if len(skips) != 1 or skips[0][1] != headings[-1]:
        raise fail(
            "ERR_PREVIEW_TARGET_AMBIGUOUS",
            "A unique final skipped heading is required.",
        )
    parent, target = skips[0]
    key = str(target.block_id)
    row = next((item for item in blocks if item["block_id"] == key), None)
    if (
        not row
        or row["access"] != "EDITABLE"
        or row["byte_start"] is None
        or any(
            item["access"] == "FROZEN"
            and item["byte_end"] is not None
            and item["byte_end"] > row["byte_start"]
            for item in blocks
        )
    ):
        raise fail(
            "ERR_GENERATION_TARGET_PROTECTED", "Heading or descendant is protected."
        )
    run = uuid5(
        NAMESPACE_URL, f"wp12b4:{ir.tenant_id}:{ir.article_version_id}:{sha(raw)}"
    )
    slot = {
        "step_order": 1,
        "target_block_ids": [key],
        "kind": "replace",
        "operation_id": "OP_11A",
        "operation_version": "1.0.0",
        "strategy_id": "STR_CORE_0011",
    }
    archive = {
        "blocks": blocks,
        "source_content_sha256": sha(raw),
        "plan": {"plan_id": str(run)},
        "slots": [slot],
    }
    book = PatchBook(raw, ir, archive, run)
    before = book.current(key)
    match = ATX.fullmatch(before.decode())
    if match is None or len(match[2]) != target.heading_level:
        raise fail("ERR_PREVIEW_TARGET_AMBIGUOUS", "Heading byte syntax is ambiguous.")
    level = parent.heading_level + 1
    if len(match[2]) - level > max_changes:
        raise fail("ERR_PREVIEW_BUDGET", "Heading repair exceeds the edit budget.")
    replacement = match[1] + "#" * level + match[3] + (match[4] or "")
    patch = asdict(
        book.stage(
            EditProposal(block_id=key, action="replace", new_text=replacement),
            slot,
            "wp12b4-heading-shadow",
            "1.0.0",
            [],
            sha(before),
        )
    )
    after = book.finish()
    reparsed = parse_document(
        after,
        ir.input_format,
        version_id=ir.article_version_id,
        tenant_id=ir.tenant_id,
        source_uri=ir.source_uri,
        parser_version=ir.parser_version,
    )
    actual = [
        (b.heading_level, b.normalized_text)
        for b in reparsed.blocks
        if b.heading_level is not None
    ]
    expected = [(b.heading_level, b.normalized_text) for b in headings[:-1]] + [
        (level, target.normalized_text)
    ]
    if actual != expected:
        raise fail("ERR_PREVIEW_STRUCTURE", "Heading verification failed.")
    return {
        "candidate": after.decode(),
        "patch": patch,
        "diff": markdown_diff([patch]),
        "verification": "SHADOW_STRUCTURE_ONLY",
        "publication_eligible": False,
    }
