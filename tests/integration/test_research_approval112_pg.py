"""Check that authorization at signature resolution is also valid at write time."""

import pytest
from alembic import command
from alembic.config import Config

from geo.build_learning import synthetic
from geo.build_learning.research import ResearchRegistry, train
from geo.build_learning.warehouse import Repository, checksum
from geo.studio.store import Store


@pytest.mark.parametrize("during_approval", ("revocation", "another_selection"))
def test_changes_during_signature_resolution_fence_selection(db, during_approval):
    command.upgrade(Config("alembic.ini"), "head")
    source = synthetic()
    store, other = Store(db), Store(db)
    repo = Repository(store, "synthetic")
    assert repo.save(source) == 1
    registry = ResearchRegistry(repo)

    def prepare(algorithm):
        run = train(source, "SYNTHETIC", algorithm)
        assert registry.record(run) == 1
        identifier = run["run_id"]
        assert registry.request(identifier, "requester") == 1
        request = store.read("synthetic", "research_request", identifier)[0]["body"]
        return run, request

    first, first_request = prepare("LINEAR")
    second, second_request = prepare("GBDT")

    def signature(role, request, revision):
        return {
            "role": role,
            "actor": "local-" + role,
            "decision": "approve",
            "digest": checksum([request, revision, False]),
        }

    signatures = ["research", "compliance"]
    assert (
        registry.select(
            first["run_id"], signatures, lambda role: signature(role, first_request, 0)
        )
        == 1
    )

    other_registry = ResearchRegistry(Repository(other, "synthetic"))

    def resolve(role):
        if role == "compliance":
            if during_approval == "revocation":
                other_registry.repo.revoke(
                    second["source_ids"][0], "synthetic withdrawal"
                )
            else:
                assert (
                    other_registry.select(
                        first["run_id"],
                        signatures,
                        lambda name: signature(name, first_request, 1),
                    )
                    == 2
                )
        return signature(role, second_request, 1)

    message = (
        "Stale or revoked model"
        if during_approval == "revocation"
        else "Selection changed during approval"
    )
    with pytest.raises(ValueError, match=message):
        registry.select(second["run_id"], signatures, resolve)
    history = store.read("synthetic", "research_selection", "active", True)
    assert [r["revision"] for r in history] == (
        [1] if during_approval == "revocation" else [2, 1]
    )
    assert all(
        row["body"]["run_id"] == first["run_id"] and not row["body"]["production"]
        for row in history
    )
    if during_approval == "revocation":
        with pytest.raises(ValueError, match="Stale or revoked model"):
            registry.request(first["run_id"], "late-request")
