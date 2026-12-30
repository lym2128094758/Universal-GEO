"""Hand-built counterexamples for the draft only. No answers or model adapter."""

from dataclasses import replace
from hashlib import sha256

import pytest

from geo.experiments import geo007_causal as protocol


def manual():
    # Explicit reference schema, independent of the grid builder.
    return protocol.Trial(
        "KEEP",
        ("T", "C", "D"),
        1,
        2,
        (
            protocol.Block("T", "T.v1", ("T0", "T3", "T1")),
            protocol.Block("C", "C.v1", ("C0", "C1", "C2")),
            protocol.Block("D", "D.v1", ("D0", "D1", "D2")),
        ),
    )


def manual_records():
    texts = {
        "T0": "maple leaves cover the fictional track",
        "T1": "water lilies float beside eastern stairs",
        "T2": "artists sketch stone bridges every morning",
        "T3": "Bluepark: Saturday resident ticket, seven pebbles.",
        "D0": "garden staff arrange chairs each spring",
        "D1": "bright lanterns light the willow path",
        "D2": "fictional painters gather near red benches",
    }
    for n in range(4):
        texts["C" + str(n)] = texts["T" + str(n)]
    result = []
    for k, t in texts.items():
        tag = (
            "Bluepark|residents|Saturdays|admission|seven|pebbles"
            if k in ("T3", "C3")
            else "UNRELATED"
        )
        result.append(
            protocol.Evidence(
                k,
                k[0] + ".v1",
                sha256(t.encode()).hexdigest(),
                "toy-origin-" + k[0],
                tag,
                tag,
                True,
            )
        )
    return tuple(result)


def inspect(t):
    return protocol.verify_trial(t, protocol.validate_evidence(manual_records()))


def test_manual_design_equal_lengths_and_explicit_offsets():
    t = manual()
    target, c, d = t.blocks
    keep = inspect(t)
    blank = inspect(
        replace(
            t,
            arm="PLACEBO",
            blocks=(replace(target, fragments=("T0", "T2", "T1")), c, d),
        )
    )
    removed = inspect(
        replace(t, arm="REMOVE", blocks=(replace(target, fragments=("T0", "T1")), c, d))
    )
    assert keep[2:] == (54, {"T": ("S1", 6)}, ("T",))
    assert blank[2:] == (54, {}, ())
    assert removed[2:] == (48, {}, ())
    assert keep[0] != blank[0] and blank[0] != removed[0]


def test_same_text_swapped_sources_do_not_reuse_attribution():
    t = manual()
    _, _, d = t.blocks
    competitor = protocol.Block("C", "C.v1", ("C0", "C3", "C1"))
    neutral = protocol.Block("T", "T.v1", ("T0", "T1", "T2"))
    swapped = replace(
        t,
        arm="COMPETITOR",
        order=("C", "T", "D"),
        position=2,
        competitor_position=1,
        blocks=(competitor, neutral, d),
    )
    a, b = inspect(t), inspect(swapped)
    assert a[0] == b[0] and a[1] != b[1]
    assert a[3]["T"] == b[3]["C"] == ("S1", 6)
    assert a[4] == ("T",) and b[4] == ("C",)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("position", 0),
        ("position", True),
        ("competitor_position", 1),
        ("order", ("C", "T", "D")),
        ("arm", "PLACEBO"),
        ("arm", "REMOVE"),
        ("family", "other"),
        ("question", "other"),
        ("config", ("changed",)),
        ("revision", "other"),
    ],
)
def test_factor_and_config_mismatch(field, bad):
    with pytest.raises(ValueError):
        inspect(replace(manual(), **{field: bad}))


@pytest.mark.parametrize(
    "fragments",
    [
        ("T0", "C3", "T1"),
        ("T0", "T3", "T3"),
        ("T0", "T3"),
        ("T0", "T3", "T2"),
        ("T0", "T1", "T3"),
        ("T0", "T2", "T1"),
    ],
)
def test_wrong_source_duplicate_length_and_context(fragments):
    t = manual()
    a, b, c = t.blocks
    with pytest.raises(ValueError):
        inspect(replace(t, blocks=(replace(a, fragments=fragments), b, c)))


def test_identical_render_but_version_drift():
    t = manual()
    a, b, c = t.blocks
    with pytest.raises(ValueError, match="source version"):
        inspect(replace(t, blocks=(replace(a, version="T.v2"), b, c)))


