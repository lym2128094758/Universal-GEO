"""WP13 must independently reject grid fabrication and wrong row associations."""

from geo.build_strategy import fingerprint
from geo.build_verify import verify

PARAGRAPH = (
    "青栈甲型在标准工况下额定功率为120千瓦。"
    "青栈乙型在标准工况下额定功率为150千瓦。"
    "青栈甲型在标准工况下额定电压为380伏。"
    "青栈丙型在标准工况下额定功率为135千瓦。"
    "青栈丙型在标准工况下额定电压不适用。"
)
ORIGINAL = "# 设备参数对比\n\n" + PARAGRAPH + "\n\n请在现场核对记录。"
GRID = (
    "\n\n| 对象 | 额定功率（标准工况） | 额定电压（标准工况） |"
    "\n| --- | --- | --- |"
    "\n| 青栈甲型 | 120千瓦 | 380伏 |"
    "\n| 青栈乙型 | 150千瓦 | — |"
    "\n| 青栈丙型 | 135千瓦 | 不适用 |"
)


def test_independent_matrix_conserves_explicit_clauses_and_refuses_tampering():
    source = "合成设备参数对比：" + PARAGRAPH
    a = ORIGINAL.index(PARAGRAPH)
    b = a + len(PARAGRAPH)

    def audit(grid, **options):
        candidate = ORIGINAL[:b] + grid + ORIGINAL[b:]
        supplied = {
            "authorized": [source],
            "source_sha256": fingerprint(ORIGINAL),
            "allow_parameter_table": True,
            "patches": [
                {"start": a, "end": b, "before": PARAGRAPH, "after": PARAGRAPH + grid}
            ],
        }
        return verify(ORIGINAL, candidate, **(supplied | options))

    result = audit(GRID)
    assert result["status"] == "PASS"
    proof = result["table_projection"]
    assert proof["dimensions"] == (3, 2) and proof["unspecified_count"] == 1
    assert "".join(ORIGINAL[l:r] for l, r in proof["source_spans"]) == PARAGRAPH

    for grid in (
        GRID.replace("150千瓦 | —", "150千瓦 | 0伏"),
        GRID.replace("150千瓦 | —", "150千瓦 | 不适用"),
        GRID.replace("135千瓦 | 不适用", "135千瓦 | 未提供"),
        GRID.replace("120千瓦", "120瓦", 1),
        GRID.replace("120千瓦", "150千瓦", 1),
        GRID.replace("标准工况", "高温工况", 1),
        GRID.replace("青栈甲型", "青栈乙型", 1),
        GRID + "\n| 青栈丁型 | — | — |",
    ):
        rejected = audit(grid)
        assert rejected["status"] == "BLOCKED" and "table_projection" not in rejected
    assert audit(GRID, authorized=[])["status"] == "BLOCKED"
    assert audit(GRID, frozen=[[a, b]])["status"] == "BLOCKED"
    assert audit(GRID, allow_parameter_table=False)["status"] == "BLOCKED"
