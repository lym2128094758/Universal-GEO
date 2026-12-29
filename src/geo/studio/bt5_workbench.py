"""Supervised Studio adapter. No article writes and no application-side reviewer codes."""

from __future__ import annotations

import json
import re
from collections import Counter

from sqlalchemy import text as sql

from geo.build_strategy import fingerprint

from .bt5_compiler import compile_instruction
from .bt5_edits import REFERENCE, generate_edits
from .bt5_language import analyze
from .bt5_safety import assess
from .bt5_web import change_items, parse_response, review_items
from .engine_delivery import reviewer
from .engine_v3_api import active
from .engine_v3_guard import LABELS
from .engine_v3_lab import stops
from .engine_v4 import compile_slot
from .review001 import alternatives, recommend, warnings
from .store import Conflict

FIELDS = {
    "optimize": set(),
    "evidence_options": set(),
    "local_generation": {"confirm"},
    "web_instruction": {"slot"},
    "paste_web": {"raw", "slot"},
    "recheck": {"raw"},
    "decide_items": {"raw", "items"},
    "save_review": {"raw", "base", "code"},
    "past_reviews": {"code"},
}
BASE = {"action", "space", "task", "name", "revision", "mode", "selection"}
HOLD = {
    "approved": False,
    "authorized_for_save": False,
    "training": False,
    "publish": False,
}


def _handoff(plan, p):
    """The existing eGrant is for a selected original sentence, never neighbouring material."""
    if not plan["external"] or stops(plan):
        raise PermissionError("未授权网页交接")
    slot = next((r for r in plan["actions"] if r["slot"] == p["slot"]), None)
    if not slot:
        raise PermissionError("无此原句授权")
    source = plan["retained"]
    a, b = slot["span"]
    q = plan["queries"]
    if source[a:b] != slot["text"] or slot["target"] != fingerprint(slot["text"]):
        raise Conflict()
    compile_slot(
        source,
        q,
        "section",
        [(a, b)],
        external=True,
        granted=True,
        frozen=plan["frozen"],
    )
    command = compile_instruction(
        slot["text"], q, mode=p["mode"], selection=p["selection"]
    )
    return (
        a,
        b,
        "只交接以下单个原句，按完整的一句原文返回改稿。不可增加上下文或参考外部附件。\n"
        + command["web_prompt"],
    )


def _vetoes(source, qs):
    # Rebuild on the server. A mode switch or whitespace-only edits must not
    # discard a failed operation proof when the draft comes back as plain text.
    return {
        "".join(x["text"].split()): x["reasons"]
        for x in generate_edits(source, qs, mode="deep", budget=1000)
        if x["state"] == "HARD_BLOCK"
    }


def _check(source, text, qs, vetoes=None):
    if len(text) > 60000 or not text.strip():
        raise ValueError("请提交完整正文，最多六万字")
    result = assess(source, text, qs)
    if vetoes is None:
        vetoes = _vetoes(source, qs)
    key = "".join(text.split())
    # Ignore presentation labels only for the existing, fully bound extractive
    # Q/A format. All legacy, semantic and operation gates still see the raw text.
    protected_view = text
    if "问：" in text:

        def exact_qa(match):
            question, sentence = match.groups()
            if (
                question in qs
                and source.count(sentence) == 1
                and sentence.endswith("。")
            ):
                return sentence
            return match[0]

        projected = re.sub(r"(?m)^问：([^\n]+)\n答：([^\n]+)$", exact_qa, text)
        if projected.replace("\n", "") == source.replace("\n", ""):
            protected_view = projected
    labels = tuple(
        LABELS[key] for key in ("summary", "section", "title", "readability")
    )
    known = (*labels, LABELS["bullet"])
    if any(label in text for label in known) and not any(
        label in source for label in known
    ):
        # Compare complete sentences including punctuation, not just numbers.
        # This projection is used solely for the additional clause alert.
        without_bullet = re.sub(
            r"(?m)^" + re.escape(LABELS["bullet"]) + r"\r?\n- (?=[^\r\n])",
            "",
            text,
        )
        without_labels = re.sub(
            r"(?m)^(?:" + "|".join(map(re.escape, labels)) + r")\r?\n(?=[^\r\n])",
            "",
            without_bullet,
        )

        def complete_units(body):
            units = re.findall(r"[^。！？\r\n]+[。！？]", body)
            if "".join(units) != body.replace("\n", "").replace("\r", ""):
                return None
            return Counter(units)

        units = complete_units(source)
        if units and units == complete_units(without_labels):
            protected_view = without_labels
    notes = warnings(source, protected_view)
    result["clause_alerts"] = notes
    denied = text != source and key in vetoes
    if denied or notes:
        result = {
            **result,
            "state": "HARD_BLOCK",
            "reviewable": False,
            "reasons": [
                *result["reasons"],
                *(["OPERATION_VETO", *vetoes[key]] if denied else []),
                *(a["code"] for a in notes),
            ],
            "dimensions": {
                **result["dimensions"],
                "technical": "EXPLICIT_BLOCK",
                "user_operation": "PREVIEW_ONLY",
                "delivery": "DELIVERY_FORBIDDEN",
            },
        }
    status = (
        "UNCHANGED"
        if source == text
        else "HARD_BLOCK"
        if result["state"] == "HARD_BLOCK"
        else "REVIEW_REQUIRED"
    )
    return {
        "text": text,
        "hash": fingerprint(text),
        "source": fingerprint(source),
        "state": status,
        "proof": result,
        "items": change_items(source, text),
        **HOLD,
    }


