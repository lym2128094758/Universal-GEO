"""Immutable candidate identity and the common eligibility predicate."""

import re
import unicodedata
from dataclasses import asdict, dataclass

from geo.build_strategy import fingerprint

VERSION = "geo-candidate-bt2.1"


def normalized(text):
    # Whitespace equivalence, not semantic truth. Keep punctuation and signs.
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", text))


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    candidate_version: str
    article_id: str
    article_version: str
    strategy_id: int | None
    strategy_version: str | None
    operation_id: str
    operation_version: str
    research_method: str
    generator_id: str
    generator_version: str
    template_id: str
    source_spans: tuple
    target_spans: tuple
    evidence_ids: tuple
    fact_ids: tuple
    content_hash: str
    semantic_fingerprint: str | None
    edit_type: str
    substantive: bool
    qualification_level: int
    proof_status: str
    wp13_status: str
    risk_flags: tuple
    estimated_gain: tuple
    observed_gain: None = None
    selection_status: str = "UNRANKED"
    delivery_status: str = "UNAPPROVED"


def pack(
    article_id,
    source,
    row,
    *,
    generator="FIX001",
    template=None,
    evidence=(),
    facts=(),
    targets=(),
    semantic=None,
    edit_type=None,
):
    """Adapt trusted rows. Never use an instance name as the operation."""
    op = row["operation"]
    identity = row["id"]
    strategy = row["strategy"]
    level = row["qualification"]["level"]
    text = row["text"]
    if (
        not all(isinstance(z, str) and z for z in (article_id, identity, op))
        or (
            strategy is not None
            and (type(strategy) is not int or not 1 <= strategy <= 18)
        )
        or type(level) is not int
        or not 0 <= level <= 3
        or (op == "noop") != (identity == "noop")
        or (op == "noop" and text != source)
    ):
        raise ValueError("invalid versioned candidate")
    sr = tuple(tuple(r) for r in row["ranges"])
    tr = tuple(tuple(r) for r in targets)
    for ranges, body in ((sr, source), (tr, text)):
        if any(
            len(s) != 2
            or not all(type(i) is int for i in s)
            or not 0 <= s[0] < s[1] <= len(body)
            for s in ranges
        ):
            raise ValueError("invalid evidence range")
    raw = row["proof"]
    return Candidate(
        identity,
        VERSION,
        article_id,
        fingerprint(source),
        strategy,
        "1.0.0" if strategy is not None else None,
        op,
        raw.get("operation_version", VERSION),
        row.get("method", "legacy_replay"),
        generator,
        VERSION,
        template or op,
        sr,
        tr,
        tuple(evidence),
        tuple(facts),
        fingerprint(text),
        semantic,
        edit_type
        or (
            "identity"
            if op == "noop"
            else "layout"
            if not row.get("substantive")
            else "legacy_edit"
        ),
        bool(row.get("substantive")),
        level,
        raw["state"],
        "PASS" if row["wp13"] else "NOT_PASS",
        tuple(raw.get("reasons", [])),
        tuple(row["scores"]),
    )


def attach(article_id, source, row, **metadata):
    return row | {"candidate": asdict(pack(article_id, source, row, **metadata))}


def candidates(source, rows):
    """Validate scope and exact text before admitting a candidate to any decision."""
    seen = set()
    for row in rows:
        c = row["candidate"]
        if (
            c["candidate_id"] != row["id"]
            or row["id"] in seen
            or c["operation_id"] != row["operation"]
            or c["strategy_id"] != row["strategy"]
            or c["article_version"] != fingerprint(source)
            or c["candidate_version"] != VERSION
            or c["content_hash"] != fingerprint(row["text"])
            or c["qualification_level"] != row["qualification"]["level"]
            or c["proof_status"] != row["proof"]["state"]
            or c["wp13_status"] != ("PASS" if row["wp13"] else "NOT_PASS")
        ):
            raise ValueError("candidate contract drift")
        seen.add(row["id"])
        if (
            c["qualification_level"] == 3
            and row["qualification"]["recommend"] is True
            and row["eligible"] is True
            and row["wp13"] is True
            and row["gate"] == "PASS"
            and c["proof_status"] == "AUTO_PASS"
        ):
            yield row


def deduplicate(rows):
    """Apply level-independent keys to already filtered candidates only."""
    exact = set()
    norm = set()
    claims = set()
    selected = []
    for row in rows:
        c = row["candidate"]
        content = c["content_hash"]
        display = normalized(row["text"])
        semantic = c["semantic_fingerprint"]
        # Semantically equal candidates are merged only with a proved equivalent presentation.
        semantic_key = (semantic, c["edit_type"]) if semantic else None
        if (
            content in exact
            or display in norm
            or semantic_key
            and semantic_key in claims
        ):
            continue
        exact.add(content)
        norm.add(display)
        selected.append(row)
        if semantic_key:
            claims.add(semantic_key)
    return selected
