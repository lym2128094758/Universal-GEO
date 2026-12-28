"""V3 read-only strategy trials. Research identifiers never dispatch production primitives."""

import json
import re
from functools import lru_cache
from itertools import pairwise, permutations
from pathlib import Path
from statistics import mean

from geo.build_lab.mvp_engine import profile, proxy, retrieve
from geo.build_strategy import fingerprint
from geo.studio.engine_v1 import PRIVATE, manifest
from geo.studio.engine_v3_guard import OPS, QAS, RULES, certify, graph, render, spans
from geo.studio.mvp_api import conflicts

BASE = Path(__file__).resolve().parents[3] / "configs"
LIMIT = 3
SPECIAL = {
    13: "请先登记经独立授权的新事实",
    16: "仅生成技术工单",
    17: "须独立裁决冲突",
    18: "不改稿",
}
GUIDE = [
    "前移完整结论句，保留前置条件，原位置去重",
    "将可独立理解的事实组成不重复提要",
    "用指定问题和整句答案形成问答",
    "逐行列出同口径参数，不删工况与单位",
    "保留主语和限定，独立排版定义",
    "把数值与工况留在同一完整句内",
    "把生效时间和适用内容并列保留",
    "将原引文和已载来源紧邻呈现",
    "保留原文全称和已证实的简称",
    "检查跨段主语与例外，拒绝补猜",
    "标题只概括段中有证据的内容",
    "只覆盖有明确原句支持的问题",
    "列出待补证事实，禁止代填",
    "把例外、限制与适用对象同时呈现",
    "只使用原文明示的术语对应关系",
    "列出排版问题，不改正文",
    "并列冲突原文并暂停，不选择真值",
    "保持原文不变",
]


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def registry():
    ops = load(BASE / "operations/operations_v1.json")
    cards = {}
    for f in sorted((BASE / "strategies").glob("STR_CORE_*.json")):
        d = load(f)["definition"]
        i = int(f.stem[-4:])
        cards[i] = {
            "id": i,
            "name": d["name"],
            "contract": d,
            "goal": GUIDE[i - 1],
            "atoms": [x for x in ops if x["parent_strategy_id"] == f.stem],
            "requires": [int(x[-4:]) for x in d["graph_relations"]["requires_prior"]],
            "research": ["R3." + x for x, j in OPS.items() if j == i],
            "version": "R3.1",
            "lifecycle": "仅研究预览",
            "human": None,
        }
    edges = load(BASE / "strategies/relations_v1.json")
    if len(cards) != 18 or sum(len(v["atoms"]) for v in cards.values()) != 62:
        raise RuntimeError("registry")
    return cards, edges


