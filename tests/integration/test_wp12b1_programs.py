"""Fictional, real PostgreSQL case matrix with deterministic candidates."""

import json
import os
from pathlib import Path
from uuid import UUID

from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp10_decisions import _set_ax_fixture, submit
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

_ = actor

SECTORS = [
    ("教育培训", "QLX", "虚构青麓研修", "课程目录与复习路径"),
    ("消费电子", "WCP", "虚构微澜器材", "便携设备维护"),
    ("工业设备", "YLD", "虚构云岭工装", "校准和安装"),
    ("软件与SaaS", "TRU", "虚构梯田云", "账号权限交接"),
    ("旅游服务", "MCW", "虚构明澈文旅", "预约行程和公示"),
    ("通用科普", "LDW", "虚构林灯科普", "参观记录与方法"),
]


CASE_CONTEXT = (
    (
        "学习安排",
        (
            "学员先下载课程目录并核对自己已完成的学习单元。复习进度由学员自行记录，课程通知通过教务列表统一维护。"
            "如需要补课，可向教务提交已缺失的单元标题与个人时间安排。现行课程说明仅用于组织学习，结业资格另由档案核对。"
        ),
    ),
    (
        "使用说明",
        (
            "阅读顺序以拆包检查、连接设置和日常维护为主。使用者可先确认箱内附件是否齐全，然后查看与自己设备对应的说明书版本。"
            "附件仅表示出厂清单，配件可用性和具体技术参数应以标明型号的原始资料为准。"
        ),
    ),
    (
        "现场交接",
        (
            "交接时应分别记录安装环境、试机条件和维护归属。需要交给下一班组的问题应在记录中保留原样，"
            "并附相应手册的小节标识。班组不得以巡检摘要替代安全规程或现场签认。"
        ),
    ),
    (
        "软件服务",
        (
            "新同事先确认所在工作区和资料归属，再核对自己看到的菜单。若没有访问权限，先联系本项目负责人说明实际业务场景，"
            "由管理员核对已有权限，审批完成后再访问资源。"
        ),
    ),
    (
        "行程阅读",
        (
            "领队在出发前会提示集合地点及联系途径。遇到行程有变化时，应使用已登记联系方式确认当前安排，"
            "并将临时更改记录在交接单。阅读游记和宣传资料时，应分别核对叙述场景与实际可预约项目。"
        ),
    ),
    (
        "观察方法",
        (
            "读者可以从观察对象、记录时间和现象三个方面整理自己的笔记。先写下能直接看见的材料，"
            "之后再单独写下自己的解释。整理得到的知识卡可供交流，进一步结论仍需结合可复核的原始记录。"
        ),
    ),
)


def _complete_article(seed: str, sector: int, mode: int) -> str:
    heading, detail = CASE_CONTEXT[sector]
    appendix = (
        "记录员先填写原始信息所在位置，再标明复核者可以查看的范围。"
        "凡材料版本缺失或来源不清晰的内容先留作待补录项，等待持有人给出可以完整核对的原件。"
        if mode == 0
        else "本文把可直接核对的内容与由读者自行记录的观察分开。遇到资料口径变化，应核对使用日期、"
        "对象以及适用的场景，并在对应段落保留修订前的记录位置。"
    )
    return (
        f"# 虚构项目资料 · {heading}\n\n{seed}\n\n## 阅读顺序\n\n{detail}"
        f"\n\n## 复核与材料\n\n{appendix}\n\n"
        "| 档案条目 | 状态 |\n| --- | --- |\n| 原始说明 | 可核对 |\n"
        "| 外部条件 | 待操作员确认 |\n"
    )


