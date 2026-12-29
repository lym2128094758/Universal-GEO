"""Read-only family-level data quality checks. No fitter, weight or training path."""

import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from scripts.bt_history import table, write
from scripts.fix001_feedback import HUB


def binary(value):
    if str(value) in ("1", "True", "true"):
        return True
    if str(value) in ("0", "False", "false"):
        return False
    raise ValueError("unknown boolean")


def tally(rows):
    cohorts = defaultdict(dict)
    versions = {}
    owners = {}
    keys = set()
    for r in rows:
        cohort = r["cohort"]
        family = r["family"]
        if (
            cohort not in ("natural", "opportunity")
            or not family
            or owners.setdefault(family, cohort) != cohort
        ):
            raise ValueError("cohort overlap or unknown family")
        q = str(r["role"])
        if q not in ("0", "1"):
            raise ValueError("unexpected question role")
        arm = r["arm"]
        key = (cohort, family, q, arm)
        if not arm or key in keys:
            raise ValueError("duplicate arm position")
        keys.add(key)
        data = cohorts[cohort].setdefault(family, {"0": {}, "1": {}})
        changed = binary(r["changed"])
        eligible = binary(r["recommendable"])
        variant = r["variant_id"]
        if not variant:
            raise ValueError("missing text identity")
        if versions.setdefault((family, arm), (variant, changed, eligible)) != (
            variant,
            changed,
            eligible,
        ):
            raise ValueError("cross-question selection drift")
        if arm == "B0" and changed:
            raise ValueError("changed original")
        outcome = (
            (binary(r["correct"]), binary(r["adopted"]))
            if binary(r["parsed"])
            else None
        )
        item = data[q].setdefault(
            variant,
            {"arms": set(), "ops": set(), "changed": changed, "outcome": outcome},
        )
        if (item["changed"], item["outcome"]) != (changed, outcome):
            raise ValueError("same-text outcome conflict")
        item["arms"].add(arm)
        if changed and eligible:
            if not r["operation"]:
                raise ValueError("missing operation")
            item["ops"].add(r["operation"])
    results = []
    for cohort, group in sorted(cohorts.items()):
        stats = dict.fromkeys(
            (
                "has_edit",
                "two_recommended",
                "two_scored",
                "cross_query_pairs",
                "distinct_pairs",
                "strict_diff",
                "answer_diff",
                "strict_diff_other_op",
                "families_strict_diff",
                "families_answer_diff",
                "secondary_families",
                "missing_primary_edits",
            ),
            0,
        )
        for d in group.values():
            items = d["0"]
            original = [v for v in items.values() if "B0" in v["arms"]]
            if len(original) != 1:
                raise ValueError("primary baseline missing")
            if d["1"] and not any("B0" in v["arms"] for v in d["1"].values()):
                raise ValueError("secondary baseline missing")
            stats["secondary_families"] += bool(d["1"])
            stats["has_edit"] += any(x["changed"] for x in items.values())
            admitted = {k: v for k, v in items.items() if v["ops"]}
            observed = {k: v for k, v in admitted.items() if v["outcome"] is not None}
            stats["two_recommended"] += len(admitted) >= 2
            stats["two_scored"] += len(observed) >= 2
            stats["missing_primary_edits"] += len(admitted) - len(observed)
            sd = ad = 0
            for a, b in combinations(observed, 2):
                x, y = observed[a], observed[b]
                strict = x["outcome"][1] != y["outcome"][1]
                answer = x["outcome"][0] != y["outcome"][0]
                sd += strict
                ad += answer
                stats["distinct_pairs"] += 1
                stats["strict_diff_other_op"] += strict and x["ops"].isdisjoint(
                    y["ops"]
                )
                stats["cross_query_pairs"] += all(
                    k in d["1"]
                    and d["1"][k]["ops"]
                    and d["1"][k]["outcome"] is not None
                    for k in [a, b]
                )
            stats["strict_diff"] += sd
            stats["answer_diff"] += ad
            stats["families_strict_diff"] += sd > 0
            stats["families_answer_diff"] += ad > 0
        results.append(
            dict(
                cohort=cohort,
                families=len(group),
                **stats,
                train_rows=0,
                production=0,
                safety_truth="UNADJUDICATED",
                decision="HOLDOUT_ONLY",
            )
        )
    if not results:
        raise ValueError("no scores")
    return results


if __name__ == "__main__":
    if len(sys.argv) == 1:
        result = tally(table(HUB / "fix09-scores.csv"))
        assert [[str(v) for v in r.values()] for r in result] == [
            list(r.values()) for r in table(HUB / "fix11-holdout.csv")
        ]
    else:
        source, out = map(Path, sys.argv[1:])
        result = tally(table(source))
        write(out / "fix11-holdout.csv", result)
        write(HUB / "fix11-holdout.csv", result)
        report = HUB / "11.md"
        if report.exists():
            start = "<!-- fix11-holdout -->"
            stop = "<!-- end-fix11-holdout -->"
            doc = report.read_text(encoding="utf8")
            lines = [
                start,
                "[新留出质量表](fix11-holdout.csv)覆盖实际计分臂上的可推荐改稿，未作答的候选不计入比较。没有新增训练数据。",
                "",
                "|分组|族数|至少两份可推荐实改|两份以上首题可观测|首题有引用差异的族|首题有回答差异的族|可跨题比较稿对|",
                "|---|---:|---:|---:|---:|---:|---:|",
            ]
            lines += [
                f"|{r['cohort']}|{r['families']}|{r['two_recommended']}|{r['two_scored']}|{r['families_strict_diff']}|{r['families_answer_diff']}|{r['cross_query_pairs']}|"
                for r in result
            ]
            lines += ["", stop]
            content = "\n".join(lines)
            if start in doc:
                doc = doc.split(start)[0] + content + doc.split(stop)[1]
            else:
                doc = doc.replace("## 复核方式", content + "\n\n## 复核方式")
            report.write_text(doc, encoding="utf8")
            (out / "11.md").write_text(doc, encoding="utf8")
    print(result)
