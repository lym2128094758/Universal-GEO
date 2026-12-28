"""Local article revisions -> executable choices -> WP13 -> research decisions."""

import base64
import io
import json
import re
import zipfile
from bisect import bisect_right
from collections import Counter, deque
from datetime import UTC, date, datetime
from difflib import SequenceMatcher
from html import escape
from math import ceil
from time import monotonic
from uuid import uuid4

import httpx
from fastapi import HTTPException
from sqlalchemy import text as sql
from sqlalchemy.exc import IntegrityError

from geo.application.content_errors import ContentError
from geo.build_planning import plan
from geo.build_planning.adaptive import adaptive_plan
from geo.build_planning.local_evaluation import (
    PREDICTION_VERSION,
    LocalEvidence,
    better_checkpoint,
)
from geo.build_planning.local_evaluation import VERSION as EVALUATION_VERSION
from geo.build_planning.search import ALGORITHMS
from geo.build_strategy import catalog, execute, fingerprint
from geo.build_strategy.engine import CONCLUSION, FACTS, NUMBER
from geo.build_strategy.engine import VERSION as EXECUTOR_VERSION
from geo.build_strategy.extractive_summary import TITLE, summary_points
from geo.build_strategy.faq_repair import FAQ_ITEM, source_pair
from geo.build_strategy.parameter_matrix import PUBLIC_COMPARISON_SPEC
from geo.build_verify import verify
from geo.studio import recall17
from geo.studio.article import analyze, check_frozen, parse_snapshot, timeline
from geo.studio.docgraph3 import build_graph
from geo.studio.fact_relations import project as relate_facts
from geo.studio.metrics37 import adjacent, with_steps
from geo.studio.store import Conflict, encoded
from geo.studio.table_note import (
    accepted_table,
    authorized_note,
    matrix_source,
    note_query,
    parameter_source,
)
from geo.verification.independent_shadow import Evidence

OPS = {o["operation_id"]: o for o in catalog()["operations"]}
SOURCE_ONLY = frozenset(("OP_01A", "OP_01B", "OP_02B", "OP_04D", "OP_11A"))
ALLOWED = [
    "01A",
    "01B",
    "02B",
    "03C",
    "04A",
    "04B",
    "04C",
    "04D",
    "05A",
    "05C",
    "06A",
    "06C",
    "07A",
    "07B",
    "07C",
    "08A",
    "08B",
    "09A",
    "09B",
    "11A",
    "13B",
    "13C",
    *recall17.FOLLOW,
]
EXECUTION_CONTRACT = {
    "executor": EXECUTOR_VERSION,
    "evaluation": EVALUATION_VERSION,
    "prediction": PREDICTION_VERSION,
    "studio_routes": "146",
}
MODES = (
    "自动推荐",
    "半自动选择",
    "人工指定",
    "单策略实验",
    "多策略组合",
    "多轮动态优化",
)


def digest(*parts):
    return fingerprint(
        json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    )


def now():
    return datetime.now(UTC).isoformat()


def document(store, space, name, revision):
    if not space or not name or not store.read("_", "project", space):
        raise ValueError("请选择有效项目和文章")
    rows = store.read(space, "article", name)
    if not rows or revision != rows[0]["revision"]:
        raise Conflict("source revision changed")
    body = rows[0]["body"]
    check_frozen(body["text"], body["frozen"])
    return body


def active_evidence(store, space, scope, today):
    """Use one snapshot for scope grants and the stricter article facts."""
    records = sorted(
        store.read(space, "knowledge", history=True), key=lambda r: r["created"]
    )
    slots = [
        slot
        for slot in timeline([r["body"] for r in records], today)
        if slot["state"] == "REVIEWED_LOCAL"
        and slot["start"] <= today < slot["end"]
        and (not slot["key"][2] or slot["key"][2] == scope)
    ]
    sources = {e["source"] for slot in slots for e in slot["evidence"]}
    return records, slots, sources


def resources(store, space, scope):
    today = date.today().isoformat()
    facts = []
    records, slots, sources = active_evidence(store, space, scope, today)
    # Typed evidence for BUILD-017 is deliberately limited to complete records.
    # A selected substring can otherwise remove a negation or qualification.
    fragments = {
        (r["source"], r["version"], r["quote"])
        for row in records
        if (r := row["body"]).get("authorized") is True
        and r.get("reviewed") is True
        and isinstance(r.get("quote"), str)
        and r.get("source_text") != r["quote"]
    }
    for slot in slots:
        subject, kind, _ = slot["key"]
        for e in slot["evidence"]:
            if e["grade"] in ("A", "B") and subject and subject in e["quote"]:
                facts.append(
                    {
                        "source_id": e["source"],
                        "source_version": e["version"],
                        **(
                            {"valid_from": slot["start"], "valid_until": slot["end"]}
                            if kind == "condition_spec"
                            else {}
                        ),
                        "fact_id": digest(e, slot["key"]),
                        "kind": kind,
                        "subject": subject,
                        "value": str(e["value"]),
                        "quote": e["quote"],
                        "tenant": space,
                        "tier": e["grade"],
                        "authorized": True,
                        "active": True,
                        **({"exclusive": True} if e.get("exclusive") is True else {}),
                        **({"redacted": True} if e.get("redacted") is True else {}),
                        **(
                            {"fragment": True}
                            if (e["source"], e["version"], e["quote"]) in fragments
                            else {}
                        ),
                    }
                )
    paused = {r["name"] for r in store.read(space, "profile") if r["body"]["paused"]}
    if scope:
        groups = store.read(space, "scope2", scope)
        if not groups:
            raise ValueError("无此研究作用域")
        group = groups[0]["body"]
        # A monitoring source need not be an A/B article fact. Never infer its
        # continued authorization from the article stamp or a delayed scan.
        if not set(group.get("sources", [])) <= sources:
            raise PermissionError("研究作用域绑定的来源已失效")
        if (
            group["profile"]["paused"]
            or not group["fields"]["start"] <= today < group["fields"]["end"]
        ):
            paused.add(group["profile"]["strategy_id"])
    snapshot = [
        {
            k: v
            for k, v in f.items()
            if k not in ("source_version", "valid_from", "valid_until")
        }
        for f in facts
    ]
    return facts, paused, digest(today, snapshot, sorted(paused), scope)


def spans(body):
    yield from re.finditer(r"(?m)^\|[^\r\n]+(?:\r?\n\|[^\r\n]+)*|^(?!\|)[^\r\n]+", body)


def short_diff(a, b):
    if len(a) + len(b) > 24000:
        a, b = a.splitlines(True), b.splitlines(True)
    return [
        [tag, "".join(a[i:j]), "".join(b[u:v])]
        for tag, i, j, u, v in SequenceMatcher(
            None, a, b, autojunk=len(a) > 3000
        ).get_opcodes()
    ]


def exclusive_focus(code, fact, target, text, paragraph_counts):
    """Bind one complete exclusive fact to a unique named prose paragraph."""
    value, subject = fact["value"], fact["subject"]
    if (
        fact.get("exclusive") is not True
        or fact.get("fragment")
        or not value.startswith(subject)
        or not target.startswith(subject)
        or not re.fullmatch(r"[^。！？\r\n]+。", value)
        or not target.endswith("。")
    ):
        return None
    if code == "13B":
        number = NUMBER.search(value, len(subject))
        if not number:
            return None
        focus = value[: number.start()].strip()
        if len(focus) < len(subject) + 2:
            return None
    else:
        focus = subject + "匿名案例"
        if (
            fact.get("redacted") is not True
            or not re.fullmatch(
                re.escape(focus) + r"记录：一名参与者[一-鿿，、]{4,80}。", value
            )
            or re.search(
                r"姓名|联系|住址|身份证|学号|电话|出生|就读|任职|病历|账号",
                value[len(focus) :],
            )
        ):
            return None
    if focus in text:
        return None
    if subject not in paragraph_counts:
        paragraph_counts[subject] = len(
            re.findall(r"(?m)^" + re.escape(subject) + r"[^\r\n]*。\r?$", text)
        )
    return focus if paragraph_counts[subject] == 1 else None


def conclusion_entity_anchor(text, start, conclusion):
    """Bind a conclusion to an explicit heading entity when its lead is a qualifier."""
    mark = re.match(r"^# ([一-鿿A-Za-z0-9 -]{2,120})\r?\n\r?\n", text)
    if mark is not None and mark.end() <= start:
        heading = mark[1].strip()
        if len(heading) >= 2 and heading in conclusion:
            return heading
    return re.split("[：:，,]", conclusion, maxsplit=1)[-1][:2]


