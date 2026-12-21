from uuid import UUID

import pytest

from geo.application.content_errors import ContentError
from geo.application.hybrid_retrieval import retrieve


def test_material_classification_tiers_and_research_boundary(wp04, knowledge, reviews):
    project = wp04.project()
    pid = UUID(project["project_id"])
    with knowledge() as service:
        base_id = service.create_knowledge_base(pid, "zones")["knowledge_base_id"]
    for zone, corpus, tier in (
        ("fact", "fact", "B"),
        ("opinion", "case", "C"),
        ("marketing", "research", "D"),
    ):
        article = wp04.client.post(
            "/articles/import",
            json=wp04.import_data(project, content=f"考研 {zone}"),
            headers=wp04.headers(f"article-{zone}"),
        ).json()["article"]
        payload = {
            "project_id": str(pid),
            "article_version_id": article["version_id"],
            "zone_type": zone,
            "corpus_zone": corpus,
            "source_tier": tier,
            "origin_ref": "fixture:sample",
            "tier_basis": "人工审签夹具",
            "allow_production_use": True,
        }
        if zone == "fact":
            for changes in ({"source_tier": "D"}, {"zone_type": "unknown"}):
                rejected = wp04.client.post(
                    "/materials", json=payload | changes, headers=reviews("invalid")
                )
                assert (
                    rejected.status_code == 422
                    and rejected.json()["code"] == "ERR_SCHEMA_INVALID"
                )
            forbidden = wp04.client.post(
                "/materials", json=payload, headers=wp04.headers("unaudited")
            )
            assert forbidden.status_code == 403
        response = wp04.client.post(
            "/materials", json=payload, headers=reviews(f"material-{zone}")
        )
        assert response.status_code == 201, response.json()
        material = response.json()
        assert material["source_tier"] == tier and material["zone_type"] == zone
        assert (
            wp04.client.post(
                "/materials", json=payload, headers=reviews(f"material-{zone}")
            ).json()
            == material
        )
        if zone == "opinion":
            update = wp04.client.post(
                f"/materials/{material['material_id']}/grade",
                json={"source_tier": "B", "tier_basis": "二次审签夹具"},
                headers=reviews("grade"),
            )
            assert update.status_code == 200 and update.json()["source_tier"] == "B"
        with knowledge() as service:
            assert (
                service.ingest_document(
                    pid, base_id, version_id=UUID(article["version_id"])
                )["status"]
                == "succeeded"
            )
    with knowledge() as service:
        assert (
            len(retrieve(service, pid, base_id, "考研", corpus_zone="case")["results"])
            == 1
        )
        for mode in ("keyword_only", "vector_only", "hybrid"):
            assert (
                retrieve(service, pid, base_id, "营销", mode=mode, evaluation=True)[
                    "results"
                ]
                == []
            )
            with pytest.raises(ContentError):
                retrieve(
                    service,
                    pid,
                    base_id,
                    "考研",
                    corpus_zone="research",
                    mode=mode,
                    evaluation=True,
                )
        assert service.search_chunks(pid, base_id, keyword="marketing") == []
