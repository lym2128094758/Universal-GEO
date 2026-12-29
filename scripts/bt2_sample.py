"""Prepare title-level BT-12 cohorts from local sources without reading model outcomes."""

import argparse
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from scripts.fix001_sample import (
    EXTRA,
    SOURCE,
    aggregate,
    canonical,
    disjoint,
    evidence,
    history,
    opportunity,
    read,
)
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_sources431 import FORBID, QUAL, SENT

VERSION = "BT-12-data-1"
SEED = 291227
GROUPS = {
    "地理环境": r"地區|地區|海拔|河流|氣候|山脈|島|海洋|平原|地理|海岸|土地",
    "历史社会": r"歷史|政府|國王|戰爭|軍隊|朝代|皇帝|總統|國家|軍事|政治",
    "语言文化": r"文字|語言|文學|文化|音樂|藝術|作品|作者|創作|表演",
    "技术科学": r"系統|電腦|技術|計算|軟體|科學|實驗|理論|資料|數學",
    "生命健康": r"動物|植物|細胞|生物|醫|患者|症狀|疾病|基因|健康",
    "社会服务": r"行政|公共|社會|法律|組織|宗教|教會|機構|協會|城市|地方|運動",
}
PLAN = {
    "version": VERSION,
    "source": "DRCD training b944790de5af02c5fbb7cd9cb1473d27d169eebf, CC BY-SA 3.0",
    "seed": SEED,
    "screen": "intact dataset-title document, 190..60000 chars, at least 3 distinct source-grounded questions",
    "natural": "first min(300, floor(0.8*N)) disjoint families in seeded order, no editability filter",
    "opportunity": "first min(100, floor(natural/4)) from remaining disjoint families with two distinct evidence sentence opportunities for visible design questions only",
    "roles": "two visible questions, one primary hidden, a second hidden where available; exact reference answer span; no model outcomes read",
    "exclusions": "known historical title/source/question and exact normalized template; five-gram containment .30; character TF-IDF .74 or latent .96 supported by lexical .32",
    "stop": "no refill from the excluded titles/records, no change after opening generated scores",
}


def source_paths(base):
    return [
        next(base.glob(f"{project}/{stage}_*/sealed"))
        for project, stage in (
            ("GEO-ENGINE-V1", "03"),
            ("GEO-ENGINE-V2", "10"),
            ("GEO-ENGINE-V3", "18"),
            *EXTRA,
            ("GEO-V4-FIX-001", "17"),
            ("GEO-V4-FIX-001", "18"),
        )
    ]


def historical_questions(paths):
    keys = set()
    questions = set()
    ids = set()
    for path in paths:
        refs = read(path / "hidden-local.json")
        keys.update(
            canonical(r["title"]) for r in read(path / "keys-local.json").values()
        )
        for group in refs.values():
            for role in ("design", "hidden"):
                for ref in group[role]:
                    questions.add(canonical(ref["query"]))
                    if (
                        ref.get("origin") == "DATASET_DRCD"
                        and ref.get("id") is not None
                    ):
                        ids.add(ref["id"])
    return keys, questions, ids


def records(raw):
    """Join released paragraphs by article title once, preserving source order."""
    grouped = defaultdict(list)
    for j, row in enumerate(raw["data"]):
        for i, p in enumerate(row["paragraphs"]):
            body = p["context"].strip()
            if body:
                grouped[row["title"]].append((j, i, body, p))
    return grouped


