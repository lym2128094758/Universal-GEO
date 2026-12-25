"""BUILD-017: real isolated Studio plans, re-planning, WP13, and feedback."""

import json
import os
from datetime import date
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.store import Store

NAME = "南坪书房"
ALIAS = ("entity", "南坪", NAME, "南坪的标准全称为南坪书房。")
ATTRIBUTE = ("entity", NAME, "预约规则", "南坪书房的核心属性为预约规则。")
GLOSS = "terminology_glossary"
A = (
    GLOSS,
    "找书机",
    "书目检索终端",
    "南坪书房：口语词找书机的标准术语为书目检索终端。",
)
B = (
    GLOSS,
    "OPAC",
    "联机公共检索目录",
    "南坪书房：图书馆领域缩写OPAC的全称为联机公共检索目录。",
)
C = (GLOSS, "查书机", "书目检索终端", "南坪书房：非商标异名查书机统一为书目检索终端。")
VALUE = "由45%变为55%，相差10个百分点"
RATE = ("numeric_spec", "南坪预约占比", VALUE, "南坪预约占比" + VALUE + "。")
TAIL = """\n\n南坪书房的咨询台设在大厅入口，工作人员可以协助读者了解馆内服务。\n\n开放区设有阅览座席，读者完成登记后可按现场指引使用。\n\n公共区域应保持安静，离开时请将书刊置于回收架。\n\n请提前核对开放安排，如需帮助请向现场工作人员咨询。\n\n失物招领服务由值班人员负责，拾到遗失物品请交给前台保管。

靠近入口的展示架陈列本周新书和各类活动信息，馆内阅览区设有分类索引。

读者可以向服务人员咨询馆藏位置和借阅手续，归还书刊时请检查个人物品。"""
CASES = {
    "06C": ("南坪预约占比增长10%。", RATE, "南坪预约占比" + VALUE + "。"),
    "09C": (
        "## 南坪书房服务\n\n南坪书房服务 · 预约规则",
        ATTRIBUTE,
        "## 南坪书房服务 · 预约规则",
    ),
    "09D": (
        "南坪书房服务\n\n南坪书房的预约规则见服务台。",
        ATTRIBUTE,
        "南坪书房服务 · 预约规则",
    ),
    "15A": ("南坪书房提供找书机。", A, "找书机（书目检索终端）"),
    "15B": ("南坪书房图书馆使用OPAC。", B, "OPAC（联机公共检索目录）"),
    "15C": (
        "南坪书房的查书机（书目检索终端）供读者使用。\n\n南坪书房设有查书机。",
        C,
        "南坪书房设有书目检索终端。",
    ),
}


def grant(fact):
    kind, subject, value, quote = fact
    return {
        "id": kind + subject,
        "source": "合成资料" + subject,
        "attribute": kind,
        "subject": subject,
        "value": value,
        "quote": quote,
        "source_text": quote,
        "span": [0, len(quote)],
        "grade": "A",
        "start": "2020-01-01",
        "end": "2099-01-01",
        "recorded": date.today().isoformat(),
        "version": "synthetic-17",
        "reviewed": True,
        "authorized": True,
    }


