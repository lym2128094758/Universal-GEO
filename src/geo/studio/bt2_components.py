"""Extractive component builders. Slots come from the server's source graph."""

import itertools
import re
from dataclasses import dataclass

from geo.build_strategy import fingerprint
from geo.studio.bt2_binding import analyze
from geo.studio.bt2_facts import build
from geo.studio.bt2_source import derived_slots
from geo.studio.engine_v3_lab import grams

VERSION = "bt2-components.1"


@dataclass(frozen=True)
class Recipe:
    component: str
    parent: int
    atom: str
    label: str
    match: tuple
    mode: str


RECIPES = (
    Recipe("C01", 3, "OP_03B", "确定性短答", (), "qa"),
    Recipe("C02", 1, "OP_01A", "核心结论", (), "lead"),
    Recipe("C03", 2, "OP_02A", "摘要", (), "summary"),
    Recipe("C04", 3, "OP_03B", "独立回答", (), "derived"),
    Recipe("C05", 12, "OP_12C", "多问回答", (), "joint"),
    Recipe("C06", 2, "OP_02B", "要点索引", (), "index"),
    Recipe("C07", 14, "OP_14A", "适用人群", ("eligible_people",), "label"),
    Recipe(
        "C08", 14, "OP_14A", "服务项目", ("service", "includes", "excludes"), "label"
    ),
    Recipe("C09", 4, "OP_04A", "参数与工况", ("operating_condition",), "table"),
    Recipe(
        "C10",
        14,
        "OP_14B",
        "条件及例外",
        ("exception", "conjunction", "disjunction"),
        "label",
    ),
    Recipe("C11", 8, "OP_08A", "来源与依据", ("citation", "origin"), "label"),
    Recipe("C12", 15, "OP_15A", "术语及实体", ("alias",), "label"),
)
BY_ID = {r.component: r for r in RECIPES}

TEMPLATES = {
    "A": ("完整原句", "qa", ()),
    "B": ("带主体原句", "qa", ()),
    "C": ("含限定短答", "qa", ("condition", "eligible_people", "operating_condition")),
    "D": ("明确时间短答", "qa", ("policy_time",)),
    "E": ("量值短答", "qa", ("parameter", "billing")),
    "F": ("原句与出处", "label", ("citation", "origin")),
    "G": ("多事实并列摘录", "summary", ()),
    "H": ("陈述式摘录", "label", ()),
    "I": ("依据原文派生问题", "derived", ()),
    "J": ("可证多问合并", "joint", ()),
}
CONTEXT = re.compile(
    r"^\s*(?:该|該|此|因此|因而|然而|但是|而|或|以下|上文|另外|首先|随后|此前|当时|當時|其|他|她|它)|[<>|\x00\x60]|参见|參見|以下|如下|另见|另見|据此"
)
QUOTED = re.compile(r"[<>|\x00\x60]")
BLOCKED_POLICY = re.compile(
    r"撤销|撤銷|改为|改為|失效|另行|修订|修訂|并非|並非|合同例外|过期|過期"
)


def _contexts(graph, questions):
    proved = []
    for q in questions:
        if q["complete_proof"] and len(q["evidence_ids"]) == 1:
            proved.append((q["evidence_ids"][0], q["question"]))
    facts = {x["fact_id"]: x for x in graph["facts"]}
    return facts, [(facts[k], q) for k, q in proved]


def _entry(recipe, template, mode, source, items, questions=()):
    return {
        "id": recipe.component + "-" + template + "-" + str(items[0]["source_span"][0]),
        "component": recipe.component,
        "parent": recipe.parent,
        "atom": recipe.atom,
        "label": recipe.label,
        "mode": mode,
        "template": template,
        "source_version": fingerprint(source),
        "ranges": [f["source_span"] for f in items],
        "evidence": [f["fact_id"] for f in items],
        "questions": list(questions),
        "instruction": "逐字保留原句、主体、量值、时间与全部限定。仅使用登记的区间。",
    }


