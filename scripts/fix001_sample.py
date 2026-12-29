"""Design-only FIX-09 sampling. No access to generated answers or optimisation scores."""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from scripts.bt_sample import prepare
from scripts.rd3_runner import file_hash, freeze
from scripts.rd3_sources317 import grams
from scripts.rd4_sources431 import FORBID, SENT, norm, official, overlap

SEED = 94019
NATURAL, RICH = 200, 100
SOURCE = "5e6268091ab98f0bb858f03c77fba85e23b31e49a91638e4f22d0d8ec703f79a"  # pragma: allowlist secret - public dataset checksum
SCOPE = re.compile(
    r"除非|除外|不得|僅|只有|若|不適用|當.+?時|需要|必須|至少|至多|並非|限於|則|條件"
)
DEPENDENT = re.compile(
    r"但|然而|其|此外|此|它|该|這|这|由於|因此|因而|另外|例如|而|前者|後者|後來|上述|他|她|該|故|所以|其中"
)
EXTRA = (
    ("GEO-BREAKTHROUGH-001", "11"),
    ("GEO-BREAKTHROUGH-001", "12"),
    ("GEO-ENGINE-V4", "22"),
    ("GEO-ENGINE-V4", "23"),
)
PLAN = {
    "version": "FIX-09-data-v1",
    "seed": SEED,
    "primary_pool": "first 200 after exclusions, no editability filter",
    "opportunity_pool": "first 100 from remainder with two distinct standalone matching spans for two visible queries, one outside opening sentence",
    "max_characters": 60000,
    "source_hash": SOURCE,
    "base_sampling": "bt_sample.prepare, seed 94019, no binding topic quota. Readmitted tails are appended by original title before all subsequent filters.",
    "duplicate_rules": "title, source ID, template, >=.3 five-gram containment, 2-gram TFIDF cosine >=.74 or latent cosine >=.96 with lexical >=.32. Historical texts only fit the index.",
    "opportunity_criteria": "Distinct sentence starts, 18..145 characters ending in full stop, independent initial, normalized query bigram recall >=0.25 for its assigned visible query.",
    "source": "DRCD training b944790de5af02c5fbb7cd9cb1473d27d169eebf, CC BY-SA 3.0. No external transfer.",
    "roles": "2 visible, 1 primary hidden, second hidden when available. Original references immutable. No arm differences or model outputs used.",
    "stopping": "One pass. No outcome-dependent refills. Use fewer groups if exhausted.",
}


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def canonical(s):
    return norm(unicodedata.normalize("NFKC", s))


def aggregate(source):
    blocks = defaultdict(list)
    for row in source["data"]:
        for block in row["paragraphs"]:
            text = block["context"].strip()
            if text and text not in blocks[row["title"]]:
                blocks[row["title"]].append(text)
    return {k: "\n\n".join(v) for k, v in blocks.items()}


def opportunity(doc):
    # This function cannot see question labels or proposed edits.
    a, b = doc["questions"]
    spans = [
        m
        for m in SENT.finditer(doc["text"])
        if 18 <= len(m[0]) <= 145 and m[0].endswith("。") and not DEPENDENT.match(m[0])
    ]
    left = {m.start() for m in spans if overlap(a, m[0]) >= 0.25}
    right = {m.start() for m in spans if overlap(b, m[0]) >= 0.25}
    return bool(left and right and len(left | right) >= 2)


def evidence(text, rec):
    blocks = text.split("\n\n")
    block = rec["context"]
    fact = rec["fact"]
    if (
        blocks.count(block) != 1
        or block.count(fact) != 1
        or not rec["answers"]
        or rec["answers"][0] not in fact
    ):
        raise ValueError("ambiguous or inconsistent evidence")
    idx = blocks.index(block)
    start = sum(len(b) + 2 for b in blocks[:idx]) + block.index(fact)
    end = start + len(fact)
    if text[start:end] != fact:
        raise ValueError("evidence mismatch")
    return rec | {
        "block": idx,
        "source_range": [start, end],
        "qualifiers": [m[0] for m in SCOPE.finditer(fact)],
    }


