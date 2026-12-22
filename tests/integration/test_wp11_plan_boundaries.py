"""Additional live-database WP11 authorization and slot boundaries."""

from uuid import UUID, uuid4

from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp10_decisions import LONG, snapshot, submit
from test_wp11_plans import SUMMARY, actor, build, read, review

from geo.infrastructure.storage.config import open_store

_ = actor  # Register the imported scoped reviewer fixture for this module.


def _scope_with_fact(wp04, project, reviews, *, key="bound"):
    origin = "星河学院课程价目原始公开台账。"
    material = _reviewed_material(
        wp04, reviews, project, _import(wp04, project, key + "-ledger", origin, "text")
    )
    fact = _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            origin,
            origin,
            "source_citation",
            key + "-source",
        ),
    )
    body = LONG + "\n\n报名与课程条件由教务维护。"
    simulation = SUMMARY | {"has_price": True}
    report = submit(
        wp04,
        key,
        snapshot(wp04, project, key, body) | {"simulation_context": simulation},
    )
    assert set(report["selected_strategies"]) == {"STR_CORE_0002", "STR_CORE_0008"}, (
        report["selected_strategies"]
    )
    built = build(wp04, report, "build-" + key)
    assert built.status_code == 201, built.json()
    return material, fact, report, built.json()


def test_two_strategies_serialize_same_block_and_minimize_fact_scope(wp04, reviews):
    project = wp04.project()
    _, fact, report, plan = _scope_with_fact(wp04, project, reviews)
    slots = plan["slots"]
    assert report["selected_strategies"] == [slot["strategy_id"] for slot in slots]
    assert len(slots) == 2
    assert slots[0]["target_block_ids"] == slots[1]["target_block_ids"]
    assert slots[0]["depends_on_steps"] == [] and slots[1]["depends_on_steps"] == [1]
    citation = next(slot for slot in slots if slot["operation_id"] == "OP_08B")
    summary = next(slot for slot in slots if slot["operation_id"] == "OP_02B")
    assert plan["plan"]["authorized_fact_ids"] == [fact["claim_id"]]
    assert (
        citation["allowed_fact_ids"] == [fact["claim_id"]]
        and not summary["allowed_fact_ids"]
    )
    assert plan["fact_refs"][fact["claim_id"]]["evidence_sha256"]
    assert plan["estimated_reservations"]["edit_basis_points"] == 2000
    assert not plan["deliverable_for_execution"]


def test_review_expired_fact_and_replay_no_revision(wp04, actor, reviews):
    project = wp04.project()
    headers = actor(project)
    material, _, report, plan = _scope_with_fact(wp04, project, reviews, key="expiring")
    rid = report["decision_id"]
    assert (
        wp04.client.post(
            f"/optimization-runs/{rid}/replay", headers=wp04.headers("only-replay")
        ).status_code
        == 200
    )
    assert len(read(wp04, report, "/versions").json()) == 1
    with wp04.db.begin() as con:
        con.execute(
            text("""
            UPDATE geo_core.client_materials SET consent_expires_at=clock_timestamp() - interval '1 second'
            WHERE material_id=:id
        """),
            {"id": UUID(material)},
        )
    assert review(wp04, report, plan, headers("expired")).status_code == 409
    assert read(wp04, report).status_code == 409
    with wp04.db.connect() as con:
        assert (
            con.scalar(text("SELECT count(*) FROM geo_core.optimization_plan_reviews"))
            == 0
        )


