"""Independent falsification controls and recounts of exported research receipts."""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

import pytest

from geo.application.unified_competition import Context, compile_candidate
from geo.experiments.geo006_eligibility import eligibility
from geo.experiments.geo006_guard import guarded
from geo.experiments.geo006_scoring import score
from geo.studio.review001 import alternatives
from scripts import geo006_paired as paired
from scripts.geo006_decide import replay_table
from scripts.geo006_outcomes import audit_table, linked_pair

RESULTS = Path(__file__).resolve().parents[2] / "research" / "results"
R2 = RESULTS / "geo001-round2"
EXT = RESULTS / "core-research006"


def receipts(name, folder=R2):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def key(r):
    return r["family"], r["ordinal"]


def test_independent_population_and_post_audit_monotonicity():
    offers = receipts("offers")
    checked = {key(r): r for r in receipts("guard")}
    assert len(offers) == len(checked) == len({key(r) for r in offers}) == 915
    proposals = [r for r in offers if r["role"] == "STRATEGY"]
    assert len(proposals) == 275
    assert all(
        r["prior"] == r["shadow"] == "0" for r in offers if r["role"] != "STRATEGY"
    )
    old = [r for r in proposals if r["prior"] == "1"]
    shadow = [r for r in proposals if r["shadow"] == "1"]
    assert (len(old), len({r["family"] for r in old})) == (12, 9)
    assert (len(shadow), len({r["family"] for r in shadow})) == (27, 23)
    parents = defaultdict(set)
    mechanisms = defaultdict(set)
    for r in shadow:
        mechanisms[r["family"]].add(r["method"])
        if r["prior"] == "1":
            parents[r["family"]].add(r["strategy"])
        else:
            assert r["method"] == "FOCUS" and r["witness"] == "1"
            assert int(r["S0"]) == -int(r["cost"]) < 0
    assert {k for k, v in parents.items() if len(v) > 1} == {"R019"}
    assert {k for k, v in mechanisms.items() if len(v) > 1} == {"R019", "R125"}
    for r in offers:
        x = checked[key(r)]
        assert x["before"] == r["shadow"] and x["after"] == r["prior"]


def test_independent_choices_and_endpoints():
    post = {(x["family"], x["arm_id"]): x for x in receipts("rechecked")}
    obs = receipts("outcomes")
    assert (
        len(obs) == len(post) == len({(r["family"], r["arm_id"]) for r in obs}) == 640
    )
    for arm in "ABCD":
        group = [r for r in obs if r["arm_id"] == arm]
        assert len(group) == 160
        assert Counter(r["strict"] for r in group) == {"1": 31, "0": 126, "UNKNOWN": 3}
        assert {key(r) for r in group if r["changed"] == "1"} == (
            {("R125", "2")} if arm in "AC" else set()
        )
        for r in group:
            assert r["technical"] == r["delivery"] == "NOT_RUN"
            assert r["claim_support"] == r["causal"] == "UNKNOWN"
            assert r["body_id"] == post[r["family"], arm]["body_id"]


@pytest.mark.parametrize(
    ("prefix", "after"),
    [
        ("甲" * 247 + "。", "开放只针对持证居民。"),
        ("甲" * 247 + "。", "开放仅面向持证居民。"),
        ("甲" * 247 + "。", "青枫公园坐落在海滨。"),
        ("甲" * 240 + "。秋叶公园位于南部大道。", "古城公园位于东海路。前两句均有误。"),
    ],
)
def test_real_generator_positive_proxy_is_not_authority(prefix, after):
    qs = ("青枫公园位于哪里？", "松江学院开设什么专业？")
    tail = "" if "前两句" in after else "古城公园位于东海路。"
    source = (
        prefix
        + "青枫公园位于中山北路。"
        + after
        + tail
        + "松江学院是一所铁路工程学校。"
    )
    c = Context(source, qs)
    row = compile_candidate(c, "FOCUS", alternatives(source, qs)["FOCUS"]["text"])
    rivals = ("沙滩位于海边。", "游客中心开设泳池。")
    assert row.verification_status == "HARD_BLOCKED"
    assert eligibility(c, row)["eligible"]
    assert score(c, row, competitors=(rivals, rivals))["score"] == 1
    assert not guarded(c, row)["eligible"]