def _content(alias, brand, theme, length):
    pieces = [
        f"# {alias} {theme}\r\n\r\n官方名称：{brand}（简称：{alias}）。\r\n\r\n# 支持材料\r\n\r\n"
    ]
    verbs = [
        "核对原始记录",
        "确认保留范围",
        "复核处理步骤",
        "归档现场说明",
        "整理参考目录",
    ]
    sections = [
        "使用前说明",
        "交接材料",
        "典型场景",
        "常见问题",
        "后续服务",
        "术语核对",
        "附录",
    ]
    total = len(pieces[0])
    n = 0
    while total < length:
        title = sections[n % len(sections)]
        procedure = verbs[(n // len(sections) + n) % len(verbs)]
        n += 1
        section = (
            f"## {title} · {n}\r\n\r\n关于{theme}，本段保存虚构案例 {n} 中的记录。"
            f"候选人或操作员先{procedure}，然后把对应记录附在审核表。工程编号 X-{n:04} 不可挪用。\r\n\r\n"
            f"| 项目 | 条件 | 状态 |\r\n|---|---|---|\r\n| 场景{n} | 附件{n + 7} | 待核对 |\r\n\r\n"
        )
        if n % 4 == 0:
            section += "合同与免责声明以原始审签件为准。\r\n\r\n"
        pieces.append(section)
        total += len(section)
    return "".join(pieces)


def _project(wp04, key):
    response = wp04.client.post(
        "/projects", json={"name": f"虚构 WP12B1 项目 {key}"}, headers=wp04.headers(key)
    )
    assert response.status_code == 201
    return response.json()


def _bind_brand(wp04, project, brand, alias):
    with wp04.db.begin() as db:
        brand_id = db.execute(
            text("""INSERT INTO geo_core.brands(tenant_id,brand_name,aliases)
                 VALUES (:tenant,:name,ARRAY[:alias]) RETURNING brand_id"""),
            {"tenant": wp04.tenants[0], "name": brand, "alias": alias},
        ).scalar_one()
        product = db.execute(
            text("""INSERT INTO geo_core.products_services(tenant_id,brand_id,product_name)
                 VALUES (:tenant,:brand,'独立型号-MOCK-MISSING') RETURNING product_id"""),
            {"tenant": wp04.tenants[0], "brand": brand_id},
        ).scalar_one()
        db.execute(
            text("""
            UPDATE geo_core.content_portfolios SET brand_id=:brand,product_id=:product WHERE portfolio_id=:project
        """),
            {
                "brand": brand_id,
                "product": product,
                "project": UUID(project["project_id"]),
            },
        )


def _export(cases, root):
    dirs = {
        "cases": root / "04_十二篇完整业务案例",
        "source": root / "05_原始文章",
        "candidate": root / "06_优化候选稿",
        "diff": root / "07_Patch与Diff",
    }
    for folder in dirs.values():
        folder.mkdir(parents=True, exist_ok=True)
    compare = [
        "# WP12 原文与候选稿完整对照",
        "",
        "全为虚构资料。处理后的全文来自系统实际运行。",
    ]
    for row in cases:
        key = row["case"]
        (dirs["cases"] / f"{key}_Mock.json").write_text(
            json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (dirs["source"] / f"{key}_原文_Mock.md").write_bytes(row["original"].encode())
        result = row["result"]
        compare.extend(
            [
                "",
                f"## {key} · {row['industry']}",
                "",
                f"结果 {result.get('status', result.get('code'))}，目标平台 {row['decision']['platform_id']}。",
            ]
        )
        if "candidate" in row:
            (dirs["candidate"] / f"{key}_候选_Mock.md").write_bytes(
                row["candidate"].encode()
            )
            (dirs["diff"] / f"{key}_Diff_Mock.md").write_text(
                row["markdown_diff"], encoding="utf-8"
            )
            (dirs["diff"] / f"{key}_Patch_Mock.json").write_text(
                json.dumps(result["patches"], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            compare.extend(
                [
                    "",
                    "### 原文",
                    "",
                    row["original"],
                    "",
                    "### 候选稿",
                    "",
                    row["candidate"],
                ]
            )
        else:
            compare.extend(["", f"原稿见 05_原始文章/{key}_原文_Mock.md。"])
    (root / "WP12_原文与优化稿完整对照.md").write_text(
        "\n".join(compare) + "\n", encoding="utf-8"
    )


def test_twelve_business_cases_and_three_deterministic_modifications(
    wp04, actor, reviews
):
    cases = []
    for i, (industry, alias, brand, theme) in enumerate(SECTORS):
        for variant in range(2):
            key = f"wp12b1-{2 * i + variant + 1:02}"
            project = _project(wp04, key)
            headers = actor(project)
            enabled(wp04, project)
            deterministic = i < 3 and variant == 0
            fixture_flags = {}
            if deterministic:
                fixture_flags = {"budget": {"steps": 1}}
                _bind_brand(wp04, project, brand, alias)
                original = _content(alias, brand, theme, (2200, 5200, 10200)[i])
            elif i == 0:
                original = (
                    "虚构课程标价3000元。请核对有效期。\n\n报名条件详见原始证明。"
                )
            elif i == 1:
                original = "虚构消费电子对比。\n\n甲型与乙型的功率需向厂方确认。"
                fixture_flags = {"query_intent": "comparison"}
            elif i == 2:
                original = "虚构设备巡检记录。\n\n合同编号 YLD-120，不接受转让。"
                fixture_flags = {
                    "simulation_context": {
                        "high_traffic": True,
                        "stable_citations": True,
                    }
                }
            elif i == 3 and variant == 0:
                original = "虚构软件入口。\n\n授权指南由维护方另行核对。"
            elif i == 3:
                original = "虚构账号介绍。\n\n只保留已有设置说明。"
            elif i == 4 and variant == 0:
                evidence = "星河学院旅游团合同采用虚构报价条款。"
                ev = _import(wp04, project, key + "-ledger", evidence, "text")
                material = _reviewed_material(wp04, reviews, project, ev)
                fact = _confirm(
                    wp04,
                    reviews,
                    _draft(
                        wp04,
                        reviews,
                        project,
                        material,
                        evidence,
                        evidence,
                        "numeric_spec",
                        "fixture-b1-disputed",
                    ),
                )
                with wp04.db.begin() as con:
                    con.execute(
                        text(
                            "UPDATE geo_core.factual_claims SET claim_status='DISPUTED' WHERE claim_id=:id"
                        ),
                        {"id": UUID(fact["claim_id"])},
                    )
                original = "虚构旅行合同。\n\n星河学院涉及未裁决事实。"
            elif i == 4:
                original = "虚构旅行叙事。\n\n我们沿河前往山脚，发现一处安静的休息站。"
            elif variant == 0:
                original = "虚构科普活动。\n\n本篇介绍观察和记录的基本方式。"
            else:
                original = "虚构知识卡片。\n\n由虚构资料馆整理。"
            if not deterministic:
                original = _complete_article(original, i, variant)
            article = _import(wp04, project, key + "-body", original)
            refs = {
                "project_id": project["project_id"],
                "article_version_id": article["version_id"],
            }
            diagnostic = wp04.client.post(
                f"/articles/{article['source_article_id']}/diagnose",
                json=refs,
                headers=wp04.headers(key + "-diag"),
            )
            assert diagnostic.status_code == 200, diagnostic.json()
            refs["feature_snapshot_id"] = diagnostic.json()["diagnosis_id"]
            if i == 3 and variant == 0:
                _set_ax_fixture(wp04, refs["feature_snapshot_id"], 0)
            decision = submit(wp04, key, refs | fixture_flags)
            response = build(wp04, decision, key + "-plan")
            assert response.status_code == 201, response.json()
            plan = response.json()
            assert (
                review(wp04, decision, plan, headers(key + "-review")).status_code
                == 200
            )
            answer = post(wp04, decision, plan, headers(key + "-generate"))
            result = answer.json()
            row = {
                "case": key,
                "industry": industry,
                "fictional": True,
                "original": original,
                "query": f"如何理解{theme}？",
                "external_query_run": False,
                "synthetic_ax_fixture": i == 3 and variant == 0,
                "decision": decision,
                "plan": plan,
                "result": result,
            }
            if deterministic:
                assert answer.status_code == 200, (
                    result,
                    plan["disposition"],
                    plan["unbound"],
                    decision["selected_strategies"],
                )
                assert result["status"] == "SUCCEEDED" and not result["is_mock"]
                assert result["result"]["model_snapshot_id"] == "NOT_CALLED"
                assert (
                    len(result["patches"]) == 1
                    and result["patches"][0]["operation_id"] == "OP_09A"
                )
                version = result["candidate_version_id"]
                diff = wp04.client.get(
                    f"/article-versions/{version}/diff",
                    params={"project_id": project["project_id"]},
                    headers=headers(key + "-diff"),
                )
                assert diff.status_code == 200, diff.json()
                candidate = diff.json()
                assert candidate["before"] == original
                expected = (
                    "# " + brand + "（" + alias + "）" + original[len("# " + alias) :]
                )
                assert candidate["after"] == expected
                assert (
                    result["freeze"]["verified"] and not result["publication_eligible"]
                )
                row["candidate"] = candidate["after"]
                row["markdown_diff"] = candidate["markdown_diff"]
            if i == 3 and variant == 0:
                assert (
                    result["status"] == "TECHNICAL_TICKET"
                    and len(result["work_order"]["tasks"]) == 4
                )
                assert (
                    result["candidate_version_id"] is None
                    and not result["work_order"]["body_modified"]
                )
            if i == 4 and variant == 0:
                assert decision["action"] == "HOLD_PUBLISH"
                assert answer.status_code == 409
            cases.append(row)
    assert len(cases) == 12 and sum("candidate" in case for case in cases) == 3
    if output := os.getenv("GEO_WP12B1_OUTPUT"):
        _export(cases, Path(output))
