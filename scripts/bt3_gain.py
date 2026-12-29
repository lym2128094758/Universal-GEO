"""BT003-09. Reconstruct historical FIX-001 retrieval and locked local receipts only."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from geo.build_lab.mvp_engine import prompt
from geo.document_processing.knowledge_chunking import TOKENS
from geo.experiments.local_pilot_retrieval import rank
from geo.studio.bt2_rank import pool
from geo.studio.engine_v3_lab import measure
from scripts.bt2_environment_answers import exact_key, validate
from scripts.bt2_rank_audit import load, read, write
from scripts.bt_infer import peers, search
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_score471 import score

CASES = ("F018", "F043", "F046")
PUBLIC = Path("research/review/core-breakthrough003")
HISTORY = Path("research/review/core-breakthrough002")
PINNED = {"17": ("F", 200), "18": ("G", 100)}
FIELDS = (
    "parsed",
    "correct",
    "adopted",
    "exact",
    "target",
    "supported",
    "fact",
    "abstain",
    "attribution_error",
    "quote_without_use",
)


def design_features(preview, body):
    """Uses only editor-visible queries and the original source diagnosis."""
    questions = preview["questions"]
    anchors = [d["evidence"] for d in preview["diagnosis"]]
    visible = measure(body, questions, anchors)
    values = [r["value"] for r in visible]
    a, b = [mean(r["engines"][i]["score"] for r in visible) for i in (0, 1)]
    return {
        "length": len(body),
        "paragraphs": len(body.split("\n\n")),
        "visible_mean": mean(values),
        "visible_min": min(values),
        "visible0": values[0],
        "visible1": values[1],
        "fixed": a,
        "sparse": b,
        "coverage": mean(int(e["coverage"]) for r in visible for e in r["engines"]),
    }


def observed_features(body, block, ref, snap):
    """Audit-only. Never used as input to selection or a prediction feature."""
    target = [
        (k, snap["parts"][i]) for i, k in snap["roles"].items() if k.startswith("T")
    ]
    observed = grade(target, ref)
    sentence = ref["fact"]
    q = ref["query"]
    ledger = rank(q, block, None)["bm25"]
    if [x["key"] for x in ledger] != snap["ranked"]:
        raise ValueError("sparse replay changed")
    evidence = next(
        (x for x in ledger if x["key"].startswith("T") and sentence in block[x["key"]]),
        None,
    )
    locations = [
        (int(i), v.index(sentence))
        for i, v in snap["parts"].items()
        if snap["roles"][i].startswith("T") and sentence in v
    ]
    count = sum(v.count(sentence) for _, v in target)
    snapped = [v for _, v in target]
    required = {sentence}
    if ref.get("second_fact"):
        required.add(ref["second_fact"])
    unique = sum(any(s in v for v in snapped) for s in required)
    front = body.find(sentence)
    qi = body.find(q)
    return {
        "bm25": max(x["score"] for x in ledger if x["key"].startswith("T")),
        "evidence_bm25": evidence["score"] if evidence else None,
        "evidence_rr": 1 / evidence["rank"] if evidence else 0,
        "top_target": int(snap["ranked"][0].startswith("T")),
        "packed_target": int(bool(target)),
        "hit": observed["hit"],
        "unique_recall": unique / len(required),
        "joint": observed["joint"],
        "condition": observed["conditional"],
        "context": observed["context"],
        "source_offset": front if front >= 0 else None,
        "evidence_slot": locations[0][0] if locations else None,
        "slot_offset": locations[0][1] if locations else None,
        "literal_distance": abs(qi - front) if min(qi, front) >= 0 else None,
        "untruncated": int(bool(target) and all(block[k] == v for k, v in target)),
        "fact_density": sum(
            len(TOKENS.findall(s)) for s in required if any(s in v for v in snapped)
        )
        / max(snap["used"], 1),
        "answer_present": observed["answer"],
        "budget_used": snap["used"] / 256,
        "competitors": len({k for k in snap["roles"].values() if k.startswith("C")}),
        "repeat": max(0, count - 1) / max(count, 1),
    }


def bodies(doc, lock):
    preview = lock["preview"]
    if doc["text"] != preview["original"] or doc["questions"] != preview["questions"]:
        raise ValueError("design drift")
    arms = defaultdict(list)
    for arm, body in lock["versions"].items():
        arms[body].append(arm)
    candidates = {r["text"]: r for r in pool(preview)}
    if not candidates.keys() <= arms.keys() or lock["versions"]["B0"] != doc["text"]:
        raise ValueError("registered body missing")
    if not all(
        k in {r["id"] for r in candidates.values()}
        for k in (lock["decisions"]["B8"], lock["decisions"]["B9"])
    ):
        raise ValueError("policy drift")
    for i, body in enumerate(dict.fromkeys([doc["text"], *arms])):
        c = candidates.get(body)
        x = design_features(preview, body)
        if (
            c
            and abs(
                x["visible_mean"]
                - mean(d["baseline"] for d in preview["diagnosis"])
                - mean(c["scores"])
            )
            > 1e-9
        ):
            raise ValueError("visible objective drift")
        if c:
            key = c["id"]
            candidate_arm = "B0" if key == "noop" else "candidate:" + key
            if candidate_arm not in arms[body]:
                raise ValueError("candidate alias mismatch")
        else:
            key = f"audit-{i}"
        yield (
            body,
            arms[body],
            {
                "family": doc["id"],
                "id": key,
                "edit": int(i != 0),
                "eligible": int(c is not None),
                "operation": c["operation"] if c else "audit_only",
                "cost": c["cost"] if c else None,
                "substantive": int(c["substantive"]) if c else None,
                "B8": int(key == lock["decisions"]["B8"]),
                "B9": int(key == lock["decisions"]["B9"]),
                **x,
            },
        )


def verify_answer(root, model, raw, ref, snap):
    msg = prompt(ref["query"], snap)
    identity = exact_key(model, msg)
    if raw["request"] != identity:
        raise ValueError("answer prompt drift")
    receipt = read(root / "cache" / (identity + ".json"))
    validate(receipt, identity, msg, model)
    outcome = score(receipt["raw"], receipt["finish"], snap, ref)
    if not all(raw[k] == outcome[k] for k in FIELDS):
        raise ValueError("strict scoring drift")
    return {k: int(outcome[k]) for k in FIELDS}, receipt


def reconstruct(root, doc, docs, refs, pins, model, requests, traces):
    family = doc["id"]
    choice = root / "chosen" / (family + ".json")
    if file_hash(choice) != pins[family]:
        raise ValueError("historical edit lock drift")
    lock = read(choice)
    other = peers(doc, docs)
    answers = read(root / "qwen25_15b" / (family + ".json"))
    labels = refs[family]["hidden"][:2]
    data = {(r["role"], r["arm"]): r for r in answers}
    if len(data) != len(answers) or set(data) != {
        (role, arm) for role in range(len(labels)) for arm in lock["versions"]
    }:
        raise ValueError("missing or duplicate answer")
    for body, names, visible in bodies(doc, lock):
        block = split(body) | other
        for role, ref in enumerate(labels):
            raw = data[role, names[0]]
            if (
                any(
                    {k: data[role, a][k] for k in (*FIELDS, "family", "request")}
                    != {k: raw[k] for k in (*FIELDS, "family", "request")}
                    for a in names
                )
                or raw["family"] != family
            ):
                raise ValueError("same text has inconsistent receipt")
            snap = search(body, other, ref)
            fields, receipt = verify_answer(root, model, raw, ref, snap)
            observed = observed_features(body, block, ref, snap)
            if (
                observed["hit"] != raw["hit"]
                or observed["condition"] != raw["conditional"]
                or snap["used"] != raw["used"]
            ):
                raise ValueError("historical retrieval drift")
            request = requests.setdefault(raw["request"], len(requests) + 1)
            if family in CASES and visible["operation"] in ("noop", "E06"):
                traces.append(
                    {
                        "family": family,
                        "id": visible["id"],
                        "role": role,
                        "arms": names,
                        "snapshot": snap,
                        "ref": ref,
                        "receipt": receipt,
                        "outcome": fields,
                    }
                )
            yield (
                visible
                | {"role": role, "aliases": len(names), "request": request}
                | observed
                | fields
            )


def engine_panel():
    """Re-use only the outcome-free 11-family grid for engine sensitivity."""
    with (HISTORY / "bt11-grid.csv").open(encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            if (
                r["role"].startswith("hidden")
                and r["arm"] in ("B0", "SAFE_E06")
                and r["setting"]
                == r["engine"] + ":" + r["budget"] + ":paragraph:ranked:2"
            ):
                yield {
                    k: r[k]
                    for k in (
                        "family",
                        "arm",
                        "role",
                        "engine",
                        "budget",
                        "required_facts",
                        "evidence_rank",
                        "primary_fact",
                        "lexical_proxy",
                    )
                }


def main(fix, output):
    if (
        fix.resolve().name != "GEO-V4-FIX-001"
        or output.resolve().name != "GEO-CORE-BREAKTHROUGH-003"
    ):
        raise ValueError("only the historical FIX-001 study is supported")
    local = next(output.glob("12_*"))
    PUBLIC.mkdir(parents=True, exist_ok=True)
    rows, traces, requests = [], [], {}
    used_sources = set()
    for part, (letter, n) in PINNED.items():
        root = next(fix.glob(part + "_*"))
        docs, refs, pins, model = load(root)
        if len(docs) != n or [r["id"] for r in docs] != [
            f"{letter}{i:03}" for i in range(1, n + 1)
        ]:
            raise ValueError("unexpected cohort")
        for d in docs:
            if d["text"] in used_sources:
                raise ValueError("cross-family duplicate")
            used_sources.add(d["text"])
            rows.extend(reconstruct(root, d, docs, refs, pins, model, requests, traces))
        print(part, len(rows), len(requests), flush=True)
    (local / "three-cases-private.json").write_text(
        json.dumps(traces, indent=2, ensure_ascii=False), encoding="utf8"
    )
    write(local / "gain-observations.csv", rows)
    write(PUBLIC / "gain-observations.csv", rows)
    write(PUBLIC / "gain-engines.csv", list(engine_panel()))
    print(
        "Verified distinct requests",
        len(requests),
        "Alias positions",
        sum(r["aliases"] for r in rows),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fix", type=Path)
    parser.add_argument("output", type=Path)
    main(**vars(parser.parse_args()))
