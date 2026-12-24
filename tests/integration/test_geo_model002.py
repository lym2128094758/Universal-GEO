"""Synthetic transport regression. No test in this module makes a paid request."""

import json
from uuid import UUID

import httpx
from geo_model002_pilot import (
    actor,
    control,
    model_gateway,
    prepare,
    strategy_run,
)
from sqlalchemy import text

from geo.infrastructure.llm.inkstone import BASE_URL, KEY_ENV, PILOT_MODEL
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from scripts.geo_model002_corpus import checked_cases

_ = actor


def test_inkstone_pilot_without_budget_and_with_revalidated_grant(
    wp04, actor, reviews, tmp_path, monkeypatch
):
    monkeypatch.setenv(KEY_ENV, "synthetic-model002-transport-credential")
    monkeypatch.setenv("GEO_INTERN_MODEL", PILOT_MODEL)
    monkeypatch.setenv("GEO_INTERN_BASE_URL", BASE_URL)
    case = next(row for row in checked_cases() if row["id"] == "edu-01")
    headers, project, _, _, report, plan, material = prepare(wp04, actor, reviews, case)
    tenant, project_id, material = (
        wp04.tenants[0],
        UUID(project["project_id"]),
        UUID(material),
    )
    wire = []

    async def transport(self, request, schema, timeout):
        wire.append(self._body(request, schema))
        if schema:
            inputs = json.loads(request.messages[1].content)
            key = next(iter(inputs["approved_variants"]))
            content = {
                "plan_id": inputs["plan_id"],
                "edits": [
                    {
                        "block_id": key,
                        "action": "replace",
                        "new_text": inputs["approved_variants"][key][0],
                    }
                ],
                "self_check_frozen_intact": True,
                "cited_fact_ids": [],
            }
            output = json.dumps(content, ensure_ascii=False)
        else:
            output = case["source"]
        return httpx.Response(
            200,
            json={
                "model": PILOT_MODEL,
                "id": "opaque-provider-fixture",
                "choices": [{"finish_reason": "stop", "message": {"content": output}}],
                "usage": {
                    "prompt_tokens": 80,
                    "completion_tokens": 67,
                    "completion_tokens_details": {"reasoning_tokens": 19},
                },
            },
        )

    monkeypatch.setattr(OpenAICompatible, "_post", transport)
    captures = []
    live = model_gateway(
        wp04.db, tenant, project_id, lambda req, res: captures.append((req, res))
    )
    outcome = strategy_run(wp04, case, headers, report, plan, material, tmp_path, live)
    assert outcome["status"] in {"PASS", "REVIEW_REQUIRED"}, outcome.get(
        "receipt", {}
    ).get("failure_reason", outcome)
    assert outcome["diff"]["before"] == case["source"]
    assert len(wire) == 1
    assert wire[0]["response_format"] == {"type": "json_object"}
    assert json.loads(wire[0]["messages"][1]["content"])["query"] == case["query"]
    assert captures[0][1].usage.reasoning_tokens == 19
    assert captures[0][1].ledger_call_id is not None
    version = outcome["receipt"]["candidate_version_id"]
    result = control(wp04, case, "B", *live, project_id, material, tmp_path)
    assert result["status"] == "PASS"
    assert len(wire) == 2 and "response_format" not in wire[1]
    with wp04.db.begin() as db:
        charges = (
            db.execute(
                text(
                    "SELECT charged_ink_points FROM geo_core.cost_ledger WHERE project_id=:project"
                ),
                {"project": project_id},
            )
            .scalars()
            .all()
        )
        assert [str(amount) for amount in charges] == [
            "0.348000000000",
            "0.348000000000",
        ]
        db.exec_driver_sql(
            "UPDATE geo_core.llm_external_grants SET revoked_at=clock_timestamp() WHERE project_id=%s",
            (project_id,),
        )
    check = wp04.client.post(
        f"/article-versions/{version}/verify",
        json={"project_id": str(project_id)},
        headers=headers("new-check-after-revocation", 1),
    )
    assert check.status_code == 200
    assert check.json()["deterministic_status"] == "BLOCKED"
    assert "WP13_EXTERNAL_GRANT_INACTIVE" in check.json()["violation_codes"]
