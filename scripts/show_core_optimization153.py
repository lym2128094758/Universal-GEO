"""Full-document local dossier with originals, real proposals, and retained versions."""

import argparse
import difflib
import json
import re
from collections import Counter
from html import escape
from pathlib import Path
from threading import Event
from time import monotonic

import httpx
from fastapi.testclient import TestClient

from geo.build_strategy import fingerprint
from geo.studio import core_rewrite, models8
from geo.studio.api import studio
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from geo.studio.store import Store
from scripts.run_competition139 import fixed_context, grade, model_prompt
from scripts.run_core_optimization152 import evaluate, studio_arms
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import offline_database, write
from scripts.screen_real_markdown135 import parse


def freeze(prior, mdn, excluded):
    historic = {r["id"] for r in read_jsonl(prior / "full-article-targets.jsonl")}
    historic.update(
        re.findall(r'"slug"\s*:\s*"([^"]+)"', excluded.read_text(encoding="utf8"))
    )
    all_docs = read_jsonl(prior / "full-article-catalog.jsonl")
    chosen = {"HEADING_GAP": [], "SEMANTIC": [], "NO_OP_CONTROL": []}
    observed = set(historic)
    bodies = set()
    for row in sorted(all_docs, key=lambda r: fingerprint(r["id"])):
        slug = row["id"]
        if slug in observed:
            continue
        body, headings, _ = parse(mdn / row["markdown_path"])
        if not 700 <= len(body) <= 4500 or fingerprint(body) in bodies:
            continue
        name = re.sub(r"[<>\\/]", "", row["title"]).strip()
        if not name or len(name) > 85:
            continue
        query = (
            next(iter(headings)).lstrip("# ").strip()
            if headings
            else f"{name} 有哪些使用条件或限制？"
        )
        diagnosis = diagnose(body, [query])
        choices = opportunities(diagnosis)
        decision = core_rewrite.semantic_plan(body, "markdown", [query], choices, [])
        category = (
            "HEADING_GAP"
            if headings
            else "SEMANTIC"
            if decision["picked"]
            else "NO_OP_CONTROL"
        )
        if (
            len(chosen[category])
            >= {"HEADING_GAP": 3, "SEMANTIC": 6, "NO_OP_CONTROL": 4}[category]
        ):
            continue
        visible = [
            r for r in all_docs if r["id"] != slug and 450 <= len(r["text"]) <= 3000
        ]
        opponent = sorted(
            visible,
            key=lambda r: (
                -len(
                    set(re.findall(r"[A-Za-z-]{3,}", query))
                    & set(re.findall(r"[A-Za-z-]{3,}", r["title"]))
                ),
                fingerprint(r["id"]),
            ),
        )[:5]
        anchors = [name] if name in body else []
        observed.add(slug)
        bodies.add(fingerprint(body))
        chosen[category].append(
            {
                "family": slug,
                "name": row["title"],
                "source": body,
                "format": "markdown",
                "source_url": "https://developer.mozilla.org/zh-CN/docs/" + slug,
                "query": query,
                "source_kind": "NATURAL_FULL_MARKDOWN",
                "spans": anchors,
                "peers": [r["text"] for r in opponent],
                "source_sha256": fingerprint(body),
                "group": category,
                "diagnosis": diagnosis,
                "opportunities": choices,
                "semantic_plan": decision,
                "arms": {"A": {"status": "PASS", "candidate": body, "model_calls": 0}},
            }
        )
        if all(
            len(chosen[k]) >= v
            for k, v in {"HEADING_GAP": 3, "SEMANTIC": 6, "NO_OP_CONTROL": 4}.items()
        ):
            break
    selection = [row for group in chosen.values() for row in group]
    if len(selection) < 12:
        raise ValueError(f"Only {len(selection)} full bodies qualified")
    return [r | {"case_id": f"FULL-{i:02}"} for i, r in enumerate(selection[:12], 1)]


def semantic(cases, path):
    with models8._local_chat_session(
        monotonic() + 1500, Event(), context_size=4096
    ) as (model, backend):
        for i, case in enumerate(cases, 1):
            if "E" in case["arms"]:
                continue
            try:
                result = core_rewrite.execute(
                    case["source"],
                    "markdown",
                    [case["query"]],
                    [],
                    case["semantic_plan"],
                    local_model=model,
                    backend=backend,
                )
            except (httpx.HTTPError, ValueError, KeyError) as error:
                result = {
                    "status": "MODEL_OR_CONTRACT_ERROR",
                    "exception": type(error).__name__,
                    "model_calls": None,
                    "candidate": None,
                }
            case["arms"]["E"] = result
            write(path, cases)
            print(f"Full document {i}/{len(cases)}: {result['status']}", flush=True)


