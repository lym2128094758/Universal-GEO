"""BT005-D06. Local-only GE-02 context packing and historical six-engine study."""

import argparse
import hashlib
import json
import math
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from geo.build_lab.contracts import REVISION
from scripts.bt2_environment import model_provider, rank_for
from scripts.bt2_rank_audit import save, write
from scripts.bt3_env import rivals
from scripts.bt4_slices import ENGINES, Units, identity, load_docs, packed
from scripts.fix001_mechanism import Cosine


@lru_cache(maxsize=1)
def tokenizer_units():
    token_path = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
        / "tokenizer.json"
    )
    expected = "249df0778f236f6ece390de0de746838ef25b9d6954b68c2ee71249e0a9d8fd4"  # pragma: allowlist secret - local BGE tokenizer SHA256
    if hashlib.sha256(token_path.read_bytes()).hexdigest() != expected:
        raise ValueError("tokenizer pin changed")
    return Units(Tokenizer.from_file(str(token_path)))


def pack_ge02_context(
    article,
    query,
    competitors=(),
    *,
    budget=256,
    chunker="paragraph",
    order="ranked",
    units=None,
):
    """Return parts keyed by T0, T1, C0, etc., source ranking and BGE token usage. No model call."""
    if (
        not all(isinstance(v, str) and v.strip() for v in (article, query))
        or not isinstance(budget, int)
        or budget < 1
    ):
        raise ValueError("nonempty article, query and positive budget required")
    if chunker not in ("paragraph", "window", "fixed", "heading") or isinstance(
        competitors, str
    ):
        raise ValueError("invalid chunker or competitor sequence")
    if isinstance(competitors, dict):
        competitors = competitors.values()
    units = units or tokenizer_units()
    blocks = {
        f"T{i}": s
        for i, s in enumerate(units.chunks(article, budget, chunker))
        if s.strip()
    }
    for i, s in enumerate(competitors):
        if not isinstance(s, str) or not s.strip():
            raise ValueError("invalid competitor")
        blocks[f"C{i}"] = units.prefix(s, budget)
    ranking = rank_for("GE-02", query, blocks, None)
    if order == "reverse":
        ranking.reverse()
    elif order == "competitor_first":
        ranking = sorted(ranking, key=lambda k: k.startswith("T"))
    elif order != "ranked":
        raise ValueError("unknown order")
    parts, used = packed(units, blocks, ranking, budget)
    return {
        "engine": "GE-02",
        "parts": dict(parts),
        "used": used,
        "ranking": ranking,
        "budget": budget,
        "chunker": chunker,
    }


def metrics(blocks, ranking, parts, anchor, proof, body):
    if (
        not anchor
        or not set(ranking) <= set(blocks)
        or len(ranking) != len(set(ranking))
    ):
        raise ValueError("untraceable ranking or empty anchor")
    relevant = {k for k, v in blocks.items() if k.startswith("T") and anchor in v}
    positions = [i for i, k in enumerate(ranking, 1) if k in relevant]
    hits = sum(i <= 3 for i in positions)
    dcg = sum(1 / math.log2(i + 1) for i in positions if i <= 3)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(3, len(relevant)) + 1))
    target = [s for k, s in parts if k.startswith("T")]
    absent = any(x not in body for x in proof)
    return {
        "minimal_absent": int(absent) if proof else None,
        "top_mask": sum(1 << (pos - 1) for pos in positions if pos <= 3),
        "relevant": len(relevant),
        "top3_relevant": hits,
        "first": min(positions, default=None),
        "hit1": int(1 in positions),
        "hit3": int(bool(hits)),
        "recall3": hits / len(relevant) if relevant else None,
        "rr": 1 / min(positions) if positions else 0.0,
        "ndcg3": dcg / ideal if ideal else None,
        "complete": int(any(anchor in s for s in target)),
        "minimal": int(all(any(x in s for s in target) for x in proof))
        if proof
        else None,
        "minimal_fracture": int(
            any(
                not any(x in v for k, v in blocks.items() if k.startswith("T"))
                for x in proof
            )
        )
        if proof and not absent
        else None,
    }


def prepare(root, cache):
    docs, records = load_docs(root)
    provider, pin = model_provider(next((root.parent / "GEO-ENGINE-V4").glob("22_*")))
    unit = Units(Tokenizer.from_file(str(provider.tokenizer_path)))
    folder = cache / pin["weights"][:16]
    folder.mkdir(parents=True, exist_ok=True)
    proposals = [
        json.loads(s)
        for s in next(root.glob("12_*/v2-history.jsonl"))
        .read_text(encoding="utf-8-sig")
        .splitlines()
    ]
    prepared = []
    strings = set()
    for (d, b, _), p in zip(records, proposals, strict=True):
        if any(d[k] != p[k] for k in ("id", "text", "questions")):
            raise ValueError("history mismatch")
        rivals4 = {k: unit.prefix(s, 256) for k, s in rivals(d, docs, 4).items()}
        strings.update(rivals4.values())
        strings.update(d["questions"])
        strings.update((q + " 请另行核实来源。") * 4 for q in d["questions"])
        arms = []
        for i, r in enumerate(p["rows"]):
            body = r["text"]
            blocks = {
                f"T{j}": s
                for j, s in enumerate(unit.chunks(body, 256, "paragraph"))
                if s.strip()
            }
            strings.update(blocks.values())
            arms.append((r, blocks))
        prepared.append((d, b, rivals4, arms))
    texts = sorted(strings, key=lambda t: (unit.count(t), t))
    matrix = {}
    try:
        for start in range(0, len(texts), 4):
            batch = texts[start : start + 4]
            file = folder / (identity("".join(identity(s) for s in batch)) + ".npy")
            if not file.exists():
                result = np.array(provider.embed_texts(batch), dtype=np.float32)
                temp = file.with_suffix(".tmp")
                with temp.open("wb") as stream:
                    np.save(stream, result)
                temp.replace(file)
            mat = np.load(file, allow_pickle=False)
            if (
                mat.shape != (len(batch), 1024)
                or not np.isfinite(mat).all()
                or not np.allclose(np.linalg.norm(mat, axis=1), 1, atol=1e-5)
            ):
                raise ValueError("vector integrity")
            matrix.update(zip(batch, mat, strict=True))
            if not start % 100:
                print(start, len(texts), flush=True)
    finally:
        provider.close()
    return prepared, unit, Cosine(matrix), pin


