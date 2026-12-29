"""BT004-C03 and C05. Local visible-query span audit. No production hooks."""

import argparse
import hashlib
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from scripts.bt2_environment import model_provider, rank_for
from scripts.bt2_rank_audit import save, write
from scripts.bt3_env import rivals
from scripts.fix001_mechanism import Cosine
from scripts.rd2_audit225 import read

CUTTERS = ("fixed", "window", "paragraph", "heading", "semantic")
BUDGETS = (120, 256, 512, 1024, 2048)
ENGINES = tuple(f"GE-0{i}" for i in range(1, 7))


def identity(text):
    return hashlib.sha256(text.encode()).hexdigest()


def load_docs(root):
    docs = read(next(root.glob("31_*/history.json")))
    old = root.parent / "GEO-CORE-BREAKTHROUGH-003"
    folder = next(old.glob("11_*/v5"))
    records = []
    for d in docs:
        b = read(folder / (d["id"] + ".json"))
        if (b["id"], b["original"], b["questions"]) != (
            d["id"],
            d["text"],
            d["questions"],
        ):
            raise ValueError("visible projection changed")
        arms = {"original": d["text"]}
        if b["selected_id"] != "noop":
            (r,) = [r for r in b["candidates"] if r["id"] == b["selected_id"]]
            if not (
                r["eligible"]
                and r["rankable"]
                and r["gate"] == "PASS"
                and r["wp13"]
                and r["proof"]["state"] == "AUTO_PASS"
                and r["text"] != d["text"]
            ):
                raise ValueError("unqualified historical choice")
            arms["selected"] = r["text"]
        graph = read(next(root.glob("05_*/graphs/" + d["id"] + ".json")))
        b["proven"] = []
        for q, binding in zip(d["questions"], graph["bindings"], strict=True):
            if q != binding["question"]:
                raise ValueError("graph query mismatch")
            proof = (
                [d["text"][a:z] for a, z in binding["minimal_evidence"]]
                if binding["status"] == "FULLY_SUPPORTED"
                else []
            )
            if any(not v for v in proof):
                raise ValueError("invalid minimal evidence")
            b["proven"].append(proof)
        records.append((d, b, arms))
    if len(records) != 200 or sum(len(a) == 2 for _, _, a in records) != 19:
        raise ValueError("projection incomplete")
    return docs, records


def sentences(s):
    starts = [0] + [m.end() for m in re.finditer(r"[。！？!?；;]+[”」』]?|\n+", s)]
    return [s[a:b] for a, b in zip(starts, starts[1:] + [len(s)], strict=True) if a < b]


class Units:
    def __init__(self, tok):
        self.tok = tok
        tok.no_padding()
        tok.no_truncation()
        self.offsets = lru_cache(maxsize=40000)(self.offsets)

    def offsets(self, text):
        return self.tok.encode(text, add_special_tokens=False).offsets

    def count(self, text):
        return len(self.offsets(text))

    def prefix(self, s, width):
        offsets = self.offsets(s)
        if len(offsets) <= width:
            return s
        end = offsets[width - 1][1]
        while end and self.count(s[:end]) > width:
            end -= 1
        if end == 0:
            raise ValueError(
                "a code point cannot be represented under this token budget"
            )
        return s[:end]

    def fixed(self, text, width, overlap=False):
        while text:
            part = self.prefix(text, width)
            yield part
            if part == text:
                break
            advance = len(part)
            if overlap:
                advance = max(1, self.offsets(part)[int(self.count(part) * 0.75)][0])
            text = text[advance:]

    def chunks(self, text, width, kind, vectors=None):
        if kind in ("fixed", "window"):
            return list(self.fixed(text, width, kind == "window"))
        if kind == "paragraph":
            sections = re.split(r"(?<=\n)", text)
        elif kind == "heading":
            sections = re.split(
                r"(?m)(?=^(?:#{1,6}\s|【[^】]{1,32}】|第[一二三四五六七八九十0-9]+[章节]|[一二三四五六七八九十]+、|[^\n。！？]{1,24}[:：]\s*$))",
                text,
            )
        elif kind == "semantic":
            ss = sentences(text)
            sections = []
            for i, s in enumerate(ss):
                if (
                    not i
                    or np.dot(vectors[s], vectors[ss[i - 1]]) < 0.60
                    or self.count(sections[-1] + s) > width
                ):
                    sections.append(s)
                else:
                    sections[-1] += s
        else:
            raise ValueError(kind)
        chunks = []
        for part in sections:
            if part:
                chunks.extend(self.fixed(part, width))
        if "".join(chunks) != text or any(
            self.count(chunk) > width for chunk in chunks
        ):
            raise ValueError("token split lost source text or exceeded budget")
        return chunks


