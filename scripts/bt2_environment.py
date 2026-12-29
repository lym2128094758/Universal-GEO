"""BT-11 historical environment replay. Target text, hidden labels, and vectors stay local."""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter

import numpy as np

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import order, profile, proxy, retrieve
from geo.document_processing.knowledge_chunking import TOKENS
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.studio.engine_v4_oava import render_oava
from geo.studio.rd4_workbench import SCOPE
from scripts.bt_infer import peers
from scripts.engine_v2_width import write
from scripts.fix001_mechanism import BUDGETS, Cosine
from scripts.fix001_panorama_review import chosen
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade
from scripts.v4_environments import Setting, chunks, target

VERSION = "BT11.1"
NATURAL = (
    "F018",
    "F043",
    "F046",
    "F049",
    "F059",
    "F066",
    "F076",
    "F125",
    "F136",
    "F160",
    "F180",
)
ENGINES = ("GE-01", "GE-02", "GE-03", "RRF", "GE-04", "GE-05", "GE-06")
SPARSE = ("GE-02", "GE-05", "GE-06")
PROBE = ("F018", "F066")
PLAN = {
    "model_calls": "cache replay plus distinct bounded CPU prompts from two families",
    "revision": VERSION,
    "natural_families": list(NATURAL),
    "budgets": list(BUDGETS),
    "prior_r1": "historical FIX-10 first two per topic. Repack archived dense ranks",
    "data_scope": "historic FIX-001 and V4-R1 only. Descriptive study",
}


def configuration():
    settings = {}
    for engine in ENGINES:
        for budget in BUDGETS:
            s = Setting(engine="GE-04" if engine == "RRF" else engine, budget=budget)
            settings[f"{engine}:{budget}:paragraph:ranked:2"] = (engine, s, "same")
    for chunker in ("sentence", "stride"):
        for budget in BUDGETS:
            s = Setting(chunker=chunker, budget=budget)
            if chunker == "stride":
                s = replace(s, width=220, overlap=48)
            for ordinal in ("ranked", "competitor_first"):
                key = f"GE-02:{budget}:{chunker}:{ordinal}:2"
                settings[key] = ("GE-02", replace(s, order=ordinal), "same")
    for engine in SPARSE:
        for budget in (256, 512):
            for rivals in (0, 4):
                key = f"{engine}:{budget}:paragraph:ranked:{rivals}"
                settings[key] = (
                    engine,
                    Setting(engine=engine, budget=budget, competitors=rivals),
                    "same",
                )
    for budget in (120, 256, 512):
        for order_name in ("competitor_first", "reverse", "packed_rotate"):
            key = f"GE-02:{budget}:paragraph:{order_name}:2"
            if order_name == "packed_rotate":
                settings[key] = ("GE-02", Setting(budget=budget), "rotate")
            else:
                settings[key] = (
                    "GE-02",
                    Setting(budget=budget, order=order_name),
                    "same",
                )
    return settings


def reorder_packed(snap, kind):
    if kind == "same" or len(snap["parts"]) <= 1:
        return snap
    if kind != "rotate":
        raise ValueError("unknown packing transform")
    labels = sorted(snap["parts"], key=int)
    perm = labels[1:] + labels[:1]
    return snap | {
        name: {i: snap[name][j] for i, j in zip(labels, perm, strict=True)}
        for name in ("parts", "roles")
    }


