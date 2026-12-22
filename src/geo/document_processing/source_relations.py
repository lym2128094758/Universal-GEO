"""Bound observations and a reversible display view; no authority or write APIs."""

import re
from collections import defaultdict
from itertools import pairwise
from typing import Protocol

from geo.document_processing.ir import DocumentIR
from geo.document_processing.source_understanding import understand
from geo.generation.patch_engine import sha

NUMBER = re.compile(r"(\d+(?:\.\d+)?|[一二两三四五六七八九十]+)(\s*\D+)")
COUNT_WORD = re.compile(
    r"([一二两三四五六七八九十]{1,3})(个阶段|阶段|级|轮|次数|次)(?![一二三四五六七八九十])"
)
RELATIVE = re.compile(r"(?P<event>[\u3400-\u9fff]{2,8}?)(?P<side>前|后)?$")
ORDINAL = re.compile(r"[一二三四五六七八九十]是\s*$")
SCOPE_BREAK = re.compile(r"[；;。！？]")
ATTRIBUTION_MARKER = re.compile(r"(?:介绍|提到|解释|表示|解读|指出|据介绍|发布会)")
PRONOUN = re.compile(r"(?:其|该|上述|它)(?=数|人|项|服务|成员|产品|结果)")
NEGATION = re.compile(r"不得|不含|并非|不适用|不提供")


class SemanticRelationPort(Protocol):
    def propose(self, source: bytes, ir: DocumentIR) -> dict:
        """Provide hypotheses only. This port cannot attest or approve a fact."""
        ...


def _inside(token: dict, span: dict) -> bool:
    return (
        token["block_id"] == span["block_id"]
        and span["byte_start"]
        <= token["byte_start"]
        < token["byte_end"]
        <= span["byte_end"]
    )


def analyze_relations(raw: bytes, ir: DocumentIR) -> dict:
    observed = understand(raw, ir)
    by_id = {str(b.block_id): b for b in ir.blocks}
    tokens = defaultdict(lambda: defaultdict(list))
    for field in (
        "quantities",
        "time",
        "conditions",
        "sample_scopes",
        "attributions",
        "entities",
    ):
        for span in observed[field]:
            tokens[span["block_id"]][field].append(span)
    groups = []
    for row in observed["enumerations"]:
        if row["form"] != "CONTIGUOUS_ORDINAL":
            continue
        block_id = row["context"]["block_id"]
        items = []
        for item in row["items"]:
            evidence = item["explanation"]
            quantities = []
            matches = list(tokens[block_id]["quantities"])
            for hit in COUNT_WORD.finditer(evidence["text"]):
                start = evidence["byte_start"] + len(
                    evidence["text"][: hit.start()].encode()
                )
                matches.append(
                    {
                        "block_id": block_id,
                        "text": hit[0],
                        "byte_start": start,
                        "byte_end": start + len(hit[0].encode()),
                    }
                )
            for token in sorted(matches, key=lambda row: row["byte_start"]):
                if not _inside(token, evidence):
                    continue
                match = NUMBER.fullmatch(token["text"])
                time = next(
                    (
                        t
                        for t in tokens[block_id]["time"]
                        if _inside(t, evidence) and _inside(token, t)
                    ),
                    None,
                )
                reference = None
                if time is not None:
                    prefix = raw[time["byte_start"] : token["byte_start"]].decode()
                    event = RELATIVE.fullmatch(prefix)
                    if event:
                        reference = {
                            "text": event["event"],
                            "direction": event["side"] or "EXPLICIT_EVENT_UNDIRECTED",
                            "byte_start": time["byte_start"],
                            "byte_end": time["byte_start"]
                            + len(event["event"].encode()),
                        }
                quantities.append(
                    token
                    | {
                        "value_text": match[1] if match else None,
                        "unit_text": match[2].strip() if match else None,
                        "time_reference": reference,
                        "attachment": "WITHIN_ITEM_NOT_ATOMIC_ATTRIBUTE",
                    }
                )
            items.append(
                item
                | {
                    "quantities": quantities,
                    "conditions": [
                        t
                        for t in tokens[block_id]["conditions"]
                        if _inside(t, evidence)
                    ],
                    "attribute_binding": "UNKNOWN",
                }
            )
        groups.append(
            {
                "kind": "ORDINAL_ITEMS",
                "block_id": block_id,
                "context": row["context"],
                "items": items,
            }
        )
    for row in observed["audiences"]:
        groups.append(
            {
                "kind": "EXPLICIT_AUDIENCE_LIST",
                "block_id": row["context"]["block_id"],
                "context": row["context"],
                "items": row["items"],
                "subject_binding": "UNKNOWN",
            }
        )
    for group in groups:
        block = by_id[group["block_id"]]
        group["section"] = block.heading_path
        start = group["items"][0].get("explanation", group["items"][0])["byte_start"]
        lead = raw[block.source_byte_start : start].decode()
        group["lead"] = {
            "text": lead,
            "byte_start": block.source_byte_start,
            "byte_end": start,
        }
        group["attribution"] = (
            "MARKER_IN_LEAD_UNRESOLVED_SPEAKER"
            if ATTRIBUTION_MARKER.search(lead)
            else "UNKNOWN"
        )
    scopes = []
    for scope in observed["sample_scopes"]:
        ctx = scope["context"]
        for q in tokens[scope["block_id"]]["quantities"]:
            if q["byte_start"] < scope["byte_end"] or not _inside(q, ctx):
                continue
            interval = raw[scope["byte_end"] : q["byte_start"]].decode()
            scopes.append(
                {
                    "sample_scope": scope,
                    "quantity": q,
                    "context": ctx,
                    "status": "UNKNOWN"
                    if SCOPE_BREAK.search(interval)
                    else "SAME_CLAUSE_CANDIDATE",
                    "reason": "NO_SCOPE_INHERITANCE_ACROSS_CLAUSE"
                    if SCOPE_BREAK.search(interval)
                    else "EXPLICIT_SCOPE_PRECEDES_VALUE; DENOMINATOR_NOT_PROVEN",
                }
            )
    unresolved = []
    for b in ir.blocks:
        if b.block_type != "PARAGRAPH" or b.original_text is None:
            continue
        for kind, pattern in (("REFERENCE", PRONOUN), ("NEGATION", NEGATION)):
            for m in pattern.finditer(b.original_text):
                offset = b.source_byte_start + len(
                    b.original_text[: m.start()].encode()
                )
                unresolved.append(
                    {
                        "kind": kind,
                        "text": m[0],
                        "byte_start": offset,
                        "byte_end": offset + len(m[0].encode()),
                        "block_id": str(b.block_id),
                        "binding": "UNKNOWN",
                        "method": "LITERAL_MARKER",
                    }
                )
    return {
        "schema": "source-relations-1",
        "article_version_id": str(ir.article_version_id),
        "source_sha256": ir.content_sha256,
        "method": "DETERMINISTIC_SOURCE_ONLY",
        "claim_status": "NOT_APPROVED",
        "groups": groups,
        "scope_candidates": scopes,
        "markers": unresolved,
        "model": "NOT_RUN",
        "observations": {
            k: observed[k]
            for k in ("quantities", "conditions", "time", "attributions", "entities")
        },
        "unresolved": [
            "INDEPENDENT_VERIFICATION",
            "CROSS_SENTENCE_SUBJECT",
            "EXACT_DENOMINATOR",
            "IMPLICIT_CONDITIONS",
        ],
    }