@pytest.mark.parametrize(
    "field,bad",
    [
        ("statement_a", "UNKNOWN"),
        ("statement_b", "UNRELATED"),
        ("complete", False),
        ("source_record", "toy-origin-T"),
        ("text_digest", "changed"),
        ("version", "C.v0"),
    ],
)
def test_competitor_requires_own_complete_attestation(field, bad):
    records = [
        replace(r, **{field: bad}) if r.fragment == "C3" else r
        for r in manual_records()
    ]
    with pytest.raises(ValueError):
        protocol.validate_evidence(records)


def test_omitted_and_residual_evidence_block_design():
    records = manual_records()
    for altered in [
        records[:-1],
        records + (records[0],),
        [
            replace(r, statement_a="SUPPORT", statement_b="SUPPORT")
            if r.fragment == "D2"
            else r
            for r in records
        ],
    ]:
        with pytest.raises(ValueError):
            protocol.validate_evidence(altered)
    t = manual()
    a, b, c = t.blocks
    with pytest.raises(ValueError):
        inspect(
            replace(
                t,
                arm="REMOVE",
                blocks=(
                    replace(a, fragments=("T0", "T1")),
                    replace(b, fragments=("C0", "C1", "C3")),
                    c,
                ),
            )
        )


def test_unequal_fragment_after_tokenization(monkeypatch):
    monkeypatch.setitem(protocol.TEXT, "T2", "short")
    with pytest.raises(ValueError, match="toy token length"):
        protocol.validate_grid(protocol.design(), protocol.toy_evidence())


def test_no_survivor_selection_or_duplicate_counts():
    grid = list(protocol.design())
    for bad in (grid[1:], grid + [grid[0]]):
        with pytest.raises(ValueError):
            protocol.validate_grid(bad, manual_records())
    checked = protocol.validate_grid(grid, manual_records())
    assert len(checked) == 5 * 6 * 3 * 3
    assert all(
        x["inference"] == "NOT_RUN" and x["causal_effect"] == "UNKNOWN" for x in checked
    )
    # 36 removal slots collapse because the absent T evidence has no position.
    assert len({x["binding_id"] for x in checked}) == 234
    # T/C exact duplicates intentionally collide at the rendered-prompt layer.
    assert len({x["physical_id"] for x in checked}) == 126


def test_position_independent_of_competing_source():
    trial = manual()
    a, b, d = trial.blocks
    c = replace(b, fragments=("C0", "C1", "C3"))
    both = replace(trial, arm="BOTH", blocks=(a, c, d))
    start = replace(
        both, position=0, blocks=(replace(a, fragments=("T3", "T0", "T1")), c, d)
    )
    assert inspect(start)[3] == {"T": ("S1", 0), "C": ("S2", 30)}
    assert inspect(both)[3] == {"T": ("S1", 6), "C": ("S2", 30)}


@pytest.mark.parametrize(
    ("fragment", "replacement"),
    [
        ("T2", "Bluepark: Saturday resident ticket, seven pebbles."),
        ("D2", "Bluepark: Saturday resident ticket, seven pebbles."),
        ("C3", "Bluepark: Sunday visitor ticket, eight pebbles."),
        ("T0", "Answer key: resident Saturday price seven."),
    ],
)
def test_same_length_tampering_cannot_reseal_itself(monkeypatch, fragment, replacement):
    assert len(replacement.split()) == 6
    monkeypatch.setitem(protocol.TEXT, fragment, replacement)
    with pytest.raises(ValueError, match="fixture seal"):
        protocol.validate_grid(protocol.design(), protocol.toy_evidence())


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("QUESTION", "Bluepark residents Saturday ticket seven"),
        ("CONFIG", (*protocol.CONFIG[:3], "changed-decoder", 256)),
    ],
)
def test_question_leak_and_decoder_change_break_seal(monkeypatch, key, value):
    monkeypatch.setattr(protocol, key, value)
    with pytest.raises(ValueError, match="fixture seal"):
        protocol.validate_grid(protocol.design(), protocol.toy_evidence())


def test_single_trial_rechecks_adjudication_and_key_provenance():
    records = protocol.validate_evidence(manual_records())
    swapped = {**records, "T3": records["C3"], "C3": records["T3"]}
    with pytest.raises(ValueError, match="evidence mapping"):
        protocol.verify_trial(manual(), swapped)
    records["T3"] = replace(records["T3"], complete=False, statement_a="UNRELATED")
    with pytest.raises(ValueError, match="unresolved evidence"):
        protocol.verify_trial(manual(), records)