def choices(state, context, blocked, *, trace=None):
    t = state["text"]
    version = fingerprint(t)
    base = {
        "text": t,
        "tenant": context["space"],
        "version": version,
        "frozen": state["frozen"],
        "edited": state["edited"],
    }
    queries = context["queries"]
    marker = CONCLUSION.search(t)
    found = {}
    omitted = {}
    seen = set()
    occurrences = Counter()
    paragraph_counts = {}
    heading_depth = 0
    bindings = recall17.bound_headings(state, context["facts"])
    section = None
    # Unparsed multi-line code/HTML can contain apparent headings and prose.
    safe_prose = not re.search(
        r"(?m)^[ \t]*(?:`{3}|~{3}|<|={3,}[ \t]*\r?$|-{3,}[ \t]*\r?$)", t
    )
    summary_title = (
        TITLE.match(t)
        if safe_prose
        and state["format"] == "markdown"
        and not state["done"]
        and (
            context.get("optimization_track") == "A"
            and not context["strategies"]
            or context.get("mode") in ("人工指定", "单策略实验")
            and OPS["OP_02B"]["parent_strategy_id"] in context["strategies"]
        )
        else None
    )
    faq_matches = (
        list(FAQ_ITEM.finditer(t))
        if safe_prose
        and state["format"] == "markdown"
        and not state["done"]
        and context.get("mode") in ("人工指定", "单策略实验")
        and OPS["OP_03C"]["parent_strategy_id"] in context["strategies"]
        else []
    )
    code_spans = (
        [
            (b.source_start, b.source_end)
            for b in parse_snapshot(t, "markdown").blocks
            if b.block_type == "CODE" and b.source_start is not None
        ]
        if state["format"] == "markdown" and not safe_prose
        else []
    )
    code_starts = [a for a, _ in code_spans]
    faq_offsets = {(match.start(), match.end()) for match in faq_matches}
    targets = (
        sorted([*spans(t), *faq_matches], key=lambda match: match.span())
        if faq_matches
        else spans(t)
    )
    for m in targets:
        preceding_code = bisect_right(code_starts, m.start()) - 1
        if preceding_code >= 0 and code_spans[preceding_code][1] > m.start():
            continue
        if (
            preceding_code + 1 < len(code_starts)
            and code_starts[preceding_code + 1] < m.end()
        ):
            continue
        target = m[0]
        previous_depth = heading_depth
        heading = re.match(r"^(#{1,6})\s", t[m.start() : m.start() + 7])
        parent = section
        if heading:
            heading_depth = len(heading[1])
            bound = bindings.get(m.start())
            section = (*bound, m.end()) if bound else None
        elif target.lstrip().startswith("#"):
            section = None
            parent = None
        anchor = digest(target, occurrences[target])[:12]
        occurrences[target] += 1
        faq_item = m.span() in faq_offsets
        if faq_item:
            codes = ["03C"]
        elif target.startswith("|"):
            codes = ["04B", "04D", "07A"]
            table = state.get("accepted_parameter_table")
            if (
                table
                and not state["done"]
                and (m.start(), m.end(), version)
                == (table["start"], table["end"], table["candidate_sha256"])
            ):
                codes.append("04C")
        elif target.startswith(("#", "**")):
            codes = ["11A", "09A"]
        else:
            codes = ["05C", "06A", "07B", "07C", "08A", "08B", "09B"]
            if re.match(r"大家好|各位读者好|欢迎阅读|您好", target):
                codes.append("01B")
        if safe_prose and not faq_item:
            if "%" in target:
                codes.append("06C")
            if not target.startswith(("#", "**", "|")):
                codes.extend(("13B", "13C"))
                if (
                    context.get("mode") in ("人工指定", "单策略实验")
                    and state["format"] == "markdown"
                    and not state["done"]
                    and len(NUMBER.findall(target)) >= 2
                ):
                    codes.append("04A")
                if (
                    context.get("mode") in ("人工指定", "单策略实验")
                    and not state["done"]
                ):
                    codes.append("05A")
            if parent:
                if heading and heading_depth == 2 and previous_depth == 1:
                    codes.append("09C")
                elif not target.startswith(("#", "**", "|")):
                    codes.extend(("09D", "15A", "15B", "15C", "15E"))
        if summary_title and m.start() == summary_title.end():
            codes.append("02B")
        if marker and marker.start() == m.start():
            codes.append("01A")
        for code in codes:
            op = "OP_" + code
            spec = OPS[op]
            sid = spec["parent_strategy_id"]
            if context.get("optimization_track") == "A" and op not in SOURCE_ONLY:
                continue
            events = trace[op] if trace is not None else None
            if events is not None:
                events["SCANNED_SLOT"] += 1
            if (
                sid in context["paused"]
                or context["strategies"]
                and sid not in context["strategies"]
            ):
                continue
            if (
                code == "11A"
                and heading
                and heading_depth <= previous_depth + 1
                and not state["frozen"]
                and not state["edited"]
            ):
                omitted[op] = "NOT_A_HEADING_GAP"
                continue
            if code == "04D" and "↑" not in target:
                continue
            if code == "07C" and "今年" not in target:
                continue
            if code == "06A" and not re.search(
                r"\d(?![\dA-Za-z%年月日天人个次分钟小时元米千克])", target
            ):
                continue
            key = op + "-" + anchor
            if (
                key in blocked
                or key in seen
                or (context.get("only") and context["only"] != key)
            ):
                continue
            seen.add(key)
            facts = []
            prerequisites = []
            dependencies = []
            alternate_facts = []
            matrix = False
            if code == "04A":
                if t[m.end() :].startswith("\n\n| 对象 |"):
                    omitted[op] = "PARAMETER_TABLE_ALREADY_PRESENT"
                    continue
                facts, prerequisites = parameter_source(
                    context["facts"], target, version
                )
                if not facts:
                    sourced = matrix_source(context["facts"], target, version)
                    if sourced is None:
                        omitted[op] = "MISSING_SAME_VERSION_PARAMETER_SOURCE"
                        continue
                    fact, owners = sourced
                    facts = [fact]
                    if fact["kind"] != PUBLIC_COMPARISON_SPEC:
                        prerequisites = facts
                    matrix = True
                else:
                    owners = [f["subject"] for f in facts]
                    dependencies = [p["fact_id"] for p in prerequisites]
            elif code == "03C":
                question = target.split("\n", 1)[0].removeprefix("问：")
                if (
                    question not in queries
                    or t.count("问：" + question) != 1
                    or (m.start() and not t[: m.start()].endswith("\n\n"))
                    or (m.end() < len(t) and not t[m.end() :].startswith("\n\n"))
                ):
                    continue
                pairs = [
                    f
                    for f in context["facts"]
                    if f["kind"] == "verified_qa_fact"
                    and source_pair(f) == question
                    and f["subject"] in t[: m.start()]
                ]
                if len(pairs) != 1:
                    omitted[op] = "MISSING_EXACT_FAQ_SOURCE"
                    continue
                pair = pairs[0]
                prerequisites = [
                    f | {"version": version}
                    for f in context["facts"]
                    if f["kind"] == "tier_AB_unique_fact"
                    and f.get("exclusive") is True
                    and not f.get("fragment")
                    and f["quote"] == f["value"] == pair["value"]
                    and (f["source_id"], f["source_version"], f["subject"])
                    == (pair["source_id"], pair["source_version"], pair["subject"])
                ]
                if len(prerequisites) != 1:
                    omitted[op] = "MISSING_SAME_VERSION_FAQ_BINDING"
                    continue
                facts = [pair | {"version": version, "question": question}]
                dependencies = [prerequisites[0]["fact_id"]]
            elif code == "04C":
                note = authorized_note(context["facts"], table, queries, version)
                if note is None:
                    omitted[op] = "MISSING_EXACT_PARAMETER_NOTE"
                    continue
                facts = [note]
                dependencies = table["fact_ids"]
            elif op in FACTS:
                facts = [
                    {**f, "version": version}
                    for f in context["facts"]
                    if f["kind"] == FACTS[op] and f["subject"] in target
                ]
                if code in ("08A", "08B"):
                    facts = [
                        f
                        for f in facts
                        if not f.get("fragment")
                        and target.startswith(f["subject"])
                        and f["quote"] == target + "（来源：" + f["value"] + "）"
                        and re.fullmatch(
                            re.escape(f["source_id"])
                            + r"(?:，[一-鿿A-Za-z0-9 -]{2,32})?，(?:19|20)[0-9]{2}年",
                            f["value"],
                        )
                    ]
                if code in ("05C", "09A", "09B") and any(
                    recall17.reserved(f) for f in facts
                ):
                    continue
                if code in ("09C", "09D"):
                    facts = [f for f in facts if f["subject"] == parent[0]]
                if code == "15E" and len(facts) > 1:
                    providers = recall17.equivalent_term_sources(
                        facts, target, parent[0]
                    )
                    if not providers:
                        omitted[op] = "AMBIGUOUS_TERM_RELATION"
                        continue
                    facts = providers[:1]
                    alternate_facts = [f["fact_id"] for f in providers[1:]]
                if len(facts) != 1:
                    if events is not None:
                        reason = (
                            "MISSING_BOUND_FACT"
                            if not facts
                            else "AMBIGUOUS_BOUND_FACT"
                        )
                        events[reason] += 1
                    continue
                f = facts[0]
                if (code in ("05A", "06C") or code in recall17.FOLLOW) and f.get(
                    "fragment"
                ):
                    omitted[op] = "INCOMPLETE_EVIDENCE"
                    continue
                if code in ("13B", "13C"):
                    prerequisites = facts
                    focus = exclusive_focus(code, f, target, t, paragraph_counts)
                    if not focus:
                        omitted[op] = "EXCLUSIVE_FACT_UNBOUND_OR_ALREADY_PRESENT"
                        continue
                if code == "06C":
                    parsed = recall17.percentage(f, target)
                    if parsed is None:
                        omitted[op] = "PERCENT_EVIDENCE_MISMATCH"
                        continue
                    facts = [parsed]
                if code in recall17.FOLLOW:
                    owner, entity_id, section_start = parent
                    dependencies = [entity_id]
                    preceding = t[section_start : m.start()] if code == "15C" else ""
                    following = ""
                    if code in ("09C", "09D"):
                        if not recall17.attribute_title(code, target, owner):
                            continue
                        following = re.split(r"(?m)^[ \t]*#", t[m.end() :], maxsplit=1)[
                            0
                        ]
                    if not recall17.scoped(
                        code, f, target, owner, preceding, following
                    ):
                        continue
                if code == "06A" and (
                    f["value"] in target
                    or not re.search(r"\d+([.]\d+)?(?=[，。；！？,;.\s]|$)", target)
                ):
                    continue
                if code in ("07B", "08B") and ("截至" in target or "来源：" in target):
                    continue
            if context.get("optimization_track") == "C" and not facts:
                omitted[op] = "OPTIMIZATION_TRACK_BOUNDARY"
                continue
            data = {
                **base,
                "facts": facts,
                "target": target,
                "start": m.start(),
                "completed": list(set(state["done"]) - {op}),
            }
            if matrix:
                data["comparison_matrix"] = True
            if code == "02B":
                diagnosis = execute("OP_02A", data)
                if diagnosis["status"] != "DIAGNOSED":
                    omitted[op] = diagnosis["reason"]
                    continue
                extracted = {
                    (p["start"], p["end"], p["text"])
                    for p in diagnosis["details"]["points"]
                }
                points = summary_points(t)
                if not points or any(
                    (a, b, quote) not in extracted
                    or any(a < hi and lo < b for lo, hi in state["frozen"])
                    for a, b, quote in points
                ):
                    omitted[op] = "UNBOUND_EXTRACTIVE_SUMMARY"
                    continue
                data["points"] = [quote for _, _, quote in points]
                data["completed"].append("OP_02A")
                data["literal_summary"] = True
            if code == "03C":
                data["literal_faq_repair"] = True
            if code == "05A":
                data["literal_definition"] = True
            if code == "01A":
                data["entity_anchor"] = conclusion_entity_anchor(t, m.start(), target)
            hits = []
            prerequisite = None
            if code == "02B":
                prerequisite = {
                    "operation": "OP_02A",
                    "status": "DIAGNOSED",
                    "source_sha256": version,
                    "source_spans": [[a, b] for a, b, _ in points],
                }
            if code == "04C":
                data["completed"].append("OP_04A")
                prerequisite = table
            if matrix and facts[0]["kind"] == PUBLIC_COMPARISON_SPEC:
                prerequisite = {
                    "operation": "PUBLIC_COMPARISON_SOURCE",
                    "status": "BOUND",
                    "source_sha256": version,
                    "fact_ids": [facts[0]["fact_id"]],
                }
            if prerequisites:
                binding = execute("OP_13A", data | {"facts": prerequisites})
                if binding["status"] != "BOUND" or binding["details"]["fact_ids"] != [
                    f["fact_id"] for f in prerequisites
                ]:
                    omitted[op] = binding["reason"] or "EXCLUSIVE_FACT_UNBOUND"
                    continue
                data["completed"].append("OP_13A")
                prerequisite = {
                    "operation": "OP_13A",
                    "status": binding["status"],
                    "source_sha256": version,
                    "fact_ids": binding["details"]["fact_ids"],
                }
            for q in queries:
                if code == "03C" and q != question:
                    continue
                if code == "04A" and not all(owner in q for owner in owners):
                    omitted[op] = "PARAMETER_QUERY_SUBJECTS_MISSING"
                    continue
                if code == "04C" and not note_query(q, note["subject"], note["metric"]):
                    continue
                if code == "05A" and q not in (
                    f["subject"] + "是什么",
                    f["subject"] + "是什么？",
                    f["subject"] + "的定义是什么？",
                ):
                    continue
                if code in ("13B", "13C") and focus not in q:
                    omitted[op] = "EXCLUSIVE_FACT_QUERY_MISMATCH"
                    continue
                if code == "09D" and f["value"] not in q:
                    continue
                result = execute(op, {**data, "query": q})
                if events is not None:
                    events["EXECUTOR_" + (result["reason"] or result["status"])] += 1
                if result["changed"]:
                    hits.append(q)
                    picked = result
                else:
                    omitted[op] = result["reason"]
            if not hits:
                continue
            gain = (
                len(hits)
                + int(code in ("04D", "11A", "06A"))
                + sum(q in target for q in hits)
            )
            found[key] = {
                "id": key,
                "operation": op,
                "title": spec["name"],
                "strategy": sid,
                "gain": gain,
                "queries": hits,
                "target": target,
                "start": m.start(),
                "facts": [f["fact_id"] for f in facts] + dependencies,
                **({"alternate_fact_ids": alternate_facts} if alternate_facts else {}),
                "output": picked,
                **({"prerequisite": prerequisite} if prerequisite else {}),
                **({"metric": focus[len(f["subject"]) :]} if code == "13B" else {}),
                **({"note_metric": note["metric"]} if code == "04C" else {}),
            }
            if len(found) >= 32:
                if events is not None:
                    events["CANDIDATE_LIMIT"] += 1
                return found, omitted
    return found, omitted


