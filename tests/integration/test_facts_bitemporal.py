from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import UUID

import pytest

from geo.application.content_errors import ContentError
from geo.application.embedding import MockEmbedding
from geo.application.hybrid_retrieval import retrieve


class OtherModelFixture(MockEmbedding):
    model_name = "fixture-1024-other-model"


class SimulatedRealSpaceFixture(MockEmbedding):
    is_mock = False


def test_fixture_demo_review_temporal_correction_and_revoke(
    wp04, knowledge, reviews, capsys
) -> None:
    project = wp04.project()
    pid = UUID(project["project_id"])
    body = "考研课程 GE-2026 共120课时。2025年售价3000元。2026年售价3500元。复核后2025年实际售价3200元。"
    article = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, content=body),
        headers=wp04.headers("price"),
    ).json()["article"]
    payload = {
        "project_id": str(pid),
        "article_version_id": article["version_id"],
        "zone_type": "fact",
        "corpus_zone": "fact",
        "source_tier": "B",
        "origin_ref": "fixture:price",
        "tier_basis": "虚构课程台账",
        "allow_production_use": True,
    }
    material = wp04.client.post(
        "/materials", json=payload, headers=reviews("price-mat")
    )
    assert material.status_code == 201, material.json()
    identifier = material.json()["material_id"]
    with knowledge() as service:
        base = service.create_knowledge_base(pid, "price")["knowledge_base_id"]
        assert (
            service.ingest_document(pid, base, version_id=UUID(article["version_id"]))[
                "status"
            ]
            == "succeeded"
        )

    def candidate(amount, start, end, evidence, **correction):
        return {
            "project_id": str(pid),
            "material_id": identifier,
            "subject": "虚构考研机构",
            "attribute": "课程价格",
            "value": amount,
            "unit": "元",
            "valid_from": start,
            "valid_to": end,
            "evidence_start": body.index(evidence),
            "evidence_text": evidence,
            **correction,
        }

    def query(valid_at, system_at=None):
        params = {"project_id": str(pid), "valid_at": valid_at}
        if system_at:
            params["system_at"] = system_at
        response = wp04.client.get("/facts", params=params, headers=wp04.headers())
        assert response.status_code == 200, response.json()
        return response.json()

    def confirm(fact, key):
        return wp04.client.post(
            f"/facts/{fact['fact_id']}/confirm", headers=reviews(key)
        )

    start, boundary = "2025-01-01T00:00:00Z", "2026-01-01T00:00:00Z"
    d25, d26 = "2025-07-01T00:00:00Z", "2026-03-01T00:00:00Z"
    original = candidate(3000, start, boundary, "2025年售价3000元。")
    rejected = wp04.client.post(
        "/facts",
        json=original | {"evidence_text": "伪造证据"},
        headers=reviews("bad-span"),
    )
    assert rejected.status_code == 422
    submission = wp04.client.post(
        "/facts", json=original, headers=reviews("draft")
    ).json()
    assert submission["status"] == "PENDING_REVIEW" and query(d25) == []
    confirmed = confirm(submission, "confirm")
    assert confirmed.status_code == 200, confirmed.json()
    first = confirmed.json()
    known_before = datetime.now(UTC).isoformat()
    assert query(d25, known_before)[0]["numeric_payload"]["value"] == 3000

    current = candidate(3500, boundary, None, "2026年售价3500元。")
    quick = current | {
        "target_article_version_id": article["version_id"],
        "missing_fact_field": "课程价格",
    }
    draft = wp04.client.post(
        "/facts/quick-add", json=quick, headers=reviews("quick")
    ).json()
    assert draft["status"] == "PENDING_REVIEW"
    assert (
        draft
        == wp04.client.post(
            "/facts/quick-add", json=quick, headers=reviews("quick")
        ).json()
    )
    assert confirm(draft, "confirm-quick").status_code == 200

    overlap = wp04.client.post(
        "/facts", json=original, headers=reviews("overlap")
    ).json()
    assert confirm(overlap, "confirm-overlap").status_code == 422
    correction = candidate(
        3200,
        start,
        boundary,
        "复核后2025年实际售价3200元。",
        fact_series_id=first["fact_series_id"],
        corrects_claim_id=first["claim_id"],
    )
    draft = wp04.client.post(
        "/facts", json=correction, headers=reviews("correct")
    ).json()
    concurrent = wp04.client.post(
        "/facts", json=correction, headers=reviews("correct-race")
    ).json()
    with ThreadPoolExecutor(2) as pool:
        one = pool.submit(confirm, draft, "confirm-correct")
        two = pool.submit(confirm, concurrent, "confirm-race")
    assert sorted([one.result().status_code, two.result().status_code]) == [200, 409]
    history = [query(d25, known_before)[0], query(d25)[0], query(d26)[0]]
    assert [row["numeric_payload"]["value"] for row in history] == [3000, 3200, 3500]
    assert history[1]["evidence_text"] == correction["evidence_text"]
    assert history[1]["raw_object_uri"].startswith("geo-local://")

    with wp04.db.begin() as db:
        # Seed a synthetic system timeline after verifying the real transaction ordering.
        for row, interval in zip(
            history,
            (
                "[2025-01-15T00:00:00Z,2026-03-15T00:00:00Z)",
                "[2026-03-15T00:00:00Z,)",
                "[2026-01-01T00:00:00Z,)",
            ),
            strict=True,
        ):
            db.exec_driver_sql(
                "UPDATE geo_core.factual_claims SET sys_period=%s::tstzrange WHERE claim_id=%s",
                (interval, UUID(row["claim_id"])),
            )
    assert query(d25, "2025-07-01T00:00:00Z")[0]["numeric_payload"]["value"] == 3000
    assert query(d25, "2026-03-16T00:00:00Z")[0]["numeric_payload"]["value"] == 3200
    for provider in (OtherModelFixture(), SimulatedRealSpaceFixture()):
        with knowledge(provider=provider) as service:
            assert (
                retrieve(
                    service, pid, base, "GE-2026", mode="vector_only", evaluation=True
                )["vector"]
                == []
            )

    with knowledge() as service:
        before = {}
        for mode in ("keyword_only", "vector_only", "hybrid"):
            result = retrieve(
                service, pid, base, "GE-2026 120课时", mode=mode, evaluation=True
            )
            assert len(result["results"]) == 1 and result["results"][0]["fact_ids"]
            before[mode] = len(result["results"])
        with pytest.raises(ContentError):
            retrieve(service, pid, base, "GE-2026", mode="hybrid")

    path = f"/materials/{identifier}/revoke"
    rev = wp04.client.post(
        path, json={"reason": "虚构授权撤销"}, headers=reviews("revoke")
    )
    assert rev.status_code == 200 and rev.json()["revoked_by"] == "fixture-reviewer"
    repeat = wp04.client.post(
        path, json={"reason": "再试"}, headers=reviews("revoke-again")
    )
    assert repeat.json()["consent_revoked_at"] == rev.json()["consent_revoked_at"]
    assert (
        wp04.client.get(
            f"/article-versions/{article['version_id']}", headers=wp04.headers()
        ).status_code
        == 403
    )
    reimport = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, content=body),
        headers=wp04.headers("again"),
    )
    assert reimport.status_code == 403
    replay = wp04.client.post(
        "/articles/import",
        json=wp04.import_data(project, content=body),
        headers=wp04.headers("price"),
    )
    assert replay.status_code == 403
    assert query(d26) == [] and query(d25, known_before) == []
    with knowledge() as service:
        after = {
            mode: len(
                retrieve(service, pid, base, "GE-2026", mode=mode, evaluation=True)[
                    "results"
                ]
            )
            for mode in before
        }
        assert not any(after.values())
        assert service.search_chunks(pid, base, query="考研") == []
        assert service.list_documents(pid, base) == []
    with capsys.disabled():
        print(
            "MOCK DEMO | FACT/B approved | pending hidden | history: 3000 / 3200 / 3500 | "
            f"evidence: {history[1]['evidence_text']} | before: {before} | after: {after}"
        )