def test_real_approval_and_audit(db):
    command.upgrade(Config("alembic.ini"), "head")
    results = []
    store = Store(db)
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as client:

        def post(path, data, status=200):
            response = client.post("/api/" + path, json=data)
            assert response.status_code == status, (path, response.text[:320])
            return response.json()

        for code, (body, fact, expected) in CASES.items():
            op = "OP_" + code
            space = "scope17-" + code
            post("projects", {"name": space})
            dependent = code != "06C"
            article = ("# 南坪\n\n" if dependent else "") + body + TAIL
            query = "预约规则" if code.startswith("09") else "南坪"
            source = {
                "text": article,
                "query": query,
                "format": "markdown",
                "name": "指南",
                "frozen": [],
            }
            assert (
                post(
                    "save",
                    {"space": space, "kind": "article", "name": "指南", "body": source},
                )
                == 1
            )
            strategies = ["STR_CORE_0009"] if dependent else ["STR_CORE_0006"]
            if code.startswith("15"):
                strategies.append("STR_CORE_0015")
            params = {
                "space": space,
                "name": "指南",
                "revision": 1,
                "queries": [query],
                "strategies": strategies,
                "mode": "单策略实验" if len(strategies) == 1 else "多策略组合",
                "algorithm": "ROLLING_H2",
                "budget": 2,
            }
            grant_body = grant(fact)
            knowledge = {
                "space": space,
                "kind": "knowledge",
                "name": grant_body["id"],
                "body": grant_body,
            }
            assert not post("flow/plan", params)["actions"]
            assert post("save", knowledge) == 1
            if dependent:
                assert not post("flow/plan", params)["actions"]
                alias = grant(ALIAS)
                assert (
                    post(
                        "save",
                        {
                            "space": space,
                            "kind": "knowledge",
                            "name": alias["id"],
                            "body": alias,
                        },
                    )
                    == 1
                )
            if code == "15A":
                # Client-controlled article metadata cannot grant an OP_09A receipt.
                forged = source | {
                    "name": "伪前置",
                    "text": article.replace("# 南坪", "# 南坪书房"),
                    "done": ["OP_09A"],
                    "edited": [[0, 6]],
                    "bindings": {"0": "fake"},
                }
                post(
                    "save",
                    {
                        "space": space,
                        "kind": "article",
                        "name": "伪前置",
                        "body": forged,
                    },
                )
                assert not post("flow/plan", params | {"name": "伪前置"})["actions"]
            plan = post("flow/plan", params)
            assert [p["operation"] for p in plan["actions"]] == [
                "OP_09A" if dependent else op
            ], plan
            req = {"space": space, "plan": plan["execution_id"], "approve": True}
            post("flow/run", req | {"approve": False}, 403)
            post("flow/run", req | {"only": op + "-invented"}, 403)
            if dependent:
                only = post("flow/run", req | {"only": plan["actions"][0]["id"]})
                assert [r["operation"] for r in only["rounds"]] == ["OP_09A"], only[
                    "rejected"
                ]
                assert not only["rejected"]
            report = post("flow/run", req)
            rows = report["rounds"] + report["rejected"]
            assert [r["operation"] for r in rows] == (
                ["OP_09A"] if dependent else []
            ) + [op], (code, [(r["operation"], r["verdict"]) for r in rows])
            attempt = rows[-1]
            assert expected in attempt["patches"][0]["after"]
            assert attempt["text"] != attempt["before"] and len(
                attempt["fact_ids"]
            ) == (2 if dependent else 1)
            if dependent:
                assert rows[0]["fact_ids"][0] in attempt["fact_ids"]
                assert rows[0]["text"] == attempt["before"]
            assert (
                report["counts"]["model_calls"] == 0 and report["publication"] is False
            )
            assert (
                store.read(space, "flow_run", report["execution_id"])[0]["body"][
                    "rejected"
                ]
                == report["rejected"]
            )
            review = {
                "space": space,
                "execution_id": report["execution_id"],
                "round": len(rows),
                "action": "accept",
            }
            if code == "09C":
                assert attempt["verdict"] == "PASS", attempt["issues"]
                sample = post("flow/feedback", review)
                assert sample["result_revision"] == 2
                assert (
                    store.read(space, "article", "指南")[0]["body"]["text"]
                    == attempt["text"]
                )
            else:
                assert attempt["verdict"] == (
                    "BLOCKED" if code == "06C" else "REVIEW_REQUIRED"
                ), attempt["issues"]
                assert attempt["text"] != report["text"]
                post("flow/feedback", review, 422)
                post("flow/feedback", review | {"round": 0, "action": "reject"})
                assert (
                    store.read(space, "article", "指南")[0]["body"]["text"] == article
                )
                assert (
                    post(
                        "save",
                        knowledge | {"base": 1, "body": grant_body | {"revoked": True}},
                    )
                    == 2
                )
                post("flow/run", req, 409)
            if code == "06C":
                partial = grant_body | {
                    "source": "截取的反例",
                    "version": "v2",
                    "source_text": "并非" + grant_body["quote"],
                    "span": [2, 2 + len(grant_body["quote"])],
                }
                assert post("save", knowledge | {"base": 2, "body": partial}) == 3
                partial_plan = post("flow/plan", params)
                assert not partial_plan["actions"]
                assert partial_plan["excluded"][op] == "INCOMPLETE_EVIDENCE"
            results.append(
                {
                    "operation": op,
                    "execution_id": report["execution_id"],
                    "plan_id": plan["execution_id"],
                    "sequence": [r["operation"] for r in rows],
                    "verdict": attempt["verdict"],
                    "best": report["best"],
                    "reasons": sorted({issue["code"] for issue in attempt["issues"]}),
                    "patches": attempt["patches"],
                    "facts": attempt["fact_ids"],
                    "counts": report["counts"],
                    "saved_revision": store.read(space, "article", "指南")[0][
                        "revision"
                    ],
                }
            )
    if out := os.environ.get("GEO_RECALL17_OUT"):
        Path(out).write_text(
            json.dumps(
                {"fixture": "synthetic, disposable PostgreSQL", "results": results},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