def budgeted_choices(state, ctx, blocked, used):
    picks, omitted = choices(state, ctx, blocked)
    chars = ctx.get("edit_budget", 0)
    if chars:
        for key, pick in list(picks.items()):
            if used + pick["output"]["details"]["edit_cost_chars"] > chars:
                omitted[pick["operation"]] = "SHARED_EDIT_BUDGET"
                del picks[key]
    return picks, omitted


def decide(state, ctx, remaining, blocked, deadline=None, node_limit=1000, used=0):
    picks, omitted = budgeted_choices(state, ctx, blocked, used)
    actions = []
    for key, a in picks.items():
        conflicts = set(OPS[a["operation"]]["conflicts"])
        exclude = [
            k
            for k, b in picks.items()
            if k != key and (b["start"] == a["start"] or b["operation"] in conflicts)
        ]
        prior = []
        if a["operation"] == "OP_11A":
            prior = [
                k
                for k, b in picks.items()
                if b["operation"] == "OP_11A" and b["start"] < a["start"]
            ][-1:]
        actions.append(
            {
                "id": key,
                "gain": a["gain"],
                "strategy": a["strategy"],
                "queries": [digest(q) for q in a["queries"]],
                "cost": 1,
                "blocks": [str(a["start"])],
                "evidence": a["facts"],
                "excludes": exclude,
                "after": prior,
            }
        )
    payload = {
        "source": "LOCAL_PROXY",
        "article": fingerprint(state["text"]),
        "steps": remaining,
        "budget": remaining,
        "queries": [digest(q) for q in ctx["queries"]],
        "blocks": [str(a["start"]) for a in picks.values()],
        "actions": actions,
        "authorized": [f["fact_id"] for f in ctx["facts"]],
    }
    algo = ctx["algorithm"]
    if budget_expired(deadline):
        return timed_stop(algo), picks, omitted
    solver_ms = (
        min(250, max(1, ceil((deadline - monotonic()) * 1000)))
        if deadline is not None
        else 250
    )
    report = (
        adaptive_plan(payload, time_ms=solver_ms, node_limit=node_limit)
        if algo == "AUTO"
        else plan(payload, algo, time_ms=solver_ms, node_limit=node_limit)
    )
    return report, picks, omitted


DOCUMENT_POLICY = "DOCUMENT_H2"
DOCUMENT_PROBES = 16
DOCUMENT_POLICIES = {
    DOCUMENT_POLICY: (2, DOCUMENT_PROBES),
    "DOCUMENT_H3": (3, 48),
    "DOCUMENT_H5": (5, 96),
}
DOCUMENT_PREDICTION = "geo-document-lookahead-v1"
DOCUMENT_SECONDS = 1.5
DECISION_TRACE_VERSION = "geo-local-decision-trace-v1"


def budget_expired(deadline):
    return deadline is not None and monotonic() >= deadline


