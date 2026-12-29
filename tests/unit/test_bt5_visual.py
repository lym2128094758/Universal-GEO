import json

import pytest

from scripts.bt5_visual import arm, article, chunks
from scripts.bt5_visual_template import render


def test_diff_restores_equal_text_and_preserves_unicode():
    assert chunks("甲😀乙", "甲😀和乙") == ([], [[2, 3]])
    assert chunks("甲乙丙", "甲丁丙") == ([[1, 2]], [[1, 2]])
    assert chunks("原稿", None) == ([], [])


def test_inline_data_cannot_close_script():
    doc = article("id", "</script><img src=x onerror=alert(1)>", "历史文章", ["问"])
    arm(doc, "E", None, "MISSING", "缺测", "无")
    with pytest.raises(ValueError):
        arm(doc, "E", "伪造稿", "OK", "", "")
    page = render("reader", [doc])
    assert "<img" not in page and "default-src 'none'" in page
    payload = page.split('id="data">')[1].split("</script>")[0]
    assert (
        json.loads(payload) == json.loads(json.dumps([doc]))
        and doc["arms"]["E"]["text"] is None
    )


def test_charts_and_reader_are_offline():
    for mode in ("reader", "chart"):
        page = render(mode, {})
        assert (
            "https://" not in page and "innerHTML" not in page and "fetch(" not in page
        )
