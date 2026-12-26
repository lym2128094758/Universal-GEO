"""Exercise cross-run parameter table and note acceptance against PostgreSQL."""

import json
import os
from datetime import date
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import grant
from test_table_write088_pg import NAME, OLD_TABLE, OWNER, QUERY

from geo.studio.api import studio
from geo.studio.store import Store
from scripts.probe_table087 import ORIGINAL, QUOTES

SOURCE = "合成设备手册"
SOURCE_VERSION = "rated-v1"
NOTE_QUERY = "青栈甲型额定功率标准工况"
NOTE = "青栈甲型额定功率为120千瓦，仅限标准工况，来源：合成设备手册。"


def specimen(condition="标准工况"):
    original = (
        ORIGINAL.replace("维护指南", "维护与功率对比 🧪").replace("标准工况", condition)
        + "\n\n"
        + OLD_TABLE
    )
    article = {
        "name": NAME,
        "text": original,
        "query": QUERY,
        "format": "markdown",
        "frozen": [[original.index(OLD_TABLE), len(original)]],
    }
    quotes = [quote.replace("标准工况", condition) for quote in QUOTES]
    numeric = [
        grant(("numeric_spec", owner, quote.removeprefix(owner), quote))
        for owner, quote in zip(OWNER, quotes, strict=True)
    ]
    summary = "青栈设备参数对比：" + "".join(quotes)
    comparison = grant(("tier_AB_unique_fact", "青栈设备", summary, summary))
    note = NOTE.replace("标准工况", condition)
    condition_fact = grant(("condition_spec", OWNER[0], note, note))
    return article, [
        fact | {"source": SOURCE, "version": SOURCE_VERSION}
        for fact in [*numeric, comparison | {"exclusive": True}, condition_fact]
    ]


