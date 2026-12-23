from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

import pytest

from geo.decision.checkpoints import Authority, select_checkpoint
from geo.decision.shadow_models import (
    ArticleState,
    Assessment,
    Budget,
    Feedback,
    Kind,
    Result,
)
from geo.verification.independent_shadow import VERSION, Evidence

NOW = datetime(2026, 1, 1, tzinfo=UTC)
ID = UUID(int=3)
SOURCE = "白砾馆开放咨询。".encode()
ADDED = "白砾馆提供预约导览。".encode()
EXTRA = "白砾馆提供查询窗口。".encode()


def fixture():
    root = ArticleState(
        tenant_id=ID,
        project_id=ID,
        original_version=ID,
        original_sha256=sha256(SOURCE).hexdigest(),
        content=SOURCE.decode(),
        query="提供哪些服务",
        intent="definition",
        platform="isolated",
        surface="web",
        article_type="markdown",
        industry="tourism",
        policy_version="test",
        as_of=NOW,
        remaining=Budget(edits=1000, added=1000, cost=0, steps=3),
        assessment=Assessment(),
    )
    states = [root]
    feedback = []
    for number, addition in enumerate((ADDED, EXTRA), 1):
        parent = states[-1]
        node = parent.model_copy(
            update={
                "parent": parent.fingerprint,
                "applied": (*parent.applied, str(number)),
                "content": parent.content + addition.decode(),
                "remaining": parent.remaining.model_copy(update={"steps": 3 - number}),
            }
        )
        states.append(node)
        feedback.append(
            Feedback(
                strategy=f"s{number}",
                strategy_version="1",
                operation="OP_02B",
                operation_version="1",
                reason="ACCEPTED",
                eligible=True,
                recalled=True,
                selected=True,
                executed=False,
                verified=False,
                state_before=parent.fingerprint,
                state_after=node.fingerprint,
                industry=root.industry,
                platform=root.platform,
                model_version=None,
                article_type=root.article_type,
                query_type=root.intent,
                valid_from=NOW,
                effect_scope="COMBINATION",
                provenance=Kind.SIMULATED,
            )
        )
    result = Result(
        algorithm="test",
        policy_version="test",
        stop="MAX_DEPTH",
        initial=root.fingerprint,
        best=states[-1].fingerprint,
        history=tuple(states),
        action_path=("1", "2"),
        attempts=(),
        feedback=tuple(feedback),
        evaluated=2,
        research_reward=1,
    )
    authority = Authority(
        ID,
        ID,
        NOW,
        SOURCE,
        True,
        root.remaining,
        frozenset({("s1", "1"), ("s2", "1")}),
        None,
        VERSION,
        (Evidence(ADDED, "a", True, NOW), Evidence(EXTRA, "b", True, NOW)),
    )
    return result, authority


def select(result, authority):
    return select_checkpoint(
        result, authority, read_retained=lambda state: state.content.encode()
    )


@pytest.mark.parametrize(
    "mode", ["revoked", "expired", "absent", "paused", "budget", "model", "verifier"]
)
def test_checkpoint_falls_back_past_consecutive_invalid_candidates(mode):
    result, authority = fixture()
    match mode:
        case "revoked":
            authority = replace(
                authority,
                facts=(replace(authority.facts[0], approved=False), authority.facts[1]),
            )
        case "expired":
            authority = replace(
                authority,
                at=NOW + timedelta(seconds=1),
                facts=(
                    replace(authority.facts[0], valid_until=NOW + timedelta(seconds=1)),
                    authority.facts[1],
                ),
            )
        case "absent":
            authority = replace(authority, facts=authority.facts[1:])
        case "paused":
            authority = replace(authority, active_strategies=frozenset({("s2", "1")}))
        case "budget":
            authority = replace(
                authority, budget=authority.budget.model_copy(update={"steps": 0})
            )
        case "model":
            authority = replace(authority, model_version="changed")
        case "verifier":
            authority = replace(authority, verifier_version="unavailable")
    out = select(result, authority)
    assert out.state == result.history[0]
    assert len(out.checks) == 3 and out.checks[-1][1] == "ORIGINAL_RETAINED"


def test_checkpoint_recovers_after_authorization_is_restored():
    result, authority = fixture()
    assert (
        select(result, replace(authority, facts=authority.facts[:1])).state
        == result.history[1]
    )
    assert select(result, authority).state == result.history[2]


def test_inaccessible_or_changed_original_returns_no_candidate():
    result, authority = fixture()
    assert select(result, replace(authority, original_access=False)).state is None
    assert select(result, replace(authority, project=UUID(int=5))).state is None
    assert select(result, replace(authority, original=b"altered")).state is None
