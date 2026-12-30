"""Synthetic 4 x 2 x 2 layout controls. Check mode needs only the standard library."""

import csv
import itertools
import json
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "research/results/core-research007"
LAYOUTS = ("ORIGINAL", "BLOCK_LEAD", "INLINE_LEAD", "TERM_INDEX")
DEPTHS = {"EARLY": 1, "CLEAN": 12, "SEAM": 30, "LATE": 41}
TOPICS = ("OTHER", "SHARED")
LEVELS = ("LIGHT", "DENSE")
LEAD = "STR_CORE_0001"
INDEX = "STR_CORE_0009"
UN = "UNKNOWN"
# Covers anonymous CSV inputs only, never a claim, question, or model prompt.
PUBLIC_TABLES = bytes(
    [
        185,
        131,
        151,
        242,
        25,
        138,
        54,
        70,
        128,
        84,
        154,
        139,
        126,
        58,
        173,
        92,
        150,
        60,
        26,
        24,
        164,
        141,
        67,
        165,
        36,
        212,
        102,
        84,
        80,
        139,
        56,
        90,
    ]
)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def fixture(depth, level, topic):
    """All names and text are independent inventions. No panel loader."""
    require(depth in DEPTHS and level in LEVELS and topic in TOPICS, "unknown control")
    owner = "绫汀" + "车站"
    other = "荻桥" + "学院"
    target = owner + "位于" + "檀浦镇金橡街" + "。"
    opening = other + "开设" + "绘图专业" + "。"
    questions = [owner + "位于哪里？", other + "开设什么专业？"]
    if topic == "SHARED":
        opening = other + "位于" + "榆尾大街" + "。"
        questions[1] = other + "位于哪里？"
    lines = [
        a + b + "医院" + "位于" + b + a + "路。"
        for a in "槐麦岚梧岑蓟"
        for b in "榛棠蕙竹桐杉桂"
    ]
    pos = DEPTHS[depth]
    s = opening + "".join(lines[:pos]) + target + "".join(lines[pos:])
    comp = (
        ("木作工具" + "陈列在仓库。", "潮汐观测" + "记录存放在值班室。")
        if level == "LIGHT"
        else (
            (owner + "位于哪里" + "需要查阅线路索引。") * 18,
            (questions[1][:-1] + "需要查阅目录。") * 18,
        )
    )
    item = {
        "id": "SYN_" + topic + "_" + depth + "_" + level,
        "text": s,
        "questions": questions,
    }
    panel = [
        item,
        *[{"id": "C" + str(i), "text": t, "questions": []} for i, t in enumerate(comp)],
    ]
    return item, panel, target, owner, opening