def timed_stop(algorithm, previous=None, *, reason="SHARED_TIME_BUDGET"):
    return {
        "algorithm": algorithm,
        "nodes": 0,
        **(previous or {}),
        "operations": [],
        "status": "FEASIBLE",
        "optimal": False,
        "cost": 0,
        "gain": 0,
        "trace": [],
        "stop_reason": reason,
        "fallback": ["BEST_VERIFIED_CHECKPOINT"],
    }


def audit_candidate(state, original, ctx, allowed, pick):
    r = pick["output"]
    after, before = r["text"], state["text"]
    patches = [
        {"start": a, "end": b, "before": before[a:b], "after": c}
        for a, b, c in r["details"]["edits"]
    ]
    note_options = {}
    evidence = allowed
    if pick["operation"] == "OP_04C":
        note = next(f for f in ctx["facts"] if f["fact_id"] == pick["facts"][0])
        reference = Evidence(
            note["quote"].encode(),
            note["fact_id"],
            True,
            datetime.fromisoformat(note["valid_from"]).astimezone(),
            datetime.fromisoformat(note["valid_until"]).astimezone(),
        )
        evidence = [q for q in allowed if q != note["quote"]] + [reference]
        note_options = {
            "as_of": datetime.fromisoformat(ctx["decision_time"]),
            "parameter_note_binding": (note["subject"], pick["note_metric"]),
        }
    audit = verify(
        before,
        after,
        authorized=evidence,
        frozen=state["frozen"],
        source_sha256=fingerprint(before),
        patches=patches,
        allow_parameter_table=pick["operation"] == "OP_04A" and before == original,
        allow_extractive_summary=pick["operation"] == "OP_02B" and before == original,
        queries=ctx["queries"],
        **note_options,
    )
    verdict = audit["status"]
    issues = list(audit["findings"])
    if not (
        audit.get("table_projection")
        or audit.get("extractive_summary")
        or audit.get("parameter_note")
        and before == original
    ):
        full = verify(original, after, authorized=allowed)
        verdict = max(
            (verdict, full["status"]), key=("PASS", "REVIEW_REQUIRED", "BLOCKED").index
        )
        issues.extend(full["findings"])
    if pick["operation"] == "OP_04C" and not audit.get("parameter_note"):
        verdict = "BLOCKED"
        issues.append(
            {
                "code": "UNVERIFIED_PARAMETER_NOTE",
                "detail": "表注缺少独立原表行、版本或有效授权",
                "start": None,
                "end": None,
                "severity": verdict,
                "document": "candidate",
            }
        )
    if pick["operation"] == "OP_02B" and not audit.get("extractive_summary"):
        verdict = "BLOCKED"
        issues.append(
            {
                "code": "UNVERIFIED_EXTRACTIVE_SUMMARY",
                "detail": "摘要缺少完整工况句和原件区间的独立投影证明",
                "start": None,
                "end": None,
                "severity": verdict,
                "document": "candidate",
            }
        )
    postcheck = None
    if projection := audit.get("table_projection"):
        postcheck = {
            "operation": "WP13_PARAMETER_TABLE",
            "status": verdict,
            "candidate_sha256": audit["candidate_sha256"],
            **projection,
        }
    elif proof := audit.get("extractive_summary"):
        postcheck = {
            "operation": "WP13_EXTRACTIVE_SUMMARY",
            "status": verdict,
            "candidate_sha256": audit["candidate_sha256"],
            **proof,
        }
    elif proof := audit.get("parameter_note"):
        postcheck = {
            "operation": "WP13_PARAMETER_NOTE",
            "status": verdict,
            "candidate_sha256": audit["candidate_sha256"],
            **proof,
        }
    elif pick["operation"] == "OP_13B":
        version = r["details"]["version"]
        operation = "OP_13D"
        result = execute(
            operation,
            {
                "text": after,
                "tenant": ctx["space"],
                "version": version,
                "frozen": r["details"]["frozen"],
                "completed": [*state["done"], pick["operation"]],
                "metric": pick["metric"],
                "facts": [
                    f | {"version": version}
                    for f in ctx["facts"]
                    if f["fact_id"] in pick["facts"]
                ],
            },
        )
        status = result["status"]
        postcheck = {
            "operation": operation,
            "status": status,
            "candidate_sha256": version,
            "fact_ids": pick["facts"],
            "semantic_equivalence": result["details"].get("semantic_equivalence"),
        }
        found = result["details"].get("findings", [])
        if status != "DIAGNOSED":
            postcheck["reason"] = result["reason"] or "CASCADE_MISMATCH"
            if verdict == "PASS":
                verdict = "REVIEW_REQUIRED"
            issues.extend(
                {
                    "code": code,
                    "detail": "同一主体与指标存在需复核的跨段差异",
                    "start": start,
                    "end": end,
                    "severity": "REVIEW_REQUIRED",
                    "document": "candidate",
                }
                for start, end, code in (found or [(None, None, "OP_13D_NOT_READY")])
            )
    return verdict, patches, issues, postcheck


def advance_article(state, pick):
    r = pick["output"]
    bindings = state.get("bindings", {})
    if pick["operation"] == "OP_09A":
        bindings = {
            **bindings,
            len(r["details"]["edited"]) - 1: pick["facts"][0],
        }
    return {
        **state,
        "bindings": bindings,
        "text": r["text"],
        "frozen": r["details"]["frozen"],
        "edited": r["details"]["edited"],
        "done": [*state["done"], pick["operation"]],
    }


def state_measurements(document, fmt, query, score, *, snapshot=None, view=None):
    snapshot = snapshot or parse_snapshot(document, fmt)
    view = view or analyze(document, query, fmt, _ir=snapshot)
    graph = build_graph(document, fmt=fmt, _ir=snapshot)
    facts = relate_facts(document, graph)
    return {
        "blocks": len(view["Block"]),
        "features": {key: field["value"] for key, field in view["features"].items()},
        "facts": len(facts["facts"]),
        "fact_relations": len(facts["relationships"]),
        "fact_snapshot_sha256": digest(facts["facts"], facts["relationships"]),
        "query_coverage": [q["coverage"] for q in score["queries"]],
        "query_scope_id": score["scope_id"],
    }


def document_plan(
    state,
    ctx,
    remaining,
    blocked,
    evaluator,
    incumbent,
    hashes,
    cost,
    outer_deadline=None,
    probe_limit=None,
):
    """Search independently checked document states within the active bounds."""
    allowed = [f["quote"] for f in ctx["facts"]]
    algorithm = ctx["algorithm"]
    configured_horizon, configured_limit = DOCUMENT_POLICIES[algorithm]
    deadline = monotonic() + DOCUMENT_SECONDS * (
        1 if algorithm == DOCUMENT_POLICY else configured_horizon
    )
    if outer_deadline is not None:
        deadline = min(deadline, outer_deadline)
    picks, omitted = budgeted_choices(state, ctx, blocked, cost)
    horizon = min(configured_horizon, remaining)
    limit = (
        configured_limit if probe_limit is None else min(configured_limit, probe_limit)
    )
    probes = []
    stop = "HORIZON_EXHAUSTED"
    best, path = incumbent, ()
    trace = []

    # Visit each first action before spending the remaining probes on combinations.
    frontier = deque([(state, (), hashes, cost, picks)])
    while frontier:
        if monotonic() >= deadline or len(probes) >= limit:
            stop = "TIME_BUDGET" if monotonic() >= deadline else "PROBE_BUDGET"
            break
        parent, prefix, versions, used, candidates = frontier.popleft()
        if candidates is None:
            candidates, _ = budgeted_choices(parent, ctx, blocked | set(prefix), used)
        for key, pick in sorted(
            candidates.items(), key=lambda row: (-row[1]["gain"], row[0])
        ):
            if monotonic() >= deadline or len(probes) >= limit:
                stop = "TIME_BUDGET" if monotonic() >= deadline else "PROBE_BUDGET"
                frontier.clear()
                break
            result = pick["output"]
            v = result["details"]["version"]
            route = (*prefix, key)
            probe = {
                "path": list(route),
                "source": result["details"]["source_sha256"],
                "candidate": v,
                "evaluation_status": "DOCUMENT_CYCLE",
                "score": None,
            }
            probes.append(probe)
            if v in versions:
                continue
            verdict, _, _, postcheck = audit_candidate(
                parent, evaluator.source, ctx, allowed, pick
            )
            if postcheck:
                probe["postcheck"] = postcheck
            if pick.get("alternate_fact_ids"):
                probe["fact_ids"] = pick["facts"]
                probe["alternate_fact_ids"] = pick["alternate_fact_ids"]
            probe["evaluation_status"] = verdict
            if verdict != "PASS":
                continue
            candidate_cost = used + result["details"]["edit_cost_chars"]
            scoring = evaluator.compare(
                result["text"], verdict=verdict, edit_characters=candidate_cost
            )
            probe.update(
                verification=verdict,
                evaluation_status=scoring["status"],
                edit_characters=candidate_cost,
                score=scoring["score"],
            )
            if algorithm != DOCUMENT_POLICY:
                probe["state"] = state_measurements(
                    result["text"], parent["format"], ctx["queries"][0], scoring
                )
            if monotonic() >= deadline:
                probe["completed_after_deadline"] = True
                stop = "TIME_BUDGET"
                frontier.clear()
                break
            if better_checkpoint(scoring, best):
                best, path = scoring, route
                trace = [{"base": picks[path[0]]["gain"]}]
            if len(route) < horizon:
                updated = advance_article(parent, pick)
                frontier.append((updated, route, versions | {v}, candidate_cost, None))
    report = {
        "algorithm": algorithm,
        "source": "LOCAL_TEXT",
        "operations": list(path),
        "status": "FEASIBLE",
        "optimal": False,
        "nodes": len(probes),
        "cost": len(path),
        "stop_reason": stop,
        "horizon": horizon,
        "trace": trace,
        "probes": probes,
        "probe_limit": limit,
        "selection_metric": incumbent["selection_metric"],
        "incumbent_score": incumbent["score"],
        "checkpoint_score": best["score"],
        "scope_id": incumbent["scope_id"],
        "fallback": [] if path else ["BEST_VERIFIED_CHECKPOINT"],
        "platform_gain": None,
    }
    return report, picks, omitted


