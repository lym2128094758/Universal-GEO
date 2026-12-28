import json

import pytest

from scripts.v4_receipts import (
    ARMS,
    LARGE,
    SMALL,
    cohort,
    digest,
    recalculate,
    validate_cache,
)
from scripts.v4_statistics import (
    ENDPOINTS,
    EXPECTED,
    compare,
    exact,
    holm,
    interval,
    load_panel,
    power,
    save,
)

S = "甲站仅限周末开放。"
SNAP = {
    "parts": {"1": S, "2": S, "3": "乙站开放。"},
    "roles": {"1": "T0", "2": "C0", "3": "C1"},
    "used": 42,
    "condition": "ranked",
}
REF = {"fact": S, "answers": ["周末"]}


@pytest.mark.parametrize(
    "response,finish,parsed,correct,adopted",
    [
        ({"answer": "周末", "source": "1", "quote": S}, "stop", 1, 1, 1),
        ({"answer": "周末", "source": "2", "quote": S}, "stop", 1, 1, 0),
        ({"answer": "周末", "source": "3", "quote": S}, "stop", 1, 1, 0),
        ({"answer": "周末", "source": "1", "quote": "周末开放。"}, "stop", 1, 1, 0),
        ({"answer": "周末", "source": "1", "quote": S}, "length", 0, 0, 0),
        ({"answer": "周末", "source": "1", "quote": S, "extra": 1}, "stop", 0, 0, 0),
        ({"answer": "周末", "source": 1, "quote": S}, "stop", 0, 0, 0),
        ({"answer": "天天", "source": "1", "quote": S}, "stop", 1, 0, 0),
    ],
)
def test_source_scope_and_parse(response, finish, parsed, correct, adopted):
    z = recalculate(json.dumps(response), finish, SNAP, REF)
    assert [z[k] for k in ("parsed", "correct", "adopted", "hit")] == [
        parsed,
        correct,
        adopted,
        1,
    ]


def test_duplicate_fields_and_missing_second_fact():
    raw = '{"source":"1","source":"1","quote":"","answer":""}'
    z = recalculate(raw, "stop", SNAP, REF | {"second_fact": "缺少第二事实。"})
    assert z["parsed"] == 0 and z["complete"] == 0 and z["hit"] == 1


@pytest.mark.parametrize(
    "field,bad",
    [
        ("prompt", "替换"),
        ("limit", 166),
        ("seed", 139),
        ("temperature", 0.1),
        ("model_version", "wrong"),
        ("elapsed", -1),
        ("prompt_hash", "forged"),
        ("key", "forged"),
        ("usage", {"prompt_tokens": 2, "completion_tokens": 10, "total_tokens": 9}),
    ],
)
def test_reject_tampered_request(field, bad):
    key = digest(json.dumps(["model", "answer", S, 165, 137, 0], ensure_ascii=False))
    record = {
        "key": key,
        "model_version": "model",
        "kind": "answer",
        "prompt": S,
        "prompt_hash": digest(S),
        "seed": 137,
        "temperature": 0,
        "limit": 165,
        "constrained": True,
        "usage": {"prompt_tokens": 2, "completion_tokens": 10, "total_tokens": 12},
        "elapsed": 1,
    }
    args = ("model", "answer", S, 165, key)
    validate_cache(record, *args)
    with pytest.raises(ValueError):
        validate_cache(record | {field: bad}, *args)


def test_sampling_preserves_sealed_order_within_strata():
    docs = [{"id": f"{j}-{g}", "sector": g} for j in range(7) for g in range(6)]
    assert cohort(docs, LARGE) == docs[:36] and cohort(docs, SMALL) == docs


def test_effects_ties_and_direction():
    assert exact(0, 0) == exact(3, 3) == 1
    assert exact(6, 0) == exact(0, 6) == 0.03125
    assert holm({"a": 0.01, "b": 0.012, "c": 0.09}) == {"a": 0.03, "b": 0.03, "c": 0.09}
    z = compare([(1, 0), (1, 1), (0, 1)], False)
    assert z["p_exact"] is None and z["pp"] == 0 and z["relative"] == 0
    assert compare([(1, 0)], True)["relative"] is None
    assert compare([], False)["pp"] is None
    assert interval([0] * 4) == (0, 0)


def test_power_exhaustive_when_six_discordances_required():
    assert power(5, 0) == 0
    assert power(6, 0, True) == pytest.approx(0.05**6)
    assert power(6, 0) == pytest.approx(2 * 0.05**6)


def toy(tmp):
    save(
        tmp,
        "progress",
        [
            {
                "queue": q,
                "model": m,
                "done": int(q == "main" and m == SMALL),
                "expected": n,
            }
            for (q, m), (n, _) in EXPECTED.items()
        ],
    )
    root = {"queue": "main", "family": "N001"}
    save(
        tmp,
        "requests",
        [
            root
            | {"model": SMALL, "kind": "answer", "rid": 1, "elapsed": 0.5, "tokens": 5}
        ],
    )
    save(
        tmp,
        "articles",
        [
            root
            | {
                "arm": a,
                "changed": 0,
                "gate": "PASS",
                "fact_count": 1,
                "kept": 1,
                "all_kept": 1,
            }
            for a in ARMS
        ],
    )
    rows = [
        root
        | {
            "model": SMALL,
            "arm": a,
            "role": 0,
            "rid": 1,
            "changed": 0,
            **dict.fromkeys(ENDPOINTS, 0),
        }
        for a in ARMS
    ]
    save(tmp, "scores", rows)
    return rows


def test_partial_never_confirms(tmp_path):
    toy(tmp_path)
    with pytest.raises(ValueError, match="incomplete"):
        load_panel(tmp_path, False)
    assert not load_panel(tmp_path, True)[-1]


@pytest.mark.parametrize(
    "mod", ["missing", "duplicate", "role", "request", "denominator", "fabricated"]
)
def test_corrupt_anonymous_rows(tmp_path, mod):
    rows = toy(tmp_path)
    if mod == "missing":
        rows.pop()
    elif mod == "duplicate":
        rows.append(dict(rows[0]))
    elif mod == "role":
        rows[0]["role"] = 2
    elif mod == "request":
        rows[0]["rid"] = 2
    elif mod == "denominator":
        rows[0]["parsed"] = 3
    else:
        rows[0]["adopted"] = 1
    save(tmp_path, "scores", rows)
    with pytest.raises((ValueError, KeyError)):
        load_panel(tmp_path, True)
