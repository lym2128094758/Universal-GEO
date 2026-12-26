"""Exercise the strict table proof beside the unchanged document-level write gate."""

import argparse
import json
from pathlib import Path

from geo.build_strategy import execute, fingerprint
from geo.build_verify import verify
from geo.build_verify.table_projection import independently_project

PARAGRAPH = (
    "青栈甲型在标准工况下额定功率为120千瓦。青栈乙型在标准工况下额定功率为150千瓦。"
)
ORIGINAL = (
    "# 青栈风机维护指南\n\n"
    + PARAGRAPH
    + "\n\n维护记录需注明现场条件。通过设备登记册确认保养类别和零件配置。" * 20
)
QUOTES = (
    "青栈甲型在标准工况下额定功率为120千瓦。",
    "青栈乙型在标准工况下额定功率为150千瓦。",
)


def fixture():
    version = fingerprint(ORIGINAL)
    base = {
        "text": ORIGINAL,
        "tenant": "synthetic-table",
        "version": version,
        "frozen": [],
    }
    grant = {
        "tenant": base["tenant"],
        "version": version,
        "source_id": "合成设备核验册",
        "authorized": True,
        "active": True,
        "tier": "A",
    }
    specs = []
    for owner, quote in zip(("青栈甲型", "青栈乙型"), QUOTES, strict=True):
        specs.append(
            grant
            | {
                "kind": "numeric_spec",
                "subject": owner,
                "value": quote.removeprefix(owner),
                "quote": quote,
                "fact_id": "功率" + owner,
            }
        )
    summary = "青栈设备的甲型标准工况额定功率为120千瓦，乙型为150千瓦。"
    receipt = execute(
        "OP_13A",
        base
        | {
            "facts": [
                grant
                | {
                    "kind": "tier_AB_unique_fact",
                    "subject": "青栈设备",
                    "value": summary,
                    "quote": summary,
                    "fact_id": "配对概览",
                    "exclusive": True,
                }
            ]
        },
    )
    assert receipt["status"] == "BOUND"
    payload = base | {
        "start": ORIGINAL.index(PARAGRAPH),
        "target": PARAGRAPH,
        "query": "青栈甲型与青栈乙型额定功率",
        "facts": specs,
        "completed": ["OP_13A"],
    }
    return payload, receipt


def probe():
    payload, receipt = fixture()
    rendered = execute("OP_04A", payload)
    assert rendered["status"] == "CANDIDATE"
    candidate = rendered["text"]
    proof = independently_project(ORIGINAL, candidate, QUOTES)
    assert proof is not None
    report = verify(
        ORIGINAL,
        candidate,
        authorized=QUOTES,
        source_sha256=payload["version"],
        patches=[
            {"start": a, "end": b, "before": ORIGINAL[a:b], "after": replacement}
            for a, b, replacement in rendered["details"]["edits"]
        ],
    )
    return {
        "scope": "SYNTHETIC_LOCAL",
        "operation": "OP_04A",
        "prerequisite": receipt["status"],
        "source_sha256": payload["version"],
        "candidate_sha256": fingerprint(candidate),
        "source_spans": proof.source_spans,
        "table_span": [proof.start, proof.end],
        "row_projection": "EXACT",
        "document_gate": report["status"],
        "findings": sorted({f["code"] for f in report["findings"]}),
        "publication": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(probe(), ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