def questions(paragraphs, body, seen_queries, seen_ids):
    used_queries = set()
    used_ids = set()
    refs = []
    for article, para, context, block in paragraphs:
        if len(context) < 15:
            continue
        spans = tuple(SENT.finditer(context))
        for item in block["qas"]:
            q = item["question"].strip()
            key = canonical(q)
            qid = item["id"]
            if (
                not 5 <= len(q) <= 130
                or not key
                or FORBID.search(q)
                or key in seen_queries
                or key in used_queries
                or qid in seen_ids
                or qid in used_ids
            ):
                continue
            aliases = []
            choices = []
            for answer in item["answers"]:
                alias = answer["text"]
                if not isinstance(alias, str) or not alias.strip():
                    continue
                pos = answer.get("answer_start", -1)
                if type(pos) is not int or not 0 <= pos < len(context):
                    continue
                start = pos - (len(block["context"]) - len(block["context"].lstrip()))
                if start < 0 or context[start : start + len(alias)] != alias:
                    if context.count(alias) != 1:
                        continue
                    start = context.index(alias)
                sentence = next(
                    (
                        m[0]
                        for m in spans
                        if m.start() <= start and start + len(alias) <= m.end()
                    ),
                    None,
                )
                if sentence:
                    choices.append(sentence)
                    aliases.append(alias)
            if not aliases or len(set(choices)) != 1:
                continue
            try:
                ref = evidence(
                    body,
                    {
                        "query": q,
                        "origin": "DATASET_DRCD",
                        "id": qid,
                        "source_paragraph": [article, para],
                        "fact": choices[0],
                        "answers": list(dict.fromkeys(aliases)),
                        "context": context,
                        "kind": "condition"
                        if QUAL.search(q)
                        else "comparison"
                        if re.search("相比|哪一個|有何不同|区别", q)
                        else "direct",
                    },
                )
            except ValueError:
                continue
            if body.count(ref["fact"]) != 1 or key in canonical(body):
                continue
            refs.append(ref)
            used_queries.add(key)
            used_ids.add(qid)
    return refs


def roles(refs):
    """Prefer hidden source facts distinct from visible facts when available."""
    visible = list(refs[:2])
    other_block = next(
        (j for j, x in enumerate(refs[1:], 1) if x["block"] != refs[0]["block"]),
        None,
    )
    if other_block is not None:
        visible[1] = refs[other_block]
    facts = {canonical(r["fact"]) for r in visible}
    remaining = [r for r in refs if r not in visible]
    ranked = sorted(remaining, key=lambda r: canonical(r["fact"]) in facts)
    hidden = ranked[:1]
    second = next(
        (x for x in ranked[1:] if x["source_range"] != hidden[0]["source_range"]),
        None,
    )
    if second is not None:
        hidden.append(second)
    return {"design": visible, "hidden": hidden}


def topic(title, body):
    votes = {k: len(re.findall(p, title * 3 + body[:500])) for k, p in GROUPS.items()}
    label = max(votes, key=votes.get)
    return label if votes[label] else "其他主题"