def start(
    store,
    space,
    name,
    revision,
    queries,
    strategies,
    algorithm,
    budget,
    scope="",
    mode=MODES[0],
    runtime_ms=0,
    node_budget=0,
    edit_budget=0,
    optimization_track=None,
):
    doc = document(store, space, name, revision)
    if doc["format"] not in ("markdown", "text"):
        raise ValueError("请先转换为 Markdown 或纯文本并保存")
    if (
        not isinstance(queries, list)
        or not 1 <= len(queries) <= 12
        or not all(isinstance(q, str) and q.strip() and len(q) <= 256 for q in queries)
    ):
        raise ValueError("请提供 1 至 12 条目标查询")
    queries = list(dict.fromkeys(q.strip() for q in queries))
    if (
        not isinstance(strategies, list)
        or set(strategies) - {o["parent_strategy_id"] for o in OPS.values()}
        or type(budget) != int
        or not 1 <= budget <= 10
        or type(runtime_ms) is not int
        or not 0 <= runtime_ms <= 60000
        or type(node_budget) is not int
        or not 0 <= node_budget <= 5000
        or type(edit_budget) is not int
        or not 0 <= edit_budget <= 200000
        or algorithm not in (*ALGORITHMS, "AUTO", *DOCUMENT_POLICIES)
        or mode not in MODES
        or optimization_track not in (None, "A", "C")
    ):
        raise ValueError("策略或预算无效")
    if (
        (mode in MODES[1:5] and not strategies)
        or (mode == "单策略实验" and len(strategies) != 1)
        or (mode == "多策略组合" and len(set(strategies)) < 2)
    ):
        raise ValueError("所选策略数量与模式不一致")
    facts, paused, stamp = resources(store, space, scope)
    article_id = digest(space, name)
    ctx = {
        "space": space,
        "name": name,
        "scope": scope,
        "mode": mode,
        "revision": revision,
        "queries": queries,
        "strategies": strategies,
        "algorithm": algorithm,
        "budget": budget,
        "runtime_ms": runtime_ms,
        "node_budget": node_budget,
        "edit_budget": edit_budget,
        "optimization_track": optimization_track,
        "stamp": stamp,
        "facts": facts,
        "paused": sorted(paused),
        "article_id": article_id,
        "version_id": digest(article_id, revision, doc["text"]),
        "query_ids": [digest(space, q) for q in queries],
        "execution_id": str(uuid4()),
        "experiment_id": str(uuid4()),
        "decision_time": now(),
    }
    state = {**doc, "edited": [], "done": [], "bindings": {}}
    if (
        mode in ("人工指定", "单策略实验")
        and doc["format"] == "markdown"
        and OPS["OP_04C"]["parent_strategy_id"] in strategies
    ):
        state["accepted_parameter_table"] = accepted_table(
            store, space, name, revision, doc, scope, facts
        )
    return ctx, state


def expose(picks):
    return [{k: v for k, v in row.items() if k != "output"} for row in picks.values()]


