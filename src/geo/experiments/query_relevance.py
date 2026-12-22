"""Offline relevance experiments. No serving route or strategy policy imports this module."""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from math import log2
from uuid import NAMESPACE_URL, UUID, uuid5

from geo.application.hybrid_retrieval import RetrievalPolicy, bm25, rrf
from geo.generation.semantic_templates import overlap

METHODS = ("R0", "R1", "R2", "R3", "R4")
ATTRIBUTES = {
    "price": r"多少钱|售价|价格|收费|月费|优惠|学费|成本|赔付",
    "timing": r"什么时候|多久|何时|几点|几分钟|第几|几天|最晚|周几|时间",
    "eligibility": r"适合|适用|可否|能不能|条件|须|能否",
    "comparison": r"区别|对比|比较|相同|一样",
    "evaluation": r"值得|好不好|怎么样|推荐",
    "contents": r"哪些|包含|有什么|包括|格式",
}
FACET_SPLIT = re.compile(r"[，；;]|(?:如何|怎样|怎么)(?:用于|核验|判断|估计|识别|排列)")


@dataclass(frozen=True)
class Passage:
    key: str
    text: str
    entity: str = ""


@dataclass(frozen=True)
class Hit:
    key: str
    score: float
    confidence: float


def query_profile(query: str, entities: Sequence[str]) -> dict:
    facets = tuple(
        s.strip(" ？?。")
        for s in FACET_SPLIT.split(query)
        if len(s.strip(" ？?。")) >= 3
    )
    return {
        "intents": tuple(
            name for name, regex in ATTRIBUTES.items() if re.search(regex, query)
        ),
        "entities": tuple(sorted({e for e in entities if e and e in query})),
        "facets": facets if len(facets) > 1 else (),
        "source": "SHADOW_HEURISTIC",
    }


def overlap_terms(query: str, text: str) -> list[str]:
    terms = {
        word[i : i + 2]
        for word in re.findall(r"[\w]+", query.casefold())
        for i in range(len(word) - 1)
    }
    return sorted(term for term in terms if term in text.casefold())


def _sorted(
    scores: Mapping[str, float], confidence: Mapping[str, float] | None = None
) -> list[Hit]:
    quality = scores if confidence is None else confidence
    return [
        Hit(key, value, quality[key])
        for key, value in sorted(scores.items(), key=lambda row: (-row[1], row[0]))
    ]


def rank_query(
    query: str,
    passages: Sequence[Passage],
    dense: Callable[[str, Sequence[Passage]], Mapping[str, float]] | None,
) -> dict[str, list[Hit]]:
    if len({p.key for p in passages}) != len(passages):
        raise ValueError("Candidate keys must be unique.")
    policy = RetrievalPolicy()
    keys = {uuid5(NAMESPACE_URL, "geo-sem-001/" + p.key): p for p in passages}
    lexical = bm25(
        query, {i: p.text for i, p in keys.items()}, k1=policy.k1, b=policy.b
    )
    runs = {
        "R0": _sorted(
            {p.key: float(score) for p in passages if (score := overlap(query, p.text))}
        ),
        "R1": _sorted({keys[k].key: value for k, value in lexical.items()}),
    }
    if dense is None or not passages:
        return runs
    semantic = dense(query, passages)
    if set(semantic) != {p.key for p in passages}:
        raise ValueError("Dense rankings must describe the same candidates.")
    by_key: dict[str, UUID] = {v.key: k for k, v in keys.items()}
    runs["R2"] = _sorted(semantic)
    fused = {
        keys[k].key: score
        for k, score in rrf(
            [[by_key[h.key] for h in runs[name]] for name in ("R1", "R2")],
            policy.rrf_k,
        ).items()
    }
    runs["R3"] = _sorted(fused, semantic)
    profile = query_profile(query, [p.entity for p in passages])
    facets = [dense(text, passages) for text in profile["facets"]]
    adjusted = {}
    for p in passages:
        entity = bool(profile["entities"] and p.entity in profile["entities"])
        intent_pattern = "|".join(ATTRIBUTES[key] for key in profile["intents"])
        attribute = bool(intent_pattern and re.search(intent_pattern, p.text))
        weakest = min((scores[p.key] for scores in facets), default=semantic[p.key])
        relevance = 0.55 * semantic[p.key] + 0.45 * weakest
        adjusted[p.key] = relevance + 0.025 * entity + 0.015 * attribute
    runs["R4"] = _sorted(
        {key: adjusted[key] + fused[key] for key in adjusted}, adjusted
    )
    return runs


