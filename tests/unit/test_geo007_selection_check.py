"""Independent hand-built examples. No selection implementation, private data or model."""

from copy import deepcopy

import pytest

from scripts import geo007_selection_check as audit


def candidate(i, kind, alias, **changes):
    result = dict(
        zip(
            audit.OFFERS,
            [
                "R001",
                str(i),
                "RESEARCH",
                kind,
                audit.ADAPTER[kind],
                alias,
                "1",
                "0",
                "1",
                "1",
                "12",
                "20",
                "1",
                "PENDING_REVIEW",
                "1",
                "1",
                "1",
                "1",
                "0",
            ],
            strict=True,
        )
    )
    result.update(changes)
    return result


def questions(i):
    return [
        dict(zip(audit.DETAIL, values, strict=True))
        for values in [
            [
                "R001",
                str(i),
                "1",
                "1",
                "0",
                "1",
                "0",
                "1",
                "1",
                "1",
                "1",
                "0",
                "250",
                "256",
            ],
            [
                "R001",
                str(i),
                "2",
                "0",
                "UNKNOWN",
                "UNKNOWN",
                "UNKNOWN",
                "UNKNOWN",
                "0",
                "0",
                "UNKNOWN",
                "UNKNOWN",
                "230",
                "230",
            ],
        ]
    ]


def example():
    key = ("R001", 0)
    baseline = (
        {
            key: {
                "method": "ORIGINAL",
                "strategy": "STR_CORE_0018",
                "gate": "IDENTITY",
                "cost": "0",
                "generated": "SUCCESS",
            }
        },
        {key: {"after": "0"}},
        {key: {"body_id": "9", "actual_change": "0"}},
        {"R001": "OPEN"},
    )
    control = dict(
        zip(
            audit.OFFERS,
            [
                "R001",
                "0",
                "CONTROL",
                "ORIGINAL",
                "STR_CORE_0018",
                "B0",
                "0",
                "0",
                "0",
                "1",
                "0",
                "UNKNOWN",
                "UNKNOWN",
                "IDENTITY",
                "0",
                "UNKNOWN",
                "UNKNOWN",
                "UNKNOWN",
                "0",
            ],
            strict=True,
        )
    )
    offers = [
        control,
        candidate(1, "INLINE_LEAD", "B1"),
        candidate(2, "TERM_INDEX", "B2"),
    ]
    detail = questions(1) + questions(2)
    family = dict(
        zip(
            audit.FAMILIES,
            [
                "R001",
                "0",
                "1",
                "0",
                "2",
                "2",
                "2",
                "2",
                "2",
                "2",
                "2",
                "2",
                "2",
                "1",
                "2",
                "1",
                "1",
                "LOCKED",
                "OPEN",
                "QUALIFIED",
                "QUALIFIED",
            ],
            strict=True,
        )
    )
    empty = {
        "rows": 0,
        "families": 0,
        "unique_bodies": 0,
        "parent": {},
        "reasons_overlap": {},
    }
    dual = {
        "rows": 2,
        "families": 1,
        "unique_bodies": 2,
        "parent": {"STR_CORE_0001": 1, "STR_CORE_0009": 1},
        "reasons_overlap": {"PENDING_REVIEW": 2},
    }
    summary = {
        "version": "core007-collection-v1",
        "families": 1,
        "scope": {"OPEN": 1},
        "original_slots": 1,
        "prior_slots": 1,
        "old_qualified": empty,
        "short_edits": dual,
        "qualified": dual,
        "new_qualified": dual,
        "lead_stage": {"QUALIFIED": 1},
        "index_stage": {"QUALIFIED": 1},
        "changed_visible_families": 1,
        "gained_visible_families": 1,
        "new_cross_parent_generated": 1,
        "registered_executions": 0,
        "generated_multiple_parents": 1,
        "qualified_families": 1,
        "qualified_multiple_bodies": 1,
        "opportunities": 1,
        "sample": ["R001"],
        "slots": 3,
        "true_holdout": False,
        "approval": False,
        "delivery": "NOT_RUN",
    }
    return baseline, offers, detail, [family], summary


