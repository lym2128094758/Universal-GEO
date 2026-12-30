"""007 regression and resource receipts. Export aggregate measurements, never raw JUnit."""

import argparse
import csv
import json
import platform
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/results/core-research007"
PREVIOUS = OUT.parent / "core-research006"
RUNS = ("regression", "review", "new")
N = 2575


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def coverage(previous, current, added):
    def join(groups):
        result = set()
        for keys in groups:
            require(
                len(keys) == len(set(keys)) and not result.intersection(keys),
                "overlapping batches",
            )
            result.update(keys)
        return result

    before, now = join(previous), join(current)
    diff = {
        "previous": len(before),
        "current_baseline": len(now),
        "missing": len(before - now),
        "unexpected": len(now - before),
    }
    require(before == now and len(before) == N, "test identity drift")
    require(
        added and len(set(added)) == len(added) and not set(added).intersection(before),
        "not new",
    )
    require(
        all(any(n.startswith("test_geo007_") for n in a.split(".")) for a, _ in added),
        "unrelated test",
    )
    return diff


def manifest(folder):
    run = folder / "paired"
    seal = folder / "selection.json"
    require(
        list(sha256(seal.read_bytes().replace(b"\r\n", b"\n")).digest())
        == read(OUT / "selection_pin.json")["sealed_bytes"],
        "private lock",
    )
    record = read(run / "run.json")
    require(
        record["roster"] == read(OUT / "selection_pin.json")["sealed_bytes"]
        and record["parser"] == read(OUT / "protocol.json")["parser"]
        and record["version"] == read(OUT / "paired_summary.json")["version"]
        and {p.name for p in run.iterdir()}
        == {"run.json", "requests.json", "origins.json"}
        and read(run / "requests.json") == record["jobs"] == read(seal)["cohort"] == []
        and read(run / "origins.json") == {}
        and read(seal)["limit"] == 60,
        "nonempty collection or different assessment",
    )
    return {
        "private_selection_match": True,
        "roster_slots": 0,
        "reserved": 0,
        "answer_records": 0,
        "parser": record["parser"],
        "stage": "NO_ELIGIBLE_PAIR",
    }


def export(folder, prior):
    from scripts.geo001_acceptance import suite
    from scripts.geo006_acceptance import resources

    require(
        all(
            p.resolve().is_dir() and not p.resolve().is_relative_to(ROOT)
            for p in (folder, prior)
        ),
        "external logs only",
    )
    old = [
        suite(prior / n)[0] for n in ("regression.xml", "review.xml", "new-final.xml")
    ]
    runs = {k: suite(folder / (k + ".xml")) for k in RUNS}
    data = coverage(old, [runs[n][0] for n in RUNS[:2]], runs["new"][0])
    data["runs"] = {}
    items = []
    for name, (keys, span) in runs.items():
        data["runs"][name] = {
            "passed": len(keys),
            "failures": 0,
            "errors": 0,
            "skipped": 0,
            "seconds": span,
        }
        for i, ((module, _), ms) in enumerate(sorted(keys.items()), 1):
            layer = next(
                (x for x in ("integration", "unit") if x in module.split(".")), "other"
            )
            items.append(
                {"run": name, "ordinal": i, "layer": layer, "result": "PASS", "ms": ms}
            )
    data["distinct"] = len(items)
    data["layers"] = Counter(x["layer"] for x in items)
    data["python"] = platform.python_version()
    data["packages"] = {
        n: version(n)
        for n in ("pytest", "numpy", "scipy", "tokenizers", "scikit-learn", "ruff")
    }
    data["assessment"] = manifest(folder)
    sample = resources(folder / "resources.csv")
    for disk in ("project_bytes", "workspace_bytes"):
        x = sample[disk]
        x["max_drop_from_start"] = x["start"] - x["min"]
    data["sampled"] = sample
    validate(items, data)
    with (OUT / "test_cases.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(items[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(items)
    (OUT / "tests.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8", newline="\n"
    )


def validate(items, data):
    runs = data["runs"]
    require(
        set(runs) == set(RUNS)
        and data["previous"]
        == data["current_baseline"]
        == N
        == runs["regression"]["passed"] + runs["review"]["passed"]
        == read(PREVIOUS / "tests.json")["distinct"]
        and data["missing"] == data["unexpected"] == 0
        and runs["review"]["passed"] == 1,
        "regression totals",
    )
    require(
        data["distinct"] == len(items) == N + runs["new"]["passed"]
        and runs["new"]["passed"] > 0
        and Counter(x["layer"] for x in items) == data["layers"],
        "case totals",
    )
    for x in items:
        require(
            list(x) == ["run", "ordinal", "layer", "result", "ms"]
            and x["result"] == "PASS"
            and x["run"] in RUNS
            and int(x["ms"]) >= 0
            and x["layer"] in ("unit", "integration", "other"),
            "case result",
        )
    for key in RUNS:
        r = runs[key]
        require(
            [int(x["ordinal"]) for x in items if x["run"] == key]
            == list(range(1, 1 + r["passed"]))
            and all(r[n] == 0 for n in ("errors", "failures", "skipped"))
            and r["seconds"] > 0,
            "case membership",
        )
    assessment = data["assessment"]
    pairs = read(OUT / "paired_summary.json")
    require(
        assessment
        == {
            "private_selection_match": True,
            "roster_slots": 0,
            "reserved": 0,
            "answer_records": 0,
            "parser": read(OUT / "protocol.json")["parser"],
            "stage": "NO_ELIGIBLE_PAIR",
        }
        and pairs["result"] == assessment["stage"]
        and pairs["slots"] == pairs["new_attempts"] == pairs["paid_calls"] == 0,
        "assessment totals",
    )
    samples = data["sampled"]
    require(
        samples["samples"] >= 3
        and 0
        < samples["seconds"]
        <= (samples["samples"] - 1) * (samples["max_interval_seconds"] + 0.001)
        and samples["max_interval_seconds"] > 0,
        "sample timing",
    )
    for disk in ("project_bytes", "workspace_bytes", "gpu_used_mib"):
        m = samples[disk]
        require(
            0
            <= m["min"]
            <= min(m["start"], m["end"])
            <= max(m["start"], m["end"])
            <= m["max"],
            "sample range",
        )
        if disk != "gpu_used_mib":
            require(
                m["min"] > 5 * 2**30
                and m["max_drop_from_start"] == m["start"] - m["min"],
                "free disk low or inconsistent",
            )


def check():
    with (OUT / "test_cases.csv").open(encoding="utf8", newline="") as f:
        items = list(csv.DictReader(f))
    data = read(OUT / "tests.json")
    validate(items, data)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--export", nargs=2, type=Path, metavar=("CURRENT", "BASELINE"))
    args = p.parse_args()
    if args.export:
        export(*args.export)
    print(json.dumps(check(), ensure_ascii=False))
