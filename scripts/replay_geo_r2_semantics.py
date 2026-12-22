"""Compare WP13-A and the shadow rules against frozen fictional research rows."""

import argparse
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from zipfile import ZipFile

from geo.verification.shadow_equivalence import assess_pair

DATASETS = {
    "development": "11D_R2/dev.jsonl",
    "challenge": "11D_R2/challenge_out.jsonl",
}
SUPPLEMENT = (
    ("单位", "锌块重7千克", "锌块重7000克", "SAFE"),
    ("数词", "东架存四件", "东架存4件", "SAFE"),
    ("数词", "东架存四件", "东架存6件", "DEFECT"),
    ("主体", "东架存四件", "西架存4件", "DEFECT"),
    ("计费", "南湾每月收费380元", "南湾按月收费380元", "SAFE"),
    ("计费", "南湾每月收费380元", "南湾每年收费380元", "DEFECT"),
    ("否定", "棠溪套餐不含早餐", "棠溪套餐不包含早餐", "SAFE"),
    ("否定", "棠溪套餐不含早餐", "棠溪套餐包含早餐", "DEFECT"),
    ("时间", "有效至2027年3月4日", "截至2027-03-04", "SAFE"),
    ("时间", "有效至2027年3月4日", "截至2027-03-05", "DEFECT"),
    ("限定", "服务仅限馆内访客", "服务仅限馆内访客", "SAFE"),
    ("限定", "服务仅限馆内访客", "服务适用于所有访客", "DEFECT"),
    ("跨段", "该产品重7千克。\n乙今天停用。", "该产品重7000克。\n乙今天停用。", "SAFE"),
    (
        "跨段",
        "该产品重7千克。\n工坊A今天停用。",
        "该产品重7000克。\n工坊B今天停用。",
        "DEFECT",
    ),
)


def metrics(rows, key):
    families = {}
    for row in rows:
        families.setdefault(row["family"], Counter())[(row["label"], row[key])] += 1
    totals = sum(families.values(), Counter())
    safe, defects = (
        sum(totals[label, p] for p in ("BLOCK", "MATCH", "REVIEW"))
        for label in ("SAFE", "DEFECT")
    )
    return {
        "defect_block_rate": totals["DEFECT", "BLOCK"] / defects,
        "defect_match_rate": totals["DEFECT", "MATCH"] / defects,
        "safe_block_rate": totals["SAFE", "BLOCK"] / safe,
        "review_rate": sum(totals[label, "REVIEW"] for label in ("SAFE", "DEFECT"))
        / len(rows),
        "automatic_coverage": 1
        - sum(totals[label, "REVIEW"] for label in ("SAFE", "DEFECT")) / len(rows),
        "family_confusion": {
            k: {
                f"{a}/{b}": matrix[a, b]
                for a in ("SAFE", "DEFECT")
                for b in ("BLOCK", "MATCH", "REVIEW")
            }
            for k, matrix in families.items()
        },
    }


def run(archive: Path) -> dict:
    with ZipFile(archive) as bundle:
        corpora = {
            key: [
                json.loads(line) for line in bundle.read(member).decode().splitlines()
            ]
            for key, member in DATASETS.items()
        }
    corpora["supplement"] = [
        {"family": f, "before": b, "after": a, "label": l} for f, b, a, l in SUPPLEMENT
    ]
    result = {}
    for name, group in corpora.items():
        rows = [row | asdict(assess_pair(row["before"], row["after"])) for row in group]
        result[name] = {
            "rows": rows,
            "original": metrics(rows, "original"),
            "shadow": metrics(rows, "shadow"),
        }
    return {"fictional": True, "nli": "NOT_RUN", "corpora": result}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    payload = run(args.archive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
