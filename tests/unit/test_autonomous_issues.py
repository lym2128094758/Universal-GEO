from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities


def test_additional_issue_cues_link_to_original_and_leave_gaps_explicit():
    text = "# 设备说明\n\n北部设备的额定电压为120。\n\n具体参数以正式通知为准。"
    report = diagnose(text, ["额定电压是什么？"], extended=True)
    evidence = {r["problem_type"]: r for r in report["signals"]}
    for code in (
        "POTENTIAL_BARE_MEASURE",
        "POTENTIAL_OFFICIAL_SCOPE",
        "UNRESOLVED_DEFINITION_QUERY",
    ):
        row = evidence[code]
        a, b = row["position"]
        assert row["evidence"] == text[a:b]
    found = opportunities(report)
    rows = [r for r in found if r["problem_type"] in evidence]
    assert any(r["class"] == "FACT_REQUEST" for r in rows)
    assert all(not r["directly_editable"] for r in rows)
