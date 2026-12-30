"""Recount GE-02 transmission from anonymous 006 traces with the standard library."""

import itertools
import json
from collections import Counter, defaultdict
from hashlib import sha256

from scripts.geo007_history_check import (
    METRICS,
    OUT,
    R2,
    index,
    read,
    require,
    rows,
    strings,
)
from scripts.geo007_history_check import check as check_history

# Canonical digest of the two public, anonymous inputs only.
PUBLIC_INPUTS = bytes(
    [
        135,
        255,
        196,
        27,
        38,
        141,
        193,
        153,
        222,
        152,
        32,
        227,
        129,
        80,
        204,
        197,
        203,
        216,
        103,
        218,
        127,
        183,
        38,
        48,
        23,
        227,
        128,
        237,
        199,
        54,
        130,
        174,
    ]
)
QUESTIONS = ("1", "2", "3")
OUTCOME = ("request", "observation", "answer", *METRICS)


def classify(blocks, left, right):
    """Intersect actual draft coordinates, never count rival copies as a moved span."""
    require(0 <= left < right, "empty span")
    seen = 0
    ranks = []
    size = 0
    for b in blocks:
        if not b["chunk"].startswith("T"):
            continue
        start = int(b["start"])
        overlap = max(0, min(right, start + int(b["chars"])) - max(left, start))
        if not overlap:
            continue
        size += overlap
        ranks.append(b["rank"])
        seen += max(0, min(right, start + int(b["kept_chars"])) - max(left, start))
    require(size == right - left and 0 <= seen <= size, "unbound move")
    return (
        "|".join(ranks),
        seen,
        ("FULL" if seen == size else "PART" if seen else "OUT"),
    )


def observed_positions(blocks, length, start=0, end=0):
    """Project target-only packed positions back onto the original article."""
    order = list(range(length))
    if start or end:
        require(0 < start < end <= length, "invalid splice")
        order = order[start:end] + [None, None] + order[:start] + order[end:]
    positions = set()
    for b in blocks:
        if b["chunk"].startswith("T"):
            z = int(b["start"])
            positions.update(order[z : z + int(b["kept_chars"])])
    return positions - {None}


def packing(r, blocks):
    require(
        [int(b["rank"]) for b in blocks] == list(range(1, len(blocks) + 1)), "rank gap"
    )
    names = {b["chunk"] for b in blocks}
    require(
        len(names) == len(blocks)
        and {s for s in names if s.startswith("C")} == {"C0", "C1"},
        "source keys",
    )
    require(
        all(s.startswith(("C", "T")) and s[1:].isdigit() for s in names), "chunk class"
    )
    taken = []
    remainder = 256
    positions = []
    seen = set()
    for b in blocks:
        n, t, v, w = (
            int(b[f]) for f in ("chars", "tokens", "kept_chars", "kept_tokens")
        )
        require(
            n > 0 and 0 < t <= 256 and 0 <= v <= n and 0 <= w <= min(t, remainder),
            "budget or width",
        )
        require(
            (v == 0) == (w == 0) == (b["kept"] == "NA")
            and (v == n) == (b["content"] == b["kept"]),
            "packed equality",
        )
        if b["chunk"].startswith("T"):
            start = int(b["start"])
            require(0 <= start < start + n <= int(r["chars"]), "draft interval")
            positions.append((start, start + n))
        else:
            require(b["start"] == "NA", "rival offset")
        if remainder and b["content"] not in seen:
            require(w == min(remainder, t), "non-greedy packing")
        else:
            require(w == 0, "repeated content")
        seen.add(b["content"])
        if w:
            taken.append(b)
            remainder -= w
    positions.sort()
    require(
        all(x[1] <= y[0] for x, y in itertools.pairwise(positions)),
        "overlap",
    )
    require(256 - remainder == int(r["used"]) == 256, "budget reconciliation")
    require(
        "|".join(f"S{i}=" + b["chunk"] for i, b in enumerate(taken, 1))
        == r["source_map"],
        "wrong source",
    )
    return tuple(b["kept"] for b in taken)