def generate():
    from geo.application.unified_competition import Context, compile_candidate
    from geo.experiments import geo007_short as short
    from geo.experiments.geo006_scoring import _bind, visible_rivals
    from scripts.bt5_env import pack_ge02_context, tokenizer_units
    from scripts.geo006_paired import prompt_spec
    from scripts.geo007_select import compile_family, pick

    units = tokenizer_units()
    stages = []
    links = []
    blocks = []
    for topic, depth, level in itertools.product(TOPICS, DEPTHS, LEVELS):
        item, panel, claim, owner, other = fixture(depth, level, topic)
        k, s, qs = item["id"], item["text"], tuple(item["questions"])
        c = Context(s, qs)
        v = short.Visible.from_panel(item, authorized=True)
        root = compile_candidate(c, "ORIGINAL", s)
        group, features, bodies, _, status = compile_family(
            item, c, [root], {(k, 0): {"before": "0", "after": "0"}}, panel
        )
        require(
            status == "OPEN" and tuple(x["method"] for x in group) == LAYOUTS,
            "menu drift",
        )
        chosen = [x["ordinal"] for x in pick(group)]
        measured = {(x["ordinal"], x["question"]): x for x in features}
        rivals = visible_rivals(c, panel)
        edits = {e.kind: e for e in short.propose(v)}
        ids = defaultdict(dict)

        def code(q, kind, value, ids=ids):
            bucket = ids[q, kind]
            return kind + str(bucket.setdefault(value, len(bucket)))

        for row in group:
            ordinal, method = row["ordinal"], row["method"]
            text = s if method == "ORIGINAL" else short.render(s, edits[method])
            if method != "ORIGINAL":
                e = edits[method]
                require(
                    s[e.start : e.end] == claim
                    and s[e.owner_start : e.owner_end] == owner,
                    "wrong subject",
                )
                short.certify(v, e, text)
            if row["eligible"] or not ordinal:
                require(bodies[ordinal] == text, "decision body drift")
            require(
                text.count(claim) == text.count(other) == 1
                and text.count(owner) == 1 + int(method == "TERM_INDEX"),
                "source drift",
            )
            # Both fillers and locations are independent of the two visible questions.
            stages.append(
                {
                    "case": k,
                    "topic": topic,
                    "depth": depth,
                    "level": level,
                    "ordinal": ordinal,
                    "method": method,
                    "parent": row["parent"] if ordinal else "CONTROL",
                    "body": row["body"],
                    "chars": len(text),
                    "tokens_to_claim": units.count(text[: text.index(claim)]),
                    "claim_start": text.index(claim),
                    "claim_size": len(claim),
                    "name_size": len(owner),
                    "index_start": text.index(owner)
                    if method == "TERM_INDEX"
                    else "NA",
                    "other_start": text.index(other),
                    "other_size": len(other),
                    **{
                        a: row[a]
                        for a in (
                            "cost",
                            "budget",
                            "paragraphs",
                            "reason",
                            "eligible",
                            "gain",
                            "changed_inputs",
                            "coverage",
                            "registered_executor",
                        )
                    },
                    "selection": chosen.index(ordinal) + 1 if ordinal in chosen else 0,
                }
            )
            for q, (question, comp) in enumerate(zip(qs, rivals, strict=True), 1):
                anchor = _bind(s, question)
                require(
                    anchor
                    and anchor.text == anchor.anchor == (claim if q == 1 else other),
                    "anchor mismatch",
                )
                pack = pack_ge02_context(text, question, comp)
                chunks = units.chunks(text, 256, "paragraph")
                complete = {f"T{j}": z for j, z in enumerate(chunks) if z.strip()}
                complete.update(
                    {f"C{j}": units.prefix(z, 256) for j, z in enumerate(comp)}
                )
                passages = {f"S{j}": z for j, z in enumerate(pack["parts"].values(), 1)}
                # Local serialization only. Deliberately no model version or client.
                prompt, _ = prompt_spec(question, passages, "SYNTHETIC_NO_MODEL")
                evidence = {a: b for a, b in pack["parts"].items() if a.startswith("T")}

                def hit(needle, evidence=evidence):
                    return int(any(needle in z for z in evidence.values()))

                before = pack_ge02_context(s, question, comp)
                changed = int(list(before["parts"].values()) != list(passages.values()))
                z = measured.get((ordinal, q))
                if z:
                    require(
                        z["post"] == z["anchor_post"] == hit(anchor.text)
                        and z["changed"] == changed
                        and z["bound"] == 1,
                        "mismatched selection features",
                    )
                links.append(
                    {
                        "case": k,
                        "ordinal": ordinal,
                        "q": q,
                        "claim": hit(claim),
                        "name": hit(owner),
                        "anchor": hit(anchor.text),
                        "used": pack["used"],
                        "map": "|".join(pack["parts"]),
                        "parts": code(q, "P", tuple(passages.items())),
                        "prompt": code(q, "M", prompt),
                        "changed": changed,
                        "picker_input": int(z is not None),
                        "index_bm25_drop": z["index_bm25_drop"] if z else UN,
                    }
                )
                unranked = [name for name in complete if name not in pack["ranking"]]
                for key in [*pack["ranking"], *unranked]:
                    rank = (
                        pack["ranking"].index(key) + 1
                        if key in pack["ranking"]
                        else "UNRANKED"
                    )
                    full = complete[key]
                    kept = pack["parts"].get(key, "")
                    require(full.startswith(kept), "nonprefix")
                    blocks.append(
                        {
                            "case": k,
                            "ordinal": ordinal,
                            "q": q,
                            "rank": rank,
                            "block": key,
                            "start": sum(map(len, chunks[: int(key[1:])]))
                            if key.startswith("T")
                            else "NA",
                            "chars": len(full),
                            "tokens": units.count(full),
                            "content": code(q, "X", full),
                            "kept_chars": len(kept),
                            "kept_tokens": units.count(kept),
                            "kept": code(q, "X", kept) if kept else "NA",
                        }
                    )
    return [
        [{k: str(v) for k, v in row.items()} for row in records]
        for records in (stages, links, blocks)
    ]


