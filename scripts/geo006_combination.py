"""Rebuild controlled composition receipts. No historical articles or inference."""

from collections import Counter

from geo.application.unified_competition import Context, registry
from geo.experiments.geo006_combination import compare, explore, recover, whole_gate
from geo.strategies.predicates import Signal
from scripts.geo001_recount import ROOT, require, write

OUT = ROOT / "research/results/core-research006"
CASES = (
    "NEUTRAL",
    "SEAM",
    "BUDGET",
    "NAMED_SEAM",
    "NAMED_BUDGET",
    "CLOSED_SEAM",
    "CLOSED_TAIL",
    "CLOSED_BUDGET",
)


def fixture(case):
    prefix = "工作人员每天核对两份值班材料，记录由当班人员签字归档。" * 12
    tail = "游客可在值班室查看当天登记的开放信息，闭园前请交还借用物品。"
    school = "松江学院是一所铁路工程学校。"
    parks = "青枫公园位于中山北路。古城公园位于东海路。"
    if case.startswith("CLOSED_"):
        lines = [
            f"{a}{b}医院位于迎宾大道旁的绿荫路。"
            for a in "金玉山水星"
            for b in "红黄蓝紫白青梅柳"
        ]
        start = "".join(lines[:19])
        end = "".join(lines[19:38])
        if case == "CLOSED_BUDGET":
            source = start + school + parks + end
        elif case == "CLOSED_TAIL":
            source = start + parks + end + school
        elif case == "CLOSED_SEAM":
            source = (
                start + parks + "".join(lines[19:37]) + "杏林医院位于海棠路。" + school
            )
        else:
            raise ValueError("unknown fixture")
    elif case == "NAMED_SEAM":
        source = (
            prefix
            + "请查阅本次登记表。"
            + parks
            + tail * 10
            + "图书档案每周整理归还，值班记录每天更新。海棠医院位于红岩街。"
            + school
        )
    elif case == "NAMED_BUDGET":
        source = (
            prefix[:-27]
            + "工作人员每天核对两份值班材料。海棠医院位于红岩街。"
            + school
            + parks
            + tail * 15
        )
    elif case == "BUDGET":
        source = prefix + school + parks + tail * 15
    elif case == "NEUTRAL":
        source = prefix + parks + tail * 10 + school
    elif case == "SEAM":
        source = prefix + "请查阅本次登记表。" + parks + tail * 11 + school
    else:
        raise ValueError("unknown fixture")
    return Context(source, ("青枫公园在哪里？", "松江学院是一所什么学校？"))


def evidence(case):
    c = fixture(case)
    menu, tree = explore(c)
    actions = {a.name: a for a in menu}
    receipts = []
    outputs = {}
    methods = compare(c, menu, tree)
    for t in tree.values():
        body = recover(c.source, t.applied)
        key = outputs.setdefault(body, len(outputs))
        additive = [tree[k,].score for k in t.path]
        receipts.append(
            {
                "case": case,
                "path": "+".join(t.path) or "ORIGINAL",
                "methods": "+".join(actions[i].method for i in t.path) or "ORIGINAL",
                "original_char_ranges": "|".join(
                    f"{actions[i].lo}-{actions[i].hi}" for i in t.path
                ),
                "step_byte_ranges": "|".join(
                    f"{x.byte_start}-{x.byte_end}"
                    for r in t.applied
                    for x in r.target_blocks
                ),
                "step_costs": "|".join(str(r.cost) for r in t.applied),
                "status": t.status,
                "applied_prefix": len(t.applied),
                "body_ordinal": key,
                "charged": t.cost,
                "paragraphs": t.paragraphs,
                "whole_checks": t.whole_checks,
                "rolled_back": int(bool(t.applied)),
                "joint": t.score,
                "single_sum": sum(additive) if None not in additive else None,
                "gap": t.score - sum(additive)
                if None not in additive and t.score is not None
                else None,
            }
        )
    labels = Counter(x["status"] for x in receipts)
    require(
        labels["ORIGINAL"] == 1 and labels["REVIEW_ONLY"] > 0, "no executable controls"
    )
    # Caller-supplied corruption is a negative control, never an experimental observation.
    good = next(t for t in tree.values() if t.status == "REVIEW_ONLY" and t.path)
    corrupted = recover(c.source, good.applied).replace("中山北路", "中山北路18号")
    require(not whole_gate(c, corrupted), "corrupt document accepted")
    return receipts, [{"case": case, **m} for m in methods]


def hypotheses():
    pairs = [
        (1, 2, "BLOCKED", "SAME_LEAD_DESTINATION"),
        (9, 11, "NOT_RUN", "ENTITY_AUTHORIZATION_AND_HEADING_SCOPE"),
        (6, 8, "NOT_RUN", "NUMBER_QUALIFIER_AND_SOURCE_AUTHORIZATION"),
        (5, 3, "BLOCKED", "MISSING_QA_FACT_AND_0013"),
        (11, 10, "BLOCKED", "MISSING_ENTITY_STEP"),
        (7, 14, "BLOCKED", "MISSING_RELATION_CONTEXT"),
    ]
    out = []
    for a, b, status, reason in pairs:
        ids = [f"STR_CORE_{i:04d}" for i in (a, b)]
        checks = registry().graph.combine(
            ids, {"ctx.same_target_block": Signal(True)} if a == 1 else {}
        )
        require(bool(checks.issues) == (status == "BLOCKED"), "graph drift")
        out.append(
            {
                "pair": "+".join(ids),
                "status": status,
                "reason": reason,
                "issues": "|".join(checks.issues),
            }
        )
    return out


def main():
    paths = []
    comparisons = []
    for case in CASES:
        receipts, methods = evidence(case)
        paths.extend(receipts)
        comparisons.extend(methods)
    write(OUT / "combination_paths.csv", paths)
    write(OUT / "combination_methods.csv", comparisons)
    write(OUT / "combination_hypotheses.csv", hypotheses())
    print(Counter((x["case"], x["status"]) for x in paths))


if __name__ == "__main__":
    main()
