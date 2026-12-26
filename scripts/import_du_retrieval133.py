"""Import the published offline Chinese search benchmark without redistributing raw texts."""

import argparse
import json
from collections import Counter
from hashlib import file_digest, sha256
from pathlib import Path
from statistics import fmean

import duckdb
import httpx

from geo.application.hybrid_retrieval import tokenize
from geo.experiments.local_pilot_retrieval import rank
from scripts.import_real117 import family_groups, jsonl, normalized
from scripts.run_pipeline099 import write

MANIFEST = (
    Path(__file__).resolve().parents[1] / "research/corpus/duretrieval-build133.json"
)


def hydrate(root, manifest, fetch):
    root.mkdir(parents=True, exist_ok=True)
    repo = manifest["dataset"]
    revision = manifest["upstream_revision_short"]
    for file in manifest["files"]:
        path = root / file["name"]
        if not path.exists() and fetch:
            url = f"{repo}/resolve/{revision}/{file['path']}"
            with httpx.stream(
                "GET", url, timeout=45, follow_redirects=True
            ) as download:
                download.raise_for_status()
                staged = path.with_suffix(".part")
                with staged.open("wb") as handle:
                    for chunk in download.iter_bytes():
                        handle.write(chunk)
            with staged.open("rb") as handle:
                digest = file_digest(handle, "sha256").hexdigest()
            if staged.stat().st_size != file["bytes"] or digest != file["sha256"]:
                raise ValueError(
                    "upstream snapshot did not match the frozen fingerprint"
                )
            staged.replace(path)
        with path.open("rb") as handle:
            actual = file_digest(handle, "sha256").hexdigest()
        if path.stat().st_size != file["bytes"] or actual != file["sha256"]:
            raise ValueError(f"frozen Parquet integrity mismatch for {file['name']}")


def load(root, out):
    with duckdb.connect() as db:
        for view, name in (
            ("items", "corpus.parquet"),
            ("questions", "queries.parquet"),
            ("qrels", "data.parquet"),
        ):
            db.read_parquet(str(root / name)).create_view(view, replace=False)
        doc_count, unique_doc, nulls = db.execute(
            "SELECT count(*), count(DISTINCT _id), count(*) FILTER (WHERE text IS NULL) FROM items"
        ).fetchone()
        if doc_count != unique_doc or nulls:
            raise ValueError(
                "upstream passages contain invalid identities or empty labels"
            )
        queries = db.execute("SELECT _id,text FROM questions ORDER BY _id").fetchall()
        if len(queries) != len({k for k, _ in queries}) or any(
            not t for _, t in queries
        ):
            raise ValueError("invalid search-log query identities")
        rows = db.execute(
            'SELECT "query-id","corpus-id",score FROM qrels ORDER BY 1,2'
        ).fetchall()
        keys = set()
        query_keys = {qid for qid, _ in queries}
        for qid, pid, score in rows:
            if (qid, pid) in keys or qid not in query_keys or score is None:
                raise ValueError("invalid query/passage judgment identity")
            keys.add((qid, pid))
        missing = db.execute(
            'SELECT COUNT(*) FROM qrels q LEFT JOIN items d ON q."corpus-id"=d._id WHERE d._id IS NULL'
        ).fetchone()[0]
        if missing:
            raise ValueError("qrels contain unbound passage IDs")
        exact_text_groups = db.execute(
            "SELECT count(DISTINCT text) FROM items"
        ).fetchone()[0]
        judged = db.execute(
            'SELECT DISTINCT d._id,d.title,d.text FROM items d JOIN qrels q ON q."corpus-id"=d._id'
        ).fetchall()
    documents = [
        {
            "id": key,
            "title": title or "",
            "text": text,
            "source_domain": None,
            "source_family": key,
        }
        for key, title, text in judged
    ]
    groups, duplicate_counts = family_groups(documents)
    qrel_counter = Counter(qid for qid, _, score in rows if score > 0)
    out.mkdir(parents=True, exist_ok=False)
    jsonl(
        out / "queries-official-dev.jsonl",
        (
            {
                "id": qid,
                "query": text,
                "query_timestamp": None,
                "log_origin": "BAIDU_SEARCH_REAL_USER",
                "upstream_split": "dev",
                "user_identity": None,
                "positive_judgments": qrel_counter[qid],
            }
            for qid, text in queries
        ),
    )
    jsonl(
        out / "judgments-official-dev.jsonl",
        (
            {
                "query_id": qid,
                "passage_id": pid,
                "relevance": score,
                "family": groups[pid],
                "answer_span": None,
                "annotation_kind": "PASSAGE_RELEVANCE",
            }
            for qid, pid, score in rows
        ),
    )
    jsonl(
        out / "judged-passage-groups.jsonl",
        (
            {
                "passage_id": pid,
                "family": f,
                "domain": None,
                "publication_time": None,
            }
            for pid, f in sorted(groups.items())
        ),
    )
    return {
        "work_package": "BUILD-133",
        "scope": "MTEB_REPACKAGED_DURETRIEVAL_DEV_OFFLINE",
        "search_log_queries": len(queries),
        "exact_normalized_query_groups": len({normalized(t) for _, t in queries}),
        "passage_records": doc_count,
        "distinct_exact_texts": exact_text_groups,
        "qrels": len(rows),
        "judged_passages": len(judged),
        "judged_passage_families": len(set(groups.values())),
        "relevance_histogram": dict(Counter(score for _, _, score in rows)),
        "queries_without_positive_qrels": sum(
            key not in qrel_counter for key, _ in queries
        ),
        "judged_subset_duplicates": dict(duplicate_counts),
        "connected_original_benchmark_splits": ["dev"],
        "domain_time_isolation_status": "UNAVAILABLE",
        "official_train_test_imported": False,
        "raw_corpus_redistributed": False,
        "independent_human_answer_labels": False,
    }


