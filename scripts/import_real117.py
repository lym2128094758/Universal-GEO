"""Import licensed real-source records into separate document and judgment layers."""

import argparse
import csv
import gzip
import json
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import file_digest, sha256
from pathlib import Path

import duckdb

from scripts.run_pipeline099 import write

META = {
    "cmrc": ("CC-BY-SA-4.0", "zh.wikipedia.org", "WIKIPEDIA_CONTEXT"),
    "miracl": (
        "Apache-2.0 annotations; Wikipedia terms for text",
        "zh.wikipedia.org",
        "WIKIPEDIA_PASSAGE",
    ),
    "scifact": ("CC-BY-SA-4.0 BEIR edition", None, "PUBLISHED_ABSTRACT"),
    "cngeo": ("MIT released questions", None, "NO_DOCUMENTS"),
}


def document(dataset, identifier, title, body, family, snapshot=None):
    license_name, domain, kind = META[dataset]
    return {
        "dataset": dataset,
        "id": f"{dataset}:{identifier}",
        "title": title,
        "text": body,
        "source_family": f"{dataset}:{family}",
        "source_domain": domain,
        "dataset_snapshot_date": snapshot,
        "article_publication_date": None,
        "source_kind": kind,
        "license": license_name,
        "sha256": sha256(body.encode()).hexdigest(),
    }


def query(dataset, identifier, text, partition, provenance):
    return {
        "dataset": dataset,
        "id": f"{dataset}:{identifier}",
        "query": text.strip(),
        "upstream_split": partition,
        "query_origin": provenance,
        "is_verified_actual_user_query": False,
        "query_timestamp": None,
    }


def judgment(q, d, level, kind, spans=()):
    return {
        "query_id": q["id"],
        "document_id": d["id"],
        "relevance": level,
        "annotation_kind": kind,
        "source_answer_spans": list(spans),
    }


def import_cmrc(root):
    docs, queries, qrels = [], [], []
    for partition in ("train", "dev", "trial"):
        path = root / "cmrc" / "squad-style-data" / f"cmrc2018_{partition}.json"
        for entry in json.loads(path.read_text(encoding="utf8"))["data"]:
            for block in entry["paragraphs"]:
                body = block["context"]
                doc = document(
                    "cmrc",
                    f"{partition}:{block['id']}",
                    entry["title"],
                    body,
                    entry["title"],
                    "2018-01-22",
                )
                docs.append(doc)
                for item in block["qas"]:
                    q = query(
                        "cmrc",
                        f"{partition}:{item['id']}",
                        item["question"],
                        partition,
                        "HUMAN_AUTHORED_READING_COMPREHENSION",
                    )
                    queries.append(q)
                    spans = []
                    for answer in item["answers"]:
                        a = answer["answer_start"]
                        b = a + len(answer["text"])
                        if 0 <= a < b <= len(body) and body[a:b] == answer["text"]:
                            spans.append([a, b])
                    qrels.append(
                        judgment(
                            q,
                            doc,
                            1,
                            "CMRC_CONTEXT_ASSOCIATION",
                            sorted({tuple(span) for span in spans}),
                        )
                    )
    return docs, queries, qrels


def import_miracl(root, extra_limit=1500):
    docs, queries, qrels = [], [], []
    labels = []
    folder = root / "miracl" / "miracl-v1.0-zh"
    targets = set()
    for partition in ("train", "dev"):
        path = folder / "topics" / f"topics.miracl-v1.0-zh-{partition}.tsv"
        lookup = {}
        with path.open(encoding="utf8") as handle:
            for line in handle:
                identifier, text = line.rstrip("\r\n").split("\t", 1)
                q = query(
                    "miracl", identifier, text, partition, "HUMAN_AUTHORED_SEARCH_TASK"
                )
                lookup[identifier] = q
                queries.append(q)
        path = folder / "qrels" / f"qrels.miracl-v1.0-zh-{partition}.tsv"
        with path.open(encoding="utf8") as handle:
            for line in handle:
                identifier, _, passage, value = line.split()
                labels.append((lookup[identifier], passage, int(value)))
                targets.add(passage)
    corpus = root / "miracl_corpus" / "miracl-corpus-v1.0-zh"
    found = {}
    extra = 0
    for shard in sorted(corpus.glob("docs-*.jsonl.gz")):
        with gzip.open(shard, "rt", encoding="utf8") as handle:
            for line in handle:
                item = json.loads(line)
                identifier = item["docid"]
                if identifier in found or (
                    identifier not in targets and extra >= extra_limit
                ):
                    continue
                if identifier not in targets:
                    extra += 1
                found[identifier] = document(
                    "miracl",
                    identifier,
                    item["title"],
                    item["text"],
                    identifier.split("#")[0],
                    "2019-02-01",
                )
    docs.extend(found.values())
    for q, identifier, score in labels:
        if identifier in found:
            qrels.append(
                judgment(q, found[identifier], score, "MIRACL_HUMAN_RELEVANCE")
            )
    return docs, queries, qrels