def history(base, extra):
    rd4 = base / "GEO-AUTONOMOUS-RD-004"
    rd3 = base / "GEO-AUTONOMOUS-RD-003"
    core = base / "GEO-CORE-002"
    for path in [
        rd4 / "BUILD-431/articles-local.json",
        rd3 / "BUILD-317/corpus-local.json",
        rd3 / "BUILD-401/source-local.json",
        base / "GEO-AUTONOMOUS-RD-001/BUILD-187/natural-corpus-private-local.json",
        base / "GEO-CORE-OPTIMIZATION-001/BUILD-152/natural-runs-private-local.json",
        next(base.glob("GEO-REAL-001/BUILD-118/CMRC*.json")),
        base / "GEO-MVP-001/inputs/batch.json",
    ]:
        for r in read(path):
            yield (
                r.get("title") or r.get("name") or "",
                r.get("text") or r.get("research_text") or r["source"],
            )
    for p in [core / "data", *sorted((core / "lab").glob("*pilot*"))]:
        names = read(p / "sources-local.json")
        for r in read(p / "design.json"):
            yield names[r["id"]]["title"], r["text"]
    with (base / "GEO-REAL-001/dataset117/documents.jsonl").open(
        encoding="utf-8-sig"
    ) as f:
        for line in f:
            r = json.loads(line)
            if r["dataset"] in ("cmrc", "miracl"):
                yield r["title"], r["text"]
    for t, x, _ in official(read(rd4 / "sources/DRCD/pages/DRCD_dev.json"), "DRCD"):
        yield t, x
    for p in [
        next(base.glob(f"GEO-ENGINE-V{v}/{n}*/sealed"))
        for v, n in [(1, "03"), (2, "10"), (3, "18")]
    ] + extra:
        key = read(p / "keys-local.json")
        for r in read(p / "design.json"):
            yield key[r["id"]]["title"], r["text"]


def duplicate(lexical, latent):
    return lexical >= 0.74 or (lexical >= 0.32 and latent >= 0.96)


def disjoint(old, rows):
    """Build an offline similarity index. Hidden questions are never included."""
    import numpy as np
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    from threadpoolctl import threadpool_limits

    status = Counter()
    titles = set()
    templates = set()
    index = defaultdict(list)
    counts = []

    def template(t, text):
        return re.sub(r"\d+", "N", canonical(text.replace(t, "")))

    def add(t, text):
        titles.add(canonical(t))
        templates.add(template(t, text))
        grams0 = grams(text)
        for g in grams0:
            if g in relevant:
                index[g].append(len(counts))
        counts.append(len(grams0))

    relevant = set().union(*(grams(d["text"]) for _, d in rows))
    originals = list(dict.fromkeys(old))
    for t, x in originals:
        add(t, x)
    corpus = [canonical(x) for _, x in originals]
    docs = [canonical(d["text"]) for t, d in rows]
    previous = len(corpus)
    tf = TfidfVectorizer(
        analyzer="char",
        ngram_range=(2, 2),
        min_df=3,
        max_features=16000,
        sublinear_tf=True,
        dtype=np.float32,
    )
    with threadpool_limits(limits=1):
        hist = tf.fit_transform(corpus)
        reducer = TruncatedSVD(n_components=96, random_state=SEED, n_iter=4).fit(hist)
        matrix = tf.transform(corpus + docs)
        lat = normalize(reducer.transform(matrix))
        tf_t = matrix.tocsr()
        tf_r = matrix.T.tocsr()
        keep = []
        seen = []
        for j, (title, d) in enumerate(rows):
            x = d["text"]
            if canonical(title) in titles or template(title, x) in templates:
                status["title_or_template"] += 1
                continue
            gg = grams(x)
            if not gg or any(
                n >= 0.30 * min(len(gg), counts[i])
                for i, n in Counter(i for g in gg for i in index.get(g, ())).items()
            ):
                status["near_full"] += 1
                continue
            i = previous + j
            lexical = (tf_t[i] @ tf_r).toarray().ravel()
            near = np.where(lexical >= 0.32)[0]
            if any(
                (k < previous or k in seen) and duplicate(lexical[k], lat[k] @ lat[i])
                for k in near
            ):
                status["cosine_or_latent"] += 1
                continue
            keep.append((title, d))
            seen.append(i)
            add(title, x)
    return keep, dict(status), previous


def partitions(rows, n=NATURAL, m=RICH):
    return {
        "natural": rows[:n],
        "opportunity": [row for row in rows[n:] if opportunity(row[1])][:m],
    }