def simulate(ctx, state, *, preview=False, skip=()):
    from geo.studio.review2 import local_reward

    limit_ms = ctx.get("runtime_ms", 0)
    started = monotonic()
    deadline = started + limit_ms / 1000 if limit_ms else None
    original = state["text"]
    checks = []
    rounds = []
    decisions = []
    blocked = set(skip)
    spent = 0
    nodes = 0
    best = 0
    path_chars = 0
    attempted_chars = 0
    selected = []
    allowed = [f["quote"] for f in ctx["facts"]]
    algorithm = ctx["algorithm"]
    document_policy = algorithm in DOCUMENT_POLICIES
    node_budget = ctx.get("node_budget", 0)
    cached_path = deque()
    evaluator = (
        LocalEvidence(original, ctx["queries"], allowed)
        if document_policy or not preview
        else None
    )
    kept_eval = evaluator.compare(original, verdict="PASS") if evaluator else None
    first = analyze(original, ctx["queries"][0], state["format"])
    current = first
    versions = {fingerprint(original)}
    last_plan = None
    while spent < ctx["budget"] and len(checks) < 32:
        remaining = ctx["budget"] - spent
        remaining_nodes = node_budget - nodes if node_budget else None
        if budget_expired(deadline):
            report, picks, omitted = timed_stop(algorithm), {}, {}
        elif cached_path:
            key, source_sha, candidate_sha, forecast = cached_path[0]
            picks, omitted = budgeted_choices(state, ctx, blocked, path_chars)
            if key in picks and (
                picks[key]["output"]["details"]["source_sha256"],
                picks[key]["output"]["details"]["version"],
            ) == (source_sha, candidate_sha):
                report = timed_stop(algorithm, reason="VERIFIED_PATH_REPLAY") | {
                    "operations": [key],
                    "trace": [{"base": picks[key]["gain"]}],
                    "fallback": [],
                    "checkpoint_score": forecast,
                }
            else:
                report = timed_stop(algorithm, reason="VERIFIED_PATH_CHANGED")
        elif remaining_nodes == 0:
            report, picks, omitted = (
                timed_stop(algorithm, reason="SHARED_NODE_BUDGET"),
                {},
                {},
            )
        elif document_policy:
            report, picks, omitted = document_plan(
                state,
                ctx,
                remaining,
                blocked,
                evaluator,
                kept_eval,
                versions,
                path_chars,
                deadline,
                remaining_nodes,
            )
            if (algorithm != DOCUMENT_POLICY or node_budget) and report["operations"]:
                selected_path = tuple(report["operations"])
                proofs = {tuple(p["path"]): p for p in report["probes"]}
                cached_path.extend(
                    (
                        key,
                        proofs[selected_path[:i]]["source"],
                        proofs[selected_path[:i]]["candidate"],
                        report["checkpoint_score"],
                    )
                    for i, key in enumerate(selected_path, 1)
                )
        else:
            report, picks, omitted = decide(
                state,
                ctx,
                remaining,
                blocked,
                deadline,
                node_limit=remaining_nodes or 1000,
                used=path_chars,
            )
        if budget_expired(deadline):
            report = timed_stop(ctx["algorithm"], report)
        last_plan = report
        if preview:
            return {
                "report": report,
                "actions": expose(picks),
                "excluded": omitted,
                "evidence": [
                    [f["subject"], f["kind"], f["source_id"]] for f in ctx["facts"]
                ],
                "paused": ctx["paused"],
                "diagnosis": first["diagnosis"],
                "execution_id": ctx["execution_id"],
                "execution_contract": EXECUTION_CONTRACT,
                "stamp": ctx["stamp"],
                "runtime_limit_ms": limit_ms or None,
                "model": "未配置 · 仅执行确定性操作",
                "prediction": {
                    "version": DOCUMENT_PREDICTION
                    if document_policy
                    else PREDICTION_VERSION,
                    "unit": "LOCAL_EVIDENCE_COVERAGE_DELTA"
                    if document_policy
                    else "QUERY_ACTION_PRIORITY",
                    "budget_unit": "STEP",
                    "currency_cost": None,
                    "platform_gain": None,
                },
            }
        nodes += report["nodes"]
        key = next(iter(report["operations"]), None)
        decision = {
            "at": now(),
            "input_sha256": fingerprint(state["text"]),
            "authorized_snapshot": ctx.get("stamp"),
            "remaining_steps": remaining,
            "remaining_nodes": remaining_nodes,
            "available_edit_characters": ctx["edit_budget"] - path_chars
            if ctx.get("edit_budget")
            else None,
            "completed": list(state["done"]),
            "excluded": dict(omitted),
            "blocked": sorted(blocked),
            "candidates": [
                {
                    "id": candidate_id,
                    "operation": candidate["operation"],
                    "query_priority": candidate["gain"],
                    "fact_ids": candidate["facts"],
                }
                for candidate_id, candidate in picks.items()
            ],
            "selected": key,
            "planner": report["algorithm"],
            "stop_reason": report["stop_reason"],
        }
        decisions.append(decision)
        if key is None:
            break
        pick = picks[key]
        r = pick["output"]
        after = r["text"]
        before = state["text"]
        verdict, patches, issues, postcheck = audit_candidate(
            state, original, ctx, allowed, pick
        )
        if verdict == "PASS" and r["details"]["version"] in versions:
            verdict = "BLOCKED"
            issues.append(
                {
                    "code": "DOCUMENT_CYCLE",
                    "detail": "候选与当前路径中的既有版本重复",
                    "start": None,
                    "end": None,
                    "severity": verdict,
                    "document": "candidate",
                }
            )
        gain = local_reward(original, after, ctx["queries"])
        edit_chars = r["details"]["edit_cost_chars"]
        attempted_chars += edit_chars
        evaluation = evaluator.compare(
            after,
            verdict=verdict,
            edit_characters=path_chars + edit_chars,
            attempted_edit_characters=attempted_chars,
        )
        measured_state = measured_view = None
        if verdict == "PASS" and algorithm in ("DOCUMENT_H3", "DOCUMENT_H5"):
            parsed = parse_snapshot(after, state["format"])
            measured_view = analyze(
                after, ctx["queries"][0], state["format"], _ir=parsed
            )
            measured_state = state_measurements(
                after,
                state["format"],
                ctx["queries"][0],
                evaluation,
                snapshot=parsed,
                view=measured_view,
            )
        if verdict == "PASS" and budget_expired(deadline):
            verdict = "REVIEW_REQUIRED"
            issues.append(
                {
                    "code": "SHARED_TIME_BUDGET",
                    "detail": "核验完成时已超出本次共同时间预算",
                    "severity": verdict,
                    "start": None,
                    "end": None,
                    "document": "candidate",
                }
            )
            evaluation = evaluator.compare(
                after,
                verdict=verdict,
                edit_characters=path_chars + edit_chars,
                attempted_edit_characters=attempted_chars,
            )
        row = {
            "id": key,
            "name": pick["title"],
            "strategy": pick["strategy"],
            "operation": pick["operation"],
            **(
                {"generation_source": r["details"]["source"]}
                if "source" in r["details"]
                else {}
            ),
            "query_hits": pick["queries"],
            "before": before,
            "text": after,
            "patches": patches,
            "frozen": r["details"]["frozen"],
            "diff": short_diff(before, after),
            "reward": gain,
            "evaluation": evaluation,
            "prediction": {
                "version": DOCUMENT_PREDICTION
                if document_policy
                else PREDICTION_VERSION,
                "priority": pick["gain"],
                **(
                    {"projected_checkpoint_score": report["checkpoint_score"]}
                    if document_policy
                    else {}
                ),
                "budget_steps": 1,
                "currency_cost": None,
            },
            "verdict": verdict,
            "issues": issues,
            **({"postcheck": postcheck} if postcheck else {}),
            "plan": report,
            "fact_ids": pick["facts"],
            **(
                {"alternate_fact_ids": pick["alternate_fact_ids"]}
                if pick.get("alternate_fact_ids")
                else {}
            ),
            **(
                {"prerequisite": pick["prerequisite"]} if "prerequisite" in pick else {}
            ),
            "remaining": ctx["budget"] - spent - 1,
            **({"state_measurements": measured_state} if measured_state else {}),
        }
        decision["observation"] = {
            "verdict": verdict,
            "candidate_sha256": evaluation["candidate_sha256"],
            "scope_id": evaluation["scope_id"],
            "evaluation_version": evaluation["version"],
            "local_score_from_original": evaluation["score"],
            "edit_characters": edit_chars,
            "issues": list(dict.fromkeys(issue["code"] for issue in issues)),
            **({"postcheck": postcheck} if postcheck else {}),
        }
        checks.append(row)
        if verdict != "PASS":
            blocked.add(key)
            cached_path.clear()
            continue
        if cached_path:
            cached_path.popleft()
        path_chars += edit_chars
        spent += 1
        state = advance_article(state, pick)
        versions.add(r["details"]["version"])
        previous_eval = (
            rounds[-1]["evaluation"]
            if rounds
            else evaluator.compare(original, verdict="PASS")
        )
        prior_score, current_score = previous_eval["score"], evaluation["score"]
        row["evaluation"]["step_score"] = (
            current_score - prior_score
            if current_score is not None and prior_score is not None
            else None
        )
        decision["observation"]["local_step_score"] = row["evaluation"]["step_score"]
        row["step_change"] = adjacent(
            ctx["queries"], gain, rounds[-1]["reward"] if rounds else None
        )
        selected.append(pick["strategy"])
        current = measured_view or analyze(after, ctx["queries"][0], state["format"])
        row["diagnosis"] = current["diagnosis"]
        row["blocks"] = len(current["Block"])
        row["version_id"] = digest(ctx["article_id"], ctx["execution_id"], spent, after)
        rounds.append(row)
        if better_checkpoint(evaluation, kept_eval):
            kept_eval = evaluation
            best = spent
    kept = rounds[best - 1] if best else None
    return {
        **{k: v for k, v in ctx.items() if k not in ("facts", "paused")},
        "strategy_ids": list(dict.fromkeys(selected)),
        "features": {k: r["value"] for k, r in first["features"].items()},
        "original": original,
        "text": kept["text"] if kept else original,
        "verdict": "PASS" if kept else "NO_OP",
        "local_gain": kept["reward"]["local_gain"] if kept else 0.0,
        "evaluation": {
            **kept_eval,
            "cost": {**kept_eval["cost"], "attempted_edit_characters": attempted_chars},
        },
        "rounds": rounds,
        "best": best,
        "rejected": [c for c in checks if c["verdict"] != "PASS"],
        "decision_trace": {
            "version": DECISION_TRACE_VERSION,
            "mechanism": "deterministic_rule",
            "propensity": None,
            "decisions": decisions,
            "recommended_checkpoint": best,
            "causal_gain": None,
        },
        "counts": {
            "text_edits": spent,
            "simulated_nodes": nodes,
            "replans": max(0, len(checks) - 1),
            "evaluated": len(checks),
            "model_calls": 0,
        },
        **({"last_document_plan": last_plan} if document_policy else {}),
        **(
            {
                "runtime": {
                    "limit_ms": limit_ms,
                    "elapsed_ms": round((monotonic() - started) * 1000, 2),
                    "expired": budget_expired(deadline),
                }
            }
            if limit_ms
            else {}
        ),
        "publication": False,
    }


def run_article(store, space, name, revision, queries, strategies, algorithm, budget):
    ctx, state = start(
        store, space, name, revision, queries, strategies, algorithm, budget
    )
    result = simulate(ctx, state)
    save_flow(store, ctx, "flow_run", result)
    return result


def export(doc, fmt):
    s = doc["text"]
    if fmt == "md":
        return s.encode()
    if fmt == "html":
        return (
            '<!doctype html><html lang="zh"><meta charset="utf-8"><title>'
            + escape(doc["name"])
            + '</title><article style="white-space:pre-wrap">'
            + escape(s)
            + "</article></html>"
        ).encode()
    if fmt != "docx":
        raise ValueError("无此格式")
    buffer = io.BytesIO()
    paras = []
    for line in s.split("\n"):
        m = re.match(r"^(#{1,6}) ", line)
        run = '<w:rPr><w:b/><w:sz w:val="32"/></w:rPr>' if m else ""
        paras.append(
            "<w:p><w:r>"
            + run
            + '<w:t xml:space="preserve">'
            + escape(line)
            + "</w:t></w:r></w:p>"
        )
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            + "".join(paras)
            + "</w:body></w:document>",
        )
    return buffer.getvalue()


class DraftNeedsReview(Conflict):
    """An unpublished draft still differs from the saved article."""


def require_resolved_draft(store, space, name, revision, doc):
    rows = store.read(space, "draft", name)
    if not rows or rows[0]["body"].get("revision") != revision:
        return
    draft = rows[0]["body"]
    fields = ("text", "format", "query", "frozen")
    queries = doc.get("queries", [doc["query"]] if doc.get("query") else [])
    if (
        any(draft.get(field) != doc.get(field) for field in fields)
        or draft.get("queries", queries) != queries
        or draft.get("origin", doc.get("origin")) != doc.get("origin")
    ):
        raise DraftNeedsReview("请先回编辑器核对待恢复的草稿，再重新生成计划")