def test_hand_count():
    r = audit.check_tables(*example())
    assert r["qualified"] == 2 and r["slots"] == 3 and r["sample"] == ["R001"]
    assert not r["raw_material_verified"] and not r["private_seal_verified"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("ordinal", "01"),
        ("registered_executor", "1"),
        ("method", "TERM_INDEX"),
        ("body", "B7"),
        ("body", "B0"),
        ("eligible", "2"),
        ("eligible", "0"),
        ("gain", "0"),
        ("coverage", "2"),
        ("changed_inputs", "-1"),
        ("route", "CONTROL"),
        ("cost", "0"),
        ("cost", "21"),
        ("budget", "121"),
        ("paragraphs", "7"),
        ("old_eligible", "1"),
        ("replayed", "0"),
        ("generated", "0"),
        ("bound", "0"),
    ],
)
def test_bad_exposure(field, value):
    data = example()
    data[1][1][field] = value
    with pytest.raises(ValueError):
        audit.check_tables(*data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("question", "3"),
        ("ordinal", "4"),
        ("family", "R002"),
        ("gain", "0"),
        ("core", "0"),
        ("changed", "0"),
        ("pre_tokens", "0"),
        ("post_tokens", "257"),
        ("bound", "0"),
        ("index_bm25_drop", "UNKNOWN"),
        ("anchor_post", "0"),
    ],
)
def test_visible_join_or_domain(field, value):
    data = example()
    data[2][0][field] = value
    with pytest.raises(ValueError):
        audit.check_tables(*data)


def test_unbound_unknown_and_double_veto():
    q = questions(1)
    q[1]["gain"] = "0"
    with pytest.raises(ValueError, match="invented"):
        audit.visible(q, audit.I)
    q = questions(1)
    q[0].update(
        pre="1",
        post="0",
        anchor_pre="1",
        anchor_post="0",
        gain="-1",
        index_bm25_drop="1",
    )
    assert audit.visible(q, audit.I) == (
        (0, 1, 0),
        "VISIBLE_EVIDENCE_LOSS|INDEX_RETRIEVAL_LOSS",
    )
    assert audit.visible(q, audit.L) == ((0, 1, 0), "VISIBLE_EVIDENCE_LOSS")
    q[0].update(pre="0", anchor_pre="0", gain="0")
    assert audit.visible(q, audit.I)[1] == "INDEX_RETRIEVAL_LOSS"
    assert audit.visible(q, audit.L)[1] == "PENDING_REVIEW"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sample", ["R002"]),
        ("slots", 4),
        ("true_holdout", 0),
        ("approval", True),
        ("delivery", "OK"),
        ("new_cross_parent_generated", 2),
        ("qualified_multiple_bodies", 0),
        ("lead_stage", {"QUALIFIED": 2}),
    ],
)
def test_summary_count_types_and_roster(field, value):
    data = example()
    data[-1][field] = value
    with pytest.raises(ValueError, match="totals"):
        audit.check_tables(*data)


def test_dual_parent_distinct_body_and_lexicographic_priority():
    best = candidate(3, "BLOCK_LEAD", "B1", cost="18", gain="2")
    alias = candidate(1, "TERM_INDEX", "B1", cost="1")
    same_parent = candidate(4, "INLINE_LEAD", "B2", cost="1")
    distinct = candidate(5, "TERM_INDEX", "B3", cost="18", changed_inputs="0")
    assert audit.pair([alias, same_parent, best]) == [best]
    assert audit.pair([alias, same_parent, best, distinct]) == [best, distinct]
    lead = candidate(7, "INLINE_LEAD", "B4")
    index = candidate(1, "TERM_INDEX", "B2")
    assert audit.pair([index, lead])[0] == lead
    for field, reduced in [
        ("gain", "0"),
        ("changed_inputs", "0"),
        ("coverage", "0"),
        ("cost", "13"),
    ]:
        assert audit.pair([index, {**lead, field: reduced}])[0] == index
    earlier = candidate(2, "BLOCK_LEAD", "B5")
    assert audit.pair([lead, earlier])[0] == earlier


def test_seed_round_trip_below_at_and_above_cap():
    assert audit.draw([]) == []
    for n in (1, 19, 20):
        assert audit.draw(reversed(audit.PANEL[:n])) == list(audit.PANEL[:n])
    assert audit.draw(audit.PANEL[:21]) == [k for k in audit.PANEL[:21] if k != "R009"]
    assert audit.draw(reversed(audit.PANEL)) == [
        "R002",
        "R010",
        "R013",
        "R016",
        "R019",
        "R056",
        "R064",
        "R079",
        "R085",
        "R086",
        "R094",
        "R100",
        "R103",
        "R115",
        "R117",
        "R119",
        "R122",
        "R135",
        "R150",
        "R152",
    ]
    with pytest.raises(ValueError):
        audit.draw(["R001", "R001"])


def test_duplicate_missing_detached_and_closed_scope():
    for change in (
        "offer",
        "question",
        "missing",
        "scope",
        "roster",
        "ordinal",
        "control",
    ):
        data = example()
        baseline, offers, detail, families, _ = data
        if change == "offer":
            offers.append(deepcopy(offers[-1]))
        elif change == "question":
            detail.append(deepcopy(detail[-1]))
        elif change == "missing":
            offers.pop(0)
        elif change == "scope":
            baseline[-1]["R001"] = "PLAN_STOP"
        elif change == "roster":
            families[0]["index"] = "1"
        elif change == "ordinal":
            offers[1], offers[2] = offers[2], offers[1]
        elif change == "control":
            offers[0]["reason"] = "CONTROL_ONLY"
        with pytest.raises(ValueError):
            audit.check_tables(*data)