def render_preview(
    raw: bytes, ir: DocumentIR, relations: dict, frozen: frozenset[str]
) -> dict:
    if (
        ir.parser_version != "wp08-ir-3"
        or ir.input_format not in {"markdown", "text"}
        or sha(raw) != ir.content_sha256
        or relations["source_sha256"] != ir.content_sha256
        or relations["article_version_id"] != str(ir.article_version_id)
    ):
        raise ValueError("The preview must bind a retained paste-parser source.")
    by_id = {str(b.block_id): b for b in ir.blocks}
    protected = [b for b in ir.blocks if str(b.block_id) in frozen]
    candidates = {}
    for group in relations["groups"]:
        block = by_id[group["block_id"]]
        # No new grouping across a quoted/list/frozen/ambiguous source boundary.
        if block.block_type != "PARAGRAPH" or str(block.block_id) in frozen:
            continue
        for item in group["items"]:
            span = item.get("explanation", item)
            at = span["byte_start"]
            if (
                not block.source_byte_start < at < block.source_byte_end
                or raw[at : span["byte_end"]].decode() != span["text"]
            ):
                raise ValueError("Item is not at its original position.")
            prefix = raw[block.source_byte_start : at].decode()
            if group["kind"] == "ORDINAL_ITEMS":
                ordinal = ORDINAL.search(prefix)
                if ordinal is None:
                    continue
                at = block.source_byte_start + len(prefix[: ordinal.start()].encode())
                prefix = prefix[: ordinal.start()]
            if not prefix.rstrip().endswith(("：", ":", "；", ";")):
                continue
            if any(
                b.source_byte_start is None
                or b.source_byte_start <= at <= b.source_byte_end
                for b in protected
            ):
                continue
            candidates[at] = str(block.block_id)
    insertion = b"\r\n\r\n" if b"\r\n" in raw else b"\n\n"
    chunks, entries, cursor = [], [], 0
    for at, key in sorted(candidates.items()):
        chunks.extend((raw[cursor:at], insertion))
        entries.append(
            {
                "source_byte_offset": at,
                "display_byte_offset": at + len(entries) * len(insertion),
                "inserted": insertion.decode(),
                "block_id": key,
            }
        )
        cursor = at
    display = b"".join([*chunks, raw[cursor:]])
    result = {
        "kind": "READ_ONLY_STRUCTURE_DISPLAY",
        "source_sha256": sha(raw),
        "display_sha256": sha(display),
        "display": display.decode(),
        "insertions": entries,
        "candidate_created": False,
        "publication_eligible": False,
        "formal_verification": "NOT_RUN",
    }
    if restore(display, result) != raw:
        raise ValueError("Display does not round-trip.")
    return result


def restore(display: bytes, preview: dict) -> bytes:
    if sha(display) != preview["display_sha256"]:
        raise ValueError("Display bytes changed.")
    entries = preview["insertions"]
    if any(
        a["display_byte_offset"] >= b["display_byte_offset"]
        for a, b in pairwise(entries)
    ):
        raise ValueError("Display insertion offsets are not ordered.")
    for entry in reversed(entries):
        start = entry["display_byte_offset"]
        added = entry["inserted"].encode()
        if (
            added not in {b"\n\n", b"\r\n\r\n"}
            or display[start : start + len(added)] != added
        ):
            raise ValueError("Invalid display insertion.")
        display = display[:start] + display[start + len(added) :]
    if sha(display) != preview["source_sha256"]:
        raise ValueError("Restored content is not the original.")
    return display