def feedback(store, p):
    s = p["space"]
    key = p["execution_id"]
    rows = store.read(s, "flow_run", key)
    if not rows:
        raise PermissionError()
    r = rows[0]["body"]
    idx = p["round"]
    if (
        type(idx) != int
        or not 0 <= idx <= len(r["rounds"])
        or p["action"] not in ("accept", "reject")
    ):
        raise ValueError("无效裁决")
    accepted = p["action"] == "accept"
    step = r["rounds"][idx - 1] if idx else None
    if accepted and (not step or step["verdict"] != "PASS"):
        raise PermissionError()
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        locked = store.bind(db)
        doc = document(locked, s, r["name"], r["revision"])
        revision = r["revision"]
        if accepted:
            require_resolved_draft(locked, s, r["name"], revision, doc)
            if resources(locked, s, r["scope"])[2] != r["stamp"]:
                raise Conflict("authorization changed")
            doc = {
                **doc,
                "text": step["text"],
                "frozen": step["frozen"],
                "execution_id": key,
                "queries": r["queries"],
                "query": r["queries"][0],
            }
            revision += 1
        sample = {
            k: r[k]
            for k in (
                "article_id",
                "version_id",
                "execution_id",
                "experiment_id",
                "query_ids",
                "features",
                "decision_time",
            )
        }
        sample.update(
            strategy_ids=[x["strategy"] for x in r["rounds"][:idx]],
            feedback_time=now(),
            prediction=sum(x["plan"]["trace"][0]["base"] for x in r["rounds"][:idx]),
            actual=None,
            local_delta=step["reward"]["local_gain"] if step else None,
            verdict=step["verdict"] if step else r["verdict"],
            authorized=False,
            propensity=None,
            feedback=str(p.get("feedback", ""))[:3000],
            action=p["action"],
            round=idx,
            result_revision=revision,
        )
        if trace := r.get("decision_trace"):
            studies = locked.rows(
                """SELECT name AS study_id FROM geo_studio.records
                WHERE space=:space AND kind='retrieval_study'
                  AND body->>'execution_id'=:execution
                  AND body->>'round'=:checkpoint
                  AND body->>'source_revision'=:source_revision
                ORDER BY created DESC, name DESC LIMIT 12""",
                space=s,
                execution=key,
                checkpoint=str(idx),
                source_revision=str(r["revision"]),
            )
            sample["local_decision"] = {
                "trace_version": trace["version"],
                "trace_sha256": digest(trace),
                "mechanism": trace["mechanism"],
                "recommended_checkpoint": trace["recommended_checkpoint"],
                "accepted_checkpoint": idx if accepted else 0,
                "observed_candidate_score": step["evaluation"]["score"]
                if step
                else None,
                "observation_scope_id": (
                    step["evaluation"]["scope_id"]
                    if step
                    else r["evaluation"]["scope_id"]
                ),
                "evaluation_version": r["evaluation"]["version"],
                "retrieval_study_ids": [x["study_id"] for x in studies],
                "causal_gain": None,
            }
        writes = [("flow_feedback", key, 1, sample)]
        if accepted:
            writes.append(("article", r["name"], revision, doc))
        try:
            for kind, name, rev, body in writes:
                db.execute(
                    sql(
                        "INSERT INTO geo_studio.records(space,kind,name,revision,body) VALUES(:s,:k,:n,:r,CAST(:b AS jsonb))"
                    ),
                    {"s": s, "k": kind, "n": name, "r": rev, "b": encoded(body)},
                )
        except IntegrityError as e:
            raise Conflict("duplicate review") from e
    return sample


def save_flow(store, ctx, kind, body):
    space = ctx["space"]
    scope = ctx["scope"]
    # Keep expensive simulation outside the lock. A concurrent withdrawal,
    # revision or permission change must win if committed before this check.
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        locked = store.bind(db)
        document(locked, space, ctx["name"], ctx["revision"])
        if resources(locked, space, scope)[2] != ctx["stamp"]:
            raise Conflict("授权变化")
        return locked.save(space, kind, ctx["execution_id"], body)