def test_cannot_revive_old_denials_or_count_layouts_as_parents():
    offer = candidate(1, "BLOCK_LEAD", "B1", method="conclusion_lead", route="RECHECK")
    old = (
        {"method": "conclusion_lead", "strategy": audit.L, "generated": "SUCCESS"},
        {"after": "0"},
        {"actual_change": "1"},
    )
    with pytest.raises(ValueError, match="old slot"):
        audit.verify_offer(offer, old, questions(1), set())
    for kind in ("INLINE_LEAD", "BLOCK_LEAD"):
        with pytest.raises(ValueError, match="disposition"):
            audit.verify_offer(candidate(1, kind, "B1"), None, questions(1), {"B1"})
    rows = [candidate(1, "INLINE_LEAD", "B1"), candidate(2, "BLOCK_LEAD", "B2")]
    assert len(audit.pair(rows)) == 1


def test_gates_and_overlap_count():
    r = candidate(
        1,
        "TERM_INDEX",
        "B1",
        eligible="0",
        gain="UNKNOWN",
        coverage="UNKNOWN",
        changed_inputs="UNKNOWN",
        reason="NAME_BOUNDARY|INDEX_SCOPE",
    )
    audit.verify_offer(r, None, [], set())
    assert audit.counts([r])["reasons_overlap"] == {
        "NAME_BOUNDARY": 1,
        "INDEX_SCOPE": 1,
    }
    for reason in (
        "NAME_BOUNDARY|NAME_BOUNDARY",
        "EDIT_BUDGET",
        "NO_INDEPENDENT_CLAIM",
        "PRIOR_BLOCK",
        "",
    ):
        with pytest.raises(ValueError):
            audit.verify_offer({**r, "reason": reason}, None, [], set())


def test_public_old_rows_and_scope():
    pool, gate, identities, scope = audit.prior()
    assert len(pool) == len(gate) == len(identities) == 915
    assert sum(int(x["after"]) for x in gate.values()) == 12
    assert list(scope.values()).count("OPEN") == 147
    assert (
        list(scope.values()).count("INPUT") == 4
        and list(scope.values()).count("PLAN_STOP") == 9
    )


def test_bad_hash_grammar_and_schema(tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        audit.checksum([False] * 32)
    with pytest.raises(ValueError):
        audit.unique([("key", 1), ("key", 2)])
    monkeypatch.setattr(audit, "ROOT", tmp_path.resolve())
    for csv in (
        "a,a\n0,0\n",
        "a,b\n1,2,3\n",
        "a,b\n1\n",
        "a,b,third_question\n1,2,3\n",
    ):
        (tmp_path / "test.csv").write_text(csv, encoding="utf8")
        with pytest.raises(ValueError):
            audit.rows("test.csv", ["a", "b"])


def test_frozen_public_snapshot_and_empty_visible_header():
    status = audit.check()
    assert status["families"] == 160 and status["offers"] == 960
    assert status["scope"] == {"INPUT": 4, "PLAN_STOP": 9, "OPEN": 147}
    assert (
        status["new_rows"] == 45
        and status["new_bodies"] == 44
        and status["new_cross_parent_generated"] == 2
    )
    assert (
        status["visible_rows"] == status["qualified"] == status["slots"] == 0
        and status["sample"] == []
    )


def test_drift_of_an_implementation_file_is_fatal(monkeypatch):
    original = audit.hashfile
    monkeypatch.setattr(
        audit,
        "hashfile",
        lambda n: bytes(32) if n == "scripts/geo007_select.py" else original(n),
    )
    with pytest.raises(ValueError, match="digest mismatch"):
        audit.attest()


def test_empty_visible_is_not_an_excuse_to_omit_header(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ROOT", tmp_path.resolve())
    dest = tmp_path / "empty.csv"
    for header in (
        "",
        ",".join(audit.DETAIL[:-1]),
        ",".join(audit.DETAIL + ["reference"]),
    ):
        dest.write_text(header + "\n", encoding="utf8")
        with pytest.raises(ValueError, match="column drift"):
            audit.rows(dest.name, audit.DETAIL)
    dest.write_text(",".join(audit.DETAIL) + "\n", encoding="utf8")
    assert audit.rows(dest.name, audit.DETAIL) == []


def test_duplicate_assessment_and_budget_mismatch():
    for field, value in [("cost", "9"), ("budget", "19")]:
        base, offers, questions_in, _, _ = example()
        offers.append(candidate(3, "INLINE_LEAD", "B1", **{field: value}))
        with pytest.raises(ValueError, match="inconsistent"):
            audit.inspect_offers(offers, questions_in + questions(3), base)