def validate(stages, details):
    slots = index(stages, "family", "ordinal", "question")
    index(details, "family", "ordinal", "question", "rank")
    paired = index(rows(R2 / "paired.csv"), "family", "ordinal")
    obs = index(rows(OUT / "history_observations.csv"), "family", "ordinal")
    costs = index(rows(R2 / "budget_components.csv"), "family", "ordinal")
    require(
        len(paired) == 21
        and set(slots) == {(*key, q) for key in paired for q in QUESTIONS},
        "slot keys",
    )
    groups = defaultdict(list)
    for b in details:
        groups[b["family"], b["ordinal"], b["question"]].append(b)
    require(groups.keys() == slots.keys(), "rank keys")
    consistency = {}
    for key, r in slots.items():
        k, n, q = key
        baseline = obs[k, n]
        require(
            r["method"] == baseline["method"] and r["body"] == baseline["body_id"],
            "body key",
        )
        start, end = int(r["move_start"]), int(r["move_end"])
        if r["method"] == "ORIGINAL":
            require(start == end == int(r["charged"]) == 0, "original move")
        else:
            c = costs[k, n]
            require(
                0 < start < end <= int(r["chars"]) - 2
                and end - start == int(c["exact_moved_chars"])
                and c["charged"] == r["charged"],
                "move or charge",
            )
        if q == "3":
            targets = dict(x.split("=") for x in r["source_map"].split("|"))
            result = paired[k, n]
            require(
                r["quote"] != "UNKNOWN"
                and r["raw_response"] != "UNKNOWN"
                and (
                    (
                        result["source_resolved"] == "0"
                        and r["resolved_chunk"] == "UNRESOLVED"
                    )
                    or (
                        result["source_resolved"] == "1"
                        and r["resolved_chunk"] in targets.values()
                        and int(result["source_target"])
                        == int(r["resolved_chunk"].startswith("T"))
                    )
                ),
                "quoted source",
            )
            bound = (r["answer"], r["raw_response"], r["quote"])
            require(
                consistency.setdefault(("output", k, r["request"]), bound) == bound,
                "different output for reused request",
            )
            require(
                r["scope"] == "OBSERVED_006"
                and all(r[f] == baseline[f] for f in (*OUTCOME, "source_map", "used")),
                "historical binding",
            )
        else:
            require(
                r["scope"] == "RECONSTRUCTED_ONLY"
                and all(
                    r[f] == "UNKNOWN"
                    for f in (*OUTCOME, "raw_response", "quote", "resolved_chunk")
                ),
                "visible label contamination",
            )
        group = groups[key]
        group.sort(key=lambda b: int(b["rank"]))
        payload = packing(r, group)
        identity = tuple(
            r[m] for m in ("chars", "move_start", "move_end", "body", "charged")
        )
        require(
            consistency.setdefault((k, n), identity) == identity,
            "cross-question body drift",
        )
        for stage in (
            "packed",
            "prompt",
            "spec",
            *(("request", "observation") if q == "3" else ()),
        ):
            require(
                consistency.setdefault((k, q, stage, payload), r[stage]) == r[stage]
                and consistency.setdefault((k, q, stage, r[stage]), payload) == payload,
                "material class drift",
            )
        for b in group:
            if b["chunk"].startswith("C"):
                require(
                    consistency.setdefault((k, q, b["chunk"]), b["content"])
                    == b["content"],
                    "competitor substitution",
                )
            for prefix, name in (("", "content"), ("kept_", "kept")):
                if b[name] == "NA":
                    continue
                length = (b[prefix + "chars"], b[prefix + "tokens"])
                require(
                    consistency.setdefault((k, q, "length", b[name]), length) == length,
                    "text length drift",
                )
    return slots, groups, paired


