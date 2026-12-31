"""Local only. Validate the two response caches and project paired indicators."""

import argparse
import csv

from scripts import geo009_score as r1
from scripts.geo010_collect import BASE, PANEL, WORK, old, plan
from scripts.geo010_screen import save


def indicators(j, response, refs, upstream):
    old.require(response["status"] == "complete", "do not impute missing responses")
    result = r1.score(j, response, refs, upstream)
    a, s, q = (response["parsed"][key].strip() for key in old.FIELDS)
    cited = set(r1.CITE.findall(s))
    valid = bool(
        cited
        and cited <= j["parts"].keys()
        and not r1.CITE.sub("", s).strip(" \t,，、;；")
    )
    target = cited.intersection(j["target"])
    located = bool(valid and a and q and any(q in j["parts"][i] for i in target))
    old.require(not result["strict"] or located, "target mismatch")
    return {
        "valid": int(valid),
        "ids": "|".join(r1.CITE.findall(s)) or "NONE",
        "residue": int(bool(r1.CITE.sub("", s).strip(" \t,，、;；"))),
        "empty": int(not (a or s or q)),
        "source_empty": int(not s),
        "target_located": int(located),
        "ref_link": int(any(r1.norm(a) == r1.norm(v) and v in q for v in refs)),
        "format_only": int(
            bool(
                valid
                and target
                and q
                and not located
                and any(q in j["parts"][i].replace("**", "") for i in target)
            )
        ),
        **result,
    }


def evaluate(write=False):
    jobs = plan()
    binding = old.read(WORK / "binding.json")
    old.require(
        binding["requests"] == [j["key"] for j in jobs]
        and binding["lock"] == old.read(r1.OUT.parent / "core-research010a/lock.json"),
        "request list",
    )
    docs = {d["id"]: d for d in r1.verify_inputs(PANEL)}
    raw = r1.source(PANEL)
    upstream = r1.load_metrics(
        PANEL.parents[1] / "GEO-REAL-001/BUILD-125/07_compute_visibility_metrics.py"
    )["parse_answer_metrics"]
    with (r1.OUT / "ledger.csv").open(encoding="utf8", newline="") as f:
        baseline = list(csv.DictReader(f))
    rows = []
    oldjobs = old.read(BASE / "main-jobs.json")
    for home, batch in ((BASE, oldjobs), (WORK, jobs)):
        keys = {j["key"] for j in batch}
        for suffix in (".attempt", ".json"):
            old.require(
                {p.stem for p in (home / "answers").glob("*" + suffix)} == keys,
                "unregistered responses",
            )
    for n, (r, control, treatment) in enumerate(
        zip(baseline, oldjobs, jobs, strict=True)
    ):
        d = docs[r["family"]]
        refs = r1.answer_key(raw, d["text"], d["questions"][int(r["q"]) - 1])
        old.require(bool(refs) and int(r["request"]) == n, "reference")
        row = {k: r[k] for k in ("family", "q", "arm", "op", "request")}
        answers = []
        for prefix, j, home in (("old_", control, BASE), ("new_", treatment, WORK)):
            old.require(
                all(str(j[k]) == r[k] for k in ("family", "q", "arm", "op")),
                "assignment",
            )
            key = j["key"]
            old.require(
                (home / "answers" / (key + ".attempt")).read_text(encoding="ascii")
                == key,
                "reservation",
            )
            response = old.validate_cached(
                old.read(home / "answers" / (key + ".json")), j["spec"]
            )
            metrics = indicators(j, response, refs, upstream)
            if prefix == "old_":
                old.require(
                    all(str(v) == r[k] for k, v in metrics.items() if k in r),
                    "009 score drift",
                )
            else:
                row["seconds"] = round(response["seconds"], 5)
                row["tokens"] = response["usage"]["total_tokens"]
            answers.append(response["parsed"]["answer"])
            row.update({prefix + k: v for k, v in metrics.items()})
        row["changed"] = int(answers[0] != answers[1])
        rows.append(row)
    save("contrast.csv", rows, write)
    with (WORK / "sample.csv").open(encoding="utf-8-sig") as f:
        samples = [list(map(int, x)) for x in csv.reader(f)]
    save(
        "resources.csv",
        [
            {
                "n": len(samples),
                "free_D": min(x[0] for x in samples),
                "free_E": min(x[1] for x in samples),
                "gpu_peak": max(x[2] for x in samples),
                "gpu_free": min(x[3] for x in samples),
                "probe_s": old.read(WORK / "probe-done.json")["seconds"],
                "remainder_s": old.read(WORK / "all-done.json")["seconds"],
            }
        ],
        write,
    )
    print(
        {
            k: sum(r[k] for r in rows)
            for k in rows[0]
            if (k.startswith("new_") and k != "new_ids")
            or k in ("tokens", "seconds", "changed")
        }
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    evaluate(p.parse_args().export)