def evidence_options(source, questions):
    offered = {}
    plans = alternatives(source, questions)
    vetoes = _vetoes(source, questions) if plans else {}
    for method in ("MOVE", "FOCUS"):
        if method not in plans:
            continue
        row = plans[method]
        outcome = _check(source, row["text"], questions, vetoes)
        offered[method] = {
            **outcome,
            "mechanism": method,
            "spans": [row["range"]],
            "evidence": [{"text": row["quote"]}],
            "matches": row["positions"],
            "binding": row["binding"],
            "reviewable": outcome["state"] == "REVIEW_REQUIRED",
        }
    return {"options": offered, "suggestion": recommend(offered), **HOLD}


def _prepare(plan, p):
    s = plan["retained"]
    qs = plan["queries"]
    action = p["action"]
    if stops(plan):
        if action != "optimize":
            raise PermissionError("当前计划已有保护、冲突或授权限制")
        return {
            "original": s,
            "questions": qs,
            "stopped": stops(plan),
            "candidates": [],
            "evidence": [],
            "web_slots": [],
            **HOLD,
        }
    opts = {"mode": p["mode"], "selection": p["selection"]}
    if action == "past_reviews":
        return None
    if action == "evidence_options":
        return evidence_options(s, qs)
    if action == "optimize":
        graph = analyze(s, qs, article_id=plan["name"])
        compiled = compile_instruction(s, qs, graph, **opts)
        candidates = generate_edits(s, qs, graph, mode=p["mode"], budget=8)
        vetoes = _vetoes(s, qs)
        selected = {k for r in compiled["strategies"] for k in r["operation_ids"]}
        offered = []
        for x in candidates:
            if x["state"] == "HARD_BLOCK":
                vetoes["".join(x["text"].split())] = x["reasons"]
            check = _check(s, x["text"], qs, vetoes)
            ref = "OP_" + REFERENCE.get(x["mechanism"], "")
            offered.append(
                {
                    "id": x["id"],
                    "mechanism": x["mechanism"],
                    "reasons": list(
                        dict.fromkeys([*x["reasons"], *check["proof"]["reasons"]])
                    ),
                    "matches_plan": ref in selected,
                    "evidence": x["evidence"],
                    "spans": x["spans"],
                    "state": check["state"],
                    "text": x["text"],
                    "items": check["items"],
                    "reviewable": check["state"] == "REVIEW_REQUIRED",
                }
            )
        offered.sort(
            key=lambda row: (
                row["mechanism"] != "noop",
                not row["reviewable"],
                not row["matches_plan"],
            )
        )
        slots = []
        for x in plan["actions"]:
            try:
                _handoff(plan, p | {"slot": x["slot"]})
            except (PermissionError, ValueError):
                continue
            slots.append({"slot": x["slot"], "text": x["text"]})
        return {
            "original": s,
            "questions": qs,
            "human_plan": compiled["human_plan"],
            "article": compiled["article_plan"],
            "missing": compiled["missing_materials"],
            "evidence": [
                {
                    "question": b["question"],
                    "reason": b["reason"],
                    "status": b["status"],
                    "quotes": [s[a:b] for a, b in b["minimal_evidence"]],
                }
                for b in graph["bindings"]
            ],
            "candidates": offered,
            "web_slots": slots,
            **HOLD,
        }
    if action == "local_generation":
        if p["confirm"] is not True:
            raise PermissionError("需要主动选择本机模型")
        from .bt5_execute import run_local

        response = run_local(s, qs, **opts)
        if response.get("status") != "complete":
            return {
                "text": s,
                "status": response.get("status"),
                "reason": response.get("reason") or "本机模型未完成，已保留原文",
                **HOLD,
            }
        return _check(s, response["text"], qs) | {
            "status": "complete",
            "origin": "local",
            "usage": response.get("usage", []),
        }
    if action in {"web_instruction", "paste_web"}:
        a, b, instruction = _handoff(plan, p)
        if action == "web_instruction":
            return {"instruction": instruction, "span": [a, b], **HOLD}
        text = parse_response(p["raw"], max_chars=4000)["text"]
        return _check(s, s[:a] + text + s[b:], qs) | {
            "origin": "web",
            "span": [a, b],
            "raw_text": text,
        }
    text = p["raw"]
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > 60000
        or "\0" in text
    ):
        raise ValueError("请输入有效正文")
    if action == "decide_items":
        items = p["items"]
        if (
            not isinstance(items, list)
            or len(items) > 5000
            or any(
                not isinstance(i, dict) or set(i) != {"id", "decision"} for i in items
            )
        ):
            raise ValueError("须按已核验的差异编号逐项选择")
        result = review_items(s, text, items, qs)
        body = _check(s, result["text"], qs)
        if (
            _check(s, text, qs)["state"] == "HARD_BLOCK"
            or body["state"] == "HARD_BLOCK"
        ):
            raise PermissionError("受阻稿不能采纳，请先调整并重新核验")
        return body | {"decisions": result["items"]}
    return _check(s, text, qs)