def compare(slots, groups, paired):
    visible = index(read(R2 / "visible.json"), "family", "ordinal", "index")
    roots = {k: n for (k, n), r in paired.items() if r["method"] == "ORIGINAL"}
    require(len(roots) == 9, "original families")
    result = []
    for (k, n, q), r in slots.items():
        if n == roots[k]:
            continue
        base = slots[k, roots[k], q]
        before = groups[k, roots[k], q]
        after = groups[k, n, q]
        start, end = int(r["move_start"]), int(r["move_end"])
        require(int(r["chars"]) == int(base["chars"]) + 2, "move expansion")
        old = observed_positions(before, int(base["chars"]))
        new = observed_positions(after, int(base["chars"]), start, end)
        left = classify(before, start, end)
        right = classify(after, 0, end - start)
        moved = set(range(start, end))
        require(
            (len(old & moved), len(new & moved)) == (left[1], right[1]),
            "source projection",
        )

        def same(f, r=r, base=base):
            return int(r[f] == base[f])

        outcome = {
            m: "UNKNOWN"
            for m in (
                "answer_same",
                "quote_same",
                "raw_same",
                "match_delta",
                "located_delta",
                "strict_delta",
                "reference_visible_before",
                "reference_visible_after",
            )
        }
        anchor = {m: "UNKNOWN" for m in ("anchor_before", "anchor_after")}
        if q == "3":
            outcome = {
                "answer_same": same("answer"),
                "quote_same": same("quote"),
                "raw_same": same("raw_response"),
                **{
                    tag: int(r[m]) - int(base[m])
                    for tag, m in zip(
                        ("match_delta", "located_delta", "strict_delta"),
                        METRICS,
                        strict=True,
                    )
                },
                "reference_visible_before": paired[k, roots[k]][
                    "target_reference_visible"
                ],
                "reference_visible_after": paired[k, n]["target_reference_visible"],
            }
        else:
            z = visible[k, int(n), int(q)]
            if z["status"] == "BOUND":
                anchor = {
                    "anchor_before": z["before"]["visible"],
                    "anchor_after": z["after"]["visible"],
                }
        result.append(
            strings(
                {
                    "family": k,
                    "original": roots[k],
                    "ordinal": n,
                    "question": q,
                    "method": r["method"],
                    "moved_chars": end - start,
                    "before_rank": left[0],
                    "after_rank": right[0],
                    "before_chars": left[1],
                    "after_chars": right[1],
                    "original_chars_lost": len(old - new),
                    "original_chars_added": len(new - old),
                    "original_chars_common": len(new & old),
                    "before": left[2],
                    "after": right[2],
                    "top_same": int(before[0]["content"] == after[0]["content"]),
                    "ranked_same": int(
                        [b["content"] for b in before] == [b["content"] for b in after]
                    ),
                    "packed_same": same("packed"),
                    "source_map_same": same("source_map"),
                    "prompt_same": same("prompt"),
                    "request_same": same("request") if q == "3" else "UNKNOWN",
                    **anchor,
                    **outcome,
                }
            )
        )
    return result


def summary(pairs):
    result = {}
    for q in QUESTIONS:
        data = [x for x in pairs if x["question"] == q]
        require(len(data) == 12, "pair count")
        result[q] = {
            "edits": len(data),
            "families": len({x["family"] for x in data}),
            "moved_visibility": dict(
                Counter(x["before"] + "_" + x["after"] for x in data)
            ),
            "top_same": sum(int(x["top_same"]) for x in data),
            "ranked_same": sum(int(x["ranked_same"]) for x in data),
            "packed_same": sum(int(x["packed_same"]) for x in data),
            "source_rebound": sum(x["source_map_same"] == "0" for x in data),
            "same_prompt_different_map": sum(
                x["prompt_same"] == "1" and x["source_map_same"] == "0" for x in data
            ),
            "different_prompt_moved_out": sum(
                x["prompt_same"] == "0" and x["after"] == "OUT" for x in data
            ),
        }
        if q != "3":
            result[q]["bound_anchor"] = dict(
                Counter(x["anchor_before"] + "_" + x["anchor_after"] for x in data)
            )
        else:
            result[q]["different_prompt_same_quote"] = sum(
                x["request_same"] == "0" and x["quote_same"] == "1" for x in data
            )
            result[q]["different_prompt_same_raw"] = sum(
                x["request_same"] == "0" and x["raw_same"] == "1" for x in data
            )
            result[q]["answer_path"] = dict(
                Counter(
                    "SAME_REQUEST"
                    if x["request_same"] == "1"
                    else "NEW_REQUEST_SAME_ANSWER"
                    if x["answer_same"] == "1"
                    else "NEW_ANSWER_STRICT_TIE"
                    if x["strict_delta"] == "0"
                    else "NEW_ANSWER_STRICT_WIN"
                    if x["strict_delta"] == "1"
                    else "NEW_ANSWER_STRICT_LOSS"
                    for x in data
                )
            )
    return result


def build(stages, details):
    slots, groups, paired = validate(stages, details)
    pairs = compare(slots, groups, paired)
    encoded = json.dumps(
        [stages, details], sort_keys=True, separators=(",", ":")
    ).encode()
    require(sha256(encoded).digest() == PUBLIC_INPUTS, "anonymous trace drift")
    return {
        "slots.csv": stages,
        "blocks.csv": details,
        "pairs.csv": pairs,
        "summary.json": summary(pairs),
    }


def check(folder=OUT):
    check_history()
    tables = build(
        rows(folder / "transfer_slots.csv"), rows(folder / "transfer_blocks.csv")
    )
    for fname, t in tables.items():
        path = folder / ("transfer_" + fname)
        require(
            t == (rows(path) if fname.endswith(".csv") else read(path)),
            "recount mismatch",
        )
    print("Historical transfer: 63 slot-questions, 36 edit comparisons, no inference.")


if __name__ == "__main__":
    check()
