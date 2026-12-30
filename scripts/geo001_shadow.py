"""Replay only the two visible questions. Export categorical, numeric, anonymous features."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.application.unified_competition import (
    CONTROLS,
    Context,
    DefinitionGrant,
    explain_decision,
    replay,
)
from geo.application.unified_competition import digest as source_digest
from scripts.geo001_recount import (
    HUB,
    OUT,
    digest,
    read,
    require,
    rows,
    verify_inputs,
    write,
)


def fixture(i):
    name = (
        "青枫",
        "翠湖",
        "槐安",
        "青杉",
        "北湖",
        "金松",
        "西溪",
        "云岭",
        "松泉",
        "东江",
    )[i]
    subject = name + "公园"
    school = (
        "松江",
        "滨河",
        "岭北",
        "江南",
        "清河",
        "海洋",
        "培新",
        "南山",
        "新城",
        "西林",
    )[i] + "学院"
    discipline = (
        "铁路",
        "机械",
        "电气",
        "桥梁",
        "环境",
        "水利",
        "软件",
        "建筑",
        "交通",
        "通信",
    )[i] + "工程"
    s = (
        "工作人员每天核对两份值班材料，记录由当班人员签字归档。" * (5 + i % 3)
        + school
        + "是一所"
        + discipline
        + "学校。"
        + subject
        + "位于中山北路。古城公园位于东海路。"
        + "所谓"
        + name
        + "步道，是指公园北门外的小路。"
        + "游客可在值班室查看当天登记的开放信息，闭园前请交还借用物品。" * (17 + i)
    )
    fact = DefinitionGrant(
        source_digest(s),
        f"F{i}",
        "所谓" + name + "步道，是指公园北门外的小路。",
        True,
        "A",
    )
    questions = (
        subject + ("在哪里？" if i % 2 == 0 else "位于哪条路？"),
        school + ("开设什么专业？" if i % 3 == 0 else "是什么学校？"),
    )
    return Context(s, questions, definition=fact)


def probes():
    out = []
    for i in range(10):
        c = fixture(i)
        r = explain_decision(c)
        require(r == explain_decision(c), "unstable")
        proposals = [x for x in r["candidates"] if x.method not in CONTROLS]
        types = {x.strategy_id for x in proposals}
        require(
            len({x.strategy_id for x in proposals if x.score is not None}) >= 3
            and r["method"] != "NO_OP",
            "no competition",
        )
        for x in proposals:
            require(replay(replay(c.source, x), x, True) == c.source, "round trip")
        out.append(
            {
                "case": i,
                "strategies": len(types),
                "proposals": len(proposals),
                "reviewable": len(
                    {x.strategy_id for x in proposals if x.score is not None}
                ),
                "eligible": "|".join(
                    sorted({x.strategy_id for x in proposals if x.score is not None})
                ),
                "scores": "|".join(
                    f"{x.method}={x.score}" for x in proposals if x.score is not None
                ),
                "winner": r["method"],
            }
        )
    return out


def project(panel, cache, private_receipts=None):
    private = []
    data = verify_inputs(panel)
    locked = read(panel / "decisions.json")
    controls = read(panel / "control-lock.json")
    offers = []
    manifest = []
    for d in data:
        k = d["id"]
        selected = cache / "selected" / (k + ".json")
        control = cache / "control" / (k + ".json")
        require(
            digest(selected) == locked[k] and digest(control) == controls[k],
            "frozen decisions",
        )
        geo = read(control)
        c = Context(d["text"], tuple(d["questions"]))
        control_input = {key: geo[key] for key in ("text", "tokens", "status")}
        r = explain_decision(c, geo=control_input)
        require(r == explain_decision(c, geo=control_input), "non-deterministic pool")
        old = read(selected)["rows"]
        require(
            geo["id"] == k
            and geo["text"] == old["GEO"]["text"]
            and d["text"] == old["ORIGINAL"]["text"],
            "source drift",
        )

        def arm(t, old=old, c=c):
            if c.source == t:
                return "ORIGINAL"
            return next(
                (a for a, x in old.items() if x["review"] and x["text"] == t),
                "UNOBSERVED",
            )

        if private_receipts:
            private.append(
                {"family": k, "records": [x.model_dump() for x in r["candidates"]]}
            )
        ids = sorted(x.candidate_id for x in r["candidates"])
        for rank, x in enumerate(r["candidates"], 1):
            text = replay(c.source, x)
            require(replay(text, x, True) == c.source, "restore")
            offers.append(
                {
                    "family": k,
                    "ordinal": ids.index(x.candidate_id),
                    "method": x.method,
                    "strategy": x.strategy_id,
                    "operation": "|".join(x.operation_ids),
                    "ranges": "|".join(
                        f"{a.block}/{a.byte_start}/{a.byte_end}"
                        for a in x.target_blocks
                    ),
                    "facts": len(x.authorized_fact_ids),
                    "conflicts": "|".join(x.conflicts),
                    "rank": rank,
                    "generated": x.generation_status,
                    "gate": x.verification_status,
                    "choice": x.selection_status,
                    "reason": x.fallback_reason or "",
                    "score": x.score,
                    "cost": x.cost,
                    "cache_tokens": x.historical_tokens,
                    "matched": arm(text)
                    if x.generation_status == "SUCCESS"
                    else "UNOBSERVED",
                }
            )
        manifest.append(
            {
                "family": k,
                "pool": len(ids),
                "selected": r["method"],
                "reason": r["reason"],
                "match": arm(r["preview"]),
                "prior": old["PICK"]["method"],
                "same": int(r["preview"] == old["PICK"]["text"]),
            }
        )
    if private_receipts:
        require(
            not private_receipts.resolve().is_relative_to(OUT.parents[2]),
            "private receipts outside repository",
        )
        private_receipts.write_text(
            json.dumps(private, ensure_ascii=False), encoding="utf8"
        )
    return offers, manifest


def coverage(offers):
    from geo.application.unified_competition import REFERENCES, registry
    from geo.build_strategy import catalog

    seed = registry()
    history = {
        r["operation"]: r
        for r in rows(HUB.parent / "mvp001/06_operation_execution_matrix.csv")
    }
    prev = {
        r["operation_id"]: r
        for r in rows(OUT.parent / "competition-operation-matrix-build145.csv")
    }
    routes = {r["operation_id"]: r for r in catalog()["operations"]}
    require(
        set(prev) == set(routes) == set(history) == set(seed.operations),
        "operation inventory",
    )
    from geo.build_strategy.engine import execute, rollback
    from tests.unit.test_build_strategy import example

    detail = []
    for op, x in sorted(seed.operations.items()):
        h = history[op]
        sid = x.parent_strategy_id
        require(
            h["strategy"] == sid == routes[op]["parent_strategy_id"], "parent drift"
        )
        methods = "|".join(k for k, v in REFERENCES.items() if "OP_" + v == op)
        current = [r for r in offers if r["operation"] == op]
        payload = example(op)
        check = execute(op, payload)
        require(
            check["status"] != "BLOCKED"
            and check["changed"] == bool(int(h["executor"]))
            and check["publish"] == "HOLD_PUBLISH"
            and rollback(payload["text"], check["text"], check) == payload["text"],
            "executor mismatch " + op,
        )
        stale = execute(op, payload | {"version": "stale"})
        require(stale["status"] == "BLOCKED" and not stale["changed"], "version gate")
        if check["changed"]:
            at = payload["text"].index(payload["target"])
            require(
                execute(op, payload | {"frozen": [[at, at + 1]]})["status"]
                == "BLOCKED",
                "freeze gate",
            )
        detail.append(
            {
                "call": "geo.build_strategy.engine.execute",
                "result": check["status"],
                "changed": int(check["changed"]),
                "reversed": int(check["changed"]),
                "stale_rejected": 1,
                "response": "SYNTHETIC"
                if routes[op]["route"] == "CONSTRAINED"
                else "NONE",
                "strategy": sid,
                "operation": op,
                "name": x.name,
                "registry": x.implementation_status,
                "route": routes[op]["route"],
                "studio": h["studio"],
                "prior_receipt": prev[op]["previous_storage_receipt"],
                "prior_trial": prev[op]["prior_specialty_outcome"],
                "executor": h["executor"],
                "prior_plans": h["mvp_research_plans"],
                "conditions": "configs/strategies/" + sid + ".json",
                "adapter": methods or "NOT_RUN",
                "recalled": len(current),
                "generated": sum(r["generated"] == "SUCCESS" for r in current),
                "checked": sum(r["gate"] != "NOT_VERIFIED" for r in current),
                "review": sum(r["gate"] == "PENDING_REVIEW" for r in current),
                "competed": sum(
                    r["score"] != "" and r["score"] is not None for r in current
                ),
                "positive": sum(int(r["score"] or 0) > 0 for r in current),
                "verifier": "_check" if methods else "NOT_RUN",
                "planner": "single_draft" if methods else "NOT_RUN",
                "selected": sum(r["choice"] == "SELECTED" for r in current),
            }
        )
    parents = []
    for sid, card in seed.cards.items():
        group = [r for r in detail if r["strategy"] == sid]
        status = (
            "CONTROL"
            if sid.endswith("0018")
            else "STUDIO_SHADOW"
            if any(r["adapter"] != "NOT_RUN" for r in group)
            else "NOT_RUN"
        )
        parents.append(
            dict(
                strategy=sid,
                name=card["definition"]["name"],
                registered=len(group),
                recall=status,
                planner="single_draft" if status != "NOT_RUN" else status,
                verifier="_check" if status == "STUDIO_SHADOW" else "NOT_RUN",
                operations="|".join(r["operation"] for r in group),
                historical_trial_operations=sum(
                    r["prior_trial"] != "UNMEASURED_THIS_SPECIALTY" for r in group
                ),
                **{
                    key: sum(int(r[key]) for r in group)
                    for key in (
                        "executor",
                        "studio",
                        "prior_plans",
                        "recalled",
                        "generated",
                        "checked",
                        "review",
                        "competed",
                        "positive",
                        "selected",
                    )
                },
            )
        )
    return parents, detail


if __name__ == "__main__":
    pool, families = project(*map(Path, sys.argv[1:]))
    write(OUT / "pool.csv", pool)
    write(OUT / "families.csv", families)
    print(
        Counter(r["selected"] for r in families), Counter(r["reason"] for r in families)
    )
    print(probes())
