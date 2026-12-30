"""GEO007 local blind review. Only aggregate diagnostics go to stdout."""

import argparse
import csv
import hashlib
import json
import os
import re
from copy import deepcopy
from pathlib import Path

from geo.experiments.geo007_blind import (
    UNKNOWN,
    claims,
    compare,
    digest,
    issue,
    loads,
    material,
    packet,
    require,
    summarize,
    verify,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "research" / "results"


def read(path):
    require(path.is_file() and not path.is_symlink(), "input unavailable")
    return loads(path.read_text(encoding="utf-8-sig"))


def checkpoint(path, content):
    require(not path.is_symlink(), "linked output")
    try:
        with path.open("x", encoding="utf8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
    except FileExistsError:
        require(digest(read(path)) == digest(content), "existing checkpoint differs")


def public_slots():
    def rows(name):
        with (RESULTS / name).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    old = rows("geo001-round1/pick_failures.csv")
    paired = rows("geo001-round2/paired.csv")
    slots = {(x["family"], -1) for x in old} | {
        (x["family"], int(x["ordinal"])) for x in paired
    }
    require(len(old) == 12 and len(paired) == 21 and len(slots) == 33, "public cohort")
    classes = rows("geo001-round2/paired_requests.csv")
    result = {
        (x["family"], int(x["ordinal"])): (x["family"], int(x["request_class"]))
        for x in classes
    }
    result.update({(x["family"], -1): (x["family"], -1) for x in old})
    require(
        len(classes) == 21
        and result.keys() == slots
        and len(set(result.values())) == 30,
        "request classes",
    )
    return result


def audit(source, cache, sha256):
    # The old serializer and validator are pure functions. No inference entry point.
    from scripts.autonomous_models192 import SECOND_PIN
    from scripts.geo006_paired import prompt_spec, validate_cached

    lock = source.parent / "selection-lock.json"
    require(hashlib.sha256(lock.read_bytes()).hexdigest() == sha256, "selection lock")
    run = read(source / "run.json")
    masked = read(source / "masked.json")
    mapping = read(source / "mapping.json")
    history = read(source / "frozen-historical.json")
    require(
        run["lock"] == sha256
        and run["jobs"]
        == [[x["family"], x["ordinal"], x["article"], x["receipt"]] for x in mapping],
        "old job binding",
    )
    classes = public_slots()
    require(
        len(mapping) == 33
        and all(type(x["ordinal"]) is int for x in mapping)
        and {(x["family"], x["ordinal"]) for x in mapping} == classes.keys(),
        "slot drift",
    )
    cases = {}
    for x in masked:
        content = {k: v for k, v in x.items() if k not in ("binding", "id")}
        code = digest([sha256, content], legacy=True)[:20]
        require(
            code == x["id"]
            and code not in cases
            and x["binding"] == digest(["geo006-blind-1", code, content], legacy=True),
            "old material binding",
        )
        cases[code] = material(x)
    require(
        len(cases) == 30 and set(cases) == {x["id"] for x in mapping},
        "wrong material count",
    )
    require(
        len(history) == 30
        and set(history) == {x["receipt"] for x in mapping}
        and sum(v is None for v in history.values()) == 9,
        "request ledger",
    )
    receipts = {}
    equivalence = {}
    by_code = {x["id"]: x for x in masked}
    groups = {}
    for x in mapping:
        key = x["receipt"]
        i = x["id"]
        require(
            re.fullmatch("[a-f0-9]{64}", key) and receipts.setdefault(key, i) == i,
            "receipt identity",
        )
        group = classes[x["family"], x["ordinal"]]
        require(equivalence.setdefault(group, key) == key, "equivalence drift")
        folder = source if history[key] is None else cache / "answers"
        record = read(folder / (key + ".json"))
        case = by_code[i]
        _, spec = prompt_spec(case["question"], case["passages"], SECOND_PIN)
        response = validate_cached(record, spec)
        require(
            record["key"] == key
            and x["response"] == record["digest"]
            and history[key] in (None, record["digest"])
            and response["raw"] == case["response"]
            and response["status"] == case["observation"],
            "response binding",
        )
        parsed = cases[i]["response"]
        src = parsed["source"].strip()
        quote = parsed["quote"].strip().encode()
        pos = case["passages"].get(src, "").encode().find(quote) if quote else -1
        section = x["section"]
        require(
            (section is None) == (src not in case["passages"])
            and (section or "").startswith("T") == (src in case["targets"])
            and x["quote_byte_start"] == (pos if pos >= 0 else None)
            and x["quote_byte_end"] == (pos + len(quote) if pos >= 0 else None),
            "source mapping",
        )
    for name, historical, expected in (
        ("historical_mismatch", True, 12),
        ("paired_retest", False, 18),
    ):
        rows = [x for x in mapping if (x["ordinal"] == -1) == historical]
        ids = sorted({x["id"] for x in rows})
        require(
            len(ids) == expected
            and len({x["family"] for x in rows}) == (12 if historical else 9),
            "subset",
        )
        groups[name] = {"slots": len(rows), "ids": ids}
    require(
        not set(groups["historical_mismatch"]["ids"])
        & set(groups["paired_retest"]["ids"]),
        "overlapping cohorts",
    )
    return {
        "mode": "RESTRICTED",
        "materials": cases,
        "groups": groups,
        "pin": digest([run, masked, mapping, history]),
    }


def fiction():
    # Independent, intentionally fictional training examples. No external inputs.
    examples = [
        ("月舟站几点开门？", "九时", "月舟站九时开门。", "九时", "九时开门"),
        ("月舟站哪天闭馆？", "周二", "月舟站周一闭馆。", "周一", "周一闭馆"),
        (
            "谁可领取星票？",
            "持蓝卡的成人",
            "仅持蓝卡的成人可领取星票。",
            "成人",
            "成人可领取星票",
        ),
        ("灯塔几层？", "四层", "灯塔有四层。", "四层。顶层开放。", "四层"),
        ("云桥何时维修？", "未定", "日期未定。", "", ""),
    ]
    cases = {}
    for n, (q, ref, text, answer, quote) in enumerate(examples):
        cases[str(n)] = material(
            {
                "question": q,
                "references": [ref],
                "targets": ["S1"],
                "passages": {"S1": text, "S2": "蓝鲸车站明日休息。"},
                "observation": "complete",
                "response": json.dumps(
                    {"answer": answer, "quote": quote, "source": "S1" if quote else ""}
                ),
            }
        )
    return {
        "mode": "FICTION_ONLY",
        "materials": cases,
        "groups": {
            "fiction_alpha": {"slots": 3, "ids": ["0", "1", "2"]},
            "fiction_beta": {"slots": 3, "ids": ["3", "4"]},
        },
    }


def practice():
    batch = fiction()
    keys = [issue(batch, s) for s in ("A", "B")]
    ballots = []
    for key in keys:
        ballot = packet(batch, key)
        ballot["reviewer"] = "fiction_" + key["seat"]
        for idx, row in zip(key["order"], ballot["rows"], strict=True):
            for n, item in enumerate(row["items"]):
                for f, choice in item["judgments"].items():
                    value = (
                        "NO"
                        if f in ("condition_omitted", "reference_conflict")
                        else "YES"
                    )
                    if idx == "1" and f == "reference_conflict":
                        value = "YES"
                    if idx == "2" and f in (
                        "answer_correct",
                        "answer_complete",
                        "condition_omitted",
                    ):
                        value = "YES" if f == "condition_omitted" else "NO"
                        if key["seat"] == "B" and f != "answer_complete":
                            value = UNKNOWN
                    if idx == "3" and n and f in ("answer_correct", "supports_claim"):
                        value = "NO" if key["seat"] == "A" else "YES"
                    if idx == "4":
                        value = "NO" if f == "answers_question" else UNKNOWN
                    choice.update(value=value, basis="虚构题的练习选项，非真人意见")
        ballots.append(ballot)
    _, _, disputes = compare(batch, keys, ballots)
    ck = issue(batch, "C", disputes)
    ck["parents"] = digest(ballots)
    c = packet(batch, ck, disputes)
    c["reviewer"] = "fiction_C"
    for row in c["rows"]:
        for item in row["items"]:
            for f, x in item["judgments"].items():
                x.update(
                    value="YES" if f == "condition_omitted" else "NO",
                    basis="练习用复核选项",
                )
    return summarize(batch, keys, ballots, (ck, c))


def key_for(path, batch, seat, disputes=None, ballots=None):
    if path.exists():
        key = read(path)
    else:
        key = issue(batch, seat, disputes)
        if ballots is not None:
            key["parents"] = digest(ballots)
        checkpoint(path, key)
    require(
        key["seat"] == seat and (ballots is None or key["parents"] == digest(ballots)),
        "seat drift",
    )
    return key


def assignment(batch, work, seat, *, issue_now, disputes=None, ballots=None):
    """Once issued, both the private key and the exact blank are immutable."""
    kp = work / f"key-{seat}.json"
    bp = work / f"blank-{seat}.json"
    lock = work / f"assignment-{seat}.json"
    create = issue_now and not lock.exists()
    key = key_for(kp, batch, seat, disputes, ballots) if create else read(kp)
    require(
        key["seat"] == seat
        and (ballots is None or key.get("parents") == digest(ballots)),
        "assignment drift",
    )
    blank = packet(batch, key, disputes)
    seal = {"digest": digest([key, blank])}
    if create:
        checkpoint(bp, blank)
        checkpoint(lock, seal)
    require(
        read(lock) == seal and digest(read(bp)) == digest(blank), "assignment drift"
    )
    return key


def workflow(batch, work, action):
    require(
        work.is_absolute()
        and not work.drive.startswith(chr(92) * 2)
        and not work.resolve().is_relative_to(ROOT)
        and work == work.resolve()
        and not work.is_symlink(),
        "external private directory required",
    )
    work.mkdir(parents=True, exist_ok=True)
    checkpoint(work / "pin.json", {"mode": batch["mode"], "digest": digest(batch)})
    if action == "audit":
        return summarize(batch)
    plan = {
        i: [x["end"] for x in m["claims"][:-1]] for i, m in batch["materials"].items()
    }
    if action == "draft":
        checkpoint(work / "proposed-cuts.json", plan)
        return summarize(batch)
    batch = deepcopy(batch)
    approved = read(work / "checked-cuts.json")
    require(
        type(approved) is dict
        and set(approved) == set(plan)
        and all(type(x) is list for x in approved.values()),
        "claim plan scope",
    )
    for i, m in batch["materials"].items():
        m["claims"] = claims(m["response"]["answer"], approved[i])
    require(action in ("issue", "compare", "finalize"), "invalid workflow stage")
    keys = []
    for seat in ("A", "B"):
        keys.append(assignment(batch, work, seat, issue_now=action == "issue"))
    require(keys[0]["nonce"] != keys[1]["nonce"], "reused seat nonce")
    if action == "issue":
        return summarize(batch)
    ballots = [read(work / f"return-{s}.json") for s in ("A", "B")]
    left, right, disputes = compare(batch, keys, ballots)
    checkpoint(work / "primary-lock.json", {"digest": digest(ballots)})
    checkpoint(
        work / "private-differences.json",
        [
            {
                "id": i,
                "claim_index": n,
                "field": f,
                "A": left[i, n, f],
                "B": right[i, n, f],
            }
            for (i, n), fields in disputes.items()
            for f in fields
        ],
    )
    arbitration = None
    if disputes:
        ck = assignment(
            batch,
            work,
            "C",
            issue_now=action == "compare",
            disputes=disputes,
            ballots=ballots,
        )
        if action == "finalize":
            arbitration = (ck, read(work / "return-C.json"))
    else:
        require(
            not any(
                (work / f"{name}-C.json").exists()
                for name in ("key", "blank", "assignment", "return")
            ),
            "unsolicited arbitration",
        )
    result = summarize(batch, keys, ballots, arbitration)
    if action == "finalize":
        # Freeze the full decision including the adjudicator and basis, even
        # when two submissions would yield identical aggregate values.
        checkpoint(
            work / "final-lock.json", {"digest": digest([keys, ballots, arbitration])}
        )
        third = verify(batch, *arbitration, disputes) if arbitration else {}
        checkpoint(
            work / "private-final.json",
            [
                {
                    "id": i,
                    "claim_index": n,
                    "field": f,
                    "value": v if v == right[i, n, f] else third[i, n, f],
                    "origin": "AB" if v == right[i, n, f] else "C",
                }
                for (i, n, f), v in left.items()
            ],
        )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action", choices=("practice", "audit", "draft", "issue", "compare", "finalize")
    )
    p.add_argument("--source", type=Path)
    p.add_argument("--cache", type=Path)
    p.add_argument("--sha256")
    p.add_argument("--work", type=Path)
    p.add_argument("--fiction", action="store_true")
    args = p.parse_args()
    if args.action == "practice":
        require(
            not any((args.source, args.cache, args.sha256, args.work)),
            "practice takes no data",
        )
        result = practice()
    else:
        require(args.work, "private work folder required")
        if args.fiction:
            require(
                not any((args.source, args.cache, args.sha256)), "fiction takes no data"
            )
            batch = fiction()
        else:
            require(
                args.source and args.cache and args.sha256,
                "supply audited local inputs",
            )
            require(
                args.work == args.source.resolve().parent.parent / "geo007" / "blind",
                "restricted batch path",
            )
            batch = audit(args.source, args.cache, args.sha256)
        result = workflow(batch, args.work, args.action)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