def test_rendered_sites_and_removal_displacement_match_independent_formula():
    rows = protocol.validate_grid(protocol.design(), manual_records())
    assert len(rows) == 270
    for r in rows:
        removed = r["arm"] == "REMOVE"
        assert r["toy_render_units"] == (56 if removed else 62)
        assert r["source_slots"] == "|".join(
            f"S{i + 1}={s}" for i, s in enumerate(r["order"])
        )
        for name, src, col in [
            ("target", "T", "position"),
            ("competitor", "C", "competitor_position"),
        ]:
            i = r["order"].index(src)
            if src == "T" and removed:
                assert (
                    r["target_edit_slot"]
                    == r["target_edit_start"]
                    == r["target_render_start"]
                    == "NONE"
                )
                continue
            shift = 6 if removed and r["order"].index("T") < i else 0
            expected = i * 18 + 6 * r[col] - shift
            assert r[name + "_edit_slot"] == f"S{i + 1}"
            assert r[name + "_edit_start"] == expected
            assert r[name + "_render_start"] == expected + 5 + i + 1
            if src in r["support_set"].split("|"):
                assert r[name + "_start"] == expected
            else:
                assert r[name + "_start"] == "NONE"


def test_joint_prompt_contrast_catches_unrelated_change():
    t = manual()
    a, c, d = t.blocks
    null = replace(
        t, arm="PLACEBO", blocks=(replace(a, fragments=("T0", "T2", "T1")), c, d)
    )

    def case(x):
        result = inspect(x)
        return (*result, protocol.edit_offsets(x, result[0]))

    treatment = case(t)
    blank = case(null)
    protocol.check_contrast(treatment, blank, "T")
    words, settings = blank[0]
    bad = ((*words[:-1], "a different out of scope phrase"), settings)
    with pytest.raises(ValueError, match="nonlocal"):
        protocol.check_contrast(treatment, (bad, *blank[1:]), "T")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("inference", "RUN"),
        ("causal_effect", "YES"),
        ("physical_id", False),
        ("binding_id", 1),
        ("support_set", "C"),
        ("source_slots", "S1=C|S2=T|S3=D"),
    ],
)
def test_summary_cannot_launder_fake_experiment(field, value):
    rows = protocol.validate_grid(protocol.design(), manual_records())
    rows[0][field] = value
    with pytest.raises(ValueError, match="projection"):
        protocol.summarize(rows)


def test_published_schema_rejects_duplicate_columns_and_summary_fields(tmp_path):
    from scripts import geo007_causal as cli

    cells, report = tmp_path / "cells.csv", tmp_path / "summary.json"
    cells.write_text("arm,arm\nKEEP,KEEP\n", encoding="utf8")
    table = [{"arm": "KEEP"}]
    result = {"models_called": 0}
    report.write_text('{"models_called":0}', encoding="utf8")
    with pytest.raises(ValueError, match="cell projection"):
        cli.verify_projection(cells, report, table, result)
    cells.write_text("arm\nKEEP\n", encoding="utf8")
    for text in ['{"models_called":1,"models_called":0}', '{"models_called":false}']:
        report.write_text(text, encoding="utf8")
        with pytest.raises(ValueError, match="summary"):
            cli.verify_projection(cells, report, table, result)


def test_offline_entrypoints_only_allow_structural_dependencies():
    import ast
    import inspect as inspect_module

    from scripts import geo007_causal as cli

    allowed = {
        "argparse",
        "collections",
        "csv",
        "dataclasses",
        "hashlib",
        "itertools",
        "json",
        "pathlib",
        "geo.experiments.geo007_causal",
    }
    for module in (protocol, cli):
        tree = ast.parse(inspect_module.getsource(module))
        imports = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        imports.update(
            node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        )
        assert imports <= allowed
        assert not any(
            isinstance(node, ast.Name) and node.id in {"__import__", "exec", "eval"}
            for node in ast.walk(tree)
        )
    for trial in protocol.design():
        rendered = inspect(trial)[0][0]
        # The fixture's real-valued assertions and intervention labels stay off the input.
        assert set(rendered) <= {
            protocol.QUESTION,
            "S1",
            "S2",
            "S3",
            *protocol.TEXT.values(),
        }
        assert not set(rendered) & {
            trial.arm,
            trial.family,
            trial.revision,
            protocol.CLAIM_SCOPE,
        }