def adversaries(doc, docs, q):
    pool = rivals(doc, docs, 4)
    # Synthetic stress documents contain no factual answer. The strong distractor repeats the query.
    return {
        "standard": dict(list(pool.items())[:2]),
        "more": pool,
        "none": {},
        "strong": dict(list(pool.items())[:2]) | {"C4": (q + " 需要核查来源。") * 5},
        "unanswerable": dict(list(pool.items())[:2])
        | {"C4": "该问题缺少核验材料，本文暂不提供答案。"},
    }


def prepare(root):
    docs, records = load_docs(root)
    provider, pins = model_provider(next((root.parent / "GEO-ENGINE-V4").glob("22_*")))
    units = Units(Tokenizer.from_file(str(provider.tokenizer_path)))
    texts = set()
    for d, _, arms in records:
        for body in arms.values():
            texts.update(sentences(body))
        if len(arms) == 2:
            for q in d["questions"]:
                texts.add(q)
                for pool in adversaries(d, docs, q).values():
                    texts.update(pool.values())
            for body in arms.values():
                texts.update(units.chunks(body, 256, "paragraph"))
    folder = next(root.glob("24_*")) / "local-vectors" / pins["weights"][:16]
    folder.mkdir(parents=True, exist_ok=True)
    keys = sorted(texts, key=lambda t: (units.count(t), t))
    vectors = {}
    # Validate fixed batch composition too. Quantized ONNX can vary slightly with batch peers.
    for start in range(0, len(keys), 4):
        batch = keys[start : start + 4]
        file = folder / (identity("".join(identity(s) for s in batch)) + ".npy")
        if not file.exists():
            mat = np.asarray(provider.embed_texts(batch), dtype=np.float32)
            temp = file.with_suffix(".tmp")
            with temp.open("wb") as f:
                np.save(f, mat)
            temp.replace(file)
        mat = np.load(file, allow_pickle=False)
        if (
            mat.shape != (len(batch), 1024)
            or not np.isfinite(mat).all()
            or not np.allclose(np.linalg.norm(mat, axis=1), 1, atol=1e-5)
        ):
            raise ValueError("invalid vector cache")
        vectors.update(zip(batch, mat, strict=True))
        if start % 100 == 0:
            print(start, len(keys), flush=True)
    provider.close()
    return docs, records, units, vectors, pins


def packed(units, blocks, order, budget):
    remaining = budget
    parts = []
    seen = set()
    for key in order:
        if not remaining:
            break
        s = blocks[key]
        if s in seen or not s.strip():
            continue
        seen.add(s)
        try:
            text = units.prefix(s, remaining)
        except ValueError:
            break
        parts.append((key, text))
        n = units.count(text)
        remaining -= n
        if remaining < 0:
            raise ValueError("token budget exceeded")
        if text != s:
            break
    return parts, budget - remaining


def coverage(needles, parts):
    return (
        sum(any(s in t for t in parts) for s in needles) / len(needles)
        if needles
        else None
    )


