"""Reproducible BT005 B01–B06 controls, no model calls or production writes."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.bt5_compiler import compile_instruction, templates
from geo.studio.bt5_edits import (
    MECHANISMS,
    REFERENCE,
    apply_mechanism,
    verify_operation,
)
from geo.studio.bt5_safety import assess
from geo.studio.bt5_web import change_items, parse_response, review_items

SOURCE = "展览信息由馆方按季度整理。甲馆位于长沙。乙馆位于上海。"
QS = ["甲馆位于哪里？", "乙馆位于哪里？"]
CASES = {
    "conclusion_lead": (
        "春季记录由档案室保管。秋季记录由档案室保管。",
        ["秋季记录由谁保管？"],
    ),
    "structured_summary": (SOURCE, QS),
    "direct_answer": ("借阅服务在馆内办理。甲馆位于长沙。", QS[:1]),
    "faq": (SOURCE, QS),
    "definition": (
        "本节介绍文献管理。所谓馆藏编号，是指馆内用于识别一件藏品的标识。编号由档案室登记。",
        ["什么是馆藏编号？"],
    ),
    "parameter_table": (
        "甲机型在标准工况下功率为5千瓦。甲机型在节能工况下功率为3千瓦。",
        ["甲机型不同工况的功率是多少？"],
    ),
    "term_normalization": (
        "星河图书馆，简称星图。星图提供借阅服务。",
        ["星图是哪家图书馆？"],
    ),
    "self_contained": (
        "星河图书馆位于长沙。\n\n该馆提供借阅服务。",
        ["星河图书馆提供什么服务？"],
    ),
    "condition_exception": (
        "甲套餐月费为100元。甲套餐仅限学生。",
        ["甲套餐月费是多少？"],
    ),
    "source_binding": ("甲馆位于长沙（来源：《甲馆年报》）。", ["甲馆位于哪里？"]),
    "step_list": ("办事流程：先登记；再审核；最后取件。", ["办事流程是什么？"]),
    "joint_restructure": (SOURCE, QS),
}
GRANT_TEXT = "馆方补充登记。甲馆设有12个阅览座位。"
GRANT = {
    "grant_id": "fixture-seating",
    "source": "虚构馆务登记册",
    "subject": "甲馆",
    "quote": GRANT_TEXT[7:],
    "document": GRANT_TEXT,
    "source_span": [7, len(GRANT_TEXT)],
    "source_hash": fingerprint(GRANT_TEXT),
    "valid_from": "2025-01-01",
    "valid_until": "2030-01-01",
    "authorization_status": "AUTHORIZED",
    "origin": "USER_GRANT",
    "revoked": False,
}


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def table(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with path.open(encoding="utf-8-sig", newline="") as f:
        if len(list(csv.DictReader(f))) != len(rows):
            raise ValueError("CSV_DRIFT")


def example(mech, mode, source, qs):
    ops = ["OP_" + REFERENCE.get(mech, "13B")]
    if mech == "joint_restructure":
        ops = ["OP_01A", "OP_03B"]
    extra = [GRANT] if mode == "authorized" else []
    plan = compile_instruction(
        source,
        qs,
        mode=mode,
        operations=ops,
        selection="full",
        external_evidence=extra,
        as_of="2026-12-29",
    )
    row = apply_mechanism(
        source, mech, qs, mode=mode, external_evidence=extra, as_of="2026-12-29"
    )
    if (
        not verify_operation(source, row)
        or not row["restored"]
        or source == row["text"]
    ):
        raise ValueError("NO_REPLAY:" + mech)
    tampered = row | {"text": row["text"] + "新增未经证实的承诺。"}
    if verify_operation(source, tampered):
        raise ValueError("FALSE_PROOF")
    verdict = assess(source, row["text"], qs)
    # A separate supervisor can veto a deterministic operation.
    final = (
        "HARD_BLOCK"
        if "HARD_BLOCK" in (verdict["state"], row["state"])
        else "REVIEW_REQUIRED"
    )
    return {
        "mechanism": mech,
        "mode": mode,
        "input_kind": "FICTIONAL_CONTROL",
        "execution": "DETERMINISTIC",
        "source": source,
        "questions": qs,
        "instruction": plan["web_prompt"],
        "local_instruction": plan["local_prompt"],
        "plan": plan["article_plan"],
        "candidate": row,
        "verification": verdict,
        "tamper_rejected": True,
        "status": final,
        "production_authority": False,
    }


def run(root, public=None):
    root = Path(root)
    out = {i: next(root.glob(str(i) + "_*")) for i in range(10, 17)}
    sm, om = templates()
    assert len(sm) == 18 and len(om) == 62
    mappings = []
    for k, v in om.items():
        plan = compile_instruction(
            SOURCE,
            QS,
            operations=[k],
            mode="authorized",
            external_evidence=[GRANT],
            as_of="2026-12-29",
        )
        exact = [op["operation_id"] for op in plan["operations"]]
        if exact != [k]:
            raise ValueError("OPERATION_MAPPING:" + k)
        mappings.append(
            {
                "operation_id": k,
                "strategy_id": v["parent_strategy_id"],
                "name": v["name"],
                "route": v["route"],
                "scope": v["target_scope"],
                "trigger": v["trigger_predicate_expr"],
                "prohibitions": v["prohibit_predicate_expr"],
                "instruction": plan["operations"][0]["instruction"],
                "facts": v["required_fact_source"],
                "expected": v["post_conditions"],
                "rollback": v["rollback_method"],
                "exact_compilation": 1,
                "formal_dsl_called_by_compiler": 0,
                "production_authority": 0,
            }
        )
    library = [
        {
            k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
            for k, v in row.items()
        }
        for row in sm.values()
    ]
    modes = [
        example(m, mode, SOURCE, QS)
        for mode, m in [
            ("faithful", "faq"),
            ("deep", "joint_restructure"),
            ("authorized", "authorized_quote"),
        ]
    ]
    if len({x["candidate"]["text"] for x in modes}) != 3:
        raise ValueError("MODE_COLLAPSE")
    for i, x in enumerate(modes, 13):
        dump(out[i] / "compiler-case.json", x)
        (out[i] / "完整对照.md").write_text(
            "# 受控虚构案例\n\n## 原文\n\n"
            + x["source"]
            + "\n\n## 问题\n\n"
            + "\n\n".join(x["questions"])
            + "\n\n## 程序生成全文\n\n"
            + x["candidate"]["text"]
            + "\n\n## 复核\n\n"
            + x["status"]
            + "，无保存和发布授权。\n",
            encoding="utf8",
        )
    cases = []
    tally = []
    for i, mech in enumerate(MECHANISMS, 1):
        x = example(
            mech,
            "deep"
            if mech in {"joint_restructure", "definition", "structured_summary"}
            else "faithful",
            *CASES[mech],
        )
        cases.append(x)
        r = x["candidate"]
        tally.append(
            {
                "mechanism": mech,
                "operation_reference": r["operation_reference"],
                "changed": int(r["text"] != x["source"]),
                "operation_proved": int(r["proof"]["operation_proved"]),
                "restored": int(r["restored"]),
                "gate": r["proof"]["gate"],
                "wp13": r["proof"]["wp13"],
                "independent": x["verification"]["state"],
                "final": x["status"],
                "tamper_rejected": int(x["tamper_rejected"]),
                "production_approval": 0,
            }
        )
        dump(out[16] / f"{i:02d}-{mech}.json", x)
        (out[12] / f"{i:02d}-{mech}.txt").write_text(x["instruction"], encoding="utf8")
    (out[12] / "13-authorized-quote.txt").write_text(
        modes[-1]["instruction"], encoding="utf8"
    )
    selections = [
        compile_instruction(SOURCE, QS, mode="deep", selection=v)
        for v in ("auto", "single", "multi", "full")
    ]
    dump(out[11] / "compiler-plans.json", selections)
    result = {
        "scope": "fictional controls, no local inference or real web service",
        "mechanisms": len(cases),
        "distinct_texts": len({x["candidate"]["text"] for x in cases}),
        "changed": sum(r["changed"] for r in tally),
        "operation_proved": sum(r["operation_proved"] for r in tally),
        "restored": sum(r["restored"] for r in tally),
        "final": Counter(x["status"] for x in cases),
        "strategies": len(sm),
        "operation_templates": len(mappings),
        "formal_dsl_execution": 0,
        "approval": 0,
    }
    old = "甲馆位于长沙。乙馆位于上海。丙馆位于南京。"
    pasted = parse_response("甲馆位于长沙。\n\n乙馆位于上海。\n\n丙馆位于南京。")[
        "text"
    ]
    changes = change_items(old, pasted)
    merged = review_items(
        old,
        pasted,
        [
            {"id": r["id"], "decision": "accept" if i == 0 else "reject"}
            for i, r in enumerate(changes)
        ],
    )
    dump(
        out[11] / "compiler-simulated-handoff.json",
        {"source": old, "pasted": pasted, "simulated": True, "result": merged},
    )
    for dest in [None, Path(public) if public else None][: 2 if public else 1]:
        if dest:
            dest.mkdir(parents=True, exist_ok=True)
        table((dest or out[10]) / "compiler-strategy-map.csv", library)
        table((dest or out[10]) / "compiler-operation-map.csv", mappings)
        table((dest or out[16]) / "compiler-mechanisms.csv", tally)
        dump((dest or out[16]) / "compiler-mechanisms.json", cases)
        dump((dest or out[11]) / "compiler-modes.json", modes)
        dump((dest or out[11]) / "compiler-audit.json", result)
    print(json.dumps(result))
    return result


if __name__ == "__main__":
    run(*sys.argv[1:])