def import_scifact(root):
    with duckdb.connect() as db:
        values = {}
        for kind in ("corpus", "queries"):
            path = next((root / "scifact" / kind).glob("*.parquet"))
            values[kind] = db.execute(
                "SELECT _id,title,text FROM read_parquet(?)", [str(path)]
            ).fetchall()
    docs = {i: document("scifact", i, t, b, i) for i, t, b in values["corpus"]}
    claims = {i: b for i, _, b in values["queries"]}
    queries, qrels = {}, []
    for partition in ("train", "test"):
        with (root / "scifact_qrels" / f"{partition}.tsv").open(encoding="utf8") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                identifier, did = row["query-id"], row["corpus-id"]
                q = queries.setdefault(
                    identifier,
                    query(
                        "scifact",
                        identifier,
                        claims[identifier],
                        partition,
                        "SCIENTIFIC_CLAIM_ANNOTATION",
                    ),
                )
                qrels.append(
                    judgment(
                        q,
                        docs[did],
                        int(row["score"]),
                        "BEIR_DOCUMENT_RELEVANCE_NOT_FACT_VERDICT",
                    )
                )
    return list(docs.values()), list(queries.values()), qrels


def import_cngeo(root):
    queries = []
    for file in sorted((root / "cngeo" / "dataset").glob("*.csv")):
        if file.name == "README.csv":
            continue
        with file.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                queries.append(
                    query(
                        "cngeo",
                        f"{row['domain']}:{row['query_id']}",
                        row["query_zh"],
                        None,
                        "RELEASED_GEO_QUESTION_ORIGIN_UNCONFIRMED",
                    )
                )
    return [], queries, []


def normalized(text):
    return re.sub(r"[^\w]+", "", unicodedata.normalize("NFKC", text).casefold())


@lru_cache(maxsize=200_000)
def shingle_bits(shingle):
    number = int.from_bytes(sha256(shingle.encode()).digest()[:8], "big")
    return tuple(1 if number & (1 << i) else -1 for i in range(64))


def simhash(text):
    if len(text) < 40:
        return None
    scores = [0] * 64
    for shingle in {text[i : i + 4] for i in range(len(text) - 3)}:
        for index, sign in enumerate(shingle_bits(shingle)):
            scores[index] += sign
    return sum(1 << index for index, n in enumerate(scores) if n > 0)


def family_groups(documents):
    """Join source families, exact normalized duplicates and Hamming-distance candidates."""
    parents = {d["id"]: d["id"] for d in documents}
    known, exact, bands = {}, {}, defaultdict(list)

    def find(key):
        while key != parents[key]:
            parents[key] = parents[parents[key]]
            key = parents[key]
        return key

    def join(a, b):
        a, b = sorted((find(a), find(b)))
        parents[b] = a

    counts = Counter()
    for doc in sorted(documents, key=lambda d: d["id"]):
        key = doc["id"]
        scope = (
            (doc["source_domain"], normalized(doc["title"]))
            if doc["source_domain"] and doc["title"]
            else doc["source_family"]
        )
        join(key, known.setdefault(scope, key))
        body = normalized(doc["text"])
        if not body:
            continue
        digest = sha256(body.encode()).hexdigest()
        other = exact.setdefault(digest, key)
        if other != key:
            join(key, other)
            counts["exact_duplicate_records"] += 1
            continue
        signature = simhash(body)
        if signature is None:
            continue
        compared = set()
        for n in range(4):
            band = n, (signature >> (n * 16)) & 65535
            for other, value, length in bands[band]:
                if (
                    other not in compared
                    and min(length, len(body)) / max(length, len(body)) >= 0.9
                    and (signature ^ value).bit_count() <= 3
                ):
                    compared.add(other)
                    join(key, other)
                    counts["near_duplicate_candidate_pairs"] += 1
            bands[band].append((key, signature, len(body)))
    return {key: find(key) for key in parents}, counts


