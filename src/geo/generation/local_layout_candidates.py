"""Isolated planning actions that change presentation while preserving prose verbatim."""

import itertools
import re
from dataclasses import dataclass

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.studio.article import parse_snapshot

MAX_VARIANTS = 8
COMPLETE_SENTENCE = re.compile(r"[^。！？]+[。！？]")
DEPENDENT = re.compile(
    r"^(?:但|不过|然而|如果|若|否则|除外|其次|其中|所以|因此|上述|"
    r"前者|后者|此处|它|其|该|这|另|同样|例如|同时|接着|随后)"
)
SENSITIVE = re.compile(
    r"https?://|\[|\||[<>{}`]|如果|除非|仅限|仅适用|不适用|禁止|撤销|除外|以.{0,8}为准"
)
UNSAFE_PARAGRAPH = re.compile(r"^\s*(?:[-+*] |[0-9]+[.)]|>|[#|])")


@dataclass(frozen=True, slots=True)
class LayoutCandidate:
    operation: str
    block_id: str
    original_sha256: str
    start: int
    end: int
    before: str
    after: str
    changed_characters: int


def variants(text, *, fmt, frozen=(), maximum=MAX_VARIANTS):
    if not 1 <= maximum <= 30:
        raise ValueError("invalid layout probe budget")
    ir = parse_snapshot(text, fmt)
    limit = 0
    newline = "\r\n" if "\r\n" in text else "\n"
    for row in ir.blocks:
        a, b = row.source_start, row.source_end
        if (
            row.block_type != "PARAGRAPH"
            or a is None
            or b is None
            or not 55 <= b - a <= 1200
        ):
            continue
        original = text[a:b]
        if SENSITIVE.search(original) or UNSAFE_PARAGRAPH.match(original):
            continue
        clauses = list(COMPLETE_SENTENCE.finditer(original))
        if not clauses or clauses[-1].end() != len(original):
            continue
        for left, right in itertools.pairwise(clauses):
            at = a + left.end()
            if any(x <= at <= y for x, y in frozen) or DEPENDENT.match(
                right[0].strip()
            ):
                continue
            if min(len(left[0]), len(right[0])) < 20:
                continue
            yield LayoutCandidate(
                "RESEARCH_LAYOUT_SPLIT",
                str(row.block_id),
                ir.content_sha256,
                at,
                at,
                "",
                newline * 2,
                len(newline) * 2,
            )
            limit += 1
            if limit >= maximum:
                return


def evaluate_candidate(text, candidate, *, frozen=(), queries=()):
    if (
        fingerprint(text) != candidate.original_sha256
        or text[candidate.start : candidate.end] != candidate.before
    ):
        raise ValueError("draft version or exact slot changed")
    if candidate.operation != "RESEARCH_LAYOUT_SPLIT" or candidate.after not in {
        "\n\n",
        "\r\n\r\n",
    }:
        raise ValueError("research action cannot add prose")
    draft = text[: candidate.start] + candidate.after + text[candidate.end :]
    patch = {
        "start": candidate.start,
        "end": candidate.end,
        "before": candidate.before,
        "after": candidate.after,
    }
    audit = verify(
        text,
        draft,
        frozen=frozen,
        source_sha256=candidate.original_sha256,
        patches=[patch],
        queries=queries,
    )
    return {
        "candidate": draft,
        "patch": patch,
        "verdict": audit["status"],
        "independent_wp13": audit,
    }
