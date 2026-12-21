import json
import os
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from geo.application.article_diagnosis import (
    DiagnosisRequest,
    decision_now,
    diagnose,
    facts_at,
)
from geo.application.content_errors import ContentError
from geo.document_processing.ir import parse_document
from geo.features.manifest import manifest

STATEMENT = "星河学院课程包含120课时。"
FEE = "星河学院2026年课程售价3000元。"
LOCK = "合同条款：原价不含教材，缴费后不接受转让。"
DEMO = f"""# 星河学院 2026 年考研课程参数

结论：课程包含120课时，适用于第一次准备考研的学员。

## 课程安排

{STATEMENT}{FEE}

| 项目 | 数值 |
| --- | --- |
| 课程时长 | 120课时 |
| 课程价格 | 3000元 |

## 常见问题

问：可以转让吗？

{LOCK}
"""


def _import(wp04, project, key, body, kind="markdown", **version_fields):
    result = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(
            project, content=body, input_format=kind, **version_fields
        ),
        headers=wp04.headers(key),
    )
    assert result.status_code == 201, result.json()
    return result.json()["article"]


def _reviewed_material(wp04, reviews, project, article):
    result = wp04.client.post(
        "/materials",
        json={
            "project_id": project["project_id"],
            "article_version_id": article["version_id"],
            "zone_type": "fact",
            "corpus_zone": "fact",
            "source_tier": "B",
            "origin_ref": "fixture:fictional-education-ledger",
            "tier_basis": "虚构教育课程台账",
            "allow_production_use": True,
        },
        headers=reviews("material"),
    )
    assert result.status_code == 201, result.json()
    return result.json()["material_id"]


def _draft(
    wp04, reviews, project, material_id, body, sentence, attribute, value, **fields
):
    result = wp04.client.post(
        "/facts",
        json={
            "project_id": project["project_id"],
            "material_id": material_id,
            "subject": "星河学院",
            "attribute": attribute,
            "value": value,
            "valid_from": "2020-01-01T00:00:00Z",
            "valid_to": "2099-01-01T00:00:00Z",
            "evidence_text": sentence,
            "evidence_start": body.index(sentence),
            **fields,
        },
        headers=reviews(f"draft-{value}"),
    )
    assert result.status_code == 201, result.json()
    return result.json()


def _confirm(wp04, reviews, draft):
    result = wp04.client.post(
        f"/facts/{draft['fact_id']}/confirm",
        headers=reviews(f"confirm-{draft['fact_id']}"),
    )
    assert result.status_code == 200, result.json()
    return result.json()


def _request(project, article):
    return {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }


