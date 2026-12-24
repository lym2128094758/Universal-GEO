from io import BytesIO
from zipfile import ZipFile

import pytest

from geo.studio.article import analyze, read_document, timeline


def test_projection_and_offsets():
    t = "# 标题\n\n仅限新用户。\n\n服务期限为30天。\n\n|项目|值|\n|---|---|\n|期限|30天|"
    doc = analyze(t, "适用条件")
    assert len(doc["features"]) == 20 and len(doc["TableCell"]) == 4
    assert doc["Relation"][0]["status"] == "UNKNOWN"
    for e in doc["Evidence"]:
        assert t[e["start"] : e["end"]] == e["quote"]
    assert all(c["status"] == "UNKNOWN" for c in doc["Claim"])
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<d><body><p><r><t>示例</t></r></p></body></d>")
    assert read_document(buf.getvalue(), "docx")["text"] == "示例"
    assert analyze("<h1>标题</h1><p>期限30天</p>", fmt="html")["Block"]
    with pytest.raises(ValueError):
        read_document(b"", "text")


def test_multi_source_partial_conflict_and_revocation():
    a = {
        "source": "a",
        "recorded": "2026-01-01",
        "subject": "s",
        "attribute": "x",
        "id": 1,
        "authorized": True,
        "reviewed": True,
        "start": "2026-01-01",
        "end": "2026-10-01",
        "quote": "5天",
        "value": 5,
        "source_text": "5天",
        "span": [0, 2],
        "grade": 1,
        "version": 1,
    }
    b = {
        **a,
        "source": "b",
        "start": "2026-04-01",
        "value": 6,
        "quote": "6天",
        "source_text": "6天",
    }
    records = [a, b, {**b, "revoked": True, "recorded": "2026-05-01"}]
    assert [s["state"] for s in timeline(records, "2026-04-02")] == [
        "REVIEWED_LOCAL",
        "CONFLICT",
    ]
    assert len(timeline(records, "2026-06-01")) == 1
    with pytest.raises(ValueError):
        timeline([{**a, "span": [1, 2]}], "2026-03-01")
