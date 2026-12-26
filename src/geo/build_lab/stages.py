"""Read-only E3 via WP06 and a transaction-scoped pgvector index."""

import os
import re
from contextlib import contextmanager
from itertools import pairwise
from pathlib import Path
from random import Random
from statistics import mean
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from geo.application.hybrid_retrieval import tokenize
from geo.document_processing.ir import PASTE_PARSER_VERSION, parse_document
from geo.document_processing.knowledge_chunking import TOKENS
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.provenance import digest

from .contracts import REVISION


def sources(f, a):
    peers = f.competitors | f.co_versions.get(a.id, {})
    return {"target": f.versions.get(a.id, f.article)} | {
        k: peers[k]
        for k in sorted(peers)
        if a.competitors is None or k in a.competitors
    }


def section_chunks(body):
    version = uuid5(NAMESPACE_URL, "lab-section:" + body)
    ir = parse_document(
        body.encode(),
        "markdown",
        version_id=version,
        tenant_id=UUID(int=0),
        source_uri="lab://sections/" + str(version),
        parser_version=PASTE_PARSER_VERSION,
    )
    boundaries = sorted(
        {0, len(body)}
        | {
            b.source_start
            for b in ir.blocks
            if b.heading_level and b.source_start is not None
        }
    )
    return [body[a:b] for a, b in pairwise(boundaries)]


def chunks(f, a):
    out = {}
    for key, body in sources(f, a).items():
        if a.split == "fixed":
            parts = [body[i : i + a.width] for i in range(0, len(body), a.width)]
        elif a.split == "section":
            parts = section_chunks(body)
        else:
            parts = re.split(
                r"(?<=[。；！？!?])|\n+" if a.split == "sentence" else r"\n+", body
            )
        out.update({f"{key}/{i}": t for i, t in enumerate(parts) if t.strip()})
    return out


def question(c, f, q):
    return " ".join(t.text for t in f.queries) if c.kind == "joint_query" else q.text


@contextmanager
def index_for(c):
    if not c.dense:
        yield None
        return
    from geo.infrastructure.llm.local_models import LocalOnnxEmbedding

    url = make_url(
        os.environ.get(
            "GEO_DATABASE_URL",
            "postgresql+psycopg://geo_studio@127.0.0.1:55631/geo_offline",
        )
    )
    if (
        url.drivername != "postgresql+psycopg"
        or url.host not in {"127.0.0.1", "localhost", "::1"}
        or url.query
    ):
        raise ValueError("offline PostgreSQL required")
    model_dir = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    engine = create_engine(url)
    provider = LocalOnnxEmbedding(
        model_dir / "model_quantized.onnx",
        model_dir / "tokenizer.json",
        provider_version=REVISION,
    )
    try:
        corpus = {question(c, f, q) for f in c.selected for q in f.queries}
        corpus.update(
            t
            for f in c.selected
            for a in c.arms
            if a.ranker != "bm25"
            for t in chunks(f, a).values()
        )
        with engine.begin() as db:
            yield LocalIndex(db, provider, corpus, storage="vector")
    finally:
        provider.close()
        engine.dispose()


def f1(query, body):
    x, y = set(tokenize(query)), set(tokenize(body))
    return 2 * len(x & y) / max(1, len(x) + len(y))


def choose(method, query, items):
    if method == "off" or not items:
        return None
    return (
        next(iter(items))
        if method == "first"
        else max(items, key=lambda i: f1(query, items[i]))
    )


def e2(c, f, q, a):
    pool = sources(f, a)
    if len(pool) < 2:
        raise ValueError("no competing source")
    order = sorted(pool)
    text = question(c, f, q)
    Random(f"{c.seed}/{f.id}/{q.id}").shuffle(order)
    trials = []
    for base in (order, order[::-1]):
        for i in range(len(base)):
            seq = base[i:] + base[:i]
            selected = choose(a.generation, text, {k: pool[k] for k in seq})
            trials.append(
                {
                    "order": seq,
                    "position": seq.index("target") + 1,
                    "picked": selected,
                    "target": int(selected == "target"),
                }
            )
    first, last = [
        mean(r["target"] for r in trials if r["position"] == pos)
        for pos in (1, len(pool))
    ]
    return {
        "generation": "SIMULATED_SELECTOR",
        "trials": trials,
        "position_bias": abs(first - last),
        "mock_selection": mean(r["target"] for r in trials),
        "target_rr": None,
        "evidence_coverage": coverage(q, [pool["target"]]),
    }


