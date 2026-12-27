from datetime import UTC, datetime, timedelta

from geo.build_planning import plan
from geo.build_planning.semantic_dependencies import StateEvidence, prepare_shadow
from geo.build_planning.state import Problem, World


def test_true_source_state_does_not_require_edit_history_and_revoked_state_is_inert():
    now = datetime(2026, 12, 27, tzinfo=UTC)
    options = [
        {"id": "authorized-a", "gain": 3, "provides": ["extra"], "evidence": ["grant"]},
        {"id": "authorized-b", "gain": 1, "provides": ["extra"], "evidence": ["grant"]},
        {
            "id": "edit",
            "gain": 5,
            "requires": ["owner-known"],
            "any_of": [["extra", "condition"]],
            "invalidates": ["owner-known"],
        },
    ]
    evidence = [
        StateEvidence("owner-known", "source", now, "offset", True),
        StateEvidence(
            "condition",
            "source",
            now,
            "source-fact",
            True,
            now + timedelta(days=1),
            "grant",
        ),
    ]
    data = {
        "article": "source",
        "actions": options,
        "steps": 2,
        "budget": 2,
        "authorized": ["grant"],
    }
    prepared = prepare_shadow(data, evidence, article_revision="source", at=now)
    assert plan(prepared, "EXHAUSTIVE_SEARCH")["operations"] in (
        ["authorized-a", "edit"],
        ["edit", "authorized-a"],
    )
    world = World(Problem.model_validate(prepared))
    moved = world.replay(["edit"])
    assert "owner-known" not in moved.state.features
    revoked = prepare_shadow(
        data | {"authorized": []}, evidence, article_revision="source", at=now
    )
    assert plan(revoked, "EXHAUSTIVE_SEARCH")["operations"] == []
