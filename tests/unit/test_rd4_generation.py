import pytest

from geo.studio.rd4_generation import schema
from geo.studio.rd4_workbench import assemble, bind, eligible, experiment, strict

T = "远山项目仅在低功耗模式下支持连续使用12小时。\n\n远山项目由实验室记录结果。"
Q = ["远山项目支持连续使用多少小时？", "远山项目由谁记录结果？"]


def test_isolated_version_plan():
    job = eligible(T, Q)
    p = bind(job, '{"id":0,"goal":"明确适用条件"}')
    assert schema("plan")["additionalProperties"] is False
    with pytest.raises(ValueError):
        assemble(T + " ", job, p, "{}")
    with pytest.raises(ValueError):
        bind(job, '{"id":true,"goal":"a"}')
    with pytest.raises(ValueError):
        strict('{"id":0,"id":1}')
    before = job["choices"][0]["text"]
    assert (
        assemble(T, job, p, '{"text":"' + before + '！"}')["status"]
        == "NO_SUBSTANTIVE_CHANGE"
    )
    response = assemble(T, job, p, '{"text":"远山项目保证连续使用24小时。"}')
    assert response["status"] == "BLOCKED" and not response["authorized_for_save"]


def test_plan_first_and_retained():
    def call(k, p, n):
        return {
            "raw": '{"id":0,"goal":"指明主体"}'
            if k == "plan"
            else '{"text":"远山项目保证能够使用24小时。"}',
            "finish": "stop",
        }

    got = experiment(T, eligible(T, Q), call)
    assert got["drafts"]["ours"]["status"] == "BLOCKED"
    assert got["retained"] == T
    assert (
        experiment(T, eligible(T, Q, frozen=[(0, len(T))]), call)["status"] == "NO_SLOT"
    )