ANSWER_SCHEMA = {
    "type": "object",
    "required": ["answer", "citations"],
    "additionalProperties": False,
    "properties": {
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "maxItems": 6,
            "items": {
                "type": "object",
                "required": ["source", "quote"],
                "additionalProperties": False,
                "properties": {
                    "source": {"type": "string"},
                    "quote": {"type": "string"},
                },
            },
        },
    },
}


def constrained_answer(model, query, context):
    start = monotonic()
    try:
        response = model.post(
            "/v1/chat/completions",
            json={
                "messages": [{"role": "user", "content": model_prompt(query, context)}],
                "temperature": 0,
                "seed": 9153,
                "max_tokens": 330,
                "stream": False,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "grounded_answer",
                        "strict": True,
                        "schema": ANSWER_SCHEMA,
                    },
                },
                "chat_template_kwargs": {"enable_thinking": False},
            },
            timeout=65,
        )
    except httpx.HTTPError as error:
        return {"http": None, "finish": type(error).__name__, "text": ""}
    if response.status_code != 200:
        return {"http": response.status_code, "finish": "HTTP_ERROR", "text": ""}
    page = response.json()
    result = page["choices"][0]
    return {
        "http": response.status_code,
        "finish": result["finish_reason"],
        "text": result["message"].get("content") or "",
        "usage": page.get("usage"),
        "elapsed_ms": round((monotonic() - start) * 1000, 3),
    }


def citations(cases, path):
    with models8._local_chat_session(
        monotonic() + 1200, Event(), context_size=4096
    ) as (model, _):
        for index, case in enumerate(cases):
            if case.get("generation_protocol") == "SCHEMA_ENFORCED":
                continue
            if "generation" in case:
                case.setdefault("generation_initial", case["generation"])
            source = case["source"]
            proposal = next(
                (
                    (arm, result)
                    for arm in ("E", "D", "F")
                    if (result := case["arms"].get(arm))
                    and result.get("candidate")
                    and result["candidate"] != source
                ),
                None,
            )
            comparison = [("ORIGINAL", source)] + (
                [("CANDIDATE_" + proposal[0], proposal[1]["candidate"])]
                if proposal
                else []
            )
            observations = {}
            for name, body in comparison:
                context = fixed_context(body, case["peers"], index % 6)
                answer = constrained_answer(model, case["query"], context)
                observations[name] = {
                    "receipt": answer,
                    "literal_name_probe": grade(answer, context, case["spans"]),
                }
            case["generation"] = observations
            case["generation_protocol"] = "SCHEMA_ENFORCED"
            write(path, cases)
            print(f"Full document citation probe {index + 1}/{len(cases)}", flush=True)


def structural_review(cases):
    reviewed = {}
    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):

        def post(route, body):
            response = client.post("/api/" + route, json=body)
            response.raise_for_status()
            return response.json()

        for case in cases:
            if case["group"] != "HEADING_GAP":
                continue
            key = case["case_id"]
            post("projects", {"name": key})
            post(
                "save",
                {
                    "space": key,
                    "kind": "article",
                    "name": "draft",
                    "body": {
                        "name": "draft",
                        "text": case["source"],
                        "format": "markdown",
                        "query": case["query"],
                        "frozen": [],
                    },
                },
            )
            proposal = post(
                "flow/plan",
                {
                    "space": key,
                    "name": "draft",
                    "revision": 1,
                    "queries": [case["query"]],
                    "strategies": [],
                    "algorithm": "GREEDY",
                    "budget": 1,
                    "mode": "自动推荐",
                    "optimization_track": "A",
                    "edit_budget": 160,
                },
            )
            actual = post(
                "flow/run",
                {"space": key, "plan": proposal["execution_id"], "approve": True},
            )
            target = next(
                (
                    (i, r)
                    for i, r in enumerate(actual["rounds"], 1)
                    if r["verdict"] == "PASS" and r["operation"] == "OP_11A"
                ),
                None,
            )
            if target is None or actual["publication"]:
                continue
            index, step = target
            review = post(
                "flow/feedback",
                {
                    "space": key,
                    "execution_id": actual["execution_id"],
                    "action": "accept",
                    "round": index,
                    "feedback": "隔离实库接线回读，用户未参与盲审",
                },
            )
            versions = Store(db).read(key, "article", "draft", history=True)
            by_version = {row["revision"]: row["body"]["text"] for row in versions}
            if review["result_revision"] != 2 or by_version != {
                1: case["source"],
                2: step["text"],
            }:
                raise ValueError("Formal reviewed versions could not be re-read")
            reviewed[key] = {
                "operation": step["operation"],
                "original": by_version[1],
                "reviewed_text": by_version[2],
                "verified": step["verdict"],
                "retention": "ISOLATED_EXPLICIT_REVIEW_FIXTURE",
                "published": False,
            }
    return reviewed