def test_diagnosis_demo_persistence_and_concurrency(wp04, knowledge, reviews):
    project = wp04.project()
    article = _import(wp04, project, "article", DEMO)
    material = _import(wp04, project, "ledger", STATEMENT, "text")
    mid = _reviewed_material(wp04, reviews, project, material)
    approved = _confirm(
        wp04,
        reviews,
        _draft(wp04, reviews, project, mid, STATEMENT, STATEMENT, "课时", 120),
    )
    raw = DEMO.encode()
    ir = parse_document(
        raw,
        "markdown",
        version_id=UUID(article["version_id"]),
        tenant_id=wp04.tenants[0],
        source_uri="fixture:diagnosis",
    )
    lock = next(block for block in ir.blocks if block.normalized_text == LOCK)
    payload = _request(project, article) | {
        "diagnosis_config": {
            "freezes": [
                {
                    "block_index": lock.block_index,
                    "original_sha256": lock.content_sha256,
                    "reason": "合同条款",
                }
            ]
        }
    }
    path = f"/articles/{article['source_article_id']}/diagnose"

    def run(key):
        response = wp04.client.post(path, json=payload, headers=wp04.headers(key))
        assert response.status_code == 200, response.json()
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, replay = pool.map(run, ("demo", "demo"))
    assert first == replay
    assert first["document_structure"]["content_sha256"] == sha256(raw).hexdigest()
    assert first["article_version_id"] == article["version_id"]
    assert first["root_family_id"] == article["root_family_id"]
    assert first["ax_audit"] == {"flag": None, "status": "NOT_APPLICABLE"}
    (mask,) = first["frozen_blocks"]
    assert raw[mask["byte_start"] : mask["byte_end"]].decode() == LOCK
    values = first["feature_values"]
    assert all(row["status"] != "ERROR" for row in values.values()), values
    assert len(values) == len(first["availability_mask"]) == 20
    assert values["F_ART_08"]["value"] == 1
    assert values["F_ART_10"]["value"] == 1
    assert values["F_ART_11"]["value"] == 2 / 4
    assert values["F_ART_12"]["value"] == 1
    assert values["F_ART_16"]["value"] == pytest.approx(1 / 3)
    assert first["evidence_references"][0]["claim_id"] == approved["claim_id"]
    assert values["F_QRY_02"]["status"] == "MODEL_UNAVAILABLE"

    with knowledge() as service:
        diagnosis = service.db.execute(
            text("""
            SELECT diagnosis_status,snapshot_jsonb,decided_at FROM geo_core.article_diagnoses
            WHERE diagnosis_id=:id
        """),
            {"id": first["diagnosis_id"]},
        ).one()
        assert diagnosis.diagnosis_status == "completed"
        assert diagnosis.snapshot_jsonb == first | {
            "request": DiagnosisRequest.model_validate(payload).model_dump(mode="json")
        }
        assert diagnosis.decided_at.utcoffset() is not None
        rows = service.db.execute(
            text("""
            SELECT feature_id,availability,numeric_value FROM geo_core.feature_values
            WHERE diagnosis_id=:id
        """),
            {"id": first["diagnosis_id"]},
        ).all()
        assert len(rows) == 20
        assert {row.feature_id: row.availability for row in rows} == {
            key: value["status"] for key, value in values.items()
        }
    with knowledge(tenant=1) as service:
        assert (
            service.db.scalar(text("SELECT count(*) FROM geo_core.article_diagnoses"))
            == 0
        )
        assert (
            service.db.scalar(text("SELECT count(*) FROM geo_core.feature_values")) == 0
        )
    denied = wp04.client.post(
        path, json=payload, headers=wp04.headers("deny", tenant=1)
    )
    assert denied.status_code in (403, 404)
    assert denied.json()["code"].startswith("ERR_")
    assert (
        wp04.client.post(
            path, json=payload, headers={"Idempotency-Key": "anonymous"}
        ).status_code
        == 403
    )

    if output := os.getenv("GEO_WP08_DEMO_DIR"):
        reports = [first, *(run(f"sampling-{i}") for i in range(4))]
        for report in reports[1:]:
            for feature, row in report["feature_values"].items():
                assert {k: v for k, v in row.items() if k != "elapsed_ms"} == {
                    k: v for k, v in values[feature].items() if k != "elapsed_ms"
                }
        folder = Path(output)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "教育机构诊断原文_Mock.md").write_bytes(raw)
        (folder / "诊断响应_Mock.json").write_text(
            json.dumps(first, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (folder / "诊断耗时_Mock.json").write_text(
            json.dumps([item["diagnostics"]["elapsed_ms"] for item in reports]) + "\n",
            encoding="utf-8",
        )


def test_point_in_time_corrections_and_revocation(wp04, knowledge, reviews):
    project = wp04.project()
    revised = "星河学院课程包含140课时。"
    article = _import(wp04, project, "article", STATEMENT)
    ledger = STATEMENT + revised + FEE
    material = _import(wp04, project, "ledger", ledger, "text")
    mid = _reviewed_material(wp04, reviews, project, material)
    first = _confirm(
        wp04,
        reviews,
        _draft(wp04, reviews, project, mid, ledger, STATEMENT, "课时", 120),
    )
    unapproved = _draft(wp04, reviews, project, mid, ledger, FEE, "价格", 3000)
    request = DiagnosisRequest.model_validate(_request(project, article))
    article_id = UUID(article["source_article_id"])
    path = f"/articles/{article_id}/diagnose"
    posted = wp04.client.post(
        path, json=_request(project, article), headers=wp04.headers("original")
    )
    assert posted.status_code == 200, posted.json()
    with knowledge() as service:
        cutoff = decision_now(service.db)
        assert {
            str(row["claim_id"])
            for row in facts_at(service.db, request.project_id, cutoff)
        } == {first["claim_id"]}
        original = diagnose(
            service.db, service.store, article_id, request, decided_at=cutoff
        )
        assert original["feature_values"]["F_ART_16"]["value"] == 1
        assert {ref["claim_id"] for ref in original["evidence_references"]} == {
            first["claim_id"]
        }

    _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            mid,
            ledger,
            revised,
            "课时",
            140,
            fact_series_id=first["fact_series_id"],
            corrects_claim_id=first["claim_id"],
        ),
    )
    _confirm(wp04, reviews, unapproved)
    later = _import(
        wp04,
        project,
        "later",
        revised,
        article_id=article["source_article_id"],
        parent_version_id=article["version_id"],
    )
    assert later["source_article_id"] == article["source_article_id"]
    assert later["version_id"] != article["version_id"]
    with knowledge() as service:
        replay = diagnose(
            service.db, service.store, article_id, request, decided_at=cutoff
        )
        assert replay["evidence_references"] == original["evidence_references"]
        assert {
            k: (v["value"], v["status"]) for k, v in replay["feature_values"].items()
        } == {
            k: (v["value"], v["status"]) for k, v in original["feature_values"].items()
        }
        with pytest.raises(ContentError) as exc:
            diagnose(
                service.db,
                service.store,
                UUID(later["source_article_id"]),
                DiagnosisRequest.model_validate(_request(project, later)),
                decided_at=cutoff,
            )
        assert exc.value.code == "ERR_PIT_VIOLATION"
    caller_cutoff = wp04.client.post(
        path,
        json=_request(project, article) | {"decided_at": cutoff.isoformat()},
        headers=wp04.headers("as-of"),
    )
    assert caller_cutoff.status_code == 403
    revoked = wp04.client.post(
        f"/materials/{mid}/revoke",
        json={"reason": "虚构授权撤销"},
        headers=reviews("revoke"),
    )
    assert revoked.status_code == 200, revoked.json()
    replay = wp04.client.post(
        path, json=_request(project, article), headers=wp04.headers("original")
    )
    assert replay.status_code == 409
    assert replay.json()["code"] == "ERR_GATE_BLOCKED"
    with knowledge() as service:
        withdrawn = diagnose(
            service.db, service.store, article_id, request, decided_at=cutoff
        )
        assert withdrawn["evidence_references"] == []