def probe(root, out):
    """Sample fixed official queries and challenging unjudged competitor passages."""
    with duckdb.connect() as db:
        db.read_parquet(str(root / "corpus.parquet")).create_view("passages")
        db.read_parquet(str(root / "queries.parquet")).create_view("questions")
        db.read_parquet(str(root / "data.parquet")).create_view("labels")
        query_pool = db.execute(
            "SELECT _id, text FROM questions ORDER BY sha256('geo133/' || _id) LIMIT 48"
        ).fetchall()
        result = []
        for qid, query in query_pool:
            judged = dict(
                db.execute(
                    """
                    SELECT p._id, p.text FROM passages p JOIN labels r ON p._id = r."corpus-id"
                    WHERE r."query-id" = ? AND r.score > 0
                    """,
                    [qid],
                ).fetchall()
            )
            tokens = sorted(
                {w for w in tokenize(query) if len(w) >= 2}, key=lambda w: (-len(w), w)
            )
            params = [*tokens[:6], qid]
            rival_pool = db.execute(
                """
                WITH available AS (
                    SELECT _id, text, list_sum(list_transform(?::VARCHAR[], term -> contains(text, term)::INT)) AS overlap
                    FROM passages WHERE NOT EXISTS (
                        SELECT 1 FROM labels r WHERE r."query-id" = ? AND r."corpus-id" = passages._id
                    )
                ) SELECT _id,text FROM available ORDER BY overlap DESC NULLS LAST, _id LIMIT 48
                """,
                [params[:-1], params[-1]],
            ).fetchall()
            ordered = rank(query, judged | dict(rival_pool), None)["bm25"]
            observed = [row["rank"] for row in ordered if row["key"] in judged]
            result.append(
                {
                    "query_id": qid,
                    "positives": len(judged),
                    "unjudged_competitors": len(rival_pool),
                    "best_rank": min(observed),
                    "recall_at_10": sum(i <= 10 for i in observed) / len(judged),
                    "query_sha256": sha256(query.encode()).hexdigest(),
                }
            )
    jsonl(out / "retrieval-probe-private-local.jsonl", result)
    return {
        "queries": len(result),
        "positive_recall_at_10_mean": fmean(r["recall_at_10"] for r in result),
        "hit_at_10_fraction": fmean(r["best_rank"] <= 10 for r in result),
        "mrr": fmean(1 / r["best_rank"] for r in result),
        "scheme": "LABEL_POSITIVES_PLUS_LEXICAL_UNJUDGED_RIVALS_RECEIPT",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf8"))
    hydrate(args.source, manifest, args.fetch)
    result = load(args.source, args.output)
    if args.probe:
        result["local_retrieval_probe"] = probe(args.source, args.output)
    write(args.output / "duretrieval-build133.json", result)


if __name__ == "__main__":
    main()