def validate(ids):
    cards, edges = registry()
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= LIMIT
        or any(type(i) is not int or i not in cards for i in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("按执行顺序选 1 至 3 条不同策略")
    for e in edges:
        a, b = int(e["source"][-4:]), int(e["target"][-4:])
        if a in ids and b in ids:
            if e["kind"] == "CONFLICTS_WITH":
                raise ValueError("策略冲突，请分组实验")
            if e["kind"] in ("REQUIRES", "PRECEDES") and ids.index(a) > ids.index(b):
                raise ValueError(f"先运行 {a} 再运行 {b}")
    for j, i in enumerate(ids):
        if i in SPECIAL and i != 18:
            raise ValueError(SPECIAL[i])
        missing = set(cards[i]["requires"]) - set(ids[:j])
        if missing:
            raise ValueError(
                f"正式前置未满足 {sorted(missing)}，仅允许单项原文抽取预览"
                if len(ids) > 1
                else f"缺少前置 {sorted(missing)}"
            )
    return True


def grams(t):
    return set(pairwise(t))


def locations(t, qs):
    rs = spans(t)
    qset = [grams(q) for q in qs]
    ranked = sorted(
        [
            (len(grams(t[a:b]) & g), a, b, j)
            for a, b in rs
            if b - a <= 420
            for j, g in enumerate(qset)
        ],
        key=lambda z: (-z[0], z[1], z[3]),
    )
    return [(a, b, qs[j]) for score, a, b, j in ranked if score]


def proposals(t, qs, ids, width=1):
    if type(width) is not int or width not in (1, 2, 3):
        raise ValueError("每类最多 3 个定位")
    choices = locations(t, qs)
    for op, i in OPS.items():
        if i not in ids or i in SPECIAL:
            continue
        hits = {}
        for a, b, q in choices:
            if op in RULES and not re.search(RULES[op], t[a:b]):
                continue
            if op == "lead" and not t[:a].strip():
                continue
            if op == "long_qa":
                a = t.rfind("\n", 0, a) + 1
                b = t.find("\n", b) if "\n" in t[b:] else len(t)
                if b - a > 900 or (a, b) in spans(t):
                    continue
            if (
                op == "bind_block"
                and (not t[:a].strip() or t[:a].endswith("\n"))
                and (not t[b:].strip() or t[b:].startswith("\n"))
            ):
                continue
            hits.setdefault((a, b), q)
            if len(hits) >= max(width, 2):
                break
        if op in {"table", "multi", "index", "bullet"}:
            if len(hits) >= 2:
                yield op, sorted(list(hits)[:2]), ""
        else:
            for r, q in list(hits.items())[:width]:
                yield op, [r], q if op in QAS else ""


def slices(t):
    # Same split as RD4 target, preserving source identity.
    parts = [
        s[j : j + 450]
        for p in re.split(r"\n\s*\n", t)
        for s in [p.strip()]
        for j in range(0, len(s), 450)
    ]
    return {f"T{i:04}": s for i, s in enumerate(parts) if s.strip()}


def measure(t, qs, anchors, source=None):
    rows = []
    for q, u in zip(qs, anchors, strict=True):
        parts = []
        for mode, budget in (("GE-01", 120), ("GE-02", 256)):
            snap = retrieve(profile(mode, budget=budget), q, slices(t))
            texts = list(snap["parts"].values())
            visible = bool(u and any(u in x for x in texts))
            parts.append(
                {
                    "mode": mode,
                    "rank": next(
                        (n for n, x in enumerate(texts, 1) if u and u in x), None
                    ),
                    "coverage": visible,
                    "score": 0.75 * visible + 0.25 * proxy(q, snap),
                    "slices": len(texts),
                }
            )
        rows.append(
            {"query": q, "engines": parts, "value": mean(x["score"] for x in parts)}
        )
    return rows


def diagnose(plan):
    t = plan["retained"]
    qs = plan["queries"]
    blocked = stops(plan)
    candidates = list(proposals(t, qs, list(range(1, 16)))) if not blocked else []
    cards = []
    for i, c in registry()[0].items():
        ops = [op for op, _, _ in candidates if OPS[op] == i]
        reason = (
            SPECIAL.get(i)
            or blocked
            or ("命中完整原句，待双重核验" if ops else "缺少可定位且相关的原文证据")
        )
        cards.append(
            {
                "id": i,
                "name": c["name"],
                "goal": c["goal"],
                "requires": c["requires"],
                "available": (bool(ops) and not blocked) or i == 18,
                "recommended": bool(ops) and not c["requires"] and not blocked,
                "reason": reason,
                "cost": c["contract"]["model_attributes"]["edit_cost"],
                "risk": c["contract"]["mechanism_spec"]["known_risks"],
                "atoms": [(x["operation_id"], x["name"]) for x in c["atoms"]],
                "research": ops,
                "expected": None,
                "human": None,
                "lifecycle": c["lifecycle"],
                "version": c["version"],
            }
        )
    return {
        "cards": cards,
        "structure": graph(t),
        "blocked": blocked,
        "edges": registry()[1],
        "source": plan["source"],
    }


def stops(p):
    if p["state"] != "OPEN" or p["source"] != fingerprint(p["retained"]):
        raise PermissionError()
    if p["frozen"]:
        return "含冻结区，保守停用全文重排"
    if p["format"] == "html":
        return "富文本仅保留原稿"
    if p["reasons"] or conflicts(p["retained"]):
        return "；".join(p["reasons"]) or "事实冲突"
    return ""


def experiment(p, ids, mode="manual", width=1):
    if mode not in ("auto", "manual", "enumerate"):
        raise ValueError("模式")
    t = p["retained"]
    qs = p["queries"]
    if mode == "manual":
        if (
            not isinstance(ids, list)
            or len(ids) != 1
            or type(ids[0]) is not int
            or ids[0] not in registry()[0]
            or ids[0] in SPECIAL
        ):
            validate(ids)
    else:
        ids = list(range(1, 16))
    stop = stops(p)
    if stop or ids == [18]:
        return {"rows": [], "chosen": t, "reason": stop or SPECIAL[18], "raw": 0}
    loc = locations(t, qs)
    anchors = [next((t[a:b] for a, b, q in loc if q == x), "") for x in qs]
    other = next(
        (t[a:b] for a, b in spans(t) if t[a:b] not in anchors and 8 <= b - a <= 80), ""
    )
    queries = qs + ([other[:10]] if other else [])
    anchors += [other] if other else []
    baseline = measure(t, queries, anchors)

    def step(body, op, rs, q, path):
        v = render(body, op, rs, q)
        gate = certify(
            body, v, op, rs, q, authorized=True, version=fingerprint(body), queries=qs
        )
        if path:
            from collections import Counter

            from geo.studio.core002_patch import check, statements

            if check(t, v, qs)[0] != "PASS" or Counter(statements(t)) != Counter(
                statements(v)
            ):
                gate["eligible"] = False
                gate["reasons"].append("COMPOSITE_UNPROVEN")
        after = measure(v, queries, anchors)
        ds = [z["value"] - y["value"] for y, z in zip(baseline, after, strict=True)]
        trail = path + [op]
        return {
            "op": "R3." + "+".join(trail),
            "ids": [OPS[k] for k in trail],
            "text": v,
            "gate": gate,
            "changes": ds,
            "search": after,
            "non_target": ds[-1] if other else None,
            "gain": mean(ds[: len(qs)]),
            "cost": sum(b - a for a, b in rs),
            "budget": LIMIT - len(trail),
            "eligible": gate["eligible"] and min(ds) >= 0,
            "adoption": None,
            "strict_citation": None,
        }

    raw = 0
    seen = {t}
    rows = []

    def insert(row):
        nonlocal raw
        raw += 1
        if row["text"] not in seen:
            rows.append(row)
            seen.add(row["text"])

    for op, rs, q in proposals(t, qs, ids, width):
        insert(step(t, op, rs, q, []))
    sequences = [ids] if mode == "manual" and len(ids) > 1 else []
    if mode == "auto":
        starters = list(
            dict.fromkeys(
                r["ids"][0]
                for r in rows
                if r["eligible"] and not registry()[0][r["ids"][0]]["requires"]
            )
        )[:4]
        sequences = list(permutations(starters, 2))
    failures = []
    for seq in sequences:
        validate(list(seq))
        current = t
        path = []
        used = set()
        trace = []
        for i in seq:
            opts = []
            for op, rs, q in proposals(current, qs, [i], width):
                units = {current[a:b] for a, b in rs}
                if units & used:
                    continue
                row = step(current, op, rs, q, path)
                if row["gate"]["eligible"] and row["text"] != current:
                    opts.append((row, op, units))
            if not opts:
                failures.append(
                    {"sequence": seq, "at": i, "reason": "无独立目标或上一步未通过核验"}
                )
                break
            row, op, units = max(opts, key=lambda x: x[0]["gain"])
            current = row["text"]
            path.append(op)
            used.update(units)
            trace.append(
                {
                    "body": fingerprint(current),
                    "op": op,
                    "remaining": row["budget"],
                    "blocks": len(current.splitlines()),
                    "opportunities": len(locations(current, qs)),
                    "claims": len(graph(current)["claims"]),
                    "gain": row["gain"],
                    "search": row["search"],
                    "gate": row["gate"],
                }
            )
            if len(path) > 1:
                insert(row | {"trace": trace.copy()})
    valid = [
        r
        for r in rows
        if r["eligible"] and r["gain"] > 0 and (mode != "manual" or r["ids"] == ids)
    ]
    top = max(
        valid, key=lambda r: (r["gain"], -len(r["ids"]), -r["cost"]), default=None
    )
    return {
        "rows": rows,
        "raw": raw,
        "base": baseline,
        "chosen": top["text"] if top else t,
        "reason": top["op"] if top else "保留原稿，未发现无损的正增益方案",
        "failures": failures,
        "non_target": "原文未选句构造的探针" if other else None,
    }


def compile_v2(plan, ids, slots, style="分段", external=True):
    validate(ids)
    if (
        stops(plan)
        or ids == [18]
        or style not in ("单项", "分段", "整篇", "逐轮", "修复")
    ):
        raise ValueError("当前不能编译")
    ticket = manifest(plan, slots)
    if external and (
        not plan["external"]
        or any(PRIVATE.search(x["text"]) for x in ticket["example"])
    ):
        raise PermissionError()
    goals = [f"{j + 1}. {GUIDE[i - 1]}" for j, i in enumerate(ids)]
    text = (
        f"专业编辑协议 R3.1 · {style}。按下列次序统一检查，不得跨槽搬运。结构变化只由本地程序完成。"
        + ("\n先恢复错误稿中消失的限定，再逐字复核原句。" if style == "修复" else "")
        + "\n"
        + "\n".join(goals)
        + "\n目标位置由槽号指定。以下原句是唯一上下文、证据和事实白名单。仅可在原槽内做等义整理或调整空白，不增加事实、标题、解释、问句或引语。其余位置全部冻结。冲突或任一前置不成立时原样返回。整篇模式也仅核对全部授权槽，禁止索要全文。\n"
        + ticket["instruction"]
        + "\n提交前依次比对槽数、主体、来源、数值、范围、例外、时间、否定、顺序及重复。只返回数组，不输出分析。"
    )
    return ticket | {"instruction": text, "ids": ids, "style": style}
