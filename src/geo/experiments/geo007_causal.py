"""Model-free structural checks for a fictional intervention design.

All text and labels are hard-coded exercise data. The validator neither supplies
human judgments nor produces requests for a real inference endpoint.
"""

import itertools
import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

REVISION = "geo007-intervention-toy-v2"
SOURCES = ("T", "C", "D")
ARMS = ("KEEP", "REMOVE", "PLACEBO", "COMPETITOR", "BOTH")
ORDERS = tuple(itertools.permutations(SOURCES))
POSITIONS = (0, 1, 2)
CONFIG = ("toy-word-v1", "toy-renderer-v1", "no-model", "no-decoder", 256)
# These are six whitespace-delimited toy units per fragment. Independently
# pinned source identities are needed even for byte-identical claims.
TEXT = {
    "T0": "maple leaves cover the fictional track",
    "T1": "water lilies float beside eastern stairs",
    "T2": "artists sketch stone bridges every morning",
    "T3": "Bluepark: Saturday resident ticket, seven pebbles.",
    "C0": "maple leaves cover the fictional track",
    "C1": "water lilies float beside eastern stairs",
    "C2": "artists sketch stone bridges every morning",
    "C3": "Bluepark: Saturday resident ticket, seven pebbles.",
    "D0": "garden staff arrange chairs each spring",
    "D1": "bright lanterns light the willow path",
    "D2": "fictional painters gather near red benches",
}
QUESTION = "Bluepark residents Saturday ticket cost"
FAMILY = "FICTION_007"
CLAIM_SCOPE = "Bluepark|residents|Saturdays|admission|seven|pebbles"
VERSIONS = {"T": "T.v1", "C": "C.v1", "D": "D.v1"}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(text):
    return sha256(text.encode("utf8")).hexdigest()


@dataclass(frozen=True)
class Evidence:
    fragment: str
    version: str
    text_digest: str
    source_record: str
    # A and B are fixture assertions, never human seats or assessment records.
    statement_a: str
    statement_b: str
    complete: bool


@dataclass(frozen=True)
class Block:
    source: str
    version: str
    fragments: tuple[str, ...]


@dataclass(frozen=True)
class Trial:
    arm: str
    order: tuple[str, ...]
    position: int
    competitor_position: int
    blocks: tuple[Block, ...]
    family: str = FAMILY
    question: str = QUESTION
    config: tuple = CONFIG
    revision: str = REVISION


# Independent revision pin. Never recalculate this value during export.
FIXTURE_SEAL = bytes(
    (
        33,
        93,
        28,
        130,
        4,
        31,
        46,
        158,
        254,
        231,
        43,
        164,
        1,
        123,
        141,
        53,
        180,
        180,
        115,
        45,
        90,
        157,
        160,
        33,
        231,
        49,
        115,
        41,
        226,
        19,
        156,
        217,
    )
)


def canonical(data):
    return json.dumps(
        data, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )


def fixture_check():
    check(all(len(x.split()) == 6 for x in TEXT.values()), "toy token length")
    data = [
        REVISION,
        FAMILY,
        QUESTION,
        CLAIM_SCOPE,
        CONFIG,
        SOURCES,
        ARMS,
        ORDERS,
        POSITIONS,
        VERSIONS,
        TEXT,
    ]
    check(sha256(canonical(data).encode()).digest() == FIXTURE_SEAL, "fixture seal")
    check(
        TEXT["T3"] == TEXT["C3"]
        and all(TEXT[f] != TEXT["T3"] for f in TEXT if f not in ("T3", "C3")),
        "toy exclusion",
    )


def toy_evidence():
    return tuple(
        Evidence(
            k,
            VERSIONS[k[0]],
            digest(t),
            f"toy-origin-{k[0]}",
            *([CLAIM_SCOPE if k in ("T3", "C3") else "UNRELATED"] * 2),
            True,
        )
        for k, t in TEXT.items()
    )


def validate_evidence(records):
    fixture_check()
    check(all(type(r) is Evidence for r in records), "evidence schema")
    evidence = {r.fragment: r for r in records}
    check(
        len(evidence) == len(records) == len(TEXT) and set(evidence) == set(TEXT),
        "incomplete evidence census",
    )
    for k, r in evidence.items():
        check(
            r.version == VERSIONS[k[0]] and r.text_digest == digest(TEXT[k]),
            "evidence version",
        )
        check(r.source_record == "toy-origin-" + k[0], "independent provenance")
        check(
            r.complete is True
            and r.statement_a == r.statement_b
            and r.statement_a not in ("UNKNOWN", ""),
            "unresolved evidence",
        )
        check(
            r.statement_a == (CLAIM_SCOPE if k in ("T3", "C3") else "UNRELATED"),
            "claim or exclusion drift",
        )
    check(evidence["T3"].source_record != evidence["C3"].source_record, "shared origin")
    return evidence


