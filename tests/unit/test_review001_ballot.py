import pytest

from scripts.review001_ballot import bind, load, page, reconcile

C = [
    bind(
        "case",
        "甲班仅限参加过测评。乙班免费。",
        "乙班免费。甲班仅限参加过测评。",
        ["什么条件？"],
    )
]


def vote(k):
    return {
        "reviewer": "person_" + k,
        "version": "review-1",
        "slot": k,
        "rows": [
            {
                "id": "case",
                "binding": C[0]["binding"],
                "quote": "甲班仅限参加过测评。",
                "note": "甲班条件一致",
                "fact": "支持",
                "use": "建议采用",
            }
        ],
    }


def test_agreement_not_approval():
    x = reconcile(C, vote("A"), vote("B"))
    assert not any(x[k] for k in ("training", "approved", "identity_verified"))
    assert not x["rows"][0]["differences"]
    b = vote("B")
    b["rows"][0]["use"] = "保留原稿"
    assert reconcile(C, vote("A"), b)["rows"][0]["status"] == "需第三人裁决"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("fact", "冲突"),
        ("use", ""),
        ("id", "other"),
        ("quote", "不存在的证据"),
        ("binding", "stale"),
        ("note", ""),
        ("approved", "yes"),
    ],
)
def test_reject(field, value):
    b = vote("B")
    b["rows"][0][field] = value
    with pytest.raises(ValueError):
        reconcile(C, vote("A"), b)


def test_duplicate_and_untrusted_content():
    with pytest.raises(ValueError):
        load('{"id":1,"id":2}')
    with pytest.raises(ValueError):
        reconcile(C, vote("A"), vote("B") | {"reviewer": "Person_A"})
    with pytest.raises(ValueError):
        reconcile(C, vote("A"), vote("B") | {"rows": []})
    with pytest.raises(ValueError):
        reconcile([C[0] | {"candidate": "变更"}], vote("A"), vote("B"))
    assert "</script><img" not in page(
        [bind("case", "甲乙", "</script><img src=x>", [])], "A"
    )