def settings(engine, q, target, pool, index, baseline, extended):
    standard = target | dict(list(pool.items())[:2])
    ranked = rank_for(engine, q, standard, index)
    yield "ranked", standard, ranked
    if not extended:
        return
    yield "reverse", standard, list(reversed(ranked))
    fixed = list(
        dict.fromkeys(
            "T" if k.startswith("T") else k
            for k in (ranked if baseline is None else baseline)
        )
    )
    yield (
        "fixed_source",
        standard,
        [k for slot in fixed for k in (target if slot == "T" else [slot])],
    )
    for name, other in (
        ("none", {}),
        ("four", pool),
        (
            "strong",
            dict(list(pool.items())[:2]) | {"C4": (q + " 请另行核实来源。") * 4},
        ),
    ):
        blocks = target | other
        yield name, blocks, rank_for(engine, q, blocks, index)


def execute(root, out, cache):
    prepared, unit, index, pin = prepare(root, cache)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    slices = []
    for d, b, pool, arms in prepared:
        for j, q in enumerate(d["questions"]):
            anchor = b["diagnosis"][j]["evidence"]
            proof = b["proven"][j]
            baseline = {}
            for i, (r, target) in enumerate(arms):
                meta = {
                    "family": d["id"],
                    "role": j,
                    "arm": r["id"],
                    "mechanism": r["mechanism"],
                    "status": r["state"],
                    "changed": int(r["text"] != d["text"]),
                    "han": len([v for v in r["text"] if "\u4e00" <= v <= "\u9fff"]),
                }
                for engine in ENGINES:
                    for name, blocks, rank in settings(
                        engine, q, target, pool, index, baseline.get(engine), i <= 1
                    ):
                        if not i and name == "ranked":
                            baseline[engine] = rank
                        for budget in (120, 256, 512):
                            parts, used = packed(unit, blocks, rank, budget)
                            rows.append(
                                meta
                                | {
                                    "engine": engine,
                                    "scenario": name,
                                    "budget": budget,
                                    "used": used,
                                }
                                | metrics(blocks, rank, parts, anchor, proof, r["text"])
                            )
                for cutter, width in (
                    ("fixed", 120),
                    ("window", 120),
                    ("paragraph", 120),
                    ("paragraph", 256),
                ):
                    source = {
                        f"T{n}": s
                        for n, s in enumerate(unit.chunks(r["text"], width, cutter))
                        if s.strip()
                    }
                    blocks = source | dict(list(pool.items())[:2])
                    ranked = rank_for("GE-02", q, blocks, None)
                    for cutoff in (1, 3, 10):
                        rank = ranked[:cutoff]
                        parts, used = packed(unit, blocks, rank, 256)
                        slices.append(
                            meta
                            | {
                                "cutter": cutter,
                                "width": width,
                                "cutoff": cutoff,
                                "used": used,
                            }
                            | metrics(blocks, rank, parts, anchor, proof, r["text"])
                        )
        if int(d["id"][1:]) % 20 == 0:
            print(d["id"], len(rows), len(slices), flush=True)
    dest = out.parent / "24_多来源竞争与切片实验"
    dest.mkdir(exist_ok=True)
    write(out / "env-grid.csv", rows)
    write(dest / "env-slices.csv", slices)
    write(
        out / "env-engine-summary.csv",
        summarize(rows, ("engine", "scenario", "budget")),
    )
    write(
        dest / "env-slice-summary.csv", summarize(slices, ("cutter", "width", "cutoff"))
    )
    result = {
        "families": len(prepared),
        "candidates": sum(len(arms) - 1 for _, _, _, arms in prepared),
        "positions": len(rows),
        "slices": len(slices),
        "vectors": len(index.matrix),
        "pin": pin,
        "generation_calls": 0,
    }
    save(out / "env-summary.json", result)
    return result


def summarize(rows, keys):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    results = []
    for key, group in groups.items():
        orig = {(r["family"], r["role"]): r for r in group if r["mechanism"] == "noop"}
        edits = [r for r in group if r["mechanism"] != "noop"]
        ds = [r["complete"] - orig[r["family"], r["role"]]["complete"] for r in edits]
        summary = dict(zip(keys, key, strict=True)) | {
            "original": len(orig),
            "pairs": len(ds),
            "win": ds.count(1),
            "loss": ds.count(-1),
            "tie": ds.count(0),
        }
        for k in (
            "hit1",
            "hit3",
            "recall3",
            "rr",
            "ndcg3",
            "complete",
            "minimal",
            "minimal_absent",
            "minimal_fracture",
        ):
            vals = [r[k] for r in orig.values() if r[k] is not None]
            summary[k + "_n"] = len(vals)
            summary[k + "_mean"] = sum(vals) / len(vals) if vals else None
        results.append(summary)
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("bt004", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("cache", type=Path)
    args = p.parse_args()
    print(execute(args.bt004, args.output, args.cache))
