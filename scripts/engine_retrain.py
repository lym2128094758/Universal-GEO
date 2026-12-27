"""Independent local snapshot replay and conservative study inventory."""

import argparse
from collections import Counter
from pathlib import Path

from geo.studio.engine_shadow import load as trusted
from geo.studio.engine_shadow import predict
from scripts.core002_stats import load, write
from scripts.engine_train import FEATURES, build, dataset, key, train
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def reproduce(folder, source=None):
    facts = read(folder / "snapshot.json")
    info = read(folder / "training.json")
    if info["snapshot"] != key(facts) or info["code"] != file_hash(
        Path(__file__).with_name("engine_train.py")
    ):
        raise ValueError("training lineage")
    if source is not None:
        import tempfile

        with tempfile.TemporaryDirectory() as temp:
            new = dataset(Path(temp) / "test.sqlite", build(source), info["cutoff_ns"])
            if facts != new:
                raise ValueError("input replay")
    model = trusted(folder / "model.json", info["model"])
    again, report = train(facts)
    if again != model or report != read(folder / "oof.json"):
        raise ValueError("fit drift")
    if not all(
        predict(again, x["features"]) == predict(model, x["features"]) for x in facts
    ):
        raise ValueError("prediction drift")
    return {
        "n": len(facts),
        "groups": len(report["folds"]),
        "identical": True,
        "rebuilt": source is not None,
    }


def inventory(repo, folder):
    vault = repo / "research/review"
    hub = vault / "mvp001"
    rows = load(hub / "08_experiment_results.csv")
    calls = load(hub / "calls.csv")
    funnel = load(hub / "07_decision_funnel.csv")
    by_id = {
        z["call"] for z in calls if z["kind"] == "answer" and z["phase"] == "answer"
    }
    keys = {x["request_id"] for x in rows}
    if (
        keys != by_id
        or len(rows) != 2552
        or len(keys) != 977
        or len(funnel) != 100
        or sum(int(x["draft_slots"]) for x in funnel) != 516
    ):
        raise ValueError("MVP drift")
    focus = [
        x
        for x in rows
        if x["phase"] == "full"
        and x["engine"] == "GE-02"
        and x["endpoint"] == "official"
    ]
    if (
        len({x["article_family_id"] for x in focus}) != 62
        or len({x["query_id"] for x in focus}) != 124
    ):
        raise ValueError("MVP main")
    summary = []
    for arm in sorted({x["method"] for x in focus}):
        subset = [x for x in focus if x["method"] == arm]
        summary.append(
            {
                "arm": arm,
                "n": len(subset),
                "correct": sum(int(x["answer_correct"]) for x in subset),
                "adopted": sum(int(x["strict_citation"]) for x in subset),
            }
        )
    write(folder / "mvp.csv", summary)

    def audit(name, data, calls, role, label):
        return {
            "source": name,
            "rows": len(data),
            "families": len({x["article_family_id"] for x in data}),
            "questions": len({x["query_id"] for x in data}),
            "requests": calls,
            "unscored": sum(not x["answer_correct"] for x in data),
            "repeated_assignments": len(data) - calls,
            "permission": "local research",
            "labels": label,
            "use": role,
        }

    sources = [
        audit("MVP", rows, len(keys), "audit only; old reuse", "mixed official/proxy")
    ]
    for note in sorted((vault / "history").glob("GEO-*.md")):
        if not any(
            k in note.stem for k in ("-EXP", "-EXEC", "-PLAN", "-VERIFY", "-MODEL")
        ):
            continue
        text = note.read_text(encoding="utf8")
        if len(text.strip()) < 50:
            raise ValueError("empty legacy")
        sources.append(
            {
                "source": note.stem,
                "rows": None,
                "families": None,
                "questions": None,
                "requests": None,
                "unscored": None,
                "repeated_assignments": None,
                "permission": "report only",
                "labels": "mixed, unaligned",
                "use": "exclude: no comparable source/gate/time binding",
            }
        )
    for name in ("RD1", "RD2", "RD3", "RD4"):
        sources.append(
            {
                "source": name,
                "rows": None,
                "families": None,
                "questions": None,
                "requests": None,
                "unscored": None,
                "repeated_assignments": None,
                "permission": "audit only",
                "labels": "overlap or mixed",
                "use": "exclude: incompatible outcome or split",
            }
        )
    main = load(vault / "core002/outcomes.csv")
    measured = [x for x in main if x["request"]]
    sources.append(
        {
            "source": "CORE-002",
            "rows": len(main),
            "families": len({x["family"] for x in main}),
            "questions": len(
                {
                    (x["family"], x["role"])
                    for x in main
                    if x["role"].startswith("hidden")
                }
            ),
            "requests": len({x["request"] for x in measured}),
            "unscored": len(main) - len(measured),
            "repeated_assignments": len(measured)
            - len({x["request"] for x in measured}),
            "permission": "local derived only",
            "labels": "official aliases, automatic score",
            "use": "first hidden A3/A6 vs A0 parsed safe pairs",
        }
    )
    sources.append(
        {
            "source": "ENGINE-01",
            "rows": len(read(vault / "engine01/cases.json")),
            "families": 10,
            "questions": None,
            "requests": None,
            "unscored": None,
            "repeated_assignments": None,
            "permission": "fictional",
            "labels": "no human",
            "use": "integration only",
        }
    )
    write(folder / "sources.csv", sources)


def share(root, model, folder):
    folder.mkdir(exist_ok=True, parents=True)
    inventory(root, folder)
    report = read(model / "oof.json")
    for k in ("results", "policies", "curve"):
        write(folder / (k + ".csv"), report[k])
    freeze(
        folder,
        {
            "evaluation.json": {
                k: report[k] for k in ("labels", "metrics", "n", "families")
            },
            "contracts.json": {
                "before": [
                    "length",
                    "paragraphs",
                    "sentences",
                    "digits",
                    "limits",
                    "query_length",
                    "overlap",
                    "first_position",
                ],
                "post_generation": list(FEATURES),
                "evaluation_only": [
                    "hidden",
                    "answers",
                    "correct",
                    "adopted",
                    "rank_oracle",
                    "target",
                    "human",
                    "request",
                ],
                "fold_seed": 3102,
                "unit": "family",
                "permitted": "offline shadow only",
                "estimator": "ridge 12 and pairwise logistic l2 0.15",
                "production_change": False,
            },
        },
    )
    write(
        folder / "labels-needed.csv",
        [
            {
                "task": k,
                "group": "",
                "rater": "",
                "independent_label": "",
                "allowed": reason,
            }
            for k, reason in (
                ("M01", "意图类别或未知"),
                ("M02", "重复、证据不足或限定不清，可多选"),
                ("M03", "逐操作硬资格内可编辑性，未试留空"),
            )
        ],
    )
    return Counter(x["policy"] for x in report["policies"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("--root", type=Path)
    p.add_argument("--share", type=Path)
    a = p.parse_args()
    print(reproduce(a.model, a.root))
    if a.share:
        print(share(Path(__file__).resolve().parents[1], a.model, a.share))