def test_corrupted_whitespace_value_cannot_enter_audited_replay():
    data = receipts("offers")
    row = next(r for r in data if key(r) == ("R012", "1"))
    row["S0"] = "1000000"
    assert any(key(x) == ("R012", 1) and x["arm_id"] == "C" for x in replay_table(data))
    with pytest.raises(ValueError, match="whitespace S0"):
        audit_table(data)


def test_corrupted_shadow_flag_cannot_suppress_an_offer():
    data = receipts("offers")
    next(r for r in data if key(r) == ("R012", "1"))["shadow"] = "0"
    with pytest.raises(ValueError, match="independent qualification"):
        audit_table(data)


def test_shared_missing_outcomes_have_zero_difference():
    x = ["1", "0", "UNKNOWN", "UNKNOWN", "UNKNOWN"]
    r = linked_pair(x, x, [True] * len(x))
    assert r["net_bounds"] == [-3, 3] and r["linked_net_bounds"] == [0, 0]
    with pytest.raises(ValueError, match="shared body"):
        linked_pair(["1"], ["0"], [True])
    assert linked_pair(["UNKNOWN"], ["1"], [False])["linked_net_bounds"] == [-1, 0]


def test_no_source_cannot_be_certified_correct():
    content = {"observation": "complete", "passages": {"S1": "synthetic"}}
    c = content | {
        "id": "abc",
        "binding": paired.fingerprint([paired.RULE, "abc", content]),
    }
    b = paired.form([c], "A")
    b["reviewer"] = "judgeA"
    b["rows"][0].update(
        {k: "UNKNOWN" for k in paired.JUDGMENTS},
        note="test",
        source_id="NONE",
        citation_present="NO",
        source_correct="YES",
    )
    with pytest.raises(ValueError):
        paired.verify_ballot([c], b, "A")


def test_paired_recount_from_slots_not_summary():
    data = receipts("paired")
    classes = {key(r): r for r in receipts("paired_requests")}
    orig = {r["family"]: r for r in data if r["method"] == "ORIGINAL"}
    assert len(data) == len(classes) == 21 and len(orig) == 9
    assert Counter(r["origin"] for r in data) == {"HISTORICAL": 12, "LOCAL": 9}
    assert sum(int(r["attempts"]) for r in data) == 9
    repeated = set()
    delta = defaultdict(list)
    for r in data:
        assert r["status"] == "complete"
        assert r["supports_claim"] == r["causal_contribution"] == "UNKNOWN"
        base = orig[r["family"]]
        if r != base:
            if classes[key(r)]["same_as_original"] == "1":
                repeated.add(key(r))
                assert all(
                    r[m] == base[m]
                    for m in ("strict", "answer_match", "citation_located")
                )
            delta[r["family"]].append(int(r["strict"]) - int(base["strict"]))
    assert repeated == {("R083", "5"), ("R125", "1"), ("R125", "2")}
    assert len(delta) == 9 and fmean(map(fmean, delta.values())) == 0
    assert {k: fmean(v) for k, v in delta.items() if sum(v)} == {"R016": 1, "R118": -1}


