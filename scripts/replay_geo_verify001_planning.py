"""Reproduce two-round independent verification through the shadow planner."""

import argparse
import json
from dataclasses import replace
from pathlib import Path

from study_geo_plan001 import OBJECTIVE, scenario

from geo.decision.checkpoints import Authority, select_checkpoint
from geo.decision.shadow_models import Action, Edit, Kind, Verification
from geo.decision.shadow_planner import Method, run
from geo.decision.shadow_semantic_gate import require_independent
from geo.verification.independent_shadow import VERSION, Evidence


def replay(revoke):
    root, ports = scenario("original_sufficient", "青石站提供2次线下导览。")
    addition = "青石站提供预约确认。"
    original = root.content.encode()
    authorizations = (Evidence(addition.encode(), "synthetic:1", True, root.as_of),)

    def evidence(state):
        if revoke and state.applied:
            return (replace(authorizations[0], approved=False),)
        return authorizations

    def offers(state, _ir):
        if not state.applied:
            at, before, after = len(original), "", "\n" + addition
        elif revoke:
            at, before, after = len(state.content.encode()), "", "\n"
        else:
            at, before, after = 0, "青石站提供2次", "青石站提供8次"
        return (
            Action(
                id=f"round-{len(state.applied) + 1}",
                strategy="synthetic",
                strategy_version="1",
                operation="OP_02B",
                kind=Kind.SIMULATED,
                purpose="verification rehearsal",
                expected_digest=state.content_digest,
                edits=(Edit(at=at, before=before, after=after),),
                prior_gain=1,
            ),
        )

    def formal(*_):
        return Verification(status="PASS", mode="SIMULATED")

    def analyze(state, _ir):
        return state.assessment.model_copy(
            update={"proxy": (("answer_support", float(len(state.applied) + 1)),)}
        )

    new_ports = replace(
        ports,
        offers=offers,
        analyze=analyze,
        verify=require_independent(formal, original=original, evidence=evidence),
    )
    result = run(root, new_ports, OBJECTIVE, Method.BEAM, simulate=True)
    assert result.action_path == ("round-1",)
    assert any(x.status == "VERIFICATION_BLOCKED" for x in result.attempts)
    current = Authority(
        root.tenant_id,
        root.project_id,
        root.as_of,
        original,
        True,
        root.remaining,
        frozenset({("synthetic", "1")}),
        root.model_version,
        VERSION,
        tuple(replace(item, approved=False) for item in authorizations)
        if revoke
        else authorizations,
    )
    selected = select_checkpoint(
        result,
        current,
        read_retained=lambda state: state.content.encode(),
    )
    assert selected.state is not None
    assert selected.state.applied == (() if revoke else ("round-1",))
    return result.model_dump(mode="json") | {
        "currently_eligible": selected.state.fingerprint,
        "checkpoint_revalidation": selected.checks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(
        json.dumps(
            {"numeric_change": replay(False), "revoked_evidence": replay(True)},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
