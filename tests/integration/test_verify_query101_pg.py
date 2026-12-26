"""Bind literal query echoes to the saved article revision and approved passages."""

from datetime import UTC, datetime, timedelta

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.build_verify import verify
from geo.studio.api import studio
from geo.studio.flow import audit_candidate
from geo.verification.independent_shadow import Evidence

SOURCE = "青湾服务站接受到场预约。"
QUERY = "青湾服务站在哪里登记？"
ANSWER = "青湾服务站在一层窗口办理登记。"
ECHO = SOURCE + "\n\n" + QUERY
QA = SOURCE + "\n\n问：" + QUERY + "\n答：" + ANSWER
ECHO_CODE = "UNBOUND_QUERY_ECHO"


def codes(result):
    return {item["code"] for item in result["findings"]}


def test_independent_verifier_requires_scoped_grounding():
    now = datetime(2026, 12, 26, tzinfo=UTC)
    active = Evidence(ANSWER.encode(), "ACTIVE", True, now - timedelta(days=1))
    invalid = (
        Evidence(ANSWER.encode(), "UNAPPROVED", False, now),
        Evidence(ANSWER.encode(), "EXPIRED", True, now - timedelta(days=1), now),
        Evidence(ANSWER.encode(), "FUTURE", True, now + timedelta(days=1)),
    )
    opts = {"queries": [QUERY], "as_of": now}
    assert verify(SOURCE, ECHO)["status"] == "PASS"
    scoped = verify(SOURCE, ECHO, **opts)
    assert (scoped["status"], codes(scoped)) == ("REVIEW_REQUIRED", {ECHO_CODE})
    assert not scoped["publication_eligible"]
    assert ECHO_CODE not in codes(verify(ECHO, ECHO, **opts))
    assert ECHO_CODE in codes(verify(ECHO, ECHO + "\n\n" + QUERY, **opts))
    heading = SOURCE + "\n\n## 问:" + QUERY.replace("？", "?")
    assert ECHO_CODE in codes(verify(SOURCE, heading, **opts))
    assert verify(SOURCE, QA, authorized=[active], **opts)["status"] == "PASS"
    appointment = "青湾服务站如何预约？"
    assert (
        verify(
            SOURCE,
            "问：" + appointment + "\n答：" + SOURCE,
            queries=[appointment],
            as_of=now,
        )["status"]
        == "PASS"
    )
    for record in invalid:
        assert ECHO_CODE in codes(verify(SOURCE, QA, authorized=[record], **opts))
    unrelated = SOURCE + "\n\n其他服务有哪些？"
    assert ECHO_CODE not in codes(verify(SOURCE, unrelated, **opts))
    wrong_patch = verify(SOURCE, ECHO, patches=[], **opts)
    assert wrong_patch["status"] == "BLOCKED"
    assert "PATCH_REPLAY_MISMATCH" in codes(wrong_patch)


def test_workbench_audit_uses_verifier_during_candidate_selection():
    state = {"text": SOURCE, "frozen": []}
    pick = {
        "operation": "OP_01B",
        "output": {
            "text": ECHO,
            "details": {"edits": [(len(SOURCE), len(SOURCE), ECHO[len(SOURCE) :])]},
        },
    }
    verdict, _, issues, _ = audit_candidate(
        state, SOURCE, {"queries": [QUERY]}, [], pick
    )
    assert verdict == "REVIEW_REQUIRED"
    assert sum(item["code"] == ECHO_CODE for item in issues) == 1


def test_studio_verify_uses_the_selected_saved_revision(db):
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, body, expect=200):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == expect, (path, response.text[:200])
            return response.json()

        space, name = "echo101", "服务指南"
        post("projects", {"name": space})
        article = {
            "space": space,
            "kind": "article",
            "name": name,
            "body": {"text": SOURCE, "format": "markdown", "frozen": [], "name": name},
        }
        assert post("save", article | {"body": article["body"] | {"query": QUERY}}) == 1
        assert (
            post(
                "save",
                article
                | {
                    "base": 1,
                    "body": article["body"] | {"queries": ["何时开放？", QUERY]},
                },
            )
            == 2
        )
        payload = {"space": space, "name": name, "text": SOURCE, "candidate": ECHO}
        assert post("verify", payload)["status"] == "PASS"
        for revision in (1, 2):
            result = post("verify", payload | {"revision": revision, "queries": []})
            assert result["status"] == "REVIEW_REQUIRED"
            assert codes(result) == {ECHO_CODE}
        post("verify", payload | {"revision": 3}, 409)