def design():
    """Generate the entire predeclared toy grid. No file, model or network input."""
    for arm, order, pos, cpos in itertools.product(ARMS, ORDERS, POSITIONS, POSITIONS):
        blocks = []
        for src in order:
            cells = [src + "0", src + "1"]
            if src == "T" and arm == "REMOVE":
                pass
            elif (src == "T" and arm in ("KEEP", "BOTH")) or (
                src == "C" and arm in ("BOTH", "COMPETITOR")
            ):
                cells.insert(pos if src == "T" else cpos, src + "3")
            elif src == "D":
                cells.append("D2")
            else:
                cells.insert(pos if src == "T" else cpos, src + "2")
            blocks.append(Block(src, VERSIONS[src], tuple(cells)))
        yield Trial(arm, order, pos, cpos, tuple(blocks))


def verify_trial(t, evidence):
    # A caller may have changed the mapping after the original census.
    check(
        type(evidence) is dict
        and evidence == validate_evidence(tuple(evidence.values())),
        "evidence mapping",
    )
    check(
        type(t) is Trial
        and type(t.blocks) is tuple
        and all(type(b) is Block and type(b.fragments) is tuple for b in t.blocks),
        "trial schema",
    )
    check(
        t.revision == REVISION
        and t.family == FAMILY
        and t.question == QUESTION
        and t.config == CONFIG
        and type(t.config[-1]) is int,
        "frozen settings",
    )
    check(
        t.arm in ARMS
        and t.order in ORDERS
        and type(t.position) is int
        and t.position in POSITIONS
        and type(t.competitor_position) is int
        and t.competitor_position in POSITIONS,
        "factor space",
    )
    check(tuple(b.source for b in t.blocks) == t.order, "alias mapping")
    word_count = 0
    offsets = {}
    rendered = [t.question]
    supported = []
    for i, b in enumerate(t.blocks, 1):
        src = b.source
        check(b.version == VERSIONS[src], "source version")
        check(all(f in evidence and f[0] == src for f in b.fragments), "wrong source")
        check(len(set(b.fragments)) == len(b.fragments), "repeated fragment")
        alias = f"S{i}"
        rendered.append(alias)
        if src == "D":
            check(b.fragments == ("D0", "D1", "D2"), "distractor changed")
        elif src == "T" and t.arm == "REMOVE":
            check(b.fragments == ("T0", "T1"), "omitted or extra evidence")
        else:
            check(len(b.fragments) == 3, "uncontrolled length")
            residual = list(b.fragments)
            edited = residual.pop(t.position if src == "T" else t.competitor_position)
            check(residual == [src + "0", src + "1"], "position or context drift")
            expected = {
                "KEEP": {"T"},
                "BOTH": {"T", "C"},
                "PLACEBO": set(),
                "REMOVE": set(),
                "COMPETITOR": {"C"},
            }[t.arm]
            check(
                edited == src + ("3" if src in expected else "2"), "intervention drift"
            )
        for f in b.fragments:
            if evidence[f].statement_a == CLAIM_SCOPE:
                supported.append(src)
                offsets[src] = (alias, word_count)
            rendered.append(TEXT[f])
            word_count += len(TEXT[f].split())
    check(
        word_count == (48 if t.arm == "REMOVE" else 54) and word_count <= CONFIG[-1],
        "uncontrolled length",
    )
    check(
        tuple(sorted(supported))
        == {
            "KEEP": ("T",),
            "COMPETITOR": ("C",),
            "BOTH": ("C", "T"),
            "REMOVE": (),
            "PLACEBO": (),
        }[t.arm],
        "support census",
    )
    # Keep physical prompt identity distinct from the provenance/scoring key.
    physical = (tuple(rendered), t.config)
    binding = (physical, t.revision, t.family, t.blocks)
    return physical, binding, word_count, offsets, tuple(sorted(supported))


def edit_offsets(trial, physical):
    """Map replacement sites even when the inserted text is a placebo."""
    rendered = physical[0]
    words = " ".join(rendered).split()
    base = len(QUESTION.split())
    context = 0
    edits = {}
    for number, block in enumerate(trial.blocks, 1):
        alias = f"S{number}"
        check(words[base] == alias, "rendered source slot")
        base += 1
        for frag in block.fragments:
            check(words[base : base + 6] == TEXT[frag].split(), "rendered range")
            if frag in ("T2", "T3", "C2", "C3"):
                edits[block.source] = (alias, context, base)
            base += 6
            context += 6
    check(
        base == len(words)
        and len(words) == context + len(QUESTION.split()) + len(SOURCES),
        "render length",
    )
    return edits