def unique(data, *fields):
    by = {tuple(x[k] for k in fields): x for x in data}
    require(len(by) == len(data), "duplicate control record")
    return by


def span(group, start, size):
    if start == "NA":
        return "NA", 0
    lo, hi = int(start), int(start) + int(size)
    hits = [
        b
        for b in group
        if b["block"].startswith("T")
        and int(b["start"]) <= lo
        and int(b["start"]) + int(b["chars"]) >= hi
    ]
    if not hits:
        return "SPLIT", 0
    require(len(hits) == 1, "ambiguous position")
    b = hits[0]
    return b["rank"], int(int(b["start"]) + int(b["kept_chars"]) >= hi)


def recompute(stages, links, blocks):
    by = unique(stages, "case", "ordinal")
    idx = unique(links, "case", "ordinal", "q")
    unique(blocks, "case", "ordinal", "q", "block")
    cases = [f"SYN_{t}_{a}_{b}" for t in TOPICS for a in DEPTHS for b in LEVELS]
    require(
        set(by) == {(k, str(n)) for k in cases for n in range(4)}
        and set(idx) == {(k, n, q) for k, n in by for q in ("1", "2")},
        "synthetic coverage",
    )
    groups = defaultdict(list)
    for b in blocks:
        groups[b["case"], b["ordinal"], b["q"]].append(b)
    require(groups.keys() == idx.keys(), "missing ranks")
    consistency = {}
    comparisons = []
    for (k, n, q), r in idx.items():
        x = by[k, n]
        group = sorted(
            groups[k, n, q],
            key=lambda z: int(z["rank"]) if z["rank"] != "UNRANKED" else 999,
        )
        require(
            [int(b["rank"]) for b in group if b["rank"] != "UNRANKED"]
            == list(range(1, sum(b["rank"] != "UNRANKED" for b in group) + 1)),
            "rank gap",
        )
        names = {b["block"] for b in group}
        require(
            len(names) == len(group)
            and {b for b in names if b.startswith("C")} == {"C0", "C1"},
            "competitor keys",
        )
        remaining = 256
        seen = set()
        taken = []
        spans = []
        for b in group:
            length, tokens, kept, used = (
                int(b[f]) for f in ("chars", "tokens", "kept_chars", "kept_tokens")
            )
            require(
                0 < tokens <= 256
                and 0 <= kept <= length
                and used
                == (
                    0
                    if b["content"] in seen or b["rank"] == "UNRANKED"
                    else min(remaining, tokens)
                )
                and (used == 0) == (kept == 0) == (b["kept"] == "NA")
                and (kept == length) == (b["content"] == b["kept"]),
                "packing",
            )
            seen.add(b["content"])
            if b["block"].startswith("C"):
                require(
                    b["start"] == "NA"
                    and consistency.setdefault((k, q, b["block"]), b["content"])
                    == b["content"],
                    "rival replacement",
                )
            else:
                a = int(b["start"])
                require(
                    b["block"].startswith("T")
                    and 0 <= a < a + length <= int(x["chars"]),
                    "draft scope",
                )
                spans.append((a, a + length))
            if used:
                remaining -= used
                taken.append(b)
        ordered = sorted(spans)
        require(
            all(a[1] <= b[0] for a, b in itertools.pairwise(ordered)),
            "overlapping blocks",
        )
        require(
            256 - remaining == int(r["used"])
            and r["map"] == "|".join(b["block"] for b in taken),
            "source mapping",
        )
        material = tuple(b["kept"] for b in taken)
        for field in ("parts", "prompt"):
            require(
                consistency.setdefault((k, q, field, r[field]), material) == material
                and consistency.setdefault((k, q, field, material), r[field])
                == r[field],
                "input identity",
            )
        claim = span(group, x["claim_start"], x["claim_size"])
        original_name = span(group, x["claim_start"], x["name_size"])
        label = span(group, x["index_start"], x["name_size"])
        anchor = claim if q == "1" else span(group, x["other_start"], x["other_size"])
        base = idx[k, "0", q]
        require(
            (int(r["claim"]), int(r["name"]), int(r["anchor"]))
            == (claim[1], max(original_name[1], label[1]), anchor[1])
            and int(r["changed"]) == (base["prompt"] != r["prompt"]),
            "visibility mismatch",
        )
        if n != "0":
            if claim[1]:
                state = "VISIBLE"
            elif claim[0] in {"UNRANKED", "SPLIT"}:
                state = claim[0]
            else:
                block = next(b for b in group if b["rank"] == claim[0])
                state = "PREFIX_ONLY" if int(block["kept_tokens"]) else "BUDGET"
            comparisons.append(
                {
                    "case": k,
                    "ordinal": n,
                    "method": x["method"],
                    "q": q,
                    "eligible": x["eligible"],
                    "claim_rank": claim[0],
                    "claim_state": state,
                    "anchor_rank": anchor[0],
                    "name_rank": original_name[0],
                    "index_rank": label[0],
                    "index_visible": str(label[1]),
                    "in_claim_name_visible": str(original_name[1]),
                    "claim_before": base["claim"],
                    "claim_after": r["claim"],
                    "name_before": base["name"],
                    "name_after": r["name"],
                    "anchor_before": base["anchor"],
                    "anchor_after": r["anchor"],
                    "map_changed": str(int(base["map"] != r["map"])),
                    "input_changed": r["changed"],
                }
            )
    results = []
    for case in cases:
        ready = []
        root = by[case, "0"]
        require(
            root["method"] == "ORIGINAL"
            and root["body"] == "B0"
            and root["eligible"] == root["selection"] == "0",
            "identity",
        )
        for i, method in enumerate(LAYOUTS[1:], 1):
            x = by[case, str(i)]
            require(
                x["method"] == method
                and case == "SYN_" + x["topic"] + "_" + x["depth"] + "_" + x["level"]
                and x["parent"] == (INDEX if method == "TERM_INDEX" else LEAD)
                and x["registered_executor"] == "0",
                "adapter identity",
            )
            qs = [idx[case, str(i), q] for q in ("1", "2")]
            anchor_deltas = [
                int(r["anchor"]) - int(idx[case, "0", r["q"]]["anchor"]) for r in qs
            ]
            require(
                x["eligible"] in ("0", "1")
                and all(r["picker_input"] == x["eligible"] for r in qs),
                "gate/measurement mismatch",
            )
            require(
                x["claim_size"] == root["claim_size"]
                and x["other_size"] == root["other_size"]
                and x["name_size"] == root["name_size"],
                "size drift",
            )
            d = int(x["chars"]) - int(root["chars"])
            if method == "TERM_INDEX":
                require(
                    int(x["index_start"]) > 0
                    and int(x["claim_start"]) == int(root["claim_start"]) + d
                    and int(x["other_start"]) == d
                    and int(x["cost"]) == d,
                    "index drift",
                )
            else:
                require(
                    x["index_start"] == "NA"
                    and x["claim_start"] == "0"
                    and d == 2 * int(method == "BLOCK_LEAD")
                    and int(x["other_start"]) == int(x["claim_size"]) + d
                    and int(x["cost"]) >= 2 * int(x["claim_size"]) + d,
                    "move drift",
                )
            if x["eligible"] == "1":
                require(
                    x["reason"] == "PENDING_REVIEW"
                    and x["depth"] != "EARLY"
                    and x["body"] != "B0"
                    and 0 < int(x["cost"]) <= int(x["budget"]) <= 120
                    and int(x["paragraphs"]) <= 6
                    and min(anchor_deltas) >= 0
                    and (
                        x["parent"] != INDEX
                        or all(r["index_bm25_drop"] != "1" for r in qs)
                    ),
                    "unauthorized preview",
                )
                a, b, c = (
                    sum(anchor_deltas),
                    sum(int(r["changed"]) for r in qs),
                    sum(int(r["anchor"]) for r in qs),
                )
                require(
                    (int(x["gain"]), int(x["changed_inputs"]), int(x["coverage"]))
                    == (a, b, c),
                    "score drift",
                )
                ready.append(((-a, -b, -c, int(x["cost"]), x["parent"], i), x))
            else:
                require(
                    x["reason"] == "ALREADY_EARLY"
                    and x["depth"] == "EARLY"
                    and x["gain"] == x["changed_inputs"] == x["coverage"] == UN,
                    "control veto",
                )
        chosen = []
        for _, x in sorted(ready):
            if all(
                y["parent"] != x["parent"] and y["body"] != x["body"] for y in chosen
            ):
                chosen.append(x)
        for i in range(1, 4):
            x = by[case, str(i)]
            require(
                int(x["selection"]) == (chosen.index(x) + 1 if x in chosen else 0),
                "winner drift",
            )
        results.append(
            {
                "case": case,
                "eligible": len(ready),
                "distinct_parents": len(chosen),
                "picked": [x["method"] for x in chosen],
            }
        )
    return comparisons, results


