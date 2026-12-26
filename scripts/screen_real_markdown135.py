"""Run source-preserving OP_11A on actual licensed Markdown documents."""

import argparse
import re
import subprocess
from collections import Counter
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import rank
from geo.studio.api import studio
from scripts.evaluate_real119 import indexed_passages, shown
from scripts.run_pipeline099 import offline_database, write

SOURCE_REVISION = "958911e"
FEATURE = re.compile(r"^(#{1,6})\s+(\S.*)$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SET = ("html", "css")
MAX_PER_ARM = 12


def parse(path):
    raw = path.read_text(encoding="utf8")
    if not raw.startswith("---\n"):
        raise ValueError("missing source metadata")
    _, header, article = raw.split("---\n", 2)
    meta = yaml.safe_load(header)
    title = meta["title"]
    if not isinstance(title, str) or "\n" in title:
        raise ValueError("source title must be one line long")
    article = "# " + title + "\n\n" + article.lstrip("\n")
    headings = {}
    level = 0
    fence = None
    for line in article.splitlines(keepends=False):
        boundary = FENCE.match(line)
        if boundary:
            marker = boundary[1]
            if fence is None:
                fence = marker
            elif marker.startswith(fence) and not line[boundary.end() :].strip():
                fence = None
            continue
        match = FEATURE.fullmatch(line)
        if match and fence is None:
            n = len(match[1])
            if n > level + 1:
                headings[line] = "#" * (level + 1) + " " + match[2]
            level = n
    return article, headings, meta["slug"]


def cases(root):
    candidates = {}
    controls = {}
    clean_pool = {}
    size = {}
    for subset in SET:
        directory = root / "files" / "zh-cn" / "web" / subset
        content = sorted(
            directory.rglob("index.md"),
            key=lambda p: fingerprint(p.relative_to(root).as_posix()),
        )
        size[subset] = len(content)
        good = []
        untouched = []
        for path in content:
            try:
                article, headings, slug = parse(path)
            except (ValueError, KeyError, yaml.YAMLError):
                continue
            if not 800 <= len(article) <= 14000:
                continue
            row = {
                "slug": slug,
                "original": article,
                "expected": headings,
                "source_path": path.relative_to(root).as_posix(),
            }
            if headings:
                good.append(row)
            else:
                untouched.append(row)
        candidates[subset] = good[:MAX_PER_ARM]
        controls[subset] = untouched[:MAX_PER_ARM]
        clean_pool[subset] = untouched[MAX_PER_ARM : MAX_PER_ARM + 8]
    return candidates, controls, clean_pool, size


def valid_change(before, after, expected):
    old, new = before.splitlines(keepends=True), after.splitlines(keepends=True)
    if len(old) != len(new):
        return False
    changes = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    return len(changes) == 1 and expected.get(changes[0][0].rstrip("\r\n")) == changes[
        0
    ][1].rstrip("\r\n")


def local_coverage(query, original, competitor_texts, reference):
    docs = indexed_passages(original, competitor_texts)
    result = rank(query, docs, None)["bm25"]
    contexts, used = shown(docs, [k["key"] for k in result[:5]], 256)
    return {
        "passed_literal_heading": any(
            reference in t for k, t in contexts if k.startswith("T/")
        ),
        "tokens": used,
    }


def execute(db, families, labels, pools):
    outcomes = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, data):
            response = client.post("/api/" + route, json=data)
            response.raise_for_status()
            return response.json()

        for subset in SET:
            for cohort, population in (
                ("GAP", families[subset]),
                ("CONTROL", labels[subset]),
            ):
                for index, candidate in enumerate(population):
                    body = candidate["original"]
                    anchors = candidate["expected"]
                    heading = next(iter(anchors), body.splitlines()[0])
                    query = heading.lstrip("# ")
                    ref = re.split(r"[\[{(（]", query, maxsplit=1)[0].strip() or query
                    space = f"mdn135-{subset}-{cohort}-{index}"
                    post("projects", {"name": space})
                    post(
                        "save",
                        {
                            "space": space,
                            "kind": "article",
                            "name": "draft",
                            "body": {
                                "name": "draft",
                                "text": body,
                                "query": query,
                                "format": "markdown",
                                "frozen": [],
                            },
                        },
                    )
                    proposal = post(
                        "flow/plan",
                        {
                            "space": space,
                            "name": "draft",
                            "revision": 1,
                            "queries": [query],
                            "strategies": ["STR_CORE_0011"],
                            "algorithm": "GREEDY",
                            "mode": "单策略实验",
                            "budget": 1,
                            "edit_budget": 60,
                            "runtime_ms": 2500,
                        },
                    )
                    peers = {
                        f"C{i}": r["original"] for i, r in enumerate(pools[subset])
                    }
                    basis = local_coverage(query, body, peers, ref)
                    best = None
                    rejected = []
                    for action in proposal["actions"]:
                        if action["operation"] != "OP_11A":
                            continue
                        run = post(
                            "flow/run",
                            {
                                "space": space,
                                "plan": proposal["execution_id"],
                                "approve": True,
                                "only": action["id"],
                            },
                        )
                        if run["publication"]:
                            raise ValueError(
                                "research markdown experiment cannot publish"
                            )
                        trial = run["rounds"][0] if run["rounds"] else None
                        if (
                            trial
                            and trial["verdict"] == "PASS"
                            and valid_change(body, trial["text"], anchors)
                        ):
                            approval = post(
                                "flow/feedback",
                                {
                                    "space": space,
                                    "execution_id": run["execution_id"],
                                    "action": "accept",
                                    "round": 1,
                                },
                            )
                            if approval["result_revision"] != 2:
                                raise ValueError(
                                    "approved candidate was not stored in isolated workbench"
                                )
                            best = trial | {
                                "accepted_version": approval["result_revision"]
                            }
                            break
                        rejected += run["rejected"]
                    outcome = (
                        basis
                        if best is None
                        else local_coverage(query, best["text"], peers, ref)
                    )
                    outcomes.append(
                        candidate
                        | {
                            "subset": subset,
                            "cohort": cohort,
                            "query": query,
                            "proposal": proposal["excluded"],
                            "baseline": basis,
                            "outcome": outcome,
                            "approved_exact_layout_candidate": best,
                            "rejected": rejected,
                        }
                    )
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    commit = subprocess.check_output(
        ["git", "-C", str(args.source), "rev-parse", "HEAD"], text=True
    ).strip()
    if not commit.startswith(SOURCE_REVISION):
        raise ValueError("MDN checkout differs from preregistered revision")
    families, controls, pool_size, examined = cases(args.source)
    with offline_database() as db:
        rows = execute(db, families, controls, pool_size)
    metrics = {}
    for group in ("GAP", "CONTROL"):
        records = [r for r in rows if r["cohort"] == group]
        versions = [
            r for r in records if r["approved_exact_layout_candidate"] is not None
        ]
        metrics[group] = {
            "families": len(records),
            "approved_exact_candidates": len(versions),
            "isolated_saved_v2": sum(
                r["approved_exact_layout_candidate"]["accepted_version"] == 2
                for r in versions
            ),
            "paired_coverage_delta_counts": {
                str(i): sum(
                    int(r["outcome"]["passed_literal_heading"])
                    - int(r["baseline"]["passed_literal_heading"])
                    == i
                    for r in records
                )
                for i in (-1, 0, 1)
            },
            "review_findings": dict(
                Counter(
                    i["code"]
                    for r in records
                    for a in r["rejected"]
                    for i in a["issues"]
                )
            ),
            "editor_exclusions": dict(
                Counter(v for r in records for v in r["proposal"].values())
            ),
        }
    args.output.mkdir(parents=True, exist_ok=True)
    write(args.output / "mdn-layout-private-local.json", rows)
    write(
        args.output / "mdn-workbench-build135.json",
        {
            "work_package": "BUILD-135",
            "upstream_revision_short": SOURCE_REVISION,
            "source": "MDN Chinese translation HTML/CSS snapshot",
            "independent_articles_examined": examined,
            "selection": "CONTENT_MARKDOWN_HEADINGS_BEFORE_EVALUATION",
            "provenance": [
                {
                    "source_path": row["source_path"],
                    "local_article_sha256": fingerprint(row["original"]),
                }
                for row in rows
            ],
            "scope": "REAL_PUBLIC_DOCUMENTS_RESEARCH_ONLY",
            "results": metrics,
            "production_publication": False,
            "actual_user_query_in_this_run": False,
        },
    )


if __name__ == "__main__":
    main()
