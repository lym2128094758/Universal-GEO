"""Small graph enumeration and hard planning boundaries."""

import sys
from itertools import permutations
from pathlib import Path

import pytest

from geo.decision.shadow_models import (
    ArticleState,
    Edit,
    Evidence,
    Feature,
    Region,
    Verification,
)
from geo.decision.shadow_planner import (
    Limits,
    Method,
    Ports,
    parse_state,
    run,
    transition,
)

sys.path.insert(0, str(Path("scripts").resolve()))
from study_geo_plan001 import OBJECTIVE, SCENARIOS, scenario

SOURCE = "# 虚构帮助文档\n\n咨询须按各窗口排班进行。"


@pytest.mark.parametrize("name", SCENARIOS)
def test_exhaustive_and_beam_match_an_independent_small_permutation_oracle(name):
    root, ports = scenario(name, SOURCE)
    oracle = [root]
    # Independent path enumeration. No call to the planner to form or prune a frontier.
    for size in range(1, 4):
        for order in permutations([r.id for r in SCENARIOS[name]], size):
            current = root
            for action_id in order:
                action = next(
                    (
                        a
                        for a in ports.offers(
                            current, parse_state(current, current.content)
                        )
                        if a.id == action_id
                    ),
                    None,
                )
                if action is None:
                    break
                child, _ = transition(current, action, ports, simulate=True)
                if child is None:
                    break
                current = child
            else:
                oracle.append(current)
    best = min(
        oracle, key=lambda s: (-OBJECTIVE.score(root, s), len(s.applied), s.applied)
    )
    expected = OBJECTIVE.score(root, best)
    for method in (Method.EXHAUSTIVE, Method.BEAM):
        result = run(
            root, ports, OBJECTIVE, method, limits=Limits(depth=3), simulate=True
        )
        assert result.research_reward == expected
        assert result.action_path == best.applied
        assert (
            run(root, ports, OBJECTIVE, method, limits=Limits(depth=3), simulate=True)
            == result
        )
        assert all(not f.executed and not f.verified for f in result.feedback)


@pytest.mark.parametrize(
    ("scenario_name", "expected"),
    [
        ("loop", "STATE_REPEATED"),
        ("new_semantic_risk", "VERIFICATION_BLOCKED"),
        ("missing_authorization", "EVIDENCE_MISSING_OR_REVOKED"),
        ("budget_insufficient", "BUDGET_EXHAUSTED"),
    ],
)
def test_stops_return_an_already_validated_state(scenario_name, expected):
    root, ports = scenario(scenario_name, SOURCE)
    result = run(root, ports, OBJECTIVE, Method.BEAM, simulate=True)
    assert result.stop == expected
    assert bool(result.action_path) is (scenario_name == "loop")


def test_rolling_retries_at_same_state_when_a_selected_proposal_fails():
    root, ports = scenario("rolling_retry", SOURCE)
    result = run(root, ports, OBJECTIVE, Method.ROLLING_CP_SAT, simulate=True)
    assert result.action_path == ("alternative",)
    blocked = next(a for a in result.attempts if a.status == "VERIFICATION_BLOCKED")
    accepted = next(a for a in result.attempts if a.status == "ACCEPTED")
    assert blocked.state == accepted.state == result.initial
    assert all(s == "OPTIMAL" for s in result.solver_statuses)


def test_evaluation_bound_and_marginal_gain_are_enforced():
    root, ports = scenario("multiple_independent", SOURCE)
    limited = run(
        root,
        ports,
        OBJECTIVE,
        Method.EXHAUSTIVE,
        limits=Limits(evaluations=1),
        simulate=True,
    )
    assert limited.evaluated == 1
    assert limited.stop == "EVALUATION_LIMIT"
    assert limited.proof == "NO_GLOBAL_OPTIMALITY_CLAIM"
    greedy = run(
        root,
        ports,
        OBJECTIVE,
        Method.GREEDY,
        limits=Limits(minimum_gain=10),
        simulate=True,
    )
    assert greedy.stop == "MARGINAL_GAIN" and greedy.best == greedy.initial


def test_frozen_bytes_stale_patches_future_features_and_mock_proofs_are_rejected():
    root, ports = scenario("single_edit", SOURCE)
    read = parse_state(root, root.content)
    action = next(ports.offers(root, read))
    locked = root.model_copy(
        update={
            "protected": (
                Region(start=action.edits[0].at, end=len(root.content.encode())),
            )
        }
    )
    assert transition(locked, action, ports, simulate=True)[1].status == "FROZEN_REGION"
    stale = action.model_copy(
        update={"edits": (Edit(at=0, before="not actual source", after="rewrite"),)}
    )
    assert (
        transition(root, stale, ports, simulate=True)[1].status
        == "STALE_OR_OVERLAPPING_PATCH"
    )
    assert (
        transition(root, action, ports, simulate=False)[1].status
        == "SIMULATION_DISABLED"
    )
    passed = Ports(
        ports.offers,
        ports.analyze,
        lambda *_: Verification(status="PASS", mode="SIMULATED"),
    )
    forged = action.model_copy(update={"kind": "VERIFIED_REPLAY"})
    assert (
        transition(root, forged, passed, simulate=True)[1].status
        == "VERIFICATION_BLOCKED"
    )
    future = Feature(
        name="rank",
        value=1,
        available=True,
        version="v1",
        observed_at=root.as_of.replace(year=root.as_of.year + 1),
    )
    with pytest.raises(ValueError, match="after the planning cutoff"):
        ArticleState.model_validate(
            root.model_dump()
            | {
                "assessment": root.assessment.model_dump()
                | {"feature_values": (future,)}
            }
        )
    with pytest.raises(ValueError, match="Extra inputs"):
        ArticleState.model_validate(root.model_dump() | {"gold_answer": "withheld"})


def test_runtime_state_provider_unlocks_only_after_reparse_and_does_not_override_authorization():
    root, built = scenario("ordered_prerequisite", SOURCE)

    def offers(state, ir):
        for action in built.offers(state, ir):
            if action.id == "consumer":
                action = action.model_copy(
                    update={
                        "requires_actions": (),
                        "requires_evidence": ("condition_index",),
                    }
                )
            yield action

    def analysis(state, ir):
        info = built.analyze(state, ir)
        if "条件索引" not in info.issues:
            evidence = Evidence(
                key="condition_index",
                origin="VERIFIED_EDIT",
                reference="simulated-ir-heading",
                observed_at=state.as_of,
                authorized=True,
            )
            info = info.model_copy(update={"evidence": (*info.evidence, evidence)})
        return info

    result = run(
        root,
        Ports(offers, analysis, built.verify),
        OBJECTIVE,
        Method.BEAM,
        simulate=True,
    )
    assert result.action_path == ("provider", "consumer")
    receipt = next(
        a for a in result.attempts if a.action == "consumer" and a.next_state
    )
    assert receipt.evidence_providers == (
        ("condition_index", "VERIFIED_EDIT", "simulated-ir-heading"),
    )
    blocked = run(
        root,
        Ports(offers, built.analyze, built.verify),
        OBJECTIVE,
        Method.BEAM,
        simulate=True,
    )
    assert blocked.action_path == ("provider",)
