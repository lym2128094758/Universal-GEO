from dataclasses import replace
from uuid import UUID

from sqlalchemy import text
from test_geo_exec001_pipeline import actor, decision, execute, setup
from test_geo_exec001_r2 import audit_source

from geo.application.verify_candidate import history
from geo.document_processing.exec001_claim_context import ClaimStatus
from geo.generation import exec001_source
from geo.infrastructure.llm.budget import tenant_connection

_ = actor


def test_verify001_persisted_shadow_under_generation_and_replay_fault(
    wp04, actor, monkeypatch
):
    source = audit_source("E")
    classify = exec001_source.classify
    monkeypatch.setattr(
        exec001_source,
        "classify",
        lambda *a, **kw: replace(
            classify(*a, **kw),
            claim_status=ClaimStatus.CURRENT,
            contradicting_evidence=(),
        ),
    )
    project, headers, article = setup(wp04, actor, "verify001-fault", source)
    report, _ = decision(wp04, "verify001-fault", project, headers, article)
    result = execute(wp04, "verify001-fault", report, headers)
    receipt = result["wp13"]
    checked = receipt["validators"]["independent_shadow"]
    assert checked["status"] == "BLOCKED"
    assert "LIFECYCLE_UPDATE" in {x["code"] for x in checked["findings"]}
    candidate = UUID(receipt["candidate_version_id"])
    for idx in (0, 1):
        with tenant_connection(wp04.db, wp04.tenants[idx]) as db:
            db.execute(
                text("SELECT set_config('geo.wp11_project_id', :project, true)"),
                {"project": project["project_id"]},
            )
            saved = history(db, candidate)
            if idx == 0:
                assert saved[0]["validators"]["independent_shadow"] == checked
            else:
                assert not saved