def test_plan_fails_on_suspended_strategy_and_review_cannot_raise_budget(
    wp04, actor, reviews
):
    project = wp04.project()
    headers = actor(project)
    _, _, report, plan = _scope_with_fact(wp04, project, reviews, key="suspension")
    result = review(
        wp04,
        report,
        plan,
        headers("narrow"),
        "OVERRIDE",
        changes={"edit_basis_points": 1000},
    )
    assert result.json()["code"] == "ERR_PLAN_BUDGET_EXCEEDED"
    with wp04.db.begin() as con:
        con.execute(
            text("""
            INSERT INTO geo_core.strategy_use_policies(
                tenant_id,strategy_id,strategy_version,platform_id,policy_version,
                valid_from,valid_until,last_verified_at,suspension_reason,source_reference)
            VALUES (:tenant,'STR_CORE_0002','1.0.0','deepseek',1,
                now()-interval '1 day',now()+interval '1 day',now(),
                'EMERGENCY_SUSPENSION','mock WP11 test')
        """),
            {"tenant": wp04.tenants[0]},
        )
    response = review(wp04, report, plan, headers("after-suspension"))
    assert (
        response.status_code == 409
        and response.json()["code"] == "ERR_PLAN_STRATEGY_STALE"
    )


def test_repeat_paragraphs_exact_freeze_and_partial_fact_binding(wp04, reviews):
    project = wp04.project()
    proof = "星河学院课程价目来源记录。"
    material = _reviewed_material(
        wp04, reviews, project, _import(wp04, project, "repeat-ledger", proof, "text")
    )
    fact = _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            proof,
            proof,
            "source_citation",
            "repeat-source",
        ),
    )
    same = "星河学院重复段落，中文和🌌Emoji。"
    original = LONG + "\r\n\r\n" + same + "\r\n\r\n售价3000元。\r\n\r\n" + same
    refs = snapshot(wp04, project, "repeat", original)
    report = submit(wp04, "repeat", refs | {"simulation_context": SUMMARY})
    assert fact["claim_id"] in report["authorized_fact_ids"]
    plan = build(wp04, report, "repeat").json()
    raw = original.encode()
    repeated = [
        b
        for b in plan["blocks"]
        if b["byte_start"] is not None
        and raw[b["byte_start"] : b["byte_end"]].decode().strip() == same
    ]
    assert len(repeated) == 2
    assert repeated[0]["block_id"] != repeated[1]["block_id"]
    assert repeated[0]["byte_start"] < repeated[1]["byte_start"]
    assert "FACT_SLOT_BINDING_REQUIRED" in {
        entry["reason"] for entry in plan["unbound"]
    }
    assert not plan["plan"]["authorized_fact_ids"]
    assert any(b["access"] == "FROZEN" for b in plan["blocks"])


def test_zero_edit_original_and_fact_conflict(wp04, knowledge):
    project = wp04.project()
    body = "虚构远岚设备。\n\n合同编号 A-001，需保留。"
    refs = snapshot(wp04, project, "preserve", body)
    decision = submit(
        wp04,
        "preserve",
        refs
        | {
            "simulation_context": {"high_traffic": True, "stable_citations": True},
        },
    )
    plan = build(wp04, decision).json()
    assert plan["disposition"] == "PRESERVE_ORIGINAL"
    assert plan["byte_identity_operation"]["operation_id"] == "OP_18A"
    assert plan["slots"] == [] and plan["plan"]["max_edit_ratio"] == 0
    assert (
        plan["source_content_sha256"]
        == read(wp04, decision).json()["source_content_sha256"]
    )
    assert not plan["publication_eligible"]
    with knowledge() as scoped:
        scoped.db.execute(
            text("SELECT set_config('geo.wp11_project_id',:id,true)"),
            {"id": str(uuid4())},
        )
        assert (
            scoped.db.scalar(text("SELECT count(*) FROM geo_core.optimization_plans"))
            == 0
        )
        assert (
            scoped.db.scalar(text("SELECT count(*) FROM geo_core.factual_claims")) == 0
        )


def test_source_integrity_revalidated_at_review(wp04, actor, monkeypatch):
    project = wp04.project()
    headers = actor(project)
    refs = snapshot(wp04, project, "integrity", LONG)
    report = submit(wp04, "integrity", refs | {"simulation_context": SUMMARY})
    plan = build(wp04, report).json()
    store = open_store(wp04.tenants[0])
    monkeypatch.setattr(
        type(store), "get_bytes", lambda self, key: b"fixture changed bytes"
    )
    response = review(wp04, report, plan, headers("tampered"))
    assert response.status_code == 409, response.json()
