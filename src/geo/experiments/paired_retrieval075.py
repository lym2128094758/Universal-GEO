"""Same-pool, same-query retrieval comparison with fixed source evidence labels."""

from collections.abc import Mapping
from hashlib import sha256

from geo.application.hybrid_retrieval import TOKENIZER_VERSION, tokenize
from geo.build_planning.local_evaluation import BUDGETS
from geo.experiments.fact_metrics import Evidence, Reference, evaluate
from geo.experiments.local_pilot_retrieval import rank
from geo.experiments.provenance import digest
from geo.verification.evidence_alignment import lexical_form, propositions

VERSION = "geo-paired-retrieval-v1"
METHODS = ("bm25", "bge_m3_pgvector", "rrf", "reranker")
SPLITTER = "paragraph-lines-v1"


def comparison_pools(before, after, competitors):
    if (
        not isinstance(competitors, Mapping)
        or not 1 <= len(competitors) <= 12
        or any(
            not isinstance(key, str)
            or not key.strip()
            or len(key) > 80
            or not isinstance(body, str)
            or not body.strip()
            or len(body) > 20_000
            for key, body in competitors.items()
        )
    ):
        raise ValueError("请提交 1 至 12 个带名称的有限竞争文稿")
    fixed = {f"peer/{key}": body for key, body in sorted(competitors.items())}
    variants = []
    for text in (before, after):
        own = {
            f"target/{index}": paragraph.strip()
            for index, paragraph in enumerate(text.splitlines(), 1)
            if paragraph.strip()
        }
        variants.append(own | fixed)
    if any(
        len(pool) > 128 or sum(map(len, pool.values())) > 100_000 for pool in variants
    ):
        raise ValueError("本机检索对照每组最多 128 段及 10 万字符")
    return tuple(variants)


def _observe(ranks, pool, identifiers):
    result = {}
    for method, ranking in ranks.items():
        hits = []
        for row in ranking:
            key = row["key"]
            text = pool[key]
            length = len(tokenize(text))
            if length:
                facts = {lexical_form(s) for s in propositions(text)}
                # Only the judged article can supply its source assertions.
                # An identical competing sentence has different provenance.
                matched = (
                    frozenset(identifiers[s] for s in facts & identifiers.keys())
                    if key.startswith("target/")
                    else frozenset()
                )
                hits.append(Evidence(key, length, matched))
        reference = Reference(frozenset(identifiers.values()))
        result[method] = {
            "ranking": [r["key"] for r in ranking],
            "budgets": {
                str(budget): evaluate(hits, reference, k=5, budget=budget)
                for budget in BUDGETS
            },
        }
    return result


def paired(before, after, query, competitors, required, *, index=None, reranker=None):
    if reranker is not None and reranker.is_mock:
        raise ValueError("模拟重排必须使用独立实验对照")
    if not isinstance(query, str) or not query.strip() or len(query) > 256:
        raise ValueError("请填写 256 字以内的查询")
    if (
        not isinstance(required, list)
        or not 1 <= len(required) <= 20
        or any(
            not isinstance(phrase, str) or not phrase.strip() or len(phrase) > 1000
            for phrase in required
        )
    ):
        raise ValueError("请提交 1 至 20 条原稿中的必要证据")
    source = {lexical_form(s) for s in propositions(before)}
    keys = {lexical_form(phrase) for phrase in required}
    if "" in keys or not keys <= source:
        raise ValueError("必要证据须逐句定位在同一原稿")
    identifiers = {k: sha256(k.encode()).hexdigest() for k in keys}
    original, revised = comparison_pools(before, after, competitors)

    def measure(pool):
        ranks = rank(query, pool, index)
        if reranker is not None:
            from math import isfinite

            keys = [row["key"] for row in ranks.get("rrf", ranks["bm25"])[:20]]
            values = (
                list(reranker.score(query, [pool[k] for k in keys], "")) if keys else []
            )
            if len(values) != len(keys) or not all(isfinite(v) for v in values):
                raise ValueError("重排输出与候选集合不一致")
            ranks["reranker"] = [
                {"key": key}
                for key, _ in sorted(
                    zip(keys, values, strict=True), key=lambda pair: (-pair[1], pair[0])
                )
            ]
        return _observe(ranks, pool, identifiers)

    a, b = measure(original), measure(revised)
    if set(a) != set(b):
        raise ValueError("paired retrieval method mismatch")
    deltas = {}
    deltas_top5 = {}
    for method in METHODS:
        if method not in a:
            deltas[method] = deltas_top5[method] = None
            continue
        primary = {}
        for budget in BUDGETS:
            counters = [
                obs[method]["budgets"][str(budget)]["metrics"][
                    "fact_coverage_context_budget"
                ]["value"]
                for obs in (a, b)
            ]
            primary[str(budget)] = (
                counters[1] - counters[0] if None not in counters else None
            )
        deltas[method] = primary
        a5, b5 = (
            obs[method]["budgets"][str(BUDGETS[0])]["metrics"]["fact_coverage"]["value"]
            for obs in (a, b)
        )
        deltas_top5[method] = b5 - a5 if a5 is not None and b5 is not None else None
    return {
        "version": VERSION,
        "request_scope": digest(
            {
                "query": query,
                "competitors": competitors,
                "reference": sorted(identifiers.values()),
                "tokenizer": TOKENIZER_VERSION,
                "splitter": SPLITTER,
                "reranker": reranker.version if reranker is not None else None,
                "vector_index": index.snapshot if index is not None else None,
            }
        ),
        "baseline_sha256": sha256(before.encode()).hexdigest(),
        "candidate_sha256": sha256(after.encode()).hexdigest(),
        "fixed_competitor_digest": digest(competitors),
        "label_scope": "OPERATOR_LABELLED_LOCAL",
        "query": query,
        "required_count": len(identifiers),
        "required_ids": sorted(identifiers.values()),
        "tokenizer": TOKENIZER_VERSION,
        "original": a,
        "candidate": b,
        "delta_context_budget": deltas,
        "delta_top5": deltas_top5,
        "methods": {
            k: {"status": "MEASURED" if k in a else "NOT_RUN"} for k in METHODS
        },
        "provenance": {
            "splitter": SPLITTER,
            "index_snapshot": index.snapshot if index is not None else None,
            "reranker_version": reranker.version if reranker is not None else None,
        },
        "observed_platform": None,
        "actual_cost": None,
        "causal_gain": None,
    }