def test_parameter_note_links_approved_write_to_next_article_version(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    observations = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(url, data, status=200):
            response = client.post("/api/" + url, json=data)
            assert response.status_code == status, (url, response.text[:400])
            return response.json()

        def save(space, kind, name, body, base=0):
            return post(
                "save",
                {
                    "space": space,
                    "kind": kind,
                    "name": name,
                    "body": body,
                    "base": base,
                },
            )

        def flow_plan(space, revision, query, mode="单策略实验", status=200):
            return post(
                "flow/plan",
                {
                    "space": space,
                    "name": NAME,
                    "revision": revision,
                    "queries": [query],
                    "strategies": ["STR_CORE_0004"],
                    "algorithm": "GREEDY",
                    "budget": 2,
                    "mode": mode,
                },
                status,
            )

        def flow_run(space, proposal, action, status=200):
            return post(
                "flow/run",
                {
                    "space": space,
                    "plan": proposal["execution_id"],
                    "approve": True,
                    "only": action["id"],
                },
                status,
            )

        def review(space, run, action="accept", status=200):
            return post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": run["execution_id"],
                    "action": action,
                    "round": 1,
                },
                status,
            )

        for scenario in (
            "verified",
            "time-qualified",
            "missing-note",
            "wrong-version",
            "wrong-source",
            "wrong-condition",
            "expired",
            "ambiguous-owner",
            "different-query",
            "similar-query",
            "automatic",
            "rejected-table",
            "edited-order",
            "frozen-table",
            "revoked-before-run",
            "revoked-before-accept",
        ):
            space = "table-note-" + scenario
            post("projects", {"name": space})
            cond = "2026年标准工况" if scenario == "time-qualified" else "标准工况"
            article, facts = specimen(cond)
            if scenario == "wrong-version":
                facts[-1]["version"] = "rated-v2"
            if scenario == "wrong-source":
                facts[-1]["source"] = "另一份核验册"
            if scenario == "expired":
                facts[-1]["end"] = date.today().isoformat()
            if scenario == "missing-note":
                facts.pop()
            if scenario == "wrong-condition":
                fact = facts[-1]
                switched = NOTE.replace("标准工况", "特殊工况")
                fact.update(
                    quote=switched,
                    source_text=switched,
                    value=switched,
                    span=[0, len(switched)],
                )
            save(space, "article", NAME, article)
            for fact in facts:
                save(space, "knowledge", fact["id"], fact)
            draft = flow_plan(space, 1, QUERY)
            (table,) = [a for a in draft["actions"] if a["operation"] == "OP_04A"]
            original_run = flow_run(space, draft, table)
            assert original_run["rounds"], (
                scenario,
                [(r["verdict"], r["issues"]) for r in original_run["rejected"]],
            )
            (table_step,) = original_run["rounds"]
            assert table_step["prerequisite"]["operation"] == "OP_13A"
            assert table_step["postcheck"]["status"] == "PASS"
            if scenario == "rejected-table":
                assert review(space, original_run, "reject")["result_revision"] == 1
                assert not any(
                    a["operation"] == "OP_04C"
                    for a in flow_plan(space, 1, NOTE_QUERY)["actions"]
                )
                observations.append(
                    {"case": scenario, "note_actions": 0, "revision": 1}
                )
                continue
            assert review(space, original_run)["result_revision"] == 2
            accepted_body = store.read(space, "article", NAME)[0]["body"]
            rev = 2
            if scenario == "ambiguous-owner":
                save(
                    space,
                    "knowledge",
                    "同名参数",
                    facts[0]
                    | {
                        "id": "同名参数",
                        "source": "另一份核验册",
                    },
                )
            if scenario in ("edited-order", "frozen-table"):
                proof = table_step["postcheck"]
                if scenario == "edited-order":
                    text = accepted_body["text"]
                    a, b = proof["start"], proof["end"]
                    lines = text[a:b].split("\n")
                    accepted_body["text"] = (
                        text[:a] + "\n".join(lines[:-2] + lines[-2:][::-1]) + text[b:]
                    )
                else:
                    accepted_body["frozen"] = [[proof["start"] + 2, proof["end"]]]
                save(space, "article", NAME, accepted_body, base=2)
                flow_plan(space, 2, NOTE_QUERY, status=409)
                rev = 3
            mode = "自动推荐" if scenario == "automatic" else "单策略实验"
            query = "青栈乙型额定功率" if scenario == "different-query" else NOTE_QUERY
            if scenario == "similar-query":
                query = NOTE_QUERY.replace(OWNER[0], OWNER[0] + "扩展款")
            draft = flow_plan(space, rev, query, mode)
            notes = [a for a in draft["actions"] if a["operation"] == "OP_04C"]
            record = {"case": scenario, "note_actions": len(notes), "revision": rev}
            observations.append(record)
            if scenario not in (
                "verified",
                "time-qualified",
                "revoked-before-run",
                "revoked-before-accept",
            ):
                assert not notes
                continue
            (action,) = notes
            assert (
                action["prerequisite"]["execution_id"] == original_run["execution_id"]
            )
            assert action["prerequisite"]["accepted_revision"] == 2
            if scenario == "revoked-before-run":
                save(space, "knowledge", "撤回授权", facts[-1] | {"revoked": True})
                flow_run(space, draft, action, status=409)
                assert store.read(space, "article", NAME)[0]["revision"] == 2
                record["blocked_on_revocation"] = "run"
                continue
            run = flow_run(space, draft, action)
            (step,) = run["rounds"]
            assert step["operation"] == "OP_04C" and step["verdict"] == "PASS"
            proof = step["postcheck"]
            assert proof["operation"] == "WP13_PARAMETER_NOTE"
            row_start, row_end = proof["original_row"]
            assert (
                run["original"][row_start:row_end]
                == f"| {OWNER[0]} | 在{cond}下额定功率为120千瓦。 |"
            )
            a, b = proof["candidate_note"]
            assert step["text"][a:b] == "注：" + NOTE.replace("标准工况", cond)
            assert step["text"][: a - 2] + step["text"][b:] == run["original"]
            assert (
                step["text"][step["frozen"][0][0] : step["frozen"][0][1]] == OLD_TABLE
            )
            assert store.read(space, "article", NAME)[0]["revision"] == 2
            if scenario == "revoked-before-accept":
                save(space, "knowledge", "撤回授权", facts[-1] | {"revoked": True})
                review(space, run, status=409)
                assert store.read(space, "article", NAME)[0]["revision"] == 2
                record["blocked_on_revocation"] = "accept"
                continue
            assert review(space, run)["result_revision"] == 3
            current, table_rev, first = store.read(space, "article", NAME, history=True)
            assert [r["revision"] for r in (current, table_rev, first)] == [3, 2, 1]
            assert [r["body"]["text"] for r in (current, table_rev, first)] == [
                step["text"],
                table_step["text"],
                article["text"],
            ]
            response = client.get(
                "/api/flow/run",
                params={
                    "space": space,
                    "name": NAME,
                    "execution_id": run["execution_id"],
                },
            )
            assert response.status_code == 200
            readback = response.json()
            assert readback["review"]["result_revision"] == 3
            assert readback["rounds"][0]["postcheck"] == proof
            assert not any(
                a["operation"] == "OP_04C"
                for a in flow_plan(space, 3, NOTE_QUERY)["actions"]
            )
            record.update(revision=3, verifier=proof["status"], historical_replay=True)
    if output := os.getenv("GEO_TABLE092_EVIDENCE"):
        Path(output).write_text(
            json.dumps(observations, ensure_ascii=False, indent=2) + "\n",
            encoding="utf8",
        )