def line_diff(a, b):
    return "".join(
        difflib.unified_diff(
            a.splitlines(keepends=True),
            b.splitlines(keepends=True),
            "原稿",
            "最优可见候选",
            lineterm="\n",
        )
    )


def display_sections(case):
    source = case["source"]
    runs = case["arms"]
    eligible = [
        r
        for key in ("E", "D", "F", "B", "C")
        if (r := runs.get(key))
        if r["candidate"] and r["candidate"] != source
    ]
    selected = next((r for r in eligible if r["status"] == "PASS"), None)
    tested = selected or (eligible[0] if eligible else None)
    candidate = tested["candidate"] if tested else source
    retained = selected["candidate"] if selected else source
    diagnostics = [
        f"{r['problem_type']} [{r['position'][0]}, {r['position'][1]}] {r['reason']}"
        for r in case["diagnosis"]["signals"]
    ]
    opportunities = [
        f"{r['candidate_strategies'][0]} {r['problem_type']} {', '.join(r['blocking_reasons']) or '已进入相应路径'}"
        for r in case["opportunities"]
    ]
    plan = case["semantic_plan"]
    selected_note = (
        (
            f"{plan['picked']['problem_type']}，{plan['picked']['editable_scope']}，"
            "按查询覆盖与置信度进入单步预算"
        )
        if plan["picked"]
        else "无合法语义编辑槽。"
    )
    verdict = "\n".join(
        f"{k} ：{r['status']}。实际模型调用 {r.get('model_calls')}。"
        for k, r in sorted(runs.items())
    )
    guards = (tested.get("adjudication", {}) if tested else {}) or {}
    offsets = tested.get("patch", {}) if tested else {}
    retrieval = {
        "role": "BM25 五篇同源竞争文章，覆盖标记为原文名称字面",
        "original": evaluate(source, case),
        "candidate": evaluate(candidate, case),
        "retained": evaluate(retained, case),
        "external_platform": "未测",
    }
    retrieval["generation"] = case.get("generation", "未测")
    sections = [
        (
            "来源与查询",
            f"{case.get('source_url', 'CMRC 阅读理解来源')}\n{case['group']}\n{case['query']}",
        ),
        ("完整原文", source),
        (
            "诊断与来源位置",
            "\n".join(diagnostics) or "已实现的规则未命中；完整语义仍未观测。",
        ),
        ("候选策略与阻断", "\n".join(opportunities) or "无已定位机会。"),
        ("选取与逐轮状态", selected_note + "\n" + verdict),
        ("实际候选全文", candidate if tested else "本篇保留原文，未生成其它全文。"),
        ("最终保留全文", retained),
        ("逐段差异与事实边界", line_diff(source, candidate) or "本篇无改动。"),
        (
            "独立核验及成本",
            json.dumps(
                {
                    "WP13": guards.get("guard_findings", []),
                    "verdict": tested["status"] if tested else "NO_OP",
                    "edited_amount": offsets.get("amount"),
                    "model_usage": tested.get("model_usage") if tested else None,
                    "model_elapsed_ms": tested.get("elapsed_ms") if tested else None,
                    "trace": "本机候选回执",
                },
                ensure_ascii=False,
                indent=2,
            ),
        ),
        (
            "竞争检索及引用",
            json.dumps(retrieval, ensure_ascii=False, indent=2)
            + "\n字面名称探针不能判定完整语义支持。候选未获审核时仅在影子视图回答。",
        ),
        (
            "接受或放弃",
            "原规则安全候选进入本机可保留视图。"
            if selected
            else "原稿保留。语义候选若需独立复核或触发硬规则，仍作为可阅读的实验候选留档。",
        ),
    ]

    if review := case.get("isolated_explicit_review"):
        sections.append(("隔离审核测试保存的完整第 2 版", review["reviewed_text"]))
        sections.append(
            ("隔离审核与原稿差异", line_diff(source, review["reviewed_text"]))
        )
    return sections


