"""Only invented text and simulated choices. Never load the restricted review batch."""

from copy import deepcopy
from pathlib import Path

import pytest

from geo.experiments import geo007_blind as b
from scripts import geo007_blind as cli


def filled(ballot):
    assert ballot["mode"] == "FICTION_ONLY"
    ballot["reviewer"] = "local_" + ballot["seat"]
    for row in ballot["rows"]:
        for item in row["items"]:
            for choice in item["judgments"].values():
                choice.update(value=b.UNKNOWN, basis="fictional exercise")
    return ballot


def pair():
    batch = cli.fiction()
    keys = [b.issue(batch, s) for s in ("A", "B")]
    forms = [filled(b.packet(batch, k)) for k in keys]
    return batch, keys, forms


def test_round_trip_and_scope(tmp_path):
    work = tmp_path.resolve() / "fiction"

    def run(action):
        return cli.workflow(cli.fiction(), work, action)

    run("draft")
    with pytest.raises(ValueError, match="input"):
        run("issue")
    cli.checkpoint(work / "checked-cuts.json", cli.read(work / "proposed-cuts.json"))
    run("issue")
    first = cli.read(work / "blank-A.json")
    run("issue")
    assert first == cli.read(work / "blank-A.json")
    for s in ("A", "B"):
        form = filled(cli.read(work / f"blank-{s}.json"))
        if s == "B":
            single = next(x for x in form["rows"] if len(x["items"]) == 2)
            single["items"][1]["judgments"]["answer_correct"]["value"] = "NO"
        cli.checkpoint(work / f"return-{s}.json", form)
    partial = run("compare")
    assert partial["pending_fields"] == 1 and partial["arbitration_ballots"] == 0
    c = cli.read(work / "blank-C.json")
    assert len(c["rows"]) == 1 and len(c["rows"][0]["items"]) == 1
    assert c["rows"][0]["items"][0]["judgments"] == {
        "answer_correct": {"value": "", "basis": ""}
    }
    assert "fictional exercise" not in str(c) and "local_" not in str(c)
    with pytest.raises(ValueError, match="input"):
        run("finalize")
    c = filled(c)
    c["rows"][0]["items"][0]["judgments"]["answer_correct"]["value"] = "NO"
    cli.checkpoint(work / "return-C.json", c)
    final = run("finalize")
    assert final["pending_fields"] == 0 and final["arbitration_ballots"] == 1
    assert final["groups"]["fiction_beta"]["fields"]["answer_correct"]["final"] == {
        "NO": 1,
        "YES": 0,
        "UNKNOWN": 2,
    }
    private = cli.read(work / "private-final.json")
    assert (
        len(private) == 6 * len(b.FIELDS)
        and sum(x["origin"] == "C" for x in private) == 1
    )
    assert len(cli.read(work / "private-differences.json")) == 1
    assert run("finalize") == final


def test_no_votes_no_fabrication():
    report = b.summarize(cli.fiction())
    assert report["human_status"] == report["causal_adoption"] == "UNKNOWN"
    for group in report["groups"].values():
        for row in group["fields"].values():
            assert (
                row["raw_agreement"]
                == row["binary_agreement"]
                == row["kappa"]
                == "UNKNOWN"
            )
            assert row["final_n"] == row["binary_n"] == row["paired_claims"] == 0
            assert row["final"]["UNKNOWN"] == group["claims"]


def test_packet_minimizes_context_and_uses_independent_randomization(monkeypatch):
    calls = []

    def shuffle(self, ids):
        calls.append(len(ids))
        if len(calls) == 1:
            ids.reverse()

    monkeypatch.setattr(b.secrets.SystemRandom, "shuffle", shuffle)
    batch = cli.fiction()
    batch["materials"]["0"].update(
        family="hidden", method="hidden", model="hidden", historical_score="hidden"
    )
    a, c = [b.packet(batch, b.issue(batch, s)) for s in ("A", "B")]
    assert calls == [5, 5] and a["rows"][0]["context"] != c["rows"][0]["context"]
    assert {r["code"] for r in a["rows"]}.isdisjoint(r["code"] for r in c["rows"])
    assert "hidden" not in str(a) and "fiction_alpha" not in str(a)
    assert not {"id", "binding", "nonce", "order"} & a.keys()


