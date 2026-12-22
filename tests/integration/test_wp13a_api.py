from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import text
from test_wp11_plans import actor, review
from test_wp12_generation import enabled, post, setup

_ = actor


def test_wp13a_retained_candidate_verification(wp04, actor):
    project, headers, report, plan = setup(wp04, actor)
    enabled(wp04, project)
    assert review(wp04, report, plan, headers("approve")).status_code == 200
    response = post(wp04, report, plan, headers("generate"))
    assert response.status_code == 200, response.json()
    version = response.json()["candidate_version_id"]
    url = f"/article-versions/{version}/verify"
    payload = {"project_id": project["project_id"]}
    with ThreadPoolExecutor(2) as pool:
        replies = list(
            pool.map(
                lambda _: wp04.client.post(
                    url, json=payload, headers=headers("verify")
                ),
                range(2),
            )
        )
    assert all(item.status_code == 200 for item in replies), [
        item.json() for item in replies
    ]
    first, second = [item.json() for item in replies]
    assert first == second
    assert first["deterministic_status"] == "PASS"
    assert (
        first["rerank_delta"] is None
        and first["validators"]["nli"]["status"] == "NOT_RUN"
    )
    assert not first["overall_pass"] and not first["publication_eligible"]
    assert first["frozen_blocks_intact"]
    assert (
        wp04.client.post(
            url, json=payload, headers=wp04.headers("other-tenant", tenant=1)
        ).status_code
        == 403
    )
    production = wp04.client.post(
        url, json=payload | {"mode": "PRODUCTION"}, headers=headers("prod")
    )
    assert production.json()["deterministic_status"] == "VERIFIER_UNAVAILABLE"
    history = wp04.client.get(
        url.replace("/verify", "/verification-reports"),
        params=payload,
        headers=headers("history"),
    )
    assert history.status_code == 200 and len(history.json()) == 2
    with wp04.db.connect() as db:
        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.failure_cases WHERE failure_taxonomy='VERIFIER_UNAVAILABLE'"
                )
            )
            == 1
        )
