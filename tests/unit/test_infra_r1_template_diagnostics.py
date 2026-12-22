from geo.decision.semantic_diagnostics import inspect_targets
from geo.decision.solver_cpsat import Option
from geo.generation.semantic_templates import POLICY


def test_no_op_diagnostics_preserve_eligibility():
    exact = "设备归档包含审核。结论：设备归档需要当班批准。"
    opt = Option("STR_CORE_0001", None, 0, 2000, 50, 1)
    rows = [
        ("valid", exact, False),
        ("frozen", exact, True),
        ("bad", "设备归档**异常**。", False),
        ("unknown", "设备归档需要当班批准。", False),
    ]
    result = inspect_targets(opt, rows, "设备归档", 300, POLICY)
    assert result.match and result.match[1] == "valid"
    assert {
        "FROZEN_RANGE_CONFLICT",
        "TEMPLATE_FORMAT_UNSUPPORTED",
        "NO_LEGAL_VARIANT",
        "SEMANTIC_EVIDENCE_UNPROVEN",
    } <= set(result.reasons)
    assert (
        "TIED_TOP_PARAGRAPHS"
        in inspect_targets(
            opt, rows + [("second", exact, False)], "设备归档", 300, POLICY
        ).reasons
    )
    assert (
        "SLOT_BUDGET_INSUFFICIENT"
        in inspect_targets(
            Option(opt.strategy_id, None, 0, 0, 0, 1),
            rows,
            "设备归档",
            300,
            POLICY,
        ).reasons
    )
    assert (
        "NO_RELEVANT_PARAGRAPH"
        in inspect_targets(opt, rows, "火星", 300, POLICY).reasons
    )