def pack_ranked(ranked, blocks, setting, post):
    if not set(ranked) <= set(blocks) or len(ranked) != len(set(ranked)):
        raise ValueError("rank could not be traced to one source per chunk")
    if setting.order == "competitor_first":
        ranked = sorted(ranked, key=lambda k: k.startswith("T"))
    elif setting.order == "reverse":
        ranked = list(reversed(ranked))
    seen = set()
    passages = []
    for code in ranked:
        text = blocks[code]
        if text in seen:
            continue
        seen.add(text)
        passages.append(Passage(code, text))
    packed = pack(passages, setting.budget, Packing.TOKEN_TRUNCATION)
    visible = [r for r in packed["trace"] if r["passage_byte_span"]]
    by = {str(i): r for i, r in enumerate(visible, 1)}
    parts = {
        i: blocks[r["passage_id"]].encode()[: r["passage_byte_span"][1]].decode()
        for i, r in by.items()
    }
    if sum(len(TOKENS.findall(x)) for x in parts.values()) != packed["used"]:
        raise ValueError("pack units drift")
    return reorder_packed(
        {
            "parts": parts,
            "roles": {i: r["passage_id"] for i, r in by.items()},
            "used": packed["used"],
            "truncated": int(any(r["reason"] == "TOKEN_PREFIX" for r in visible)),
            "condition": "ranked",
        },
        post,
    )


def make_queries(doc, refs, private_peers):
    vals = {}
    for split_name in ("design", "hidden"):
        for i, ref in enumerate(refs[split_name][:2]):
            ref = dict(ref)
            ref["role_kind"] = "condition" if SCOPE.search(ref["query"]) else "general"
            a, b = ref["source_range"]
            if doc["text"][a:b] != ref["fact"]:
                raise ValueError("source drift")
            vals[f"{split_name}{i}"] = ref
    if doc["id"] in PROBE:
        marker = "历史对照虚构实体 BT11" + doc["id"]
        if any(marker in t for t in (doc["text"], *private_peers.values())):
            raise ValueError("unanswerable collision")
        vals["negative"] = {
            "answers": [],
            "fact": None,
            "context": "",
            "role_kind": "synthetic_negative",
            "query": f"{marker}的登记日期是什么？",
        }
    return vals


def make_variants(doc, saved):
    versions = saved["versions"]
    t = doc["text"]
    if t != versions["B0"]:
        raise ValueError("wrong baseline")
    result = {k: versions[k] for k in ("B0", "B1", "B8", "B9", "rawGEO")}
    rows = [
        r
        for r in saved["preview"]["candidates"]
        if r["eligible"] and r["operation"] == "E06"
    ]
    if rows:
        (r,) = rows
        a, b = r["ranges"][0]
        (q,) = r["targets"]
        if r["text"] != render_oava(t, "E06", [(a, b)], q):
            raise ValueError("wrong short-answer replay")
        result["SAFE_E06"] = r["text"]
        # Presentation-only control with the same source sentence in the same place.
        result["NO_ECHO"] = t[:a] + "\n\n" + t[a:b] + "\n\n" + t[b:]
    return result


def model_provider(v4_root):
    model = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    weights, tokens = model / "model_quantized.onnx", model / "tokenizer.json"
    expected = read(v4_root / "software.json")["models"]
    if (
        file_hash(weights) != expected["bge"]
        or file_hash(tokens) != expected["bge_tokenizer"]
    ):
        raise ValueError("unbound dense artifact")
    return (
        LocalOnnxEmbedding(weights, tokens, provider_version=REVISION, batch_size=4),
        {
            "version": REVISION,
            "weights": expected["bge"],
            "tokenizer": expected["bge_tokenizer"],
        },
    )


def rank_for(engine, q, blocks, index):
    if engine == "RRF":
        return [item["key"] for item in rank(q, blocks, index)["rrf"]]
    return order(
        profile(engine, competitor_count=sum(k.startswith("C") for k in blocks)),
        q,
        blocks,
        index,
    )[0]


def token_count(s):
    return len(TOKENS.findall(s))