def handle(store, p):
    action = p.get("action")
    if (
        not isinstance(action, str)
        or action not in FIELDS
        or set(p) != BASE | FIELDS[action]
        or type(p["revision"]) is not int
    ):
        raise ValueError("未知参数或版本")
    if p["mode"] not in ("faithful", "deep", "authorized") or p["selection"] not in (
        "auto",
        "single",
        "multi",
        "full",
    ):
        raise ValueError("优化模式无效")
    s = p["space"]
    task = p["task"]
    plan, _ = active(store, p)
    if "code" in p:
        reviewer(s, p)
    result = _prepare(plan, p)
    with store.engine.begin() as db:
        db.execute(sql("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE"))
        st = store.bind(db)
        current, _ = active(st, p)
        if current != plan:
            raise Conflict()
        if "code" in p:
            actor = reviewer(s, p)
            rows = st.read(s, "bt5_sandbox", task, history=True)
            if any(r["body"]["source"] != plan["source"] for r in rows):
                raise Conflict()
            base = max((r["revision"] for r in rows), default=0)
            if action == "past_reviews":
                return {
                    "versions": [
                        {
                            "revision": r["revision"],
                            "text": r["body"]["text"],
                            "state": r["body"]["state"],
                        }
                        for r in rows
                    ],
                    "base": base,
                    **HOLD,
                }
            if type(p["base"]) is not int or p["base"] != base:
                raise Conflict()
            if result["state"] != "REVIEW_REQUIRED":
                raise PermissionError("只接受有改动且未被阻断的隔离待审稿")
            saved = result | {
                "review_identity": actor,
                "task": task,
                "mode": p["mode"],
                "selection": p["selection"],
            }
            n = st.save(
                s,
                "bt5_sandbox",
                task,
                json.loads(json.dumps(saved, ensure_ascii=False)),
                base,
            )
            return result | {"base": n}
        return result
