import pytest

from scripts.autonomous_cross_corpus190 import (
    assigned_protocols,
    reconcile_generation_cache,
)
from scripts.run_competition139 import grade


def test_cached_result_cannot_cross_query_or_context_assignment():
    entry = {
        "family": "local-station",
        "sector": "travel",
        "original": "车站仅在工作日开放。",
        "query": "车站何时开放？",
        "answer_literal": "车站仅在工作日开放",
        "peers": ["周末列车安排。"] * 5,
    }
    assignments = assigned_protocols([entry])
    key = "local-station/FIXED"
    _, protocol, context, _, anchor, digest = assignments[key]
    response = {"text": '{"answer":"车站仅在工作日开放","citations":[]}'}
    receipt = {
        "family": entry["family"],
        "sector": entry["sector"],
        "protocol": protocol,
        "context": context,
        "assignment_sha256": digest,
        "raw_model": response,
        "grade": grade(response, context, [anchor]),
        "backend": {"version": "local-model-1"},
    }
    assert reconcile_generation_cache(assignments, {key: receipt}) == {"local-model-1"}
    changed = assigned_protocols([entry | {"query": "车站几点关闭？"}])
    with pytest.raises(ValueError, match="frozen assignment"):
        reconcile_generation_cache(changed, {key: receipt})
    broken = receipt | {"context": list(reversed(context))}
    with pytest.raises(ValueError, match="frozen assignment"):
        reconcile_generation_cache(assignments, {key: broken})