def render(cases, out):
    title = "Universal GEO · 完整自然文章优化对照"
    subtitle = "本机研究材料。全文、实验候选及实际留用稿分开呈现。"
    md = [f"# {title}\n\n{subtitle}\n"]
    html = [
        (
            f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>{title}</title>'
            "<style>body{max-width:1120px;margin:40px auto;padding:0 18px;font:16px/1.65 system-ui;color:#203234;background:#f6f8f7}"
            "section{margin:22px 0;padding:18px;background:white;border:1px solid #d6e0dd;border-radius:10px}"
            "details{padding:8px 0}summary{cursor:pointer;font-weight:650}pre{white-space:pre-wrap;overflow-wrap:anywhere;"
            "padding:12px;background:#f0f5f2;border-radius:7px;font:14px/1.55 ui-monospace,monospace}a{color:#135950}</style>"
            f"<h1>{title}</h1><p>{subtitle}</p><nav>"
        )
    ]
    for case in cases:
        label = f"{case['case_id']} · {case['name']}"
        html.append(f'<a href="#{case["case_id"]}">{escape(label)}</a><br>')
    html.append("</nav>")
    for case in cases:
        label = f"{case['case_id']} · {case['name']}"
        md.append(f"\n## {label}\n")
        html.append(f'<section id="{case["case_id"]}"><h2>{escape(label)}</h2>')
        for heading, body in display_sections(case):
            md.append(f"\n### {heading}\n\n~~~~text\n{body}\n~~~~\n")
            html.append(
                f"<details{' open' if heading == '来源与查询' else ''}><summary>{heading}</summary>"
                f"<pre>{escape(body)}</pre></details>"
            )
        html.append("</section>")
    (out / "完整文章优化对照.md").write_text("".join(md), encoding="utf8")
    (out / "完整文章优化对照.html").write_text(
        "".join(html) + "</html>", encoding="utf8"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("prior", type=Path)
    p.add_argument("mdn", type=Path)
    p.add_argument("excluded", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--stage",
        choices=("freeze", "model", "citations", "structural", "render"),
        required=True,
    )
    p.add_argument("--aggregate", type=Path)
    p.add_argument("--excerpt", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "full-dossier-private-local.json"
    if args.stage == "freeze":
        cases = freeze(args.prior, args.mdn, args.excluded)
        studio_arms(cases)
        write(path, cases)
    else:
        cases = json.loads(path.read_text(encoding="utf8"))
        if args.stage == "model":
            semantic(cases, path)
        elif args.stage == "citations":
            citations(cases, path)
    saved_review = args.out / "structural-review-private-local.json"
    if args.stage == "structural":
        write(saved_review, structural_review(cases))
    reviews = (
        json.loads(saved_review.read_text(encoding="utf8"))
        if saved_review.exists()
        else {}
    )
    for case in cases:
        if case["case_id"] in reviews:
            case["isolated_explicit_review"] = reviews[case["case_id"]]
    extra = []
    if args.excerpt:
        for excerpt in json.loads(args.excerpt.read_text(encoding="utf8")):
            original = excerpt["arms"]["A"]
            ordinary = excerpt["arms"].get("B", {})
            if (
                original["retrieval"]["literal_anchor"]
                and ordinary.get("candidate_retrieval", {}).get("literal_anchor")
                is False
            ):
                extra.append(
                    excerpt
                    | {
                        "case_id": "EXCERPT-NEGATIVE",
                        "group": "NEGATIVE_GAIN_MODEL_CONTROL",
                    }
                )
                break
    render([*cases, *extra], args.out)
    if args.aggregate:
        deltas = Counter()
        for case in cases:
            results = case.get("generation", {})
            if len(results) != 2 or not all(
                v["literal_name_probe"]["parse_ok"] for v in results.values()
            ):
                continue
            baseline = results["ORIGINAL"]["literal_name_probe"][
                "effective_target_literal"
            ]
            revised = next(
                v["literal_name_probe"]["effective_target_literal"]
                for key, v in results.items()
                if key != "ORIGINAL"
            )
            deltas[int(revised) - int(baseline)] += 1
        write(
            args.aggregate,
            {
                "full_families": len(cases),
                "source": "fresh MDN outside prior 100 targets and known earlier trials",
                "groups": dict(Counter(r["group"] for r in cases)),
                "formal_auto": dict(Counter(r["arms"]["D"]["status"] for r in cases)),
                "real_semantic_status": dict(
                    Counter(r["arms"]["E"]["status"] for r in cases if "E" in r["arms"])
                ),
                "complete_original_and_retained_text_in_local_report": len(cases),
                "full_answer_completions": sum(
                    len(r.get("generation", {})) for r in cases
                ),
                "full_answer_parse_ok": sum(
                    a["literal_name_probe"]["parse_ok"]
                    for r in cases
                    for a in r.get("generation", {}).values()
                ),
                "full_answer_completed_pairs": sum(
                    len(r.get("generation", {})) == 2
                    and all(
                        a["literal_name_probe"]["parse_ok"]
                        for a in r["generation"].values()
                    )
                    for r in cases
                ),
                "full_document_literal_name_probe_families": sum(
                    "generation" in r for r in cases
                ),
                "supplementary_negative_control_excerpts": len(extra),
                "isolated_explicit_review_versions_saved": len(reviews),
                "external_platform_evaluation": None,
                "paired_literal_name_probe": {
                    "improved": deltas[1],
                    "tied": deltas[0],
                    "regressed": deltas[-1],
                },
            },
        )


if __name__ == "__main__":
    main()