def build(stages, links, blocks):
    diffs, results = recompute(stages, links, blocks)
    canonical = json.dumps(
        [stages, links, blocks], sort_keys=True, separators=(",", ":")
    ).encode()
    require(sha256(canonical).digest() == PUBLIC_TABLES, "anonymous input drift")
    counts = []
    for method in LAYOUTS[1:]:
        for q in ("1", "2"):
            subset = [
                x
                for x in diffs
                if x["method"] == method and x["q"] == q and x["eligible"] == "1"
            ]
            counts.append(
                {
                    "method": method,
                    "q": q,
                    "eligible": len(subset),
                    "statement": dict(
                        Counter(x["claim_before"] + x["claim_after"] for x in subset)
                    ),
                    "exit_states": dict(
                        Counter(
                            x["claim_state"]
                            for x in subset
                            if x["claim_before"] == "1" and x["claim_after"] == "0"
                        )
                    ),
                    "name_only": sum(
                        x["name_after"] == "1" and x["claim_after"] == "0"
                        for x in subset
                    ),
                    "index_visible": sum(int(x["index_visible"]) for x in subset),
                    "bound_gain": sum(
                        x["anchor_before"] < x["anchor_after"] for x in subset
                    ),
                    "changed": sum(int(x["input_changed"]) for x in subset),
                }
            )
    return {
        "offers.csv": stages,
        "inputs.csv": links,
        "blocks.csv": blocks,
        "effects.csv": diffs,
        "summary.json": {"cases": results, "counts": counts},
    }


def check():
    def load(name):
        with (OUT / ("controls_" + name)).open(encoding="utf-8-sig", newline="") as f:
            return json.load(f) if name.endswith("json") else list(csv.DictReader(f))

    tables = build(*(load(n + ".csv") for n in ("offers", "inputs", "blocks")))
    require(
        all(data == load(name) for name, data in tables.items()), "derived table drift"
    )
    print(
        "Synthetic only: 16 controls, 48 edits, 96 paired input comparisons, no answer generation."
    )


def run():
    tables = build(*generate())
    from scripts.geo007_verify import verify_reconstruction

    verify_reconstruction("controls", tables)
    check()


if __name__ == "__main__":
    if sys.argv[1:] == ["--synthetic"]:
        run()
    elif not sys.argv[1:]:
        check()
    else:
        raise SystemExit("expected --synthetic or no arguments")
