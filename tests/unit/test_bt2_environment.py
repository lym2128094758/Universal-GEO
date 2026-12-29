import pytest

from geo.build_lab.mvp_engine import profile, retrieve
from scripts.bt2_environment import BUDGETS, ENGINES, configuration, pack_ranked
from scripts.bt2_environment_answers import exact_key, validate
from scripts.bt2_environment_layout import distance, spans, structure
from scripts.bt2_environment_stats import cross_queries, details
from scripts.v4_environments import Setting


def test_configuration_budget_and_controls():
    z = configuration()
    for engine in ENGINES:
        for size in BUDGETS:
            a, settings, post = z[f"{engine}:{size}:paragraph:ranked:2"]
            assert a == engine and settings.budget == size
            assert post == "same"
    assert {s.chunker for _, s, _ in z.values()} == {"paragraph", "sentence", "stride"}
    assert {s.competitors for _, s, _ in z.values()} == {0, 2, 4}
    assert {o for _, _, o in z.values()} == {"same", "rotate"}


def test_pack_rotation_preserves_content_roles_and_units():
    blocks = {
        "T0000": "设备适用二级电压。",
        "C0": "本资料是地域说明。",
        "T0001": "压力范围为10帕。",
    }
    order = list(blocks)
    keep = pack_ranked(order, blocks, Setting(budget=32), "same")
    rotate = pack_ranked(order, blocks, Setting(budget=32), "rotate")
    assert keep["parts"] != rotate["parts"] and keep["used"] == rotate["used"]
    assert {k: keep["parts"][i] for i, k in keep["roles"].items()} == {
        k: rotate["parts"][i] for i, k in rotate["roles"].items()
    }
    boundary = pack_ranked(order, blocks, Setting(budget=7), "same")
    assert boundary["used"] == 7 and boundary["truncated"]
    with pytest.raises(ValueError, match="traced"):
        pack_ranked(["T0059"], blocks, Setting(budget=7), "same")


def test_baseline_matches_existing_engine_packet():
    blocks = {
        "C0": "外地资料。",
        "T0000": "设备适用二级电压。",
        "T0001": "压力范围为10帕。",
    }
    z = retrieve(
        profile("GE-02", budget=32, competitor_count=1), "什么是适用电压？", blocks
    )
    s = pack_ranked(z["ranked"], blocks, Setting(budget=32, competitors=1), "same")
    assert {k: s[k] for k in ("parts", "roles", "used")} == {
        k: z[k] for k in ("parts", "roles", "used")
    }


def test_mixed_two_question_gain_counted_once():
    obs = [
        {
            "family": "F00",
            "setting": "one",
            "arm": "B1",
            "role": "hidden0",
            "required_facts": "0",
        },
        {
            "family": "F00",
            "setting": "one",
            "arm": "B1",
            "role": "hidden1",
            "required_facts": "1",
        },
        {
            "family": "F00",
            "setting": "one",
            "arm": "B8",
            "role": "hidden0",
            "required_facts": "1",
        },
        {
            "family": "F00",
            "setting": "one",
            "arm": "B8",
            "role": "hidden1",
            "required_facts": "0",
        },
    ]
    (row,) = cross_queries(obs, ("setting", "family", "arm", "role"))
    assert (
        row["families"],
        row["mixed_win_loss"],
        row["mean_net_pp"],
        row["worst_net_pp"],
    ) == (1, 1, 0, -100)
    assert details([1, 1, 0, -1])["n"] == 4
    assert details([])["p_raw"] is None
    with pytest.raises(ValueError, match="duplicate"):
        cross_queries(obs + [obs[0]], ("setting", "family", "arm", "role"))


def test_layout_missing_distance_differs_from_overlap():
    t = "甲设备适用 C1 模式。甲设备适用 C1 模式。"
    ref = {
        "fact": "甲设备适用 C1 模式。",
        "query": "不存在的问题",
        "qualifiers": ["C1 模式"],
    }
    result = structure(t, ref, "甲设备")
    assert result["fact_copies"] == 2 and result["exact_repeat_lines"] == 1
    assert (
        result["query_fact_chars"] is None and result["qualifier_fact_max_chars"] == 0
    )
    assert distance(spans(t, "甲设备"), spans(t, "C1")) > 0


def test_pinned_request_binds_model_prompt_and_settings():
    from geo.build_strategy import fingerprint

    model = "unit-model"
    msg = "one typed input"
    key = exact_key(model, msg)
    row = {
        "key": key,
        "prompt": msg,
        "prompt_hash": fingerprint(msg),
        "model_version": model,
        "kind": "answer",
        "seed": 137,
        "temperature": 0,
        "limit": 165,
        "constrained": True,
    }
    validate(row, key, msg, model)
    with pytest.raises(ValueError, match="configuration"):
        validate(row | {"temperature": 0.1}, key, msg, model)
