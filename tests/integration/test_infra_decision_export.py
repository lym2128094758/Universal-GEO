from datetime import UTC, datetime, timedelta
from uuid import UUID

from test_r4a_semantic import decide, prepare
from test_wp11_plans import actor, build, review

_ = actor


def test_learning_export_cutoff_idempotency_and_revocation(wp04, actor):
    source, state, headers, payload = prepare(wp04, actor)
    report = decide(
        wp04,
        headers,
        payload | {"semantic_legacy_replay": False},
        "infra-export",
        "仓储调度",
    )
    url = f"/optimization-runs/{report['decision_id']}/learning-record"

    def fetch(cutoff, identity):
        return wp04.client.get(
            url,
            params={"project_id": payload["project_id"], "cutoff": cutoff.isoformat()},
            headers=identity,
        )

    cutoff = datetime.now(UTC)
    assert fetch(cutoff, headers("not-admin")).status_code == 403
    state.geo_learning_export_projects = {
        (wp04.tenants[0], UUID(payload["project_id"]))
    }
    first = fetch(cutoff, headers("export"))
    assert first.status_code == 200, first.text
    data = first.json()
    assert first.headers["cache-control"] == "no-store"
    assert source not in first.text and "仓储调度" not in first.text
    assert len(data["candidates"]) == 18
    assert data["exploration_prob"] is None and data["replay_matches"]
    assert data["plans"] == data["reviews"] == []
    plan = build(wp04, report).json()
    assert review(wp04, report, plan, headers("export-approve", 1)).status_code == 200
    assert fetch(cutoff, headers("export-again")).content == first.content
    later = fetch(datetime.now(UTC), headers("later")).json()
    assert len(later["plans"]) == len(later["reviews"]) == 1 and "actor_id" not in str(
        later
    )
    assert fetch(cutoff - timedelta(days=1), headers("early")).status_code == 409
    assert fetch(cutoff, wp04.headers(tenant=1)).status_code == 403
    state.geo_learning_export_projects.clear()
    assert fetch(cutoff, headers("revoked")).status_code == 403