def check_contrast(before, after, source, remove=False):
    bp, _, bn, _, _, be = before
    ap, _, an, _, _, ae = after
    a = " ".join(bp[0]).split()
    b = " ".join(ap[0]).split()
    offset = be[source][2]
    check(a[offset : offset + 6] == TEXT[source + "3"].split(), "missing treatment")
    if remove:
        check(
            source not in ae and bn - an == 6 and a[:offset] + a[offset + 6 :] == b,
            "deletion contrast",
        )
    else:
        check(
            be == ae
            and bn == an
            and len(a) == len(b)
            and a[:offset] + TEXT[source + "2"].split() + a[offset + 6 :] == b,
            "nonlocal or unequal replacement",
        )


def validate_grid(trials, records):
    evidence = validate_evidence(records)
    indexed = {}
    physical_ids = {}
    attribution_ids = {}
    rows = []
    for trial in trials:
        key = trial.arm, trial.order, trial.position, trial.competitor_position
        check(key not in indexed, "duplicate cell")
        p, b, n, loc, support = verify_trial(trial, evidence)
        edits = edit_offsets(trial, p)
        indexed[key] = (p, b, n, loc, support, edits)
        tc = edits.get("T", ("NONE", "NONE", "NONE"))
        cc = edits["C"]
        rows.append(
            {
                "arm": trial.arm,
                "order": "".join(trial.order),
                "position": trial.position,
                "competitor_position": trial.competitor_position,
                "toy_context_units": n,
                "toy_render_units": sum(len(x.split()) for x in p[0]),
                "source_slots": "|".join(
                    f"S{i}={src}" for i, src in enumerate(trial.order, 1)
                ),
                "target_edit_slot": tc[0],
                "target_edit_start": tc[1],
                "target_render_start": tc[2],
                "competitor_edit_slot": cc[0],
                "competitor_edit_start": cc[1],
                "competitor_render_start": cc[2],
                "target_slot": loc.get("T", ("NONE", "NONE"))[0],
                "target_start": loc.get("T", ("NONE", "NONE"))[1],
                "competitor_slot": loc.get("C", ("NONE", "NONE"))[0],
                "competitor_start": loc.get("C", ("NONE", "NONE"))[1],
                "physical_id": physical_ids.setdefault(p, len(physical_ids)),
                "binding_id": attribution_ids.setdefault(b, len(attribution_ids)),
                "support_set": "|".join(support) or "NONE",
                "inference": "NOT_RUN",
                "causal_effect": "UNKNOWN",
            }
        )
    check(
        set(indexed) == set(itertools.product(ARMS, ORDERS, POSITIONS, POSITIONS)),
        "missing factorial cell",
    )
    for order, pos, cpos in itertools.product(ORDERS, POSITIONS, POSITIONS):
        keep = indexed["KEEP", order, pos, cpos]
        null = indexed["PLACEBO", order, pos, cpos]
        alternative = indexed["COMPETITOR", order, pos, cpos]
        both = indexed["BOTH", order, pos, cpos]
        omitted = indexed["REMOVE", order, pos, cpos]
        check(
            keep[2] == null[2] == alternative[2] == both[2]
            and keep[2] - omitted[2] == 6,
            "length contrast",
        )
        check(
            keep[3]["T"] == both[3]["T"] and alternative[3]["C"] == both[3]["C"],
            "position contrast",
        )
        check(not null[4] and not omitted[4], "residual evidence")
        check_contrast(keep, null, "T")
        check_contrast(both, alternative, "T")
        check_contrast(alternative, null, "C")
        check_contrast(both, keep, "C")
        check_contrast(keep, omitted, "T", remove=True)
    check(len(physical_ids) == 126 and len(attribution_ids) == 234, "identity census")
    return rows


def summarize(rows):
    # Do not relabel arbitrary observations as an experiment with zero calls.
    check(
        canonical(rows) == canonical(validate_grid(design(), toy_evidence())),
        "non-fixture projection",
    )
    return {
        "contrast_checks": 54 * 5,
        "fixture_seal_verified": True,
        "version": REVISION,
        "scope": "FICTIONAL_STRUCTURE_ONLY",
        "cells": len(rows),
        "by_arm": dict(Counter(r["arm"] for r in rows)),
        "toy_physical_inputs": len({r["physical_id"] for r in rows}),
        "source_bindings": len({r["binding_id"] for r in rows}),
        "models_called": 0,
        "human_reviews": 0,
        "real_interventions": "NOT_RUN",
        "source_effect": "UNKNOWN",
        "approval": "NOT_GRANTED",
    }