def propose(source, qs, graph, diagnosis):
    facts, paired = _contexts(graph, diagnosis)
    available = [
        f
        for f in facts.values()
        if f["authorization"]
        and f["review_state"] not in ("expired", "conflict")
        and len(f["text"]) <= 420
        and not CONTEXT.search(f["text"])
        and source.count(f["text"]) == 1
    ]
    hits = sorted(
        available,
        key=lambda f: (
            -sum(len(grams(f["text"]) & grams(q)) for q in qs),
            f["source_span"],
        ),
    )
    matched = [(f, q) for f, q in paired if f in available]
    independent = hits[:2]
    out = []
    for code in ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J"):
        _, mode, tags = TEMPLATES[code]
        if mode == "qa":
            suitable = [
                (f, q)
                for f, q in matched
                if not tags
                or set(tags) & set(f["scope"])
                or code == "E"
                and f["value"]
                or code == "C"
                and f["condition"]
            ]
            if suitable:
                f, q = suitable[0]
                out.append(_entry(BY_ID["C01"], code, mode, source, [f], [q]))
        elif mode == "derived":
            for a, b, q in list(derived_slots(source, qs))[:2]:
                found = next((f for f in available if f["source_span"] == (a, b)), None)
                if found:
                    out.append(_entry(BY_ID["C04"], code, mode, source, [found], [q]))
        elif mode == "joint" and len({f["fact_id"] for f, q in matched}) >= 2:
            values = sorted(matched[:2], key=lambda v: v[0]["source_span"])
            if values[0][0] != values[1][0]:
                out.append(
                    _entry(
                        BY_ID["C05"],
                        code,
                        mode,
                        source,
                        [x[0] for x in values],
                        [x[1] for x in values],
                    )
                )
        elif code == "F":
            sourced = next((f for f in hits if set(tags) & set(f["scope"])), None)
            if sourced:
                out.append(_entry(BY_ID["C11"], code, mode, source, [sourced]))
        elif mode in ("summary", "label") and len(independent) >= (
            2 if mode == "summary" else 1
        ):
            out.append(
                _entry(
                    BY_ID["C01"],
                    code,
                    mode,
                    source,
                    independent if mode == "summary" else independent[:1],
                )
            )
    for recipe in RECIPES:
        if recipe.mode in ("qa", "joint", "derived"):
            continue
        candidates = [
            f for f in hits if not recipe.match or set(recipe.match) & set(f["scope"])
        ]
        if recipe.mode == "lead":
            candidates = [f for f in candidates if f["source_span"][0] > 0]
        need = 2 if recipe.mode in ("summary", "index", "table") else 1
        if len(candidates) >= need:
            out.append(
                _entry(
                    recipe,
                    recipe.component,
                    recipe.mode,
                    source,
                    sorted(candidates[:need], key=lambda f: f["source_span"]),
                )
            )
    return out


def diagnostics(source, questions, article_id, grants, *, as_of=None):
    graph = build(source, article_id, authorized_spans=grants, as_of=as_of)
    binding = analyze(source, questions, graph)
    return graph, binding, propose(source, questions, graph, binding)


def project(source, edit):
    """Render exactly. Ranges refer to the same untouched source version."""
    if fingerprint(source) != edit["source_version"]:
        raise ValueError("source version")
    mode = edit["mode"]
    rr = [tuple(x) for x in edit["ranges"]]
    if len(rr) != len(set(rr)) or any(not 0 <= a < b <= len(source) for a, b in rr):
        raise ValueError("range")
    if mode in ("qa", "derived", "joint"):
        if rr != sorted(rr) or any(b > c for (_, b), (c, _) in itertools.pairwise(rr)):
            raise ValueError("overlap")
        text = source
        for (a, b), q in reversed(list(zip(rr, edit["questions"], strict=True))):
            text = (
                text[:a] + "\n\n问：" + q + "\n答：" + source[a:b] + "\n\n" + text[b:]
            )
        return text
    chunks = [source[a:b] for a, b in rr]
    if mode == "lead":
        ((a, b),) = rr
        return chunks[0] + "\n\n" + source[:a] + source[b:]
    label = edit["label"]
    if mode == "table":
        return (
            "|"
            + label
            + "与原句|\n|---|\n"
            + "".join("|" + s + "|\n" for s in chunks)
            + "\n"
            + source
        )
    if mode in ("summary", "index"):
        return label + "\n" + "\n".join("- " + s for s in chunks) + "\n\n" + source
    if mode == "label":
        a, b = rr[0]
        return source[:a] + "\n\n" + label + "\n" + chunks[0] + "\n\n" + source[b:]
    raise ValueError("mode")