def test_independent_fold_priors_scores_and_event_counts():
    data = receipts("learning", EXT)
    assert len(data) == len({(r["family"], r["body"]) for r in data}) == 420
    assert (
        len({(r["family"], r["fold"]) for r in data})
        == len({r["family"] for r in data})
        == 160
    )
    labels = {
        (r["family"], r["body"]): r for r in data if r["delta_strict"] != "UNKNOWN"
    }
    assert len(labels) == 408
    predictions = [r for r in receipts("predictions", EXT) if r["task"] == "strict_up"]
    assert (
        len(predictions)
        == len({(r["family"], r["body"]) for r in predictions})
        == len(labels)
    )
    assert sum(int(r["actual"]) for r in predictions) == 12
    for p in predictions:
        r = labels[p["family"], p["body"]]
        assert p["fold"] == r["fold"] and int(p["actual"]) == (r["delta_strict"] == "1")
        train = [x for x in labels.values() if x["fold"] != r["fold"]]
        arm = [x for x in train if x["action"] == r["action"]]
        assert float(p["mean"]) == pytest.approx(
            fmean(x["delta_strict"] == "1" for x in train), abs=1e-9
        )
        assert float(p["beta"]) == pytest.approx(
            (1 + sum(x["delta_strict"] == "1" for x in arm)) / (2 + len(arm)), abs=1e-9
        )
    metrics = {
        r["model"]: float(r["brier"])
        for r in receipts("metrics", EXT)
        if r["task"] == "strict_up"
    }
    for model, val in metrics.items():
        assert (
            round(
                fmean((float(p[model]) - int(p["actual"])) ** 2 for p in predictions), 8
            )
            == val
        )
    assert metrics["mean"] < metrics["logit"] < metrics["tree"]
    audit = json.loads((EXT / "fold_audit.json").read_text(encoding="utf8"))
    assert (audit["cross_before"], audit["cross_after"], audit["rival_slots"]) == (
        501,
        0,
        640,
    )


def test_composition_from_prefix_tree_without_planner():
    paths = receipts("combination_paths", EXT)
    methods = receipts("combination_methods", EXT)
    assert len(methods) == 5 * len({r["case"] for r in paths})
    for case in {r["case"] for r in paths}:
        group = {r["path"]: r for r in paths if r["case"] == case}
        winners = {r["method"]: r for r in methods if r["case"] == case}
        assert len(winners) == 5
        valid = {
            k: int(v["joint"])
            for k, v in group.items()
            if v["status"] in {"REVIEW_ONLY", "ORIGINAL"} and v["joint"] != ""
        }
        assert int(winners["EXACT_2"]["score"]) == max(valid.values())
        assert int(winners["SINGLE"]["score"]) == max(
            v for k, v in valid.items() if "+" not in k
        )
        for r in winners.values():
            assert valid[r["winner"]] == int(r["score"])
        for k, v in group.items():
            if k in valid and k != "ORIGINAL":
                steps = k.split("+")
                assert int(v["whole_checks"]) == len(steps) and v["rolled_back"] == "1"
                assert sum(map(int, v["step_costs"].split("|"))) == int(v["charged"])
                assert steps[0] in valid


def test_policy_simulation_uses_only_rechecked_candidates():
    eligible = {
        (x["family"], "P" + x["ordinal"])
        for x in receipts("guard")
        if x["after"] == "1"
    }
    rows = receipts("policies", EXT)
    assert len(rows) == len({(r["family"], r["policy"]) for r in rows}) == 8 * 160
    labels = {
        (r["family"], "P" + r["ordinal"]): r["strict"]
        for r in receipts("paired_deltas")
    }
    assert eligible == set(labels)
    selected = Counter()
    for r in rows:
        if r["selected"] == "ORIGINAL":
            assert r["changed"] == "0" and r["delta_strict"] == "IDENTITY"
        else:
            assert (
                r["changed"] == "1"
                and r["delta_strict"] == labels[r["family"], r["selected"]]
            )
            selected[r["policy"], r["delta_strict"]] += 1
    assert selected == {
        ("logit", "0"): 4,
        ("logit", "-1"): 1,
        ("mean", "0"): 1,
        ("mean", "-1"): 1,
        ("S0", "0"): 1,
    }


def test_model_inputs_are_invariant_to_held_out_labels_and_identifiers():
    from scripts.geo006_predict import features

    r = receipts("learning", EXT)[0]
    fields = (
        "family",
        "body",
        "ref",
        "fold",
        "question",
        "blocked",
        "delta_match",
        "delta_strict",
        "S1",
        "S2",
        "S3",
        "S4",
    )
    corrupted = r | {name: "do-not-read" for name in fields}
    for pre in (True, False):
        assert features(r, pre) == features(corrupted, pre)
