"""Conflicting sample identity must taint related split boundaries deterministically."""

from itertools import permutations

from geo.build_learning import synthetic
from geo.build_learning.warehouse import build_snapshot, training_rows


def test_id_collision_rejects_both_related_boundary_groups_in_every_order():
    full = synthetic()
    a, sibling = training_rows(full, "SYNTHETIC")[:2]
    dev, other = training_rows(full, "SYNTHETIC", "dev")[:2]
    train_related = a | {
        "id": "train-related",
        "root_family_id": "external-family",
        "source_id": "independent-source",
    }
    duplicate = a.copy()
    events = [
        a,
        dev | {"id": a["id"], "root_family_id": a["root_family_id"]},
        sibling,
        other,
        duplicate,
        train_related,
    ]
    # One non-conflicting row cites the dev source from train, under a different family.
    cross_source = a | {
        "id": "cross-source",
        "root_family_id": "cross-family",
        "source_id": dev["source_id"],
        "source_version": dev["source_version"],
    }
    config = {k: full[k] for k in ("space", "train_until", "dev_until", "as_of")}

    results = [
        build_snapshot([*order, cross_source], **config)
        for order in permutations(events)
    ]
    assert all(result == results[0] for result in results)
    result = results[0]
    assert result["quality"]["rejected"] == {
        "DUPLICATE": 1,
        "ID_COLLISION": 2,
        "FAMILY_LEAKAGE": 1,
        "SOURCE_LEAKAGE": 2,
    }
    assert [row["id"] for row in result["rows"]] == ["train-related"]