def position(ref, t, blocks, snap):
    atom = ref["fact"]
    used = snap["used"]
    spans = target(snap)
    score = grade(spans, ref)
    rank_positions = [
        int(k)
        for k, v in snap["parts"].items()
        if snap["roles"][k].startswith("T") and atom and atom in v
    ]
    target_tokens = sum(token_count(s) for _, s in spans)
    original_loc = t.find(atom) if atom else -1
    literal_query_location = t.find(ref["query"])
    return {
        "primary_fact": score["hit"],
        "required_facts": score["joint"],
        "qualifier_bound": score["conditional"],
        "answer_string": score["answer"],
        "context_complete": score["context"],
        "evidence_rank": min(rank_positions, default=None),
        "rank_has_literal": int(bool(rank_positions)) if atom else None,
        "boundary_excludes_fact": int(
            atom in t
            and not any(atom in v for k, v in blocks.items() if k.startswith("T"))
        )
        if atom
        else None,
        "first_fact_offset": original_loc if original_loc >= 0 else None,
        "query_evidence_distance": abs(original_loc - literal_query_location)
        if original_loc >= 0 and literal_query_location >= 0
        else None,
        "lexical_proxy": round(proxy(ref["query"], snap), 8),
        "body_fact_copies": t.count(atom) if atom else None,
        "packed_fact_copies": sum(s.count(atom) for _, s in spans) if atom else None,
        "used": used,
        "target_units": target_tokens,
        "competitor_units": used - target_tokens,
        "sources": len(
            {k if k.startswith("C") else "T" for k in snap["roles"].values()}
        ),
        "last_truncated": snap["truncated"],
    }


def generation_jobs(family, versions, refs, snaps):
    monitored = {
        "F018": ("B0", "SAFE_E06"),
        "F066": ("B1", "B8"),
    }
    if family not in monitored:
        return []
    panel = {
        "GE-02:256:paragraph:ranked:2",
        "GE-02:256:paragraph:packed_rotate:2",
        (
            "GE-04:256:paragraph:ranked:2"
            if family == "F018"
            else "GE-02:512:sentence:ranked:2"
        ),
    }
    return [
        {
            "panel": "new_crossed",
            "family": family,
            "role": role,
            "arm": arm,
            "setting": key,
            "snapshot": snap
            | {"condition": "negative" if role == "negative" else "ranked"},
            "ref": refs[role],
        }
        for (role, arm, key), snap in snaps.items()
        if arm in monitored[family]
        and role in ("hidden0", "hidden1", "negative")
        and key in panel
        and (role != "negative" or key == "GE-02:256:paragraph:ranked:2")
    ]