def reference(b, i):
    a = b["diagnosis"][i]
    anchor = a["evidence"]
    if anchor and a["span"] and b["original"][slice(*a["span"])] != anchor:
        raise ValueError("historical anchor no longer matches")
    facts = [
        f
        for f in b["relations"]["facts"]
        if f["evidence"] and anchor and f["evidence"] in anchor
    ]
    # Restrict relation diagnostics to explicitly anchored literals from the same source span.
    facts = [
        f
        for f in facts
        if f["source_span"][0] >= a["span"][0] and f["source_span"][1] <= a["span"][1]
    ]
    conditions = {
        s
        for f in facts
        for s in (f.get("condition") or [])
        if isinstance(s, str) and s and s in anchor
    }
    subjects = {
        f["subject"] for f in facts if f.get("subject") and f["subject"] in anchor
    }
    relations = [
        tuple(
            v
            for v in (f.get("subject"), f.get("verb"), f.get("object"))
            if v and v in anchor
        )
        for f in facts
    ]
    return (
        anchor,
        conditions,
        subjects,
        [r for r in relations if len(r) == 3],
        b["proven"][i],
    )


def span_metrics(units, body, blocks, parts, used, ref, all_anchors):
    anchor, conditions, subjects, relations, proof = ref
    source = [v for k, v in blocks.items() if k.startswith("T")]
    targets = [t for k, t in parts if k.startswith("T")]
    hits = [
        i
        for i, (k, t) in enumerate(parts, 1)
        if k.startswith("T") and anchor and anchor in t
    ]
    copies = sum(t.count(anchor) for t in targets) if anchor else None
    present = int(anchor in body) if anchor else None
    return {
        "minimal_complete": int(coverage(proof, targets) == 1) if proof else None,
        "minimal_fracture": int(coverage(proof, source) != 1)
        if proof and all(x in body for x in proof)
        else None,
        "anchor_present": present,
        "fracture": int(not any(anchor in t for t in source)) if present else None,
        "complete": int(bool(hits)) if anchor else None,
        "density": units.count(anchor) / used
        if hits and used
        else 0
        if anchor and used
        else None,
        "position": min(hits, default=None),
        "condition_coverage": coverage(conditions, targets),
        "entity_coverage": coverage(subjects, targets),
        "relation_complete": sum(
            any(all(x in t for x in relation) for t in targets)
            for relation in relations
        )
        / len(relations)
        if relations
        else None,
        "cross_query": coverage(all_anchors, targets)
        if len(all_anchors) == 2
        else None,
        "extra_copies": max(0, copies - 1) if copies is not None else None,
        "used": used,
        "packed_target": int(bool(targets)),
        "competitors": sum(k.startswith("C") for k, _ in parts),
    }


def slice_grid(d, b, arms, units, vectors):
    anchors = [x["evidence"] for x in b["diagnosis"] if x["evidence"]]
    for arm, body in arms.items():
        for kind in CUTTERS:
            for budget in BUDGETS:
                blocks = {
                    f"T{j}": s
                    for j, s in enumerate(units.chunks(body, budget, kind, vectors))
                    if s.strip()
                }
                for i, q in enumerate(d["questions"]):
                    order = rank_for("GE-02", q, blocks, None)
                    parts, used = packed(units, blocks, order, budget)
                    yield dict(
                        family=d["id"],
                        arm=arm,
                        role=i,
                        chunker=kind,
                        budget=budget,
                        chars=len(body),
                        han=len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", body)),
                        tokens=units.count(body),
                        chunks=len(blocks),
                        **span_metrics(
                            units, body, blocks, parts, used, reference(b, i), anchors
                        ),
                    )