@pytest.mark.parametrize(
    "change",
    [
        "seat",
        "version",
        "mode",
        "duplicate",
        "drop",
        "extra",
        "order",
        "passages",
        "claim",
        "empty",
        "note",
        "option",
        "missing",
        "source",
    ],
)
def test_reject_tampering_and_partial_votes(change):
    batch, keys, forms = pair()
    a = forms[0]
    row = a["rows"][0]
    item = row["items"][0]
    q = item["judgments"]["answer_complete"]
    if change in {"seat", "version", "mode"}:
        a[change] = "RESTRICTED"
    elif change == "duplicate":
        a["rows"][1] = row
    elif change == "drop":
        a["rows"].pop()
    elif change == "extra":
        row["method"] = "leak"
    elif change == "order":
        a["rows"].reverse()
    elif change == "passages":
        row["context"]["passages"].reverse()
    elif change == "claim":
        item["claim"]["text"] = "forged"
    elif change == "empty":
        q["value"] = ""
    elif change == "note":
        q["basis"] = " "
    elif change == "option":
        q["value"] = "MAYBE"
    elif change == "missing":
        item["judgments"].pop("condition_omitted")
    elif change == "source":
        row["context"]["response"]["source"] = "S9"
    with pytest.raises(ValueError):
        b.compare(batch, keys, forms)


def test_no_stale_or_overbroad_adjudication():
    batch, keys, forms = pair()
    with pytest.raises(ValueError, match="scope"):
        b.issue(batch, "C", {})
    forms[1]["rows"][0]["items"][0]["judgments"]["reference_conflict"]["value"] = "NO"
    _, _, disputes = b.compare(batch, keys, forms)
    ck = b.issue(batch, "C", disputes)
    ck["parents"] = b.digest(forms)
    c = filled(b.packet(batch, ck, disputes))
    c["reviewer"] = "LOCAL_B"
    with pytest.raises(ValueError, match="adjudicator"):
        b.summarize(batch, keys, forms, (ck, c))
    c["reviewer"] = "local_C"
    copy = deepcopy(c)
    copy["rows"][0]["items"][0]["judgments"]["answer_correct"] = {
        "value": "NO",
        "basis": "outside scope",
    }
    with pytest.raises(ValueError, match="claim or field"):
        b.summarize(batch, keys, forms, (ck, copy))
    forms[1]["rows"][0]["items"][0]["judgments"]["reference_conflict"]["basis"] = (
        "revised"
    )
    with pytest.raises(ValueError, match="stale"):
        b.summarize(batch, keys, forms, (ck, c))
    forms[0]["reviewer"] = "LOCAL_b"
    with pytest.raises(ValueError, match="same reviewer"):
        b.compare(batch, keys, forms)


def test_unsupported_source_and_unobserved_answer():
    context = cli.fiction()["materials"]["0"]
    claim = context["claims"][0]
    context["response"]["source"] = "S2"
    with pytest.raises(ValueError, match="wrong quote"):
        b.check_value(context, claim, "quote_located", "YES")
    context["response"]["source"] = "S9"
    with pytest.raises(ValueError, match="unresolved"):
        b.check_value(context, claim, "source_correct", "YES")
    context["observed"] = False
    with pytest.raises(ValueError, match="unobserved"):
        b.check_value(context, claim, "answer_correct", "NO")
    b.check_value(context, claim, "answer_correct", "UNKNOWN")
    context["observed"] = True
    with pytest.raises(ValueError, match="empty answer"):
        b.check_value(context, b.claims("")[0], "answer_correct", "YES")


@pytest.mark.parametrize("cuts", [[0], [3], [2, 1], [1, 1], [True], ["1"]])
def test_boundary_rejections(cuts):
    with pytest.raises(ValueError):
        b.claims("甲乙丙", cuts)


def test_splits_preserve_exact_text_and_positions():
    text = " 甲。乙；丙 "
    assert "".join(x["text"] for x in b.claims(text)) == text
    assert [x["text"] for x in b.claims(text, [3])] == [" 甲。", "乙；丙 "]
    assert b.claims(" ")[0]["empty"]
    with pytest.raises(ValueError, match="duplicate key"):
        b.loads('{"foo":{"yes":1,"yes":0}}')


def test_two_denominators_and_exact_kappa():
    pairs = [
        ("YES", "YES"),
        ("YES", "NO"),
        ("NO", "NO"),
        ("UNKNOWN", "UNKNOWN"),
        ("YES", "UNKNOWN"),
    ]
    x = b.agreement(pairs, ["YES", "UNKNOWN", "NO", "UNKNOWN", "NO"])
    assert x["raw_agreement"] == 3 / 5 and x["binary_agreement"] == 2 / 3
    assert x["disputes"] == 2 and x["binary_n"] == 3 and x["kappa"] == "2/5"
    assert x["matrix_ab"]["YES"]["UNKNOWN"] == 1
    assert x["final_n"] == 3 and x["final"]["UNKNOWN"] == 2
    assert b.agreement([("YES", "YES")], ["YES"])["kappa"] == "UNKNOWN"
    assert b.agreement([("YES", "NO"), ("NO", "YES")], ["UNKNOWN"] * 2)["kappa"] == "-1"