def analyze_family(doc, docs, versions, refs, config, provider):
    started = perf_counter()
    tables = {}
    by_text = {}
    for variant in versions.values():
        for name in ("paragraph", "sentence", "stride"):
            s = Setting(
                chunker=name,
                width=220 if name == "stride" else 450,
                overlap=48 if name == "stride" else 0,
            )
            for rivals in (0, 2, 4):
                cache_key = (variant, name, rivals)
                if cache_key not in by_text:
                    base = chunks(variant, s)
                    by_text[cache_key] = base | peers(doc, docs, rivals)
    fitting = {x["query"] for x in refs.values()} | {
        t
        for (v, chunker, n), texts in by_text.items()
        if chunker == "paragraph" and n == 2
        for t in texts.values()
    }
    strings = sorted(fitting, key=lambda t: (len(t), t))
    vectors = np.asarray(provider.embed_texts(strings), dtype=np.float32)
    if vectors.shape != (len(strings), 1024) or not np.isfinite(vectors).all():
        raise ValueError("invalid BGE matrix")
    embedding_seconds = perf_counter() - started
    index = Cosine(dict(zip(strings, vectors, strict=True)))
    ranks = {}
    snapshots = {}
    rows = []
    for role, ref in refs.items():
        for arm, body in versions.items():
            for key, (engine, st, post) in config.items():
                block = by_text[(body, st.chunker, st.competitors)]
                rank_key = (body, role, engine, st.chunker, st.competitors)
                if rank_key not in ranks:
                    ranks[rank_key] = rank_for(engine, ref["query"], block, index)
                snap_key = rank_key + (st.budget, st.order, post)
                if snap_key not in tables:
                    tables[snap_key] = pack_ranked(ranks[rank_key], block, st, post)
                snap = tables[snap_key]
                # Independent check that the original local API produces the same historical baseline packet.
                if key == "GE-02:256:paragraph:ranked:2":
                    control = retrieve(
                        profile("GE-02", competitor_count=2, budget=256),
                        ref["query"],
                        block,
                    )
                    assert all(
                        snap[k] == control[k] for k in ("parts", "roles", "used")
                    )
                rows.append(
                    {
                        "panel": "historical_fix11",
                        "family": doc["id"],
                        "role": role,
                        "question_kind": ref["role_kind"],
                        "arm": arm,
                        "setting": key,
                        "engine": engine,
                        "budget": st.budget,
                        "split": st.chunker,
                        "pre_order": st.order,
                        "post_order": post,
                        "competitors": st.competitors,
                        "text_changed": int(body != doc["text"]),
                        "extra_units": token_count(body) - token_count(doc["text"]),
                        "named_refs": len(ref.get("qualifiers", [])),
                        "dense_origin": "new_local_cpu"
                        if engine in ("RRF", "GE-03", "GE-04")
                        else "",
                        **position(ref, body, block, snap),
                    }
                )
                if doc["id"] in PROBE:
                    snapshots[role, arm, key] = snap
    return {
        "rows": rows,
        "dense_positions": len(strings),
        "dense_seconds": embedding_seconds,
        "jobs": generation_jobs(doc["id"], versions, refs, snapshots),
    }


def archived_ranks(v4_root, source, output):
    private = read(source / "design-local.json")
    dense = read(source / "dense-lock.json")
    imprint = read(source / "design-lock.json")
    inputs = read(v4_root / "protocol-v2-r1.json")["inputs"]
    assert imprint["input"] == inputs and imprint["panel"] == file_hash(
        source / "design-local.json"
    )
    assert imprint["choices"] == file_hash(v4_root / "selection-lock.json")
    assert all(file_hash(v4_root / "sealed" / name) == h for name, h in inputs.items())
    docs = read(v4_root / "sealed/design.json")
    labels = read(v4_root / "sealed/hidden-local.json")
    table = []
    prompt_rows = []
    for d in docs:
        family = d["id"]
        if family not in private:
            continue
        prog = source / "dense" / (family + ".json")
        assert file_hash(prog) == dense[family]
        record = read(prog)
        assert record["design"] == file_hash(source / "design-lock.json")
        for role, ref in enumerate(labels[family]["hidden"][:2]):
            for arm in ("original", "A3"):
                body = private[family]["variants"][arm]
                block = chunks(body, Setting()) | peers(d, docs, 2)
                saved = record["ranks"][str(role)][arm]
                for engine, key in (
                    ("GE-03", "GE-03"),
                    ("GE-04", "GE-04"),
                    ("RRF", "rrf_only"),
                ):
                    for b in (120, 256, 512, 1024, 2048):
                        st = Setting(budget=b)
                        snap = pack_ranked(saved[key], block, st, "rotate")
                        g = grade(target(snap), ref)
                        table.append(
                            {
                                "panel": "r1_reused_dense",
                                "family": family,
                                "arm": arm,
                                "role": role,
                                "engine": engine,
                                "budget": b,
                                "post_order": "rotate",
                                "hit": g["hit"],
                                "complete": g["joint"],
                                "used": snap["used"],
                            }
                        )
                    # Keep the exact packet for historical scale and dense effects, then check its cache binding.
                    if role == 0 and private[family]["slot"] == 1:
                        st = Setting(budget=256)
                        snap = pack_ranked(saved[key], block, st, "same")
                        if engine != "RRF":
                            prompt_rows.append(
                                {
                                    "panel": "archived_scale_dense",
                                    "family": family,
                                    "arm": arm,
                                    "role": "hidden0",
                                    "setting": engine,
                                    "snapshot": snap,
                                    "ref": ref,
                                }
                            )
                if role == 0:
                    snap = retrieve(
                        profile("GE-02", budget=256, competitor_count=2),
                        ref["query"],
                        block,
                    )
                    prompt_rows.append(
                        {
                            "panel": "archived_scale_bm25",
                            "family": family,
                            "arm": arm,
                            "role": "hidden0",
                            "setting": "GE-02",
                            "snapshot": snap,
                            "ref": ref,
                        }
                    )
    assert len(table) == 2 * 3 * 5 * 21
    write(output / "bt11-dense-repacked.csv", table)
    return prompt_rows