def engine_grid(d, b, arms, docs, units, vectors):
    index = Cosine(vectors)
    anchors = [x["evidence"] for x in b["diagnosis"] if x["evidence"]]
    for i, q in enumerate(d["questions"]):
        for engine in ENGINES:
            baseline = None
            for arm, body in arms.items():
                target = {
                    f"T{j}": s
                    for j, s in enumerate(units.chunks(body, 256, "paragraph"))
                    if s.strip()
                }
                for scenario, competitors in adversaries(d, docs, q).items():
                    blocks = target | competitors
                    rank = rank_for(engine, q, blocks, index)
                    settings = {scenario: rank}
                    if scenario == "standard":
                        if arm == "original":
                            baseline = list(
                                dict.fromkeys(
                                    k if k.startswith("C") else "T" for k in rank
                                )
                            )
                        fixed = [
                            k
                            for source in baseline
                            for k in (target if source == "T" else [source])
                        ]
                        settings.update(
                            fixed_source=fixed,
                            competitor_first=sorted(
                                rank, key=lambda k: k.startswith("T")
                            ),
                            reverse=list(reversed(rank)),
                        )
                    for name, order in settings.items():
                        if len(order) != len(set(order)) or not set(order) <= set(
                            blocks
                        ):
                            raise ValueError(
                                (d["id"], i, engine, arm, name, order, list(blocks))
                            )
                        for budget in BUDGETS:
                            parts, used = packed(units, blocks, order, budget)
                            yield dict(
                                family=d["id"],
                                arm=arm,
                                role=i,
                                engine=engine,
                                setting=name,
                                budget=budget,
                                ranked_count=len(order),
                                source_count=len(blocks),
                                first_target=next(
                                    (
                                        j
                                        for j, k in enumerate(order, 1)
                                        if k.startswith("T")
                                    ),
                                    None,
                                ),
                                **span_metrics(
                                    units,
                                    body,
                                    blocks,
                                    parts,
                                    used,
                                    reference(b, i),
                                    anchors,
                                ),
                            )


def aggregate(rows, keys):
    from collections import defaultdict

    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    results = []
    for key, group in groups.items():
        original = {
            (r["family"], r["role"]): r for r in group if r["arm"] == "original"
        }
        ds = []
        for r in group:
            if r["arm"] != "selected":
                continue
            a = original[r["family"], r["role"]]
            if None not in (a["complete"], r["complete"]):
                ds.append(r["complete"] - a["complete"])
        result = dict(zip(keys, key, strict=True)) | {
            "originals": len(original),
            "pairs": len(ds),
            "win": ds.count(1),
            "loss": ds.count(-1),
            "tie": ds.count(0),
        }
        for metric in (
            "minimal_complete",
            "minimal_fracture",
            "fracture",
            "complete",
            "density",
            "position",
            "condition_coverage",
            "entity_coverage",
            "relation_complete",
            "cross_query",
            "extra_copies",
        ):
            vals = [r[metric] for r in original.values() if r[metric] is not None]
            result[metric + "_n"] = len(vals)
            result[metric + "_mean"] = sum(vals) / len(vals) if vals else None
        results.append(result)
    return results


def run(root):
    from scripts.bt3_env_verify import verify

    docs, records, units, vectors, pins = prepare(root)
    out = next(root.glob("24_*"))
    eng = next(root.glob("21_*"))
    slices = []
    engines = []
    for d, b, arms in records:
        slices.extend(slice_grid(d, b, arms, units, vectors))
        if len(arms) > 1:
            engines.extend(engine_grid(d, b, arms, docs, units, vectors))
        if int(d["id"][1:]) % 20 == 0:
            print(d["id"], len(slices), len(engines), flush=True)
    write(out / "slices-grid.csv", slices)
    write(eng / "slices-engines.csv", engines)
    write(out / "slices-aggregate.csv", aggregate(slices, ("chunker", "budget")))
    write(
        eng / "slices-engine-aggregate.csv",
        aggregate(engines, ("engine", "setting", "budget")),
    )
    old = verify(Path("research/review/core-breakthrough003"))
    save(
        eng / "slices-summary.json",
        {
            "engines": list(ENGINES),
            "budgets": list(BUDGETS),
            "cutters": list(CUTTERS),
            "families": len(records),
            "selected": sum(len(a) == 2 for _, _, a in records),
            "positions": len(slices),
            "engine_positions": len(engines),
            "bge": pins,
            "embeddings": len(vectors),
            "legacy": old,
            "new_generation_calls": 0,
            "production": False,
        },
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    run(ap.parse_args().root)
