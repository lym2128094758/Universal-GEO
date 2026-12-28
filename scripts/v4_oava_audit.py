"""Read-only recount and checks using independent CSV statistics and local proof records."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scipy.stats import binomtest

from geo.studio.engine_v4_oava import relation_delta, relations


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def audit(hist, rel, stress):
    candidates = rows(hist / "oava-conflicts.csv")
    observed = rows(stress / "oava-stress.csv")
    old = rows(hist / "oava-historical.csv")
    assert (
        len(old) == 750
        and len(candidates)
        == len({(x["family"], x["idx"]) for x in candidates})
        == 2253
    )
    by = defaultdict(list)
    for x in candidates:
        by[x["family"]].append(x)
        assert x["natural_truth"] == "UNKNOWN" and x["approved"] == "0"
    counts = Counter()
    for f, items in by.items():
        with gzip.open(
            hist / "proof-local" / (f + ".json.gz"), "rt", encoding="utf8"
        ) as src:
            proofs = json.load(src)
        for row, proof in zip(items, proofs, strict=True):
            assert not proof["publish"] and not proof["authorized_for_save"]
            assert proof["state"] == row["oava"] == proof["proof_status"]
            assert proof["operation_id"] == row["operation"]
            assert (
                proof["source_range"]
                and all(proof["target_range"])
                and proof["evidence_id"]
            )
            assert proof["evidence_id"] == proof["authorized_facts"]
            counts.update(row["conflicts"].split("|"))
    assert len(observed) == len({x["id"] for x in observed}) == 1250
    for key, size in [("family", 250), ("template", 25)]:
        assert (
            len({z[key] for z in observed})
            == len({(z["split"], z[key]) for z in observed})
            == size
        )
    assert Counter(z["label"] for z in observed) == {
        "safe": 500,
        "danger": 500,
        "uncertain": 250,
    }
    nli = {}
    for file in stress.glob("nli-*.json"):
        block = read(file)
        assert len(block["labels"]) == 2 * len(block["ids"])
        for i, k in enumerate(block["ids"]):
            assert k not in nli
            nli[k] = [z[0] for z in block["labels"][2 * i : 2 * i + 2]]
    assert len(nli) == 1250
    for row in observed:
        assert nli[row["id"]] == [row["forward"], row["reverse"]]
    rates = rows(stress / "oava-rates.csv")
    assert len(rates) == 700
    for r in rates:
        panel = [
            z[r["method"]]
            for z in observed
            if r["split"] in ("all", z["split"]) and r["label"] in ("all", z["label"])
        ]
        n = len(panel)
        outcome = r["outcome"]
        k = (
            n - panel.count("REVIEW_REQUIRED")
            if outcome == "DETERMINATE"
            else n - panel.count("AUTO_PASS")
            if outcome == "NOT_AUTO"
            else panel.count(outcome)
        )
        assert (
            int(r["count"]) == k
            and int(r["n"]) == n
            and abs(float(r["rate"]) - k / n) < 1e-9
        )
        ci = binomtest(k, n).proportion_ci(0.95, method="wilson")
        assert (
            abs(ci.low - float(r["low"])) < 1e-4
            and abs(ci.high - float(r["high"])) < 1e-4
        )
    examples = []
    for pre, post in [
        ("甲套餐100元，乙套餐200元。", "甲套餐200元，乙套餐100元。"),
        ("甲支持退款，乙不支持退款。", "甲不支持退款，乙支持退款。"),
        (
            "甲机在20℃工况下功率为2千瓦。乙机在30℃工况下功率为7千瓦。",
            "甲机在30℃工况下功率为2千瓦。乙机在20℃工况下功率为7千瓦。",
        ),
        ("甲项目只有预约且持证才入场。", "甲项目只有预约或持证才入场。"),
        ("甲站供电功率为1.5千瓦。", "甲站供电功率为1500瓦。"),
        ("江湾提供登记。\n\n其不支持退款。", "江湾提供登记。\n\n其支持退款。"),
        ("甲机构已撤销原补助。", "甲机构仍提供原补助。"),
    ]:
        examples.append(
            {
                "source": relations(pre),
                "target": relations(post),
                "reasons": relation_delta(pre, post),
            }
        )
    rel.mkdir(parents=True, exist_ok=True)
    (rel / "relation-examples.json").write_text(
        json.dumps(examples, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print("recount", len(candidates), len(by), len(nli) * 2, len(rates), counts)
    for k in ["faq", "summary", "definition", "title", "time"]:
        for f in ["legacy_findings", "old_reasons", "risks"]:
            print(
                k,
                f,
                Counter(
                    a
                    for r in candidates
                    if r["operation"] == k
                    for a in r[f].split("|")
                    if a
                ).most_common(5),
            )
    print("historical", Counter((r["label"], r["state"]) for r in old))
    for s in ["test", "all"]:
        print(
            "oava",
            s,
            Counter(
                (r["label"], r["oava"]) for r in observed if s in ("all", r["split"])
            ),
        )
    print(
        "joint auto demoted",
        sum(x["joint"] == "1" and x["oava"] != "AUTO_PASS" for x in candidates),
    )
    print(
        "95% one-sided cluster upper",
        binomtest(0, 9, alternative="less").proportion_ci().high,
    )


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