def seal(p, subset, labels, source_ids, prefix):
    docs = []
    keys = {}
    refs = {}
    seen_titles = set()
    seen_sources = set()
    seen_queries = set()
    for index, (title, row) in enumerate(subset, 1):
        if set(row) != {
            "text",
            "id",
            "questions",
            "sector",
            "group",
            "panel",
            "vector",
        }:
            raise ValueError("unexpected design fields")
        if (
            not source_ids[title]
            or canonical(title) in seen_titles
            or not seen_sources.isdisjoint(source_ids[title])
        ):
            raise ValueError("duplicate or missing source")
        questions = labels[row["id"]]
        if (
            row["questions"] != [q["query"] for q in questions["design"]]
            or len(questions["design"]) != 2
            or not 1 <= len(questions["hidden"]) <= 2
        ):
            raise ValueError("question split mismatch")
        for role in ("design", "hidden"):
            for ref in questions[role]:
                if (
                    norm(ref["query"]) in seen_queries
                    or evidence(row["text"], ref) != ref
                ):
                    raise ValueError("overlap or evidence drift")
                seen_queries.add(norm(ref["query"]))
        seen_titles.add(canonical(title))
        seen_sources.update(source_ids[title])
        family = f"{prefix}{index:03}"
        docs.append(row | {"id": family})
        refs[family] = labels[row["id"]]
        keys[family] = {
            "title": title,
            "source": SOURCE,
            "source_ids": source_ids[title],
        }
    if not docs:
        raise ValueError("empty cohort")
    if min(Counter(d["sector"] for d in docs).values()) < 3:
        raise ValueError("too few topic peers")
    files = {"design.json": docs, "hidden-local.json": refs, "keys-local.json": keys}
    freeze(p / "sealed", files)
    pins = {name: file_hash(p / "sealed" / name) for name in files}
    lengths = [len(r["text"]) for r in docs]
    report = {
        "n": len(docs),
        "strata": dict(Counter(r["sector"] for r in docs)),
        "second": sum(len(z["hidden"]) == 2 for z in refs.values()),
        "opportunity": sum(map(opportunity, docs)),
        "min_chars": min(lengths),
        "max_chars": max(lengths),
        "long": sum(n > 10000 for n in lengths),
        "primary": len(docs),
        "design": 2 * len(docs),
        "hashes": pins,
    }
    freeze(
        p,
        {
            "protocol-v2-r1.json": {"split": {k: "test" for k in keys}, "inputs": pins},
            "pretrain-isolation.json": report,
        },
    )
    return report


def run(out, base=None):
    if base is None:
        base = out.parents[1]
    extra = [next(base.glob(stage + "/" + s + "_*/sealed")) for stage, s in EXTRA]
    source = next(base.glob("GEO-ENGINE-V2/10_*/DRCD_training.json"))
    if file_hash(source) != SOURCE:
        raise ValueError("DRCD source drift")
    freeze(out, {"sampling-plan.json": PLAN})
    pool = out / "audit"
    freeze(
        pool,
        {
            "preregistration.json": {
                "only": "availability inventory, no scoring or calling models",
                "seed": SEED,
            }
        },
    )
    if not (pool / "pretrain-isolation.json").is_file():
        prepare(base, pool, extra=extra, per_topic=10000, seed=SEED, prefix="Inventory")
    census = read(pool / "pretrain-isolation.json")
    if any(
        file_hash(pool / "sealed" / name) != h for name, h in census["hashes"].items()
    ):
        raise ValueError("inventory drift")
    raw = read(source)
    full = aggregate(raw)
    source_ids = defaultdict(list)
    for j, r in enumerate(raw["data"]):
        source_ids[r["title"]].append(j)
    keys = read(pool / "sealed/keys-local.json")
    labels = read(pool / "sealed/hidden-local.json")
    rows = []
    exclusions = Counter()
    restored = 0
    for d in read(pool / "sealed/design.json"):
        title = keys[d["id"]]["title"]
        body = full[title]
        restored += int(body != d["text"])
        if len(body) > PLAN["max_characters"] or FORBID.search(body):
            exclusions["full_body_quality"] += 1
            continue
        try:
            refs = {
                role: [evidence(body, r) for r in group]
                for role, group in labels[d["id"]].items()
            }
        except ValueError:
            exclusions["ambiguous_evidence"] += 1
            continue
        labels[d["id"]] = refs
        rows.append((title, d | {"text": body}))
    old = list(history(base, extra))
    restored_prior = [
        (t, full[t])
        for t, x in old
        if t in full and x != full[t] and x.split("\n\n", 1)[0] in full[t]
    ]
    prior = {}
    for p in extra[-2:]:
        oldkeys = read(p / "keys-local.json")
        previous = read(p / "design.json")
        prior[p.parent.name[:2]] = {
            "n": len(previous),
            "truncated": sum(
                full[oldkeys[d["id"]]["title"]] != d["text"] for d in previous
            ),
        }
    print(
        "inventory",
        len(rows),
        "old",
        len(old),
        "restored historical",
        len(restored_prior),
        flush=True,
    )
    clean, excluded, unique = disjoint(old + restored_prior, rows)
    sets = partitions(clean)
    report = {
        "historical_index": unique,
        "prior_v4": prior,
        "initial": census["n"],
        "initial_exclusions": census["exclude"],
        "longer_texts": restored,
        "full_exclusions": dict(exclusions) | excluded,
        "eligible": len(clean),
        "old_extra_full_texts": len(set(restored_prior)),
    }
    for panel, prefix in [("natural", "F"), ("opportunity", "G")]:
        report[panel] = seal(out / panel, sets[panel], labels, source_ids, prefix)
    freeze(out, {"sampling-results.json": report})
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--base", type=Path, help="Read-only historical outputs root")
    args = parser.parse_args()
    run(args.out.resolve(), args.base)
