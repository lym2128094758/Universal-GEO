"""Build and verify a public review from curated evidence. No model or database access."""

import argparse
import csv
import difflib
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
PACK = "research/designer-review"
HUB = "research/review/mvp001"
ART = "research/review/article-cases"
MANIFEST = PACK + "/review_manifest.json"
EVIDENCE = HUB + "/17_evidence_manifest.json"
FIELDS = {
    "stage",
    "baseline",
    "progress",
    "experiments",
    "capabilities",
    "failures",
    "cases",
    "open",
}
PAGES = {
    "MASTER_REPORT.md": "progress",
    "DESIGNER_START_HERE.md": "progress",
    "EXPERIMENT_STATUS.md": "experiments",
    "STRATEGY_STATUS.md": "capabilities",
    "MODULE_STATUS.md": "capabilities",
    "research/NEGATIVE_RESULTS.md": "failures",
    "ARTICLE_OPTIMIZATION_STATUS.md": "cases",
    "OPEN_PROBLEMS.md": "open",
    "DEVELOPMENT_PROGRESS.md": "progress",
}
ROOTS = (
    set(PAGES)
    | {
        k + ".md"
        for k in [
            "SYSTEM_ARCHITECTURE",
            "SAFETY_STATUS",
            "RESEARCH_INDEX",
            "CURRENT_DECISIONS",
            "NEXT_WORK_PACKAGE",
            "REPRODUCE",
            "PUBLICATION_MANIFEST",
        ]
    }
    | {
        "research/CLAIM_EVIDENCE_MATRIX.md",
        "research/HISTORICAL_RESEARCH_INDEX.md",
        "research/RESEARCH_VERSION_MATRIX.csv",
        "research/MISSING_RESEARCH.md",
        "research/EXPERIMENT_REGISTRY.csv",
        "research/results/mvp_engine.json",
        "src/geo/studio/web/deep3.js",
        "scripts/geo_review.py",
        "scripts/geo_public_sync.py",
        "scripts/geo_sync_audit.py",
        "scripts/geo_github_sync.py",
        "tests/unit/test_geo_review.py",
        "AGENTS.md",
        "RESUME_PROMPT.md",
        "docs/mvp.md",
    }
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def require(value, reason):
    if not value:
        raise ValueError(reason)


def normal(path):
    return (
        path.read_bytes().replace(b"\r\n", b"\n")
        if path.suffix != ".png"
        else path.read_bytes()
    )


def record(root, names):
    out = []
    for name in sorted(names):
        file = root / name
        require(
            file.is_file()
            and not file.is_symlink()
            and file.resolve().is_relative_to(root.resolve()),
            name,
        )
        raw = normal(file)
        out.append(
            {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        )
    return out


def links(root, files):
    count = 0
    for name in sorted(files):
        if not name.endswith(".md"):
            continue
        page = root / name
        for target in re.findall(r"\]\(([^)\n]+)\)", page.read_text(encoding="utf8")):
            rel = unquote(target.split("#", 1)[0]).strip("<>")
            if not rel or rel.startswith("https://"):
                continue
            require(
                "\\" not in rel and not rel.startswith("/") and ":" not in rel,
                name + " unsafe link " + rel,
            )
            dest = (page.parent / rel).resolve()
            require(
                dest.is_relative_to(root.resolve()) and dest.exists(),
                name + " missing " + rel,
            )
            current = root.resolve()
            for part in dest.relative_to(current).parts:
                require(
                    part in {p.name for p in current.iterdir()},
                    name + " case mismatch " + rel,
                )
                current = current / part
            count += 1
    return count


def generate(root, write=False):
    pack = root / PACK
    stage = read(pack / "stage.json")
    require(
        set(stage) == FIELDS
        and all(
            isinstance(x, str) and x.strip() and "\n" not in x for x in stage.values()
        ),
        "Invalid stage fields",
    )

    def emit(name, data):
        text = (
            json.dumps(data, ensure_ascii=False, indent=2) + "\n"
            if not isinstance(data, str)
            else data
        )
        path = root / name
        if write:
            path.write_text(text, encoding="utf8", newline="\n")
        else:
            require(
                path.is_file() and path.read_text(encoding="utf8") == text,
                "Stale review: " + name,
            )

    for name, key in PAGES.items():
        text = (root / name).read_text(encoding="utf8")
        head, sep, body = text.partition("\n")
        require(sep and head.startswith("# "), name)
        block = (
            "\n<!-- review:start -->\n**"
            + stage["stage"]
            + " · "
            + stage["baseline"]
            + "**　"
            + stage[key]
            + "\n<!-- review:end -->\n"
        )
        body = re.sub(
            r"^\n<!-- review:start -->\n.*?\n<!-- review:end -->\n",
            "",
            body,
            flags=re.DOTALL,
        )
        emit(name, head + "\n" + block + body)
    catalog = rows(root / "research/EXPERIMENT_REGISTRY.csv")
    for item in catalog:
        for file in [
            root / "research" / item["research_report"],
            root / item["repo_code"],
        ]:
            require(
                file.exists() and file.resolve().is_relative_to(root.resolve()),
                str(file),
            )
        cmd = item["offline_check"]
        require(
            cmd == "python scripts/geo_review.py check"
            or (
                re.fullmatch(r"python -m pytest -q tests/unit/test_[a-z0-9_]+\.py", cmd)
                and (root / cmd.split()[-1]).is_file()
            ),
            "Invalid offline check " + cmd,
        )
    articles = read(root / HUB / "03_article_comparison.json")
    variants = rows(root / ART / "variants.csv")
    require(len({x["case"] for x in articles}) == len(articles), "Duplicate case")
    require(
        Counter(z["case"] for z in variants)
        == {x["case"]: x["variants"] for x in articles},
        "Variant mismatch",
    )
    historical = []
    for page in sorted((root / ART).glob("K*.json")):
        item = read(page)
        require(
            page.stem == item["id"]
            and item["original"].strip()
            and len(item["rounds"]) >= 2,
            "Historical case identity",
        )
        before = item["original"]
        for i, change in enumerate(item["rounds"], 1):
            expected = list(
                difflib.unified_diff(
                    before.splitlines(),
                    change["text"].splitlines(),
                    fromfile=f"v{i - 1}",
                    tofile=f"v{i}",
                    n=0,
                    lineterm="",
                )
            )
            require(
                expected and expected == change["delta"] and change["round"] == i,
                "Round diff mismatch",
            )
            before = change["text"]
        historical.append(
            {
                "case": item["id"],
                "rounds": len(item["rounds"]),
                "selected": item["selected_round"],
                "file": page.relative_to(root).as_posix(),
            }
        )
    emit(
        PACK + "/article_case_inventory.json",
        {
            "stage": stage["stage"],
            "current": stage["cases"],
            "separate_historical_cases": historical,
            "mvp_entries": len(articles),
            "versions": len(variants),
            "changed": sum(int(z["changed"]) for z in variants),
            "full": [x["case"] for x in articles if x["text"] != "LOCAL_ONLY"],
            "index": HUB + "/03_article_comparison.json",
            "records": ART + "/variants.csv",
        },
    )
    emit(
        PACK + "/experiment_inventory.json",
        {
            "latest": stage["experiments"],
            "registry": "research/EXPERIMENT_REGISTRY.csv",
            "checkpoints": sum(x["source"] == "checkpoint_only" for x in catalog),
            "experiments": [
                x["id"] for x in catalog if x["source"] != "checkpoint_only"
            ],
            "scores": HUB + "/08_experiment_results.csv",
            "method": HUB + "/16_reproduction_guide.md",
        },
    )
    emit(
        PACK + "/latest_status.json",
        stage
        | {
            "modules": len(read(pack / "system_inventory.json")),
            "strategies": len(read(pack / "strategy_inventory.json")),
            "operations": len(read(pack / "operation_inventory.json")),
        },
    )
    emit(
        PACK + "/important_findings.md",
        "# "
        + stage["stage"]
        + " · 实验与失败\n\n"
        + stage["experiments"].replace("](research/", "](../")
        + "\n\n"
        + stage["failures"].replace("](research/", "](../")
        + "\n\n[逐项证据](../NEGATIVE_RESULTS.md)\n",
    )
    emit(
        PACK + "/unresolved_questions.md",
        "# 未决问题\n\n"
        + stage["open"]
        + "\n\n[待裁决](../../CURRENT_DECISIONS.md) · [验收欠项](../review/mvp001/15_remaining_problems.md)\n",
    )
    names = ROOTS | {
        p.relative_to(root).as_posix()
        for area in (
            "research/review",
            PACK,
            "research/results/geo001-round1",
            "research/results/geo001-round2",
            "research/results/core-research006",
            "research/results/core-research007",
            "research/results/core-research009",
            "research/results/core-research010a",
            "research/results/core-research010b",
            "research/results/core-research011",
            "research/results/core-research012",
            "research/results/core-research013",
        )
        for p in (root / area).rglob("*")
        if p.is_file()
    }
    names -= {MANIFEST, EVIDENCE}
    emit(
        EVIDENCE,
        record(root, {n for n in names if n.startswith((HUB + "/", ART + "/"))}),
    )
    emit(MANIFEST, record(root, names | {EVIDENCE}))
    return links(root, names)


def validate(root, stats=False):
    folder = root / HUB
    rr = rows(folder / "08_experiment_results.csv")
    calls = rows(folder / "calls.csv")
    require(len(calls) == len({c["call"] for c in calls}) == 1816, "Call cardinality")
    require(
        {c["call"] for c in calls if c["phase"] == "answer"}
        == {r["request_id"] for r in rr},
        "Request linkage",
    )
    require(
        Counter(r["phase"] for r in rr) == {"smoke": 672, "full": 1640, "paper": 240},
        "Phase sizes",
    )
    require(
        len({r["query_id"] for r in rr}) == 208
        and len({r["article_family_id"] for r in rr}) == 104,
        "Input cardinality",
    )
    require(len({r["request_id"] for r in rr}) == 977, "Request count")
    key = [
        "phase",
        "article_family_id",
        "query_id",
        "method",
        "engine",
        "model",
        "seed",
    ]
    require(
        len({tuple(r[k] for k in key) for r in rr}) == len(rr), "Repeated assignment"
    )
    require(
        all(
            int(r["strict_citation"])
            == int(all(r[k] == "1" for k in ("target", "supported", "fact")))
            for r in rr
        ),
        "Citation rule drift",
    )
    main = [
        r
        for r in rr
        if r["phase"] == "full"
        and r["engine"] == "GE-02"
        and r["endpoint"] == "official"
    ]
    totals = {}
    for a in ("A0", "A2", "A5"):
        group = [r for r in main if r["method"] == a]
        totals[a] = [
            len(group),
            sum(int(r["answer_correct"]) for r in group),
            sum(int(r["strict_citation"]) for r in group),
        ]
    require(
        totals == {"A0": [124, 50, 25], "A2": [124, 44, 17], "A5": [124, 51, 22]},
        "Primary outcomes",
    )
    funnel = rows(folder / "07_decision_funnel.csv")
    pool = defaultdict(list)
    for r in rows(folder / "drafts.csv"):
        if r["a5_reason"] == "ELIGIBLE":
            pool[r["family"]].append(
                (
                    float(r["q0_proxy_delta"]) + float(r["q1_proxy_delta"]),
                    -int(r["after_chars"]),
                    r["method"],
                )
            )
    require(
        [
            len(funnel),
            sum(r["plan_status"] == "PLANNED" for r in funnel),
            sum(int(r["changed"]) > 0 for r in funnel),
            sum(int(r["review_required"]) > 0 for r in funnel),
            sum(int(r["review_required"]) for r in funnel),
            len(pool),
        ]
        == [100, 87, 79, 32, 67, 6],
        "Selection funnel",
    )
    for r in funnel:
        picks = pool.get(r["family"])
        require(
            r["selection"] == (max(picks)[2] if picks else "FALLBACK"),
            "Selection mismatch",
        )
    safety = rows(folder / "10_safety_verification.csv")
    require(
        len(safety) == 1788
        and sum(
            x["dataset"] == "legacy1040" and x["reason"] == "OUTSIDE_GRAMMAR"
            for x in safety
        )
        == 1040,
        "Safety scope",
    )
    if stats:
        sys.path[:0] = [str(root), str(root / "src")]
        from geo.build_strategy import catalog
        from geo.build_strategy.engine import EDIT
        from geo.studio.flow import ALLOWED
        from scripts.audit_core_optimization146 import MANUAL_ONLY

        registry = catalog()
        for name, field in (("strategy", "strategies"), ("operation", "operations")):
            require(
                json.loads(json.dumps(registry[field]))
                == read(root / PACK / (name + "_inventory.json")),
                "Stale registry " + name,
            )
        index = {a["operation_id"]: a for a in registry["operations"]}
        measured = rows(folder / "06_operation_execution_matrix.csv")
        require(len(index) == len(measured) == 62, "Operation count")
        for row in measured:
            k = row["operation"]
            expected = [
                index[k]["route"] in EDIT,
                k[3:] in ALLOWED,
                k[3:] in ALLOWED and k not in MANUAL_ONLY,
            ]
            require(
                [int(row[col]) for col in ("executor", "studio", "auto_entry")]
                == expected,
                "Stale capability " + k,
            )
        from scripts.mvp_stats import compare, summarize

        saved = read(root / "research/results/mvp_engine.json")
        for phase in ("smoke", "paper", "full"):
            data = []
            for r in rr:
                if r["phase"] != phase:
                    continue
                row = {
                    k: None if v == "" else int(v) if v.isdigit() else v
                    for k, v in r.items()
                }
                data.append(
                    row
                    | {
                        "family": row["article_family_id"],
                        "qid": int(r["query_id"][-1]),
                        "arm": row["method"],
                        "generator": row["model"],
                        "engine_id": row["engine"],
                        "request": row["request_id"],
                        "status": row["safety_status"],
                        "changed": row["original_or_modified"] == "modified",
                        "correct": row["answer_correct"],
                        "adopted": row["strict_citation"],
                    }
                )
            require(
                summarize(data) == saved["counts"][phase], "Group mismatch " + phase
            )
            if phase == "full":
                require(
                    compare(data) == saved["paired"],
                    "Bootstrap, permutation or Holm mismatch",
                )
    return {
        "scores": len(rr),
        "calls": len(calls),
        "main": totals,
        "paired": 288 if stats else None,
    }


def check(root=ROOT, stats=False):
    return {"links": generate(root), **validate(root, stats)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("refresh", "check", "stats"))
    action = p.parse_args().action
    if action == "refresh":
        generate(ROOT, write=True)
    print(json.dumps(check(ROOT, action == "stats"), ensure_ascii=False))
