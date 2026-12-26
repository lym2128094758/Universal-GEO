"""Six-industry matrix construction and acceptance through the workbench."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import grant

from geo.studio.api import studio
from geo.studio.store import Store

CASES = [
    (
        "教育",
        ("星潭班甲", "星潭班乙"),
        "周末授课",
        ("教学时长", "限定人数"),
        ("24课时", "18人", "28课时", "20人"),
    ),
    (
        "消费电子",
        ("澄河甲型", "澄河乙型"),
        "标准测试",
        ("存储容量", "续航时长"),
        ("64GB", "12小时", "128GB", "未提供"),
    ),
    (
        "工业设备",
        ("青栈甲型", "青栈乙型"),
        "标准工况",
        ("额定功率", "额定电压"),
        ("120千瓦", "380伏", "150千瓦", "440伏"),
    ),
    (
        "企业软件",
        ("云堤甲版", "云堤乙版"),
        "基础授权",
        ("并发人数", "存储容量"),
        ("12人", "64GB", "24人", None),
    ),
    (
        "生活服务",
        ("晴台甲项", "晴台乙项"),
        "预约时段",
        ("服务价格", "计时时长"),
        ("35元", "25分钟", "50元", "不适用"),
    ),
    (
        "旅游",
        ("松谷甲线", "松谷乙线"),
        "周末团体",
        ("步行距离", "接待人数"),
        ("6公里", "12人", "9公里", "16人"),
    ),
]


def specimen(case):
    industry, owners, condition, metrics, values = case
    lines = []
    for i, value in enumerate(values):
        if value is None:
            continue
        tail = value if value in ("不适用", "未提供") else "为" + value
        lines.append(f"{owners[i // 2]}在{condition}下{metrics[i % 2]}{tail}。")
    paragraph = "".join(lines)
    body = (
        "# "
        + industry
        + "参数对比\n\n"
        + paragraph
        + "\n\n执行情况应由现场记录和批准单核对。每项条件在正式说明中保持完整。" * 16
        + "\n\n## 更新说明\n\n"
        + (
            "资料经复核才进入使用清单。接收补充内容时，应对照旧件核对条件、对象和时间。"
            "遇到不确定的范围时保留原始描述，回到记录处查验。"
            "变更结束后由登记人员保存审核记录，便于下一次查询。"
            "需要追溯的读者可核对公开说明提供的资料名称和更新范围。"
        )
        + "\n\n| 事项 | 状态 |\n|---|---|\n| 巡查 | 已登记 |"
    )
    query = "与".join(owners) + "参数对比"
    return paragraph, body, query


def test_matrix_workbench_six_industries_and_hard_negatives(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    recorded = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(url, value):
            response = client.post("/api/" + url, json=value)
            assert response.status_code == 200, (url, response.text[:340])
            return response.json()

        for i, case in enumerate(CASES + [CASES[2]] * 6):
            case_name = (
                case[0]
                if i < 6
                else (
                    "mixed-unit",
                    "mixed-condition",
                    "duplicate-cell",
                    "missing-authority",
                    "wrong-scope",
                    "frozen-source",
                )[i - 6]
            )
            space = "build093-" + case_name
            post("projects", {"name": space})
            paragraph, original, query = specimen(case)
            if case_name == "mixed-unit":
                modified = paragraph.replace("150千瓦", "150瓦")
            elif case_name == "mixed-condition":
                modified = paragraph.replace("青栈乙型在标准工况", "青栈乙型在高温工况")
            elif case_name == "duplicate-cell":
                modified = paragraph + paragraph.split("。", 1)[0] + "。"
            else:
                modified = paragraph
            original = original.replace(paragraph, modified)
            freezes = [[original.rindex("| 事项"), len(original)]]
            if case_name == "frozen-source":
                start = original.index(modified)
                freezes = [[start, start + len(modified)]]
            post(
                "save",
                {
                    "space": space,
                    "kind": "article",
                    "name": "参数稿",
                    "body": {
                        "name": "参数稿",
                        "text": original,
                        "query": query,
                        "format": "markdown",
                        "frozen": freezes,
                    },
                },
            )
            prefix = "合成" + case[0] + "参数对比："
            quote = prefix + (paragraph if case_name == "wrong-scope" else modified)
            if case_name == "wrong-scope":
                quote += "上述参数仅供其他项目参考。"
            fact = grant(("tier_AB_unique_fact", "合成" + case[0], quote, quote))
            fact.update(exclusive=True, authorized=case_name != "missing-authority")
            post(
                "save",
                {
                    "space": space,
                    "kind": "knowledge",
                    "name": "完整参数证据",
                    "body": fact,
                },
            )
            plan = post(
                "flow/plan",
                {
                    "space": space,
                    "name": "参数稿",
                    "revision": 1,
                    "queries": [query],
                    "strategies": ["STR_CORE_0004"],
                    "algorithm": "GREEDY",
                    "budget": 1,
                    "mode": "单策略实验",
                },
            )
            matrix_actions = [a for a in plan["actions"] if a["operation"] == "OP_04A"]
            result = {"scenario": case_name, "matrix_actions": len(matrix_actions)}
            recorded.append(result)
            if i >= 6:
                assert not matrix_actions, (case_name, plan)
                assert (
                    store.read(space, "article", "参数稿")[0]["body"]["text"]
                    == original
                )
                continue
            assert len(matrix_actions) == 1, (
                case_name,
                plan["excluded"],
                plan["evidence"],
            )
            (action,) = matrix_actions
            assert action["prerequisite"]["status"] == "BOUND"
            assert len(action["facts"]) == 1
            run = post(
                "flow/run",
                {
                    "space": space,
                    "plan": plan["execution_id"],
                    "approve": True,
                    "only": action["id"],
                },
            )
            assert run["rounds"], (case_name, run["rejected"])
            (accepted,) = run["rounds"]
            proof = accepted["postcheck"]
            assert accepted["verdict"] == "PASS" and proof["dimensions"] == [2, 2]
            assert proof["unspecified_count"] == case[4].count(None)
            start, end = proof["start"], proof["end"]
            grid = accepted["text"][start:end]
            assert accepted["text"][:start] + accepted["text"][end:] == original
            assert all((value or "—") in grid for value in case[4])
            assert all(original[a:b].endswith("。") for a, b in proof["source_spans"])
            feedback = post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": run["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
            )
            assert feedback["result_revision"] == 2
            latest, first = store.read(space, "article", "参数稿", history=True)
            assert (
                latest["body"]["text"] == accepted["text"]
                and first["body"]["text"] == original
            )
            result.update(
                dimensions=proof["dimensions"],
                unknown_cells=proof["unspecified_count"],
                declared_missing=case[4].count("未提供"),
                inapplicable=case[4].count("不适用"),
                safety=accepted["verdict"],
                accepted_revision=2,
            )
    if output := os.getenv("GEO_TABLE093_EVIDENCE"):
        Path(output).write_text(
            json.dumps(recorded, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