def admit(hits: Sequence[Hit], threshold: float | None) -> list[Hit]:
    if threshold is None:
        return list(hits)
    return [hit for hit in hits if hit.confidence >= threshold]


@dataclass(frozen=True)
class Judgment:
    grades: Mapping[str, int]
    kind: str
    ranking: Sequence[Hit]


def _ratio(n: float, d: int) -> float | None:
    return n / d if d else None


def metrics(rows: Sequence[Judgment], threshold: float | None = None) -> dict:
    counts = {
        "positive": 0,
        "negative": 0,
        "unknown": 0,
        "distractor": 0,
        "false_accept": 0,
        "false_distractor": 0,
        "covered": 0,
        "correct_top": 0,
        "correct_reject": 0,
        "known_covered": 0,
    }
    recalls = dict.fromkeys((1, 3, 5), 0.0)
    mrr = ndcg = 0.0
    for row in rows:
        ranked = [h.key for h in admit(row.ranking, threshold)]
        counts["covered"] += bool(ranked)
        if row.kind == "UNKNOWN":
            counts["unknown"] += 1
            continue
        counts["known_covered"] += bool(ranked)
        if not row.grades:
            distractor = row.kind == "KEYWORD_DISTRACTOR"
            counts["negative"] += 1
            counts["distractor"] += distractor
            counts["false_accept"] += bool(ranked)
            counts["false_distractor"] += distractor and bool(ranked)
            counts["correct_reject"] += not ranked
            continue
        counts["positive"] += 1
        counts["correct_top"] += bool(ranked and ranked[0] in row.grades)
        for k in recalls:
            recalls[k] += len(set(ranked[:k]) & row.grades.keys()) / len(row.grades)
        mrr += next((1 / i for i, key in enumerate(ranked, 1) if key in row.grades), 0)
        ndcg += _dcg([row.grades.get(k, 0) for k in ranked[:5]]) / _dcg(
            sorted(row.grades.values(), reverse=True)[:5]
        )
    known = len(rows) - counts["unknown"]
    return counts | {
        "precision_at_1": _ratio(counts["correct_top"], counts["known_covered"]),
        **{
            f"recall_at_{k}": _ratio(value, counts["positive"])
            for k, value in recalls.items()
        },
        "mrr": _ratio(mrr, counts["positive"]),
        "ndcg_at_5": _ratio(ndcg, counts["positive"]),
        "irrelevant_false_recall": _ratio(counts["false_accept"], counts["negative"]),
        "distractor_false_recall": _ratio(
            counts["false_distractor"], counts["distractor"]
        ),
        "correct_rejection": _ratio(counts["correct_reject"], counts["negative"]),
        "coverage": _ratio(counts["covered"], len(rows)),
        "unknown_fraction": _ratio(counts["unknown"], len(rows)),
        "known": known,
    }


def _dcg(grades: Sequence[int]) -> float:
    return sum((2**g - 1) / log2(i + 2) for i, g in enumerate(grades))


def calibrate(development: Sequence[Judgment]) -> float:
    """Maximize mean of correct positive top-1 and negative rejection, dev only."""
    if not (
        any(r.grades for r in development)
        and any(not r.grades and r.kind != "UNKNOWN" for r in development)
    ):
        raise ValueError("Calibration needs both known positives and negatives.")
    thresholds = sorted({hit.confidence for r in development for hit in r.ranking})
    if not thresholds:
        return 1.0
    thresholds.append(thresholds[-1] + 1)
    return max(
        thresholds,
        key=lambda threshold: (
            _objective(metrics(development, threshold)),
            -threshold,
        ),
    )


def _objective(result: Mapping[str, float | None]) -> float:
    return ((result["recall_at_1"] or 0.0) + (result["correct_rejection"] or 0.0)) / 2