def study(fix, v4, output, public=None):
    root = next(fix.glob("17_*"))
    v4_root = next(v4.glob("22_*"))
    source = next(fix.glob("19_*"))
    config = configuration()
    output.mkdir(parents=True, exist_ok=True)
    prereg = read(root / "preregistration.json")
    assert all(file_hash(root / "sealed" / n) == h for n, h in prereg["inputs"].items())
    docs = read(root / "sealed/design.json")
    labels = read(root / "sealed/hidden-local.json")
    provider, model = model_provider(v4_root)
    lock = freeze(
        output,
        {
            "retrieval-plan.json": PLAN
            | {
                "model": model,
                "conditions": {
                    k: [e, asdict(s), order_] for k, (e, s, order_) in config.items()
                },
                "r1": file_hash(source / "dense-lock.json"),
                "fix001_selected": file_hash(root / "selection-lock.json"),
                "code": file_hash(Path(__file__)),
            }
        },
    )
    rows = []
    jobs = []
    costs = []
    try:
        for d in docs:
            k = d["id"]
            if k not in NATURAL:
                continue
            if (output / "STOP").exists():
                return
            f = output / "replay-private" / (k + ".json")
            if not f.exists():
                versions = make_variants(d, chosen(root, k))
                ref = make_queries(d, labels[k], peers(d, docs, 4))
                result = analyze_family(d, docs, versions, ref, config, provider)
                freeze(f.parent, {f.name: result | {"lock": lock}})
            data = read(f)
            assert data["lock"] == lock
            rows += data["rows"]
            jobs += data["jobs"]
            costs.append(
                {
                    "family": k,
                    "strings": data["dense_positions"],
                    "seconds": data["dense_seconds"],
                    "device": "CPUExecutionProvider",
                }
            )
            print(
                k,
                len(data["rows"]),
                data["dense_positions"],
                round(data["dense_seconds"], 3),
                flush=True,
            )
    finally:
        provider.close()
    restored = archived_ranks(v4_root, source, output)
    pos = Counter((r["family"], r["role"], r["arm"], r["setting"]) for r in rows)
    assert set(pos.values()) == {1} and len({k[0] for k in pos}) == len(NATURAL)
    write(output / "bt11-grid.csv", rows)
    write(output / "bt11-dense-cost.csv", costs)
    freeze(output, {"answer-jobs-private.json": jobs + restored})
    print(
        "Grid",
        len(rows),
        "Dense strings",
        sum(r["strings"] for r in costs),
        "Historical contexts",
        len(restored),
        "New contexts",
        len(jobs),
        flush=True,
    )
    if public:
        import shutil

        public.mkdir(parents=True, exist_ok=True)
        for name in ("bt11-grid.csv", "bt11-dense-cost.csv", "bt11-dense-repacked.csv"):
            shutil.copyfile(output / name, public / name)


if __name__ == "__main__":
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("prior_fix", type=Path)
    command.add_argument("prior_v4", type=Path)
    command.add_argument("output", type=Path)
    command.add_argument("--public", type=Path)
    a = command.parse_args()
    study(a.prior_fix, a.prior_v4, a.output, a.public)
