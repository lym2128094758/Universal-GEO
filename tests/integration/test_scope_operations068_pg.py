import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import ALIAS, GLOSS, NAME, TAIL, grant

from geo.studio.api import studio
from geo.studio.store import Store

RELATION = (GLOSS, "预约卡", "借阅凭证", "南坪书房：术语预约卡的上位概念为借阅凭证。")


EXTRA = (
    "\n\n阅读区域提供纸质索引册，初次来访可根据索引查找不同主题区域。"
    "\n\n馆内设有面向访客的导览说明，出入口附近的服务台可说明到达各区域的路线。"
    "\n\n资料查阅过程中如需暂时离开，请妥善保管物品，并将已使用的资料整齐放回。"
    "\n\n公告板集中展示开放安排和维护提示，读者可在到访之前留意最新张贴的通知。"
    "\n\n阅读区的各类服务按分区布置，工作人员会介绍可用设施及使用时应注意的事项。"
)


def test_scoped_term_relation_runs_only_after_verified_heading(db):
    command.upgrade(Config("alembic.ini"), "head")
    samples = [
        ("scoped", "南坪书房提供预约卡。", RELATION, []),
        ("wrong-owner", "金杉书房提供预约卡。", RELATION, []),
        (
            "untyped",
            "南坪书房提供预约卡。",
            RELATION[:3] + ("南坪书房：预约卡可能是借阅凭证。",),
            [],
        ),
        ("already-bound", "南坪书房提供预约卡（借阅凭证）。", RELATION, []),
        ("frozen", "南坪书房提供预约卡。", RELATION, [[6, 18]]),
        ("expired", "南坪书房提供预约卡。", RELATION, []),
        ("fragment", "南坪书房提供预约卡。", RELATION, []),
        ("budget-too-small", "南坪书房提供预约卡。", RELATION, []),
    ]
    output = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, payload, status=200):
            response = client.post("/api/" + path, json=payload)
            assert response.status_code == status
            return response.json()

        for space, section, related, frozen in samples:
            post("projects", {"name": space})
            raw = (
                "# 南坪\n\n"
                + section
                + TAIL
                + (EXTRA if space != "budget-too-small" else "")
            )
            source = {
                "name": "手册",
                "text": raw,
                "format": "markdown",
                "frozen": frozen,
                "query": NAME,
            }
            post(
                "save",
                {"space": space, "name": "手册", "kind": "article", "body": source},
            )
            for fact in (ALIAS, related):
                body = grant(fact)
                if fact == related and space == "expired":
                    body["end"] = "2020-01-02"
                if fact == related and space == "fragment":
                    body["source_text"] = body["quote"] + "以上描述仅作示例。"
                post(
                    "save",
                    {
                        "space": space,
                        "name": body["id"],
                        "kind": "knowledge",
                        "body": body,
                    },
                )
            params = {
                "space": space,
                "name": "手册",
                "revision": 1,
                "queries": [NAME],
                "strategies": ["STR_CORE_0009", "STR_CORE_0015"],
                "algorithm": "AUTO",
                "budget": 3,
                "mode": "多轮动态优化",
            }
            plan = post("flow/plan", params)
            assert not any(a["operation"] == "OP_15E" for a in plan["actions"])
            if space == "scoped":
                # A displayed pre-upgrade plan remains readable but cannot authorize newly attached behavior.
                catalog = Store(db)
                record = catalog.read(space, "flow_plan", plan["execution_id"])[0][
                    "body"
                ]
                stale = {
                    **record,
                    "plan": {
                        k: v
                        for k, v in record["plan"].items()
                        if k != "execution_contract"
                    },
                }
                catalog.save(space, "flow_plan", "stale-prior-executor", stale)
                refused = post(
                    "flow/run",
                    {"space": space, "plan": "stale-prior-executor", "approve": True},
                    409,
                )
                assert "重新生成" in refused["detail"]
            run = post(
                "flow/run",
                {"space": space, "plan": plan["execution_id"], "approve": True},
            )
            rows = run["rounds"] + run["rejected"]
            term = [row for row in rows if row["operation"] == "OP_15E"]
            output.append(
                {
                    "scenario": space,
                    "term": [
                        {k: r[k] for k in ("verdict", "patches", "fact_ids", "issues")}
                        for r in term
                    ],
                    "safe_operations": [r["operation"] for r in run["rounds"]],
                }
            )
            if space == "scoped":
                assert any(r["operation"] == "OP_09A" for r in run["rounds"])
                wanted = os.getenv("GEO_OPS068_EVIDENCE")
                if wanted:
                    Path(wanted).write_text(
                        json.dumps(output, ensure_ascii=False, indent=2),
                        encoding="utf8",
                    )
                assert len(term) == 1
                row = term[0]
                assert row["patches"][0]["before"] == section
                assert row["patches"][0]["after"] == section + "\n\n" + RELATION[3]
                assert len(set(row["fact_ids"])) == 2
                assert row["verdict"] == "PASS"
                confirmed = post(
                    "flow/feedback",
                    {
                        "space": space,
                        "execution_id": run["execution_id"],
                        "action": "accept",
                        "round": run["rounds"].index(row) + 1,
                    },
                )
                assert confirmed["result_revision"] == 2
                output[-1]["article_revision_after_approval"] = confirmed[
                    "result_revision"
                ]
                output[-1]["execution_id"] = run["execution_id"]
                final = Store(db).read(space, "article", "手册", history=True)
                assert (
                    len(final) == 2
                    and RELATION[3] in final[0]["body"]["text"]
                    and final[1]["body"]["text"] == raw
                )
                continue
            else:
                assert not term
            assert Store(db).read(space, "article", "手册")[0]["body"]["text"] == raw
        if wanted:
            Path(wanted).write_text(
                json.dumps(output, ensure_ascii=False, indent=2), encoding="utf8"
            )