def coverage(q, visible):
    if not q.gold:
        return None
    return mean(any(t in text for text in visible) for t in q.gold)


def e3(c, f, q, a, index):
    docs = chunks(f, a)
    text = question(c, f, q)
    dense = index if a.ranker != "bm25" else None
    scores = rank(text, docs, dense)
    retrieved = [r["key"] for r in scores[a.ranker]][: a.top_k]
    ordered = (
        sorted(retrieved, key=lambda k: -f1(text, docs[k]))
        if a.reranker == "token_f1"
        else retrieved
    )
    packed = pack(
        [
            Passage(k, docs[k], role="target" if k.startswith("target/") else "other")
            for k in ordered
        ],
        a.budget,
        Packing.TOKEN_TRUNCATION,
    )
    visible = {
        t["passage_id"]: docs[t["passage_id"]]
        .encode()[: t["passage_byte_span"][1]]
        .decode()
        for t in packed["trace"]
        if t["passage_byte_span"] and t["loaded_tokens"]
    }
    chosen = choose(a.generation, text, visible)

    def position(seq):
        return next((i for i, k in enumerate(seq, 1) if k.startswith("target/")), None)

    before, after = position(retrieved), position(ordered)
    return {
        "ranker": a.ranker,
        "retrieved": retrieved,
        "reranker": a.reranker,
        "reranked": ordered,
        "delta_rank": before - after if before and after else None,
        "target_rr": 1 / after if after else 0,
        "budget": a.budget,
        "tokens": packed["used"],
        "tokenizer": packed["version"],
        "context_hash": digest(list(visible.items())),
        "context_keys": list(visible),
        "generation": "NOT_RUN" if a.generation == "off" else "SIMULATED_SELECTOR",
        "picked": chosen,
        "mock_selection": int(chosen.startswith("target/")) if chosen else None,
        "evidence_coverage": coverage(
            q, [v for k, v in visible.items() if k.startswith("target/")]
        ),
        "vector_snapshot": dense.snapshot if dense else None,
    }


def observe(c, f, q, a, index):
    body = f.versions.get(a.id, f.article)
    row = {
        "family": f.id,
        "query_id": q.id,
        "arm": a.id,
        "industry": f.industry,
        "intent": q.intent,
        "platform": "local",
        "epoch": a.epoch,
        "partition": f.partition,
        "environment": c.environment,
        "source": "OFFLINE_LOCAL" if c.environment != "E2" else "SIMULATED",
        "length": "short" if len(f.article) < 500 else "long",
        "article_digest": digest(body),
        "query_digest": digest(question(c, f, q)),
        "gold_source": q.gold_source,
        "decision_mechanism": "deterministic_rule",
        "exploration_prob": None,
        "evidence": digest(f.evidence_id),
    }
    if c.kind == "planner":
        from geo.build_planning import plan

        # Do not forward the query object, gold spans or eval evidence.
        result = plan(f.planning, a.planner, seed=c.seed)
        return row | {
            "source": result["source"],
            "generation": "NOT_RUN",
            "predicted_gain": result["gain"],
            "operations": result["operations"],
            "solver": a.planner,
            "optimal": result["optimal"],
            "nodes": result["nodes"],
            "stop_reason": result["stop_reason"],
        }
    if c.environment == "E3":
        return row | e3(c, f, q, a, index)
    if c.environment == "E2":
        return row | e2(c, f, q, a)
    from geo.build_planning.reward import signals

    return row | {
        "evidence_coverage": coverage(q, [body]),
        "target_rr": None,
        "generation": "NOT_RUN",
        "flags": signals(f.article, body),
        "tokens": len(TOKENS.findall(body)),
    }
