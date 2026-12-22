from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp10_decisions import snapshot, submit
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

_ = actor


def test_verification_after_source_revocation(wp04, actor, reviews):
    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    quote = "出处：星河学院课程服务说明。"
    material = _reviewed_material(
        wp04, reviews, project, _import(wp04, project, "source", quote, "text")
    )
    _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            quote,
            quote,
            "source_citation",
            "fixture-verified",
        ),
    )
    body = "星河学院提供课程服务，报名流程和答疑安排需要从现行课程目录中核对。\n\n" + (
        "教务流程以现有课程目录和对象的明确适用范围为基础。值班期间可核查报名记录。"
        * 12
    )
    decision = submit(
        wp04,
        "fixture",
        snapshot(wp04, project, "fixture", body)
        | {
            "budget": {"steps": 1},
            "simulation_context": {"has_price": True},
        },
    )
    plan = build(wp04, decision, "fixture").json()
    assert review(wp04, decision, plan, headers("approve")).status_code == 200
    generated = post(wp04, decision, plan, headers("generate"))
    assert generated.status_code == 200, generated.json()
    version = generated.json()["candidate_version_id"]
    url = f"/article-versions/{version}/verify"
    arguments = {"project_id": project["project_id"]}
    result = wp04.client.post(url, json=arguments, headers=headers("verify"))
    assert result.json()["deterministic_status"] == "PASS", result.json()

    revoked = wp04.client.post(
        f"/materials/{material}/revoke",
        json={"reason": "mock revocation"},
        headers=reviews("revoke"),
    )
    assert revoked.status_code == 200, revoked.json()
    blocked = wp04.client.post(url, json=arguments, headers=headers("after-revoke"))
    assert (
        blocked.status_code == 200
        and blocked.json()["deterministic_status"] == "BLOCKED"
    )
    assert blocked.json()["root_causes"][0]["root"] == "authorization_or_source"
    retry = wp04.client.post(url, json=arguments, headers=headers("verify"))
    assert retry.status_code == 409
