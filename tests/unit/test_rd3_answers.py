import json

import pytest

from scripts.rd3_answers371 import grade

LABEL = {"fact": "许可到期。", "condition_context": "仅限本省。许可到期。"}
PACK = [("B/2", LABEL["condition_context"]), ("A/0", LABEL["fact"])]


@pytest.mark.parametrize(
    "source,quote,answer,valid",
    [
        ("B/2", "许可到期。", "许可到期。", True),
        ("A/0", "许可到期。", "许可到期。", False),
        ("B/2", "许可到期。许可到期。", "许可到期。", False),
        ("B/2", "许可到期。", "证据不足", False),
        ("B/4", "许可到期。", "许可到期。", False),
        ("B/2", "许可有效。", "许可有效。", False),
    ],
)
def test_exact_quote_is_not_a_human_label(source, quote, answer, valid):
    raw = json.dumps({"source": source, "quote": quote, "answer": answer})
    g = grade(raw, PACK, "B", LABEL)
    assert g["joint"] is valid
    assert g["correct_gold"] is None


def test_duplicate_field_is_invalid():
    assert not grade(
        '{"source":"A/0","source":"B/2","quote":"","answer":""}', PACK, "B", LABEL
    )["format"]