def test_private_pin_and_output_guards(tmp_path):
    folder = tmp_path.resolve() / "fiction"
    batch = cli.fiction()
    cli.workflow(batch, folder, "audit")
    batch["materials"]["2"]["question"] = "changed"
    with pytest.raises(ValueError, match="checkpoint"):
        cli.workflow(batch, folder, "audit")
    with pytest.raises(ValueError, match="directory"):
        cli.workflow(batch, cli.ROOT / "research", "audit")
    with pytest.raises(ValueError, match="directory"):
        cli.workflow(batch, Path("relative"), "audit")


def test_aggregate_and_public_cohorts():
    classes = cli.public_slots()
    assert len(classes) == 33 and len(set(classes.values())) == 30
    assert len({v for k, v in classes.items() if k[1] >= 0}) == 18
    r = cli.practice()
    assert r["mode"] == "FICTION_ONLY" and r["human_status"] == "UNKNOWN"
    assert r["primary_ballots"] == 2 and r["arbitration_ballots"] == 1
    assert (
        r["groups"]["fiction_alpha"]["fields"]["reference_conflict"]["final"]["YES"]
        == 1
    )
    assert (
        sum(f["disputes"] for g in r["groups"].values() for f in g["fields"].values())
        == 4
    )
    assert not any(
        k in str(r) for k in ("reviewer", "fiction_A", "basis", "S1", "月舟站")
    )
    assert r == cli.read(cli.RESULTS / "core-research007" / "blind_practice.json")


def fiction_workflow(work, *, dispute):
    def call(action):
        return cli.workflow(cli.fiction(), work, action)

    call("draft")
    cli.checkpoint(work / "checked-cuts.json", cli.read(work / "proposed-cuts.json"))
    call("issue")
    for seat in ("A", "B"):
        form = filled(cli.read(work / f"blank-{seat}.json"))
        if seat == "B" and dispute:
            form["rows"][0]["items"][0]["judgments"]["reference_conflict"]["value"] = (
                "NO"
            )
        cli.checkpoint(work / f"return-{seat}.json", form)
    return call


@pytest.mark.parametrize("field", ["reviewer", "basis"])
def test_locked_arbitration_cannot_be_replaced_with_same_verdict(tmp_path, field):
    work = tmp_path.resolve() / "fiction"
    call = fiction_workflow(work, dispute=True)
    call("compare")
    third = filled(cli.read(work / "blank-C.json"))
    cli.checkpoint(work / "return-C.json", third)
    result = call("finalize")
    assert call("finalize") == result
    if field == "reviewer":
        third["reviewer"] = "fiction_alternate"
    else:
        third["rows"][0]["items"][0]["judgments"]["reference_conflict"]["basis"] = (
            "changed"
        )
    (work / "return-C.json").write_text(cli.json.dumps(third), encoding="utf8")
    with pytest.raises(ValueError):
        call("finalize")


@pytest.mark.parametrize("change", ["blank", "key_and_return"])
def test_issue_lock_must_match_original_assignment(tmp_path, change):
    work = tmp_path.resolve() / "fiction"
    call = fiction_workflow(work, dispute=False)
    if change == "blank":
        path = work / "blank-A.json"
        form = cli.read(path)
        form["rows"].reverse()
        path.write_text(cli.json.dumps(form), encoding="utf8")
    else:
        batch = cli.fiction()
        key = b.issue(batch, "A")
        new = b.packet(batch, key)
        for name, data in (
            ("key-A", key),
            ("blank-A", deepcopy(new)),
            ("return-A", filled(new)),
        ):
            (work / f"{name}.json").write_text(cli.json.dumps(data), encoding="utf8")
    with pytest.raises(ValueError):
        call("compare")


def test_no_disputes_rejects_extraneous_adjudication(tmp_path):
    work = tmp_path.resolve() / "fiction"
    call = fiction_workflow(work, dispute=False)
    report = call("compare")
    assert report["pending_fields"] == 0 and not (work / "blank-C.json").exists()
    cli.checkpoint(work / "return-C.json", {"seat": "C", "mode": "FICTION_ONLY"})
    with pytest.raises(ValueError):
        call("finalize")


def test_dispute_presentation_does_not_encode_order_chosen_by_reviewer():
    batch, keys, forms = pair()
    row = forms[0]["rows"][0]
    i = keys[0]["order"][0]
    item = row["items"][0]
    for f in ("condition_omitted", "answer_correct"):
        item["judgments"][f]["value"] = "NO"
    item["judgments"] = dict(reversed(item["judgments"].items()))
    _, _, disputes = b.compare(batch, keys, forms)
    assert disputes == {(i, 0): ["answer_correct", "condition_omitted"]}
