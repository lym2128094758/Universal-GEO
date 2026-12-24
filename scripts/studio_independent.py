"""Read exported measurements without importing the application, planner or verifier."""

import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def replay(problem, ops):
    if len(ops) > problem["steps"]:
        return None
    table = {a["id"]: a for a in problem["actions"]}
    credited = set()
    auth = set(problem["authorized"])
    used = set()
    counts = Counter()
    tags = set()
    score = cost = risk = 0
    for step, k in enumerate(ops, 1):
        a = table[k]
        if (
            k in problem["failures"]
            or counts[k] >= a.get("limit", 1)
            or not tags.issuperset(a.get("requires", ()))
            or not auth.issuperset(a.get("evidence", ()))
            or any(
                k in table[x].get("excludes", ()) or x in a.get("excludes", ())
                for x in counts
            )
        ):
            return None
        counts[k] += 1
        cost += a["cost"]
        risk += a["risk"]
        score += a["gain"]
        if cost + problem["spent"] > problem["budget"] or risk > problem["risk_budget"]:
            return None
        tags.difference_update(a.get("invalidates", ()))
        tags.update(a["provides"])
        used.update(a.get("evidence", ()))
        auth.difference_update(problem["revocations"].get(str(step), ()))
        if not used <= auth:
            return None
        for j, b in enumerate(problem["synergy"]):
            if j not in credited and all(m in counts for m in b["members"]):
                score += b["gain"]
                credited.add(j)
    return score, cost, risk


def truth(p):
    todo = [[]]
    best = 0
    while todo:
        path = todo.pop()
        outcome = replay(p, path)
        if outcome:
            best = max(best, outcome[0])
            if len(path) < p["steps"]:
                todo.extend([*path, a["id"]] for a in p["actions"])
    return best


def verify(out):
    records = {}
    calls = rows(out / "01_历史审计/calls.csv")
    assert len({r["call_id"] for r in calls}) == len(calls) == 460
    ok = [r for r in calls if r["returned"] == r["model"]]
    assert (
        len(ok) == 224
        and sum(r["outcome"] == "ERR_PROVIDER_HTTP_429" for r in calls) == 236
    )
    exhausted = [
        r
        for r in ok
        if int(r["completion_tokens"]) > 0
        and r["completion_tokens"] == r["reasoning_tokens"]
    ]
    assert len(exhausted) == 64 and all(
        r["visible_chars"] == "0" and r["finish_reason"] == "length" for r in exhausted
    )

    def estimate(group):
        return sum(
            (int(r["prompt_tokens"] or 0) + 4 * int(r["completion_tokens"] or 0))
            for r in group
        ) / Decimal(1000)

    assert estimate(exhausted) == Decimal("7219.581") and estimate(calls) == Decimal(
        "9944.410"
    )
    assert all(not r["actual_ink"] for r in calls)
    records["ledger"] = {
        "calls": len(calls),
        "estimate": str(estimate(calls)),
        "invoiced": None,
        "no_body": len(exhausted),
    }
    drafts = rows(out / "01_历史审计/最终校准/replay.csv")
    rewards = rows(out / "06_收益/historical.csv")
    assert len(drafts) == len(rewards) == 112
    assert {(r["family"], r["query"], r["arm"]) for r in drafts} == {
        (r["family"], r["query_id"], r["arm"]) for r in rewards
    }
    assert all(
        r["byte_match"] == "True" and r["publication_eligible"] == "False"
        for r in drafts
    )
    assert all(not r["net"] and not r["business"] for r in rewards)
    records["candidates"] = {
        "joined": len(rewards),
        "gates": Counter(r["gate"] for r in rewards),
    }
    cases = [
        json.loads(line)
        for line in (out / "05_规划/instances.jsonl")
        .read_text(encoding="utf8")
        .splitlines()
    ]
    runs = defaultdict(list)
    for row in rows(out / "05_规划/runs.csv"):
        runs[int(row["seed"])].append(row)
    assert len(cases) == len(runs) == 540
    hits = Counter()
    verified = 0
    small = 0
    for case in cases:
        n, _, _, _, seed = case["config"]
        p = case["problem"]
        batch = runs[seed]
        assert len({r["algorithm"] for r in batch}) == len(batch) == 12
        expected = truth(p) if n == 6 else None
        small += n == 6
        for r in batch:
            score, cost, risk = map(int, (r["gain"], r["cost"], r["risk"]))
            assert (score, cost, risk) == replay(p, r["operations"].split()), (
                seed,
                r["algorithm"],
            )
            if expected is not None:
                assert int(r["truth"]) == expected and score <= expected <= int(
                    r["bound"]
                )
                if r["optimal"] == "True":
                    assert score == expected
                hits[r["algorithm"]] += score == expected
            else:
                assert not r["truth"] and not r["true_gap"]
            verified += 1
    assert small == 108
    records["planner"] = {"replayed": verified, "small_truths": small, "hits": hits}
    examples = rows(out / "07_核验/synthetic.csv")
    assert len({(r["id"], r["side"]) for r in examples}) == len(examples) == 1040
    assert all((r["status"] == "PASS") == (r["side"] == "safe") for r in examples)
    freezes = rows(out / "07_核验/freeze.csv")
    assert len(freezes) == 11 and all(
        r["mask_covers_original"] == "True" and r["integrity"] == "MATCH"
        for r in freezes
    )
    records["verification"] = {
        "pairs": len(examples) // 2,
        "repaired_ranges": len(freezes),
    }
    lab = json.loads((out / "08_实验/dense/results.json").read_bytes())
    assert lab["done"] == lab["total"] == len(lab["rows"]) == 40
    assert all(x["exploration_prob"] is None for x in lab["rows"])
    records["retrieval"] = lab["done"]
    research = json.loads((out / "10_学习/training.json").read_bytes())
    assert (
        not research["production"]
        and research["source"] == "SYNTHETIC"
        and all(not v["enabled"] for v in research["quarantine"])
    )
    records["learning"] = research["quality"]
    c = json.loads((out / "04_策略/catalog.json").read_bytes())
    assert (
        len(c["strategies"]) == 18
        and len({r["operation_id"] for r in c["operations"]}) == 62
    )
    records["operations"] = Counter(r["route"] for r in c["operations"])
    b = json.loads((out / "11_自动化测试报告/browser.json").read_bytes())
    assert not b["errors"] and len(b["screens"]) == 15 and len(b["actions"]) >= 14
    assert all(s <= w + 4 for item in b["screens"] for _, w, s in item["bounds"])
    records["browser"] = {"screens": len(b["screens"]), "actions": len(b["actions"])}
    assert len(list(out.glob("*.xlsx"))) == 3
    for book in out.glob("*.xlsx"):
        with ZipFile(book) as z:
            assert z.testzip() is None and "xl/workbook.xml" in z.namelist()
    return records


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    result = verify(Path(sys.argv[1]))
    print(json.dumps(result, indent=2, ensure_ascii=False))
