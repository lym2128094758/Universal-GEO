"""Offline six-mechanism counterexamples and historical development planner comparison."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check
from geo.studio.engine_v3_lab import measure
from geo.studio.engine_v4_oava import render_oava
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_plan import attempt, compare, recover, snapshot


def cases(prefix):
    office = prefix + "文献服务中心"
    alias = prefix + "中心"
    site = prefix + "阅览室"
    a = prefix + "甲机"
    b = prefix + "乙机"
    s = f"{office}简称{alias}。"
    first = f"{alias}提供周末预约。"
    full = f"{office}提供周末预约。"
    common = f"{site}配有二十个座位。"
    source = f"{office}预约说明来源为《办事手册》。"
    ask = f"{office}提供什么？"
    q = f"{site}配有多少个座位？"
    yield (
        "subject",
        s + first + common + source,
        [ask, q],
        ["提供周末预约。", common],
        [
            ("expand_alias", first, full),
            ("E06", full, 0),
            ("move_source", source, full),
        ],
    )
    condition = f"{site}仅在周一接受预约。"
    audience = "预约对象仅限持证居民。"
    merged = f"{site}仅在周一接受预约，预约对象仅限持证居民。"
    yield (
        "condition",
        common + condition + audience + s,
        [f"{site}何时接受预约？", q],
        ["预约对象仅限持证居民。", common],
        [
            ("bind", condition + audience, merged),
            ("bullet", merged, common),
            ("E06", merged, 0),
        ],
    )
    row_a = f"{a}在节能模式下功率为100瓦。"
    row_b = f"{b}在标准模式下功率为200瓦。"
    env = f"{a}和{b}的测量环境均为室温25℃。"
    yield (
        "parameter",
        common + row_a + row_b + s + env,
        [f"{a}在节能模式下功率为多少瓦？", f"{b}在标准模式下功率为多少瓦？"],
        [row_a, row_b],
        [
            ("table", row_a, row_b),
            ("move_source", env, "|" + row_b + "|"),
            ("E06", row_a, 0),
        ],
    )
    yield (
        "source",
        common + full + s + source,
        [ask, q],
        [full, common],
        [("lead", full, None), ("move_source", source, full), ("E06", full, 0)],
    )
    referent = "该中心提供周末预约。"
    yield (
        "referent",
        s + referent + common + source,
        [ask, q],
        ["提供周末预约。", common],
        [("resolve", referent, full), ("lead", full, None), ("E06", full, 0)],
    )
    yield (
        "layout",
        s + full + source + common,
        [ask, q],
        [full, common],
        [("multi", full, common), ("E06", full, 0), ("E06", common, 1)],
    )


def build(t, qs, step):
    op, first, second = step

    def find(value):
        if t.count(value) != 1:
            raise ValueError("ambiguous or missing evidence")
        a = t.index(value)
        return a, a + len(value)

    span = find(first)
    targets = []
    ranges = [span]
    if op in ("expand_alias", "bind", "resolve", "move_source"):
        if op == "move_source":
            u = t.replace(first, "", 1)
            find(second)
            v = u.replace(second, second + "\n\n" + first, 1)
        else:
            v = t.replace(first, second, 1)
        code = "rewrite"
    else:
        if op in ("table", "bullet", "multi"):
            ranges = sorted([span, find(second)])
        if op == "E06":
            targets = [qs[second]]
        code = op
        v = render_oava(t, code, ranges, targets[0] if targets else "")
    return {"operation": code, "ranges": ranges, "targets": targets, "text": v}


def scenario(case, relation):
    name, text, qs, anchors, sequence = case
    baseline = [r["value"] for r in measure(text, qs, anchors)]
    state = root = snapshot(text, qs, anchors, baseline)

    def grant():
        return Scope(fingerprint(text), True, True, True)

    chain = []
    admitted = True
    remaining = 512
    for step in sequence:
        edit = build(state["text"], qs, step)
        row = attempt(
            text, state, qs, anchors, baseline, edit, grant, relation, remaining
        )
        row["request"] = step[0]
        row["ancestor_ok"] = admitted
        admitted = admitted and row["can_extend"]
        row["path_eligible"] = admitted
        row["layout_only"] = "".join(state["text"].split()) == "".join(
            edit["text"].split()
        )
        chain.append(row)
        remaining = row["remaining"]
        state = row["after"]
    recover(text, chain)
    return {
        "case": name,
        "root": root,
        "questions": qs,
        "anchors": anchors,
        "steps": chain,
        "production": False,
    }


def write(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def verify(data):
    root = data["root"]["text"]
    for i, n in enumerate(data["nodes"]):
        path = [data["events"][j] for j in n["chain"]]
        if not all(
            x["can_extend"]
            and x["whole"] == "PASS"
            and x["inspect"]["qualification"]["recommend"]
            and not x["production"]
            for x in path
        ):
            raise ValueError("ineligible path")
        recover(root, path)
        if (path[-1]["after"]["hash"] if path else fingerprint(root)) != n["hash"] or n[
            "cost"
        ] != sum(r["delta_cost"] for r in path):
            raise ValueError("invalid checkpoint")
        for j in n["next"].values():
            if data["nodes"][j]["depth"] != n["depth"] + 1:
                raise ValueError("invalid edge")
    if data["methods"]["dp"] != data["methods"]["enumerate"]:
        raise ValueError("optimality")


def positive_controls():
    for names, attribute, figures, unit in [
        (("春林通票", "明湖通票", "齐云通票"), "价格", (270, 380, 490), "元"),
        (("金桥设备", "西林设备", "明岚设备"), "功率", (110, 230, 370), "瓦"),
        (("星桥线路", "绿湖线路", "白塔线路"), "长度", (15, 27, 38), "公里"),
    ]:
        statements = [
            f"{x}{attribute}为{value}{unit}。"
            for x, value in zip(names, figures, strict=True)
        ]
        qs = [f"{x}{attribute}是多少{unit}？" for x in names]
        yield "".join(statements), qs


def run(base, out, public):
    from geo.studio.fix001_qa import relation

    out.mkdir(exist_ok=True, parents=True)
    private = out / "paths"
    private.mkdir(exist_ok=True)
    f = next(base.glob("GEO-ENGINE-V3/18_*/sealed/design.json"))

    def digest(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    manifest = {
        str(p): digest(p)
        for p in [
            f,
            Path(__file__),
            *(
                Path("src/geo/studio") / ("fix001_" + k + ".py")
                for k in ("plan", "eligibility", "proof", "qa")
            ),
        ]
    }
    lock = out / "versions.json"
    if lock.exists() and json.loads(lock.read_text(encoding="utf8")) != manifest:
        raise ValueError("changed run, choose new output")
    lock.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf8")

    def cached(k, generate):
        path = private / (k + ".json")
        if (out / "STOP").exists():
            raise RuntimeError("stopped")
        if not path.exists():
            result = generate()
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(result, ensure_ascii=False), encoding="utf8")
            tmp.replace(path)
        return json.loads(path.read_text(encoding="utf8"))

    counts = Counter()
    methods = []
    transitions = []
    nodes = []
    experiments = []

    def record(k, cohort, t, qs):
        def create():
            return compare(
                t,
                qs,
                lambda: Scope(fingerprint(t), True, True, True),
                relation=relation,
            )

        data = cached(k, create)
        if data["root"]["text"] != t or data["questions"] != qs:
            raise ValueError("input")
        verify(data)
        edges = data["events"]
        print(k, len(data["nodes"]), len(edges), flush=True)
        for edge, event in enumerate(edges):
            parent = data["nodes"][event["parent"]]
            previous = (
                edges[parent["chain"][-1]]["after"]["text"] if parent["chain"] else t
            )
            proof = event["inspect"]
            operation = event["operation"]
            markers = sum(("问：" + q + "\n答：") in previous for q in qs)
            # Counterfactual only, never fed into the solver.
            narrow = (
                check(previous, event["after"]["text"], event["targets"])[0]
                if operation == "E06" and markers
                else "UNTESTED"
            )
            transitions.append(
                {
                    "cohort": cohort,
                    "family": k,
                    "edge": edge,
                    "parent": event["parent"],
                    "round": parent["depth"] + 1,
                    "op": operation,
                    "bound": int(event["bound"]),
                    "prior_qa": markers,
                    "proof": proof["proof"]["state"],
                    "wp": int(proof["wp13"]),
                    "gate": proof["gate"],
                    "why": proof["gate_reason"],
                    "root_gate": event["whole"],
                    "narrow": narrow,
                    "eligible": int(event["can_extend"]),
                    "production": 0,
                }
            )
        for m, i in data["methods"].items():
            n = data["nodes"][i]
            ops = [edges[j]["operation"] for j in n["chain"]]
            methods.append(
                {
                    "cohort": cohort,
                    "family": k,
                    "method": m,
                    "states": len(data["nodes"]),
                    "attempts": len(edges),
                    "idx": i,
                    "rounds": n["depth"],
                    "cost": n["cost"],
                    "gain": n["score"],
                    "worst": n["worst"],
                    "path": "|".join(ops),
                    "layout_only": int(bool(ops) and set(ops) == {"seam"}),
                    "production": 0,
                }
            )
        for i, n in enumerate(data["nodes"]):
            state = edges[n["chain"][-1]]["after"] if n["chain"] else data["root"]
            nodes.append(
                {
                    "cohort": cohort,
                    "family": k,
                    "idx": i,
                    "depth": n["depth"],
                    "cost": n["cost"],
                    "blocks": len(state["blocks"]),
                    "located": len(state["locations"]),
                    "gain": n["score"],
                    "worst": n["worst"],
                    "next_states": len(n["next"]),
                    "production": 0,
                }
            )

    for i, prefix in enumerate(("云川", "岭南"), 1):
        for j, case in enumerate(cases(prefix), 1):
            k = f"S{i}{j}"
            report = cached("path-" + k, lambda case=case: scenario(case, relation))
            recover(case[1], report["steps"])
            for n, event in enumerate(report["steps"], 1):
                result = event["inspect"]
                after = event["after"]
                experiments.append(
                    {
                        "family": k,
                        "case": case[0],
                        "round": n,
                        "op": event["request"],
                        "contract": event["operation"],
                        "layout_only": int(event["layout_only"]),
                        "cost": event["delta_cost"],
                        "remaining": event["remaining"],
                        "blocks": len(after["blocks"]),
                        "locations": len(after["locations"]),
                        "evidence": sum(bool(x) for x in after["evidence"]),
                        "gain": after["score"],
                        "worst": after["worst"],
                        "proof": result["proof"]["state"],
                        "reason": "|".join(result["proof"]["reasons"]),
                        "gate": result["gate"],
                        "root_gate": event["whole"],
                        "level": result["qualification"]["level"],
                        "ancestor_ok": int(event["ancestor_ok"]),
                        "path_eligible": int(event["path_eligible"]),
                        "production": 0,
                    }
                )
            record(k, "constructed", case[1], case[2])
    for i, (text, qs) in enumerate(positive_controls(), 1):
        record(f"P{i}", "explicit", text, qs)
    for doc in json.loads(f.read_text(encoding="utf8")):
        counts[doc["sector"]] += 1
        if counts[doc["sector"]] > 4:
            continue
        record(doc["id"], "history", doc["text"], doc["questions"])
    if len(methods) != 39 * 11 or len(experiments) != 36:
        raise ValueError("incomplete")
    for name, rows in [
        ("methods", methods),
        ("states", nodes),
        ("edges", transitions),
        ("interactions", experiments),
    ]:
        for folder in [out, public]:
            write(folder / ("fix08-" + name + ".csv"), rows)


def recount(folder):
    """No raw data needed. Check links, permissions and per-state score arithmetic."""

    def read(name):
        with (folder / ("fix08-" + name + ".csv")).open(
            encoding="utf-8-sig", newline=""
        ) as f:
            return list(csv.DictReader(f))

    def require(ok):
        if not ok:
            raise ValueError("inconsistent planner table")

    states = read("states")
    edges = read("edges")
    interactions = read("interactions")
    methods = read("methods")
    by = {(r["family"], r["idx"]): r for r in states}
    require(len(by) == len(states))
    require(
        all(
            r["production"] == "0"
            for tab in [states, edges, interactions, methods]
            for r in tab
        )
    )
    counts = Counter()
    for x in edges:
        key = (x["family"], x["parent"])
        require(int(by[key]["depth"]) + 1 == int(x["round"]) <= 3)
        if int(x["eligible"]):
            require(
                x["proof"] == "AUTO_PASS"
                and x["wp"] == "1"
                and x["gate"] == x["root_gate"] == "PASS"
            )
            counts[key] += 1
    require(
        all(
            counts[k] == int(x["next_states"]) <= 4 and 0 <= int(x["cost"]) <= 512
            for k, x in by.items()
        )
    )
    require(
        len(interactions)
        == len({(x["family"], x["round"]) for x in interactions})
        == 36
    )
    spent = Counter()
    admitted = {}
    for x in interactions:
        f = x["family"]
        require(
            int(x["ancestor_ok"]) == admitted.get(f, 1)
            and int(x["path_eligible"]) <= int(x["ancestor_ok"])
        )
        admitted[f] = int(x["path_eligible"])
        spent[f] += int(x["cost"])
        require(0 < int(x["cost"]) and spent[f] + int(x["remaining"]) == 512)
    summary = {}
    for row in methods:
        f = row["family"]
        n = by[f, row["idx"]]
        require(
            row["gain"] == n["gain"]
            and row["worst"] == n["worst"]
            and row["cost"] == n["cost"]
            and row["rounds"] == n["depth"]
        )
        require(len(list(filter(bool, row["path"].split("|")))) == int(n["depth"]))
        require(row["method"] not in summary.setdefault(f, {}))
        summary[f][row["method"]] = row["idx"]
    require(
        len(summary) == 39
        and all(
            len(m) == 11 and m["dp"] == m["enumerate"] == m["astar"] == m["look3"]
            for m in summary.values()
        )
    )
    return {
        "families": len(summary),
        "states": len(states),
        "edges": len(edges),
        "attempts_after_qa": sum(x["narrow"] != "UNTESTED" for x in edges),
        "by_depth": dict(Counter(x["depth"] for x in states)),
        "production": 0,
    }


if __name__ == "__main__":
    if sys.argv[1] == "audit":
        print(json.dumps(recount(Path(sys.argv[2]))))
    else:
        run(*map(Path, sys.argv[1:]))