def test_diagnosis_rejects_cross_project_and_keeps_processing_failure(wp04, knowledge):
    project = wp04.project()
    article = _import(wp04, project, "article", DEMO)
    other = wp04.client.post(
        "/projects", json={"name": "other"}, headers=wp04.headers("other-project")
    )
    assert other.status_code == 201
    path = f"/articles/{article['source_article_id']}/diagnose"
    denied = wp04.client.post(
        path,
        json=_request(other.json(), article),
        headers=wp04.headers("wrong-project"),
    )
    assert denied.status_code == 403
    payload = _request(project, article) | {
        "diagnosis_config": {
            "freezes": [
                {
                    "block_index": 0,
                    "original_sha256": "0" * 64,
                    "reason": "hash mismatch",
                }
            ]
        }
    }
    failed = wp04.client.post(path, json=payload, headers=wp04.headers("bad-lock"))
    assert failed.status_code == 422 and failed.json()["code"] == "ERR_SCHEMA_INVALID"
    again = wp04.client.post(path, json=payload, headers=wp04.headers("bad-lock"))
    assert again.json() == failed.json()
    with knowledge() as service:
        assert (
            service.db.scalar(
                text("SELECT diagnosis_status FROM geo_core.article_diagnoses")
            )
            == "failed"
        )
        assert (
            service.db.scalar(text("SELECT count(*) FROM geo_core.feature_values")) == 0
        )


def test_wp08_migration_registry_round_trip(db):
    config = Config("alembic.ini")
    command.upgrade(config, "0010_wp08_diagnosis")
    command.downgrade(config, "0009_wp07_llm")
    command.upgrade(config, "0010_wp08_diagnosis")
    with db.connect() as connection:
        rows = connection.execute(
            text("""
            SELECT feature_id,feature_group,direction_sign,manifest_sha256 FROM geo_core.feature_registry
        """)
        ).all()
        expected = manifest()
        assert set(rows) == {
            (
                row["feature_id"],
                row["feature_group"],
                row["direction"],
                expected["content_sha256"],
            )
            for row in expected["features"]
        }


def test_wp09_fact_gate_rechecks_revocation_at_historical_cutoff(
    wp04, knowledge, reviews
):
    from datetime import UTC, datetime

    from geo.application.strategy_candidates import (
        CandidateContext,
        FactGrant,
        evaluate_catalog,
    )
    from geo.strategies.predicates import Signal

    project = wp04.project()
    pid = UUID(project["project_id"])
    article = _import(wp04, project, "wp09-source", FEE, "text")
    reference = _import(wp04, project, "wp09-ledger", STATEMENT, "text")
    mid = _reviewed_material(wp04, reviews, project, reference)
    confirmed = _confirm(
        wp04,
        reviews,
        _draft(wp04, reviews, project, mid, STATEMENT, STATEMENT, "课时", 120),
    )
    trusted = {"ctx.unique_fact_gap": Signal(True)}
    with knowledge() as service:
        cutoff = decision_now(service.db)
        grant = FactGrant(
            wp04.tenants[0],
            pid,
            "tier_AB_unique_fact",
            UUID(confirmed["claim_id"]),
            "B",
            cutoff,
            datetime(2020, 1, 1, tzinfo=UTC),
            approved=True,
        )
        context = CandidateContext(
            wp04.tenants[0],
            pid,
            UUID(article["version_id"]),
            "deepseek",
            None,
            cutoff,
            research=True,
            edits_safe=True,
            facts=(grant,),
        )
        good = evaluate_catalog(service.db, context, (), trusted, ("STR_CORE_0013",))[0]
        assert good["offline_candidate"] and good["missing_fact_types"] == []

    revoked = wp04.client.post(
        f"/materials/{mid}/revoke",
        json={"reason": "虚构撤权"},
        headers=reviews("wp09-revoke"),
    )
    assert revoked.status_code == 200, revoked.json()
    with knowledge() as service:
        decision = evaluate_catalog(
            service.db, context, (), trusted, ("STR_CORE_0013",)
        )[0]
        assert not decision["offline_candidate"]
        assert decision["missing_fact_types"] == ["tier_AB_unique_fact"]
        assert decision["action_hint"] == "REQUEST_MISSING_FACTS"