def partitions(clean):
    n = min(300, len(clean) * 4 // 5)
    return {
        "natural": clean[:n],
        "opportunity": [row for row in clean[n:] if opportunity(row[1])][
            : min(100, n // 4)
        ],
    }


def seal(folder, rows, labels, ids, prefix):
    docs, refs, keys = [], {}, {}
    for i, (title, doc) in enumerate(rows, 1):
        family = f"{prefix}{i:03}"
        qs = labels[doc["id"]]
        assert doc["questions"] == [r["query"] for r in qs["design"]]
        assert all(
            evidence(doc["text"], r) == r for group in qs.values() for r in group
        )
        docs.append(doc | {"id": family})
        refs[family] = qs
        keys[family] = {"title": title, "source": SOURCE, "source_ids": ids[title]}
    files = {"design.json": docs, "hidden-local.json": refs, "keys-local.json": keys}
    freeze(folder / "sealed", files)
    pins = {name: file_hash(folder / "sealed" / name) for name in files}
    lengths = [len(d["text"]) for d in docs]
    roles = Counter()
    for group in refs.values():
        design_facts = {tuple(r["source_range"]) for r in group["design"]}
        design_answers = {canonical(x) for r in group["design"] for x in r["answers"]}
        for ref in group["hidden"]:
            roles["hidden"] += 1
            roles["hidden_shared_fact"] += tuple(ref["source_range"]) in design_facts
            roles["hidden_shared_answer"] += any(
                canonical(x) in design_answers for x in ref["answers"]
            )
            roles["hidden_condition"] += ref["kind"] == "condition"
            roles["hidden_comparison"] += ref["kind"] == "comparison"
    summary = {
        "n": len(docs),
        "second": sum(len(z["hidden"]) == 2 for z in refs.values()),
        "strata": dict(Counter(r["sector"] for r in docs)),
        "long": sum(n > 10000 for n in lengths),
        "min_chars": min(lengths, default=0),
        "max_chars": max(lengths, default=0),
        "hashes": pins,
    } | dict(roles)
    freeze(
        folder,
        {
            "protocol-v2-r1.json": {"split": {k: "test" for k in keys}, "inputs": pins},
            "pretrain-isolation.json": summary,
        },
    )
    return summary


def run(base, out):
    out.mkdir(parents=True, exist_ok=True)
    freeze(out, {"sampling-plan.json": PLAN})
    src = next(base.glob("GEO-ENGINE-V2/10_*/DRCD_training.json"))
    if file_hash(src) != SOURCE:
        raise ValueError("unexpected DRCD dataset version")
    paths = source_paths(base)
    if (
        len(read(paths[-2] / "design.json")) != 200
        or len(read(paths[-1] / "design.json")) != 100
    ):
        raise ValueError("missing checked FIX-001 cohort")
    titles, known_queries, known_ids = historical_questions(paths)
    prior = list(history(base, paths[3:]))
    titles.update(canonical(title) for title, _ in prior)
    known_queries.update(
        canonical(q)
        for d in read(base / "GEO-MVP-001/inputs/batch.json")
        for q in d["queries"]
    )
    raw = read(src)
    full = aggregate(raw)
    grouped = list(records(raw).items())
    random.Random(SEED).shuffle(grouped)
    counts = Counter()
    docs = []
    labels = {}
    ids = {}
    for title, paragraphs in grouped:
        if canonical(title) in titles:
            counts["known_title"] += 1
            continue
        body = full[title]
        if not 190 <= len(body) <= 60000 or FORBID.search(body):
            counts["content_or_length"] += 1
            continue
        refs = questions(paragraphs, body, known_queries, known_ids)
        if len(refs) < 3:
            counts["missing_unique_aligned_questions"] += 1
            continue
        qs = roles(refs)
        key = str(len(docs))
        labels[key] = qs
        ids[title] = sorted({article for article, _, _, _ in paragraphs})
        doc = {
            "id": key,
            "text": body,
            "questions": [r["query"] for r in qs["design"]],
            "sector": topic(title, body),
            "group": "DRCD",
            "panel": False,
            "vector": False,
        }
        docs.append((title, doc))
    full_prior = [(t, full[t]) for t, x in prior if t in full and x != full[t]]
    print(
        "title/question screen",
        len(docs),
        "of",
        len(grouped),
        "history",
        len(prior),
        counts,
        flush=True,
    )
    clean, exclusions, old = disjoint(prior + full_prior, docs)
    ready = []
    seen_queries = known_queries.copy()
    seen_ids = known_ids.copy()
    for title, row in clean:
        refs = [r for xs in labels[row["id"]].values() for r in xs]
        qs = {canonical(r["query"]) for r in refs}
        ss = {r["id"] for r in refs}
        if not qs.isdisjoint(seen_queries) or not ss.isdisjoint(seen_ids):
            counts["new_cohort_query_or_id_conflict"] += 1
            continue
        ready.append((title, row))
        seen_queries.update(qs)
        seen_ids.update(ss)
    assert len(ready) >= 3
    counts.update(exclusions)
    sets = partitions(ready)
    result = {
        "version": VERSION,
        "historical_index": old,
        "historical_full_restored": len(set(full_prior)),
        "prior_fix001_natural": 200,
        "prior_fix001_opportunity": 100,
        "source_titles": len(grouped),
        "eligible": len(ready),
        "exclusions": dict(counts),
        "gate": "PREPARATION_ONLY",
    }
    for name, prefix in (("natural", "H"), ("opportunity", "I")):
        result[name] = seal(out / name, sets[name], labels, ids, prefix)
    freeze(out, {"sampling-results.json": result})
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--base", type=Path)
    args = parser.parse_args()
    run(args.base or args.out.resolve().parents[1], args.out)