def partition(queries, docs, qrels, groups):
    by_id = {d["id"]: d for d in docs}
    assigned = {}
    for d in docs:
        family = groups[d["id"]]
        digest = sha256(family.encode()).digest()[0]
        split = "dev" if digest < 180 else "test"
        d.update(family=family, group_split=split)
        assigned[d["id"]] = split
    per_query = defaultdict(list)
    for row in qrels:
        per_query[row["query_id"]].append(row)
    no_positive = 0
    for q in queries:
        judged = per_query[q["id"]]
        positive = {assigned[x["document_id"]] for x in judged if x["relevance"] > 0}
        split = next(iter(positive)) if len(positive) == 1 else None
        q["group_split"] = split
        pool = [x for x in judged if assigned[x["document_id"]] == split]
        q["positive_document_ids"] = [
            x["document_id"] for x in pool if x["relevance"] > 0
        ]
        q["judged_competitor_ids"] = [
            x["document_id"] for x in pool if x["relevance"] == 0
        ]
        q["dataset_domain_partition_candidates"] = sorted(
            {
                by_id[x["document_id"]]["source_domain"]
                for x in pool
                if by_id[x["document_id"]]["source_domain"]
            }
        )
        if not q["positive_document_ids"]:
            no_positive += 1
    return no_positive


def jsonl(path, rows):
    with path.open("x", encoding="utf8") as handle:
        for row in rows:
            handle.write(
                json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    receipts = json.loads((args.raw / "downloads.json").read_text(encoding="utf8"))
    for item in receipts:
        p = args.raw / item["source"] / item["path"]
        with p.open("rb") as f:
            if (
                item["size"] != p.stat().st_size
                or file_digest(f, "sha256").hexdigest() != item["sha256"]
            ):
                raise ValueError("download source fingerprint changed")
    docs, queries, qrels = [], [], []
    for load in (import_cmrc, import_miracl, import_scifact, import_cngeo):
        a, b, c = load(args.raw)
        docs.extend(a)
        queries.extend(b)
        qrels.extend(c)
    if len({d["id"] for d in docs}) != len(docs) or len(
        {q["id"] for q in queries}
    ) != len(queries):
        raise ValueError("source identity collision")
    groups, duplicates = family_groups(docs)
    no_positive = partition(queries, docs, qrels, groups)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("documents", docs), ("queries", queries), ("qrels", qrels)):
        jsonl(args.output / f"{name}.jsonl", rows)
    summary = {
        "source_datasets": sorted(META),
        "counts": {
            key: {
                "document_records": sum(d["dataset"] == key for d in docs),
                "document_families": len(
                    {d["family"] for d in docs if d["dataset"] == key}
                ),
                "queries": sum(q["dataset"] == key for q in queries),
                "queries_with_usable_judged_positives": sum(
                    q["dataset"] == key and bool(q["positive_document_ids"])
                    for q in queries
                ),
                "queries_with_judged_competitors": sum(
                    q["dataset"] == key and bool(q["judged_competitor_ids"])
                    for q in queries
                ),
                "query_origins": dict(
                    Counter(q["query_origin"] for q in queries if q["dataset"] == key)
                ),
                "content_grade": META[key][2],
            }
            for key in META
        },
        "all_document_records": len(docs),
        "all_source_family_groups": len(set(groups.values())),
        "all_queries": len(queries),
        "query_without_within_split_positive": no_positive,
        "qrel_count": len(qrels),
        "qrel_with_verified_literal_answer_span": sum(
            bool(r["source_answer_spans"]) for r in qrels
        ),
        "approximate_duplicate_scan": dict(duplicates),
        "source_time_split": "UNAVAILABLE_CANNOT_USE_SNAPSHOT_AS_PUBLICATION_TIME",
        "domain_isolation": "KNOWN_HOSTS_RECORDED_GROUP_SPLIT_IS_NOT_A_DOMAIN_HOLDOUT",
        "verified_logged_user_query_count": 0,
        "data_production_eligibility": False,
        "raw_source_manifest": receipts,
    }
    write(args.output / "scope.json", summary)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k != "raw_source_manifest"},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
