"""Check full comparison-to-note lineage and cell authorization in PostgreSQL."""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_parameter_matrix093_pg import CASES, specimen
from test_recall17_pg import grant

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.studio.api import studio
from geo.studio.store import Store

SOURCE = "合成参数手册"
VERSION = "comparison-v1"


@pytest.mark.parametrize(
    "scenario",
    (
        "approved-column",
        "approved-first-column",
        "wrong-condition",
        "wrong-unit",
        "wrong-version",
        "wrong-source",
        "undisclosed-cell",
        "revoked-comparison",
        "revoked-before-run",
        "revoked-before-accept",
    ),
)
def test_matrix_note_is_bound_to_one_approved_cell_and_source_version(db, scenario):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    template = CASES[1]
    industry, owners, bounds, metrics, values = template
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        space = "matrix-note102-" + scenario
        name = "参数稿"

        def post(path, body, status=200):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == status, (path, response.text[:300])
            return response.json()

        post("projects", {"name": space})
        column = 0 if scenario == "approved-first-column" else 1
        owner = owners[1 if scenario == "undisclosed-cell" else 0]
        metric = metrics[column]
        amount = values[column]
        paragraph, original, query = specimen(template)
        # One condition per metric allows different, explicit column scopes.
        if column == 1:
            alternative = "连续运行"
            for subject in owners:
                changed = f"{subject}在{bounds}下{metric}"
                paragraph = paragraph.replace(
                    changed, f"{subject}在{alternative}下{metric}"
                )
                original = original.replace(
                    changed, f"{subject}在{alternative}下{metric}"
                )
        else:
            alternative = bounds
        article = {
            "space": space,
            "kind": "article",
            "name": name,
            "body": {
                "name": name,
                "format": "markdown",
                "text": original,
                "frozen": [],
            },
        }
        assert post("save", article) == 1
        comparison = "合成" + industry + "参数对比：" + paragraph
        matrix = grant(
            ("tier_AB_unique_fact", "合成" + industry, comparison, comparison)
        )
        matrix.update(source=SOURCE, version=VERSION, exclusive=True)
        condition = "误用工况" if scenario == "wrong-condition" else alternative
        if scenario == "wrong-unit":
            amount = amount.replace("小时", "分钟")
        label = "其他来源" if scenario == "wrong-source" else SOURCE
        statement = f"{owner}{metric}为{amount}，仅限{condition}，来源：{label}。"
        note = grant(("condition_spec", owner, statement, statement))
        note.update(
            source=label,
            version="comparison-v2" if scenario == "wrong-version" else VERSION,
        )
        evidence = {}
        for row in (matrix, note):
            evidence[row["id"]] = {
                "space": space,
                "kind": "knowledge",
                "name": row["id"],
                "body": row,
            }
            assert post("save", evidence[row["id"]]) == 1

        def propose(revision, target_query):
            return post(
                "flow/plan",
                {
                    "space": space,
                    "name": name,
                    "revision": revision,
                    "queries": [target_query],
                    "strategies": ["STR_CORE_0004"],
                    "algorithm": "GREEDY",
                    "budget": 1,
                    "mode": "单策略实验",
                },
            )

        def run(plan, action, status=200):
            return post(
                "flow/run",
                {
                    "space": space,
                    "plan": plan["execution_id"],
                    "approve": True,
                    "only": action["id"],
                },
                status,
            )

        def accept(result, status=200):
            return post(
                "flow/feedback",
                {
                    "space": space,
                    "execution_id": result["execution_id"],
                    "action": "accept",
                    "round": 1,
                },
                status,
            )

        def revoke(fact):
            assert (
                post(
                    "save",
                    evidence[fact["id"]]
                    | {
                        "base": 1,
                        "body": fact | {"revoked": True},
                    },
                )
                == 2
            )

        first = propose(1, query)
        (grid,) = [
            action for action in first["actions"] if action["operation"] == "OP_04A"
        ]
        first_run = run(first, grid)
        assert accept(first_run)["result_revision"] == 2
        if scenario == "revoked-comparison":
            revoke(matrix)
        planned = propose(2, owner + metric + "是什么？")
        actions = [a for a in planned["actions"] if a["operation"] == "OP_04C"]
        if scenario in {
            "wrong-condition",
            "wrong-unit",
            "wrong-version",
            "wrong-source",
            "undisclosed-cell",
            "revoked-comparison",
        }:
            assert not actions, (scenario, planned["excluded"])
        else:
            assert len(actions) == 1, (
                scenario,
                planned["excluded"],
                planned["evidence"],
            )
            (action,) = actions
            assert action["prerequisite"]["accepted_revision"] == 2
            assert action["prerequisite"]["matrix"] is True
            assert (
                action["prerequisite"]["fact_ids"] == first_run["rounds"][0]["fact_ids"]
            )
            if scenario == "revoked-before-run":
                revoke(matrix)
                run(planned, action, 409)
            else:
                result = run(planned, action)
                assert result["rounds"], (scenario, result["rejected"])
                (step,) = result["rounds"]
                proof = step["postcheck"]
                assert proof["operation"] == "WP13_PARAMETER_NOTE"
                assert proof["authorized_claim"] == statement
                assert proof["table_column"] == column + 2 and proof["metric"] == metric
                left, right = proof["original_row"]
                assert owner in first_run["rounds"][0]["text"][left:right]
                assert step["verdict"] == "PASS" and "注：" + statement in step["text"]
                table_text = first_run["rounds"][0]["text"]
                (patch,) = step["patches"]
                # Full authorization for the note text alone cannot prove a different cell.
                for swapped in (
                    statement.replace(alternative, "偏离工况"),
                    statement.replace(amount, "99" + amount.lstrip("0123456789")),
                ):
                    tampered_patch = patch | {
                        "after": patch["after"].replace(statement, swapped)
                    }
                    tampered = step["text"].replace(statement, swapped)
                    rejected = verify(
                        table_text,
                        tampered,
                        authorized=[swapped],
                        source_sha256=fingerprint(table_text),
                        patches=[tampered_patch],
                        parameter_note_binding=(owner, metric),
                    )
                    assert (
                        rejected["status"] != "PASS"
                        and "parameter_note" not in rejected
                    )
                if scenario == "revoked-before-accept":
                    revoke(note)
                    accept(result, 409)
                else:
                    assert accept(result)["result_revision"] == 3
        versions = store.read(space, "article", name, True)
        assert versions[-1]["body"]["text"] == original
        assert [v["revision"] for v in versions] == (
            [3, 2, 1] if scenario.startswith("approved") else [2, 1]
        )