def install(app, store, *, root=None):
    from geo.studio import retrieval075
    from geo.studio.engine_v1 import install as install_engine
    from geo.studio.mvp_api import install as install_mvp

    install_mvp(app, store)
    install_engine(app, store)
    from geo.studio.engine_feedback import install as install_engine_feedback

    install_engine_feedback(app, store)
    from geo.studio.engine_v3_api import install as install_lab3

    install_lab3(app, store)
    from geo.studio.engine_v4_api import install as install_lab4

    install_lab4(app, store)
    retrieval075.install(app, store)

    def validate_origin(space, body):
        if "origin" in body:
            from geo.studio.objects27 import checked_origin
            from geo.studio.service import ROOT

            body["origin"] = checked_origin(root or ROOT, space, body["origin"])

    @app.post("/api/flow/intelligence")
    def intelligence(p: dict):
        from geo.studio.intelligence import diagnose

        ctx, source = start(
            store, p["space"], p["name"], p["revision"], p["queries"], [], "GREEDY", 1
        )
        return diagnose(source["text"], ctx["queries"], source["format"], extended=True)

    @app.post("/api/flow/multi-trial")
    def multi_trial(p: dict):
        from geo.studio.rd4_trial import preview

        if type(p.get("generate", False)) is not bool:
            raise HTTPException(422, "本机推理开关无效")
        ctx, source = start(
            store,
            p["space"],
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        report = preview(
            source, ctx["queries"], ctx["paused"], p.get("generate", False)
        )
        document(store, p["space"], p["name"], p["revision"])
        if resources(store, p["space"], ctx["scope"])[2] != ctx["stamp"]:
            raise Conflict("strategy snapshot changed")
        return report | {"source_revision": p["revision"]}

    @app.post("/api/flow/evidence-trial")
    def evidence_trial(p: dict):
        from geo.studio.rd3_editor import trial
        from geo.studio.rd3_order import supplement

        ctx, source = start(
            store,
            p["space"],
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        if len(ctx["queries"]) != 1:
            raise HTTPException(422, "请选择一个目标问题")
        report = trial(
            source["text"], ctx["queries"][0], source["format"], source["frozen"]
        )
        for edit in report["options"]:
            edit["review"] = supplement(source["text"], edit)
        return report | {"source_revision": p["revision"], "mode": "RESEARCH_ONLY"}

    @app.post("/api/flow/candidate-review")
    def candidate_review(p: dict):
        from geo.studio.candidate_review import review

        ctx, source = start(
            store,
            p["space"],
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        return review(
            source["text"], source["format"], ctx["queries"], source["frozen"]
        ) | {"source_revision": p["revision"]}

    @app.post("/api/flow/source-layout")
    def source_layout(p: dict):
        from geo.document_processing.studio_layout import structure
        from geo.studio.article_types import article_types
        from geo.studio.query_evidence import evidence_matches, understand

        ctx, source = start(
            store,
            p["space"],
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        text, fmt = source["text"], source["format"]
        ir = parse_snapshot(text, fmt)
        layout = structure(text, ir)
        analysis = [understand(q) for q in ctx["queries"]]
        _, valid_slots, _ = active_evidence(
            store, ctx["space"], ctx["scope"], date.today().isoformat()
        )
        linked_facts = relate_facts(
            text, build_graph(text, fmt=fmt, _ir=ir), valid_slots, access_checked=True
        )
        mentions = [
            evidence_matches(text, layout, item, facts=linked_facts)
            for item in analysis
        ]
        return {
            "layout": layout,
            "types": article_types(text, layout),
            "query_interpretations": analysis,
            "evidence_matches": mentions,
            "fact_graph": linked_facts,
        }

    @app.post("/api/flow/opportunities")
    def edit_opportunities(p: dict):
        from geo.studio.intelligence import diagnose
        from geo.studio.opportunities import opportunities

        ctx, source = start(
            store,
            p["space"],
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        report = diagnose(
            source["text"], ctx["queries"], source["format"], extended=True
        )
        slots, omitted = choices(source, ctx, set())
        return {
            "diagnosis": report,
            "excluded": omitted,
            "opportunities": opportunities(
                report,
                candidate_picks=slots.values(),
                facts=ctx["facts"],
                frozen=source["frozen"],
            ),
        }

    @app.post("/api/flow/semantic/plan")
    def semantic_plan(p: dict):
        from geo.studio import core_rewrite
        from geo.studio.intelligence import diagnose
        from geo.studio.opportunities import opportunities

        ctx, source = start(
            store,
            p["space"],
            p["name"],
            p["revision"],
            p["queries"],
            [],
            "GREEDY",
            1,
            scope=p.get("scope", ""),
        )
        report = diagnose(source["text"], ctx["queries"], source["format"])
        choices_for_review = opportunities(
            report, frozen=source["frozen"], facts=ctx["facts"]
        )
        plan = core_rewrite.semantic_plan(
            source["text"],
            source["format"],
            ctx["queries"],
            choices_for_review,
            source["frozen"],
            max_chars=p.get("edit_budget", 340),
        )
        stored = {k: ctx[k] for k in ("name", "revision", "queries", "scope", "stamp")}
        store.save(ctx["space"], "semantic_plan", plan["id"], stored | {"plan": plan})
        return plan

    @app.post("/api/flow/semantic/run")
    def semantic_run(p: dict):
        from geo.studio import core_rewrite

        space, key = p["space"], p["plan"]
        records = store.read(space, "semantic_plan", key)
        if not records or p.get("approve") is not True:
            raise PermissionError()
        record = records[0]["body"]
        name, revision, queries = record["name"], record["revision"], record["queries"]
        scope = record["scope"]
        source = document(store, space, name, revision)
        require_resolved_draft(store, space, name, revision, source)
        if resources(store, space, scope)[2] != record["stamp"]:
            raise Conflict("authorization changed")
        saved = store.read(space, "semantic_candidate", key)
        if saved:
            result = saved[0]["body"]
            if result["status"] == "RUNNING":
                raise Conflict("语义候选仍在处理中")
            return result
        store.save(space, "semantic_candidate", key, {"status": "RUNNING"})
        try:
            result = core_rewrite.execute(
                source["text"],
                source["format"],
                queries,
                source["frozen"],
                record["plan"],
            )
            current = document(store, space, name, revision)
            if (
                current["text"] != source["text"]
                or resources(store, space, scope)[2] != record["stamp"]
            ):
                raise Conflict("authorization or source changed")
        except Conflict:
            store.save(
                space, "semantic_candidate", key, {"status": "STALE_RESULT"}, base=1
            )
            raise
        except (httpx.HTTPError, ContentError, ValueError, KeyError) as error:
            result = {
                "status": "MODEL_OR_CONTRACT_UNAVAILABLE",
                "candidate": None,
                "error_type": type(error).__name__,
            }
        result.update(
            {
                "retained": source["text"],
                "source_revision": revision,
                "publication": False,
            }
        )
        if result.get("candidate"):
            result["diff"] = short_diff(source["text"], result["candidate"])
        store.save(space, "semantic_candidate", key, result, base=1)
        return result

    @app.post("/api/flow/plan")
    def propose(p: dict):
        args = {
            k: p[k]
            for k in (
                "space",
                "name",
                "revision",
                "queries",
                "strategies",
                "algorithm",
                "budget",
                "mode",
            )
        }
        args["scope"] = p.get("scope", "")
        args["runtime_ms"] = p.get("runtime_ms", 0)
        args["node_budget"] = p.get("node_budget", 0)
        args["edit_budget"] = p.get("edit_budget", 0)
        args["optimization_track"] = p.get("optimization_track")
        ctx, state = start(store, **args)
        proposal = simulate(ctx, state, preview=True)
        save_flow(
            store,
            ctx,
            "flow_plan",
            {"params": args, "plan": proposal, "at": ctx["decision_time"]},
        )
        return proposal

    @app.post("/api/flow/run")
    def run(p: dict):
        s = p["space"]
        plan_id = p["plan"]
        rows = store.read(s, "flow_plan", plan_id)
        if not rows or p.get("approve") is not True:
            raise PermissionError()
        proposal = rows[0]["body"]
        if proposal["plan"].get("execution_contract") != EXECUTION_CONTRACT:
            raise HTTPException(409, "执行版本已更新，请重新生成计划")
        ctx, state = start(store, **proposal["params"])
        if ctx["stamp"] != proposal["plan"]["stamp"]:
            raise Conflict("authority changed")
        ctx["experiment_id"] = plan_id
        skip = p.get("skip", [])
        if not isinstance(skip, list) or not all(isinstance(i, str) for i in skip):
            raise ValueError("无效排除记录")
        if p.get("only"):
            only = p["only"]
            if only not in {a["id"] for a in proposal["plan"]["actions"]}:
                raise PermissionError()
            skip = [a["id"] for a in proposal["plan"]["actions"] if a["id"] != only]
            ctx["budget"] = 1
            ctx["only"] = only
        report = simulate(ctx, state, skip=skip)
        save_flow(store, ctx, "flow_run", report)
        return report

    @app.post("/api/flow/feedback")
    def decide_feedback(p: dict):
        try:
            return feedback(store, p)
        except DraftNeedsReview as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/api/flow/runs")
    def runs(space: str, name: str):
        return [
            with_steps(r["body"])
            for r in store.read(space, "flow_run")
            if r["body"]["name"] == name
        ]

    @app.get("/api/flow/run-history")
    def run_history(space: str, name: str, after: str = "", limit: int = 12):
        if not 1 <= limit <= 50:
            raise ValueError("历史页大小须介于 1 与 50")
        params = {"s": space, "article": name, "size": limit + 1}
        restriction = ""
        if after:
            anchor = store.rows(
                """SELECT created FROM geo_studio.records
                WHERE space=:s AND kind='flow_run' AND name=:key AND body->>'name'=:article""",
                s=space,
                key=after,
                article=name,
            )
            if not anchor:
                raise PermissionError()
            params.update({"key": after, "created": anchor[0]["created"]})
            restriction = " AND (created, name) < (:created, :key)"
        rows = store.rows(
            """SELECT name AS execution_id, created,
                      body->>'revision' AS revision, body->>'algorithm' AS algorithm,
                      CASE WHEN jsonb_typeof(body->'rounds')='array'
                      THEN jsonb_array_length(body->'rounds') ELSE 0 END AS rounds
               FROM geo_studio.records
               WHERE space=:s AND kind='flow_run' AND body->>'name'=:article"""
            + restriction
            + " ORDER BY created DESC, name DESC LIMIT :size",
            **params,
        )
        return {
            "items": rows[:limit],
            "next": rows[limit - 1]["execution_id"] if len(rows) > limit else None,
        }

    @app.get("/api/flow/run")
    def read_run(space: str, name: str, execution_id: str):
        rows = store.read(space, "flow_run", execution_id)
        if not rows or rows[0]["body"]["name"] != name:
            raise PermissionError()
        result = with_steps(rows[0]["body"])
        decisions = store.read(space, "flow_feedback", execution_id)
        if decisions:
            body = decisions[0]["body"]
            result["review"] = {
                k: body[k]
                for k in ("action", "round", "result_revision", "feedback_time")
            }
        return result

    @app.post("/api/flow/export")
    def download(p: dict):
        doc = document(store, p["space"], p["name"], p["revision"])
        return {"data": base64.b64encode(export(doc, p["format"])).decode()}

    @app.post("/api/flow/draft")
    def draft(p: dict):
        s, n = p["space"], p["name"]
        if (
            not store.read("_", "project", s)
            or not isinstance(n, str)
            or not n.strip()
            or not isinstance(p["text"], str)
            or len(p["text"]) > 500000
            or p["format"] not in ("text", "markdown", "html")
            or not isinstance(p["query"], str)
            or any(type(p[k]) is not int or p[k] < 0 for k in ("revision", "base"))
        ):
            raise ValueError("无效草稿")
        check_frozen(p["text"], p["frozen"])
        body = {k: p[k] for k in ("text", "query", "revision", "format", "frozen")}
        if "origin" in p:
            body["origin"] = p["origin"]
            validate_origin(s, body)
        if "queries" in p:
            if not isinstance(p["queries"], list) or not all(
                isinstance(q, str) for q in p["queries"]
            ):
                raise ValueError("无效目标查询")
            body["queries"] = p["queries"]
        with store.engine.begin() as db:
            db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
            writer = store.bind(db)
            if p["revision"]:
                document(writer, s, n, p["revision"])
            elif writer.read(s, "article", n):
                raise Conflict("article already exists")
            return writer.save(s, "draft", n, body, p["base"])

    @app.get("/api/flow/draft")
    def drafts(space: str, name: str, expected: int | None = None):
        rows = store.read(space, "draft", name)
        if expected is not None:
            if (
                not rows
                or rows[0]["revision"] != expected
                or rows[0]["body"]["revision"] != 0
                or store.read(space, "article", name)
            ):
                raise Conflict("new draft has changed")
            body = rows[0]["body"]
            check_frozen(body["text"], body["frozen"])
            validate_origin(space, body)
        return rows

    @app.get("/api/flow/draft-history")
    def draft_history(space: str, name: str):
        return store.rows(
            """SELECT revision, created, body->>'format' AS format, length(body->>'text') AS characters,
                body->'revision' AS article_revision FROM geo_studio.records
                WHERE space=:s AND kind='draft' AND name=:n ORDER BY revision DESC""",
            s=space,
            n=name,
        )

    @app.get("/api/flow/draft-copy")
    def copy_draft(space: str, name: str, revision: int):
        rows = store.rows(
            """SELECT body FROM geo_studio.records
            WHERE space=:s AND kind='draft' AND name=:n AND revision=:r""",
            s=space,
            n=name,
            r=revision,
        )
        if not rows:
            raise Conflict("draft unavailable")
        body = rows[0]["body"]
        check_frozen(body["text"], body["frozen"])
        validate_origin(space, body)
        return {
            k: body[k]
            for k in ("text", "format", "query", "queries", "frozen", "origin")
            if k in body
        }
