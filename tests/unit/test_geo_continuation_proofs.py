from uuid import UUID

from geo.document_processing.ir import parse_document
from geo.verification.cascade_scan import scan
from geo.verification.continuation_numeric import exact_authorized_numeric

ID = UUID(int=1)


def test_permission_compound_is_not_a_bound_limit():
    source = "复核人应把权限调整登记为单独条目。\n\n复核人应把权限开通另行登记。"
    real = "\n\n青石站限已登记住户。\n\n青石站限当日访客。"

    def ir(text):
        return parse_document(
            text.encode(),
            "markdown",
            version_id=ID,
            tenant_id=ID,
            source_uri="synthetic",
            parser_version="wp08-ir-3",
        )

    assert scan(ir(source)) == []
    assert any(x["subject"] == "青石站" for x in scan(ir(source + real)))


def test_numeric_proof_requires_exact_quote_and_local_findings():
    old = "青石仪表记录时长为8小时。"
    new = "青石仪表记录时长为8小时（测试工况为常温）。"
    quote = "青石仪表记录时长为8小时，测试工况为常温。"
    patch = {
        "original_byte_start": 0,
        "before": old,
        "after": new,
        "operation_id": "OP_06B",
    }
    findings = {
        "findings": [
            {"code": "UNSUPPORTED_CLAIM", "candidate_span": [0, len(new.encode())]}
        ]
    }
    assert exact_authorized_numeric(old.encode(), new.encode(), patch, quote, findings)
    assert not exact_authorized_numeric(
        old.encode(), new.encode(), patch, quote.replace("常温", "高温"), findings
    )
    assert not exact_authorized_numeric(
        old.encode(), new.encode() + b"extra", patch, quote, findings
    )
    assert not exact_authorized_numeric(
        old.encode(),
        new.encode(),
        patch,
        quote,
        {"findings": [{"code": "AMBIGUOUS_EVIDENCE_SOURCE"}]},
    )
