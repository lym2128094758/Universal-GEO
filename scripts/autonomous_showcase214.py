"""Create a local six-topic dossier with source-backed original and exact layout candidates."""

import argparse
import difflib
import json
from collections import Counter
from html import escape
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.generation.local_layout_candidates import evaluate_candidate, variants
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from scripts.autonomous_cross_corpus190 import ranked
from scripts.geo_research_runner import store


def choose(rows, questions):
    topics = Counter()
    paths = {}
    for row in sorted(
        questions, key=lambda r: fingerprint(r["family"] + "/" + r["text"])
    ):
        paths.setdefault(row["family"], row)
    selected = []
    for doc in sorted(rows, key=lambda r: fingerprint(r["family"])):
        key = doc["sector"]
        question = paths.get(doc["family"])
        if not question or question["split"] != "held_out" or topics[key] >= 2:
            continue
        text = doc["research_text"]
        if not 1500 <= len(text) <= 20000:
            continue
        selected.append((doc, question))
        topics[key] += 1
    return selected


def section(page, q, peers):
    before = page["research_text"]
    inquiry = q["text"]
    results = []
    for edit in variants(before, fmt="markdown", maximum=4):
        result = evaluate_candidate(before, edit, queries=[inquiry])
        results.append(result)
    verified = next((r for r in results if r["verdict"] == "PASS"), None)
    a, b = q["answer_scope"]
    signal = before[a:b].split("。", 1)[0]
    base, base_cost = ranked(before, peers, inquiry, 512)
    draft, draft_cost = (
        ranked(verified["candidate"], peers, inquiry, 512)
        if verified
        else (base, base_cost)
    )

    def observed(view):
        return any(row["role"] == "target" and signal in row["text"] for row in view)

    flag = observed(base), observed(draft)
    final = verified["candidate"] if verified and flag == (False, True) else before
    findings = diagnose(before, [inquiry], extended=True)
    options = opportunities(findings)
    delta = "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            (verified["candidate"] if verified else before).splitlines(keepends=True),
            "原稿",
            "首个安全候选",
        )
    )
    original_path = page["origin_url"]
    return {
        "family": page["family"],
        "topic": page["sector"],
        "name": page["title"],
        "origin": original_path,
        "query": inquiry,
        "source": before,
        "candidate": verified,
        "final": final,
        "diff": delta,
        "options": [
            {
                "category": r["problem_type"],
                "evidence": r["original_evidence"],
                "reason": r["blocking_reasons"],
            }
            for r in options
        ],
        "candidate_attempts": Counter(r["verdict"] for r in results),
        "BM25_512_literal_before": flag[0],
        "BM25_512_literal_candidate": flag[1],
        "cost": {
            "budget": 512,
            "tokens_before": base_cost,
            "tokens_candidate": draft_cost,
            "changed_codepoints": len(verified["patch"]["after"]) if verified else 0,
        },
        "retained": "ISOLATED_BM25_GAIN" if final != before else "ORIGINAL",
        "model_generation": None,
        "business_outcome": None,
    }


def display(records, out):
    labels = {
        "education": "教育培训",
        "consumer_electronics": "消费电子",
        "industrial_equipment": "工业设备",
        "enterprise_software": "企业软件",
        "daily_services": "生活服务",
        "travel": "旅游出行",
    }
    beginning = "Universal GEO 六主题自然来源案例"
    notes = "每篇保留固定原件出处。正文为公开原始 HTML 的可读文本投影。候选均在本机，授权或语义不足时保留原稿。"
    md = [f"# {beginning}\n\n{notes}\n"]
    html = [
        (
            f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>{beginning}</title>'
            "<style>body{margin:32px auto;max-width:1100px;padding:0 18px;color:#173047;background:#f4f7f9;font:16px/1.6 system-ui}"
            "section{border:1px solid #d0dce6;background:#fff;margin:18px 0;padding:16px;border-radius:7px}"
            "a{color:#175579}summary{cursor:pointer;font-weight:650}details{margin:.45em 0}"
            "pre{font:14px/1.7 system-ui;white-space:pre-wrap;overflow-wrap:anywhere;border-left:3px solid #93b5ca;padding:10px;background:#f5f9fb}</style>"
            f"</head><body><h1>{beginning}</h1><p>{notes}</p><nav>"
        )
    ]
    for n, r in enumerate(records, 1):
        html.append(
            f'<a href="#case-{n}">{escape(labels[r["topic"]] + " " + r["name"])}</a><br>'
        )
    html.append("</nav>")
    for n, r in enumerate(records, 1):
        head = labels[r["topic"]] + " " + r["name"]
        html.append(
            f'<section id="case-{n}"><h2>{escape(head)}</h2><a href="{escape(r["origin"])}">固定公开来源</a>'
        )
        md.append(f"\n## {head}\n\n[固定公开来源]({r['origin']})\n")
        fields = [
            ("用户问题", r["query"]),
            ("完整原文投影", r["source"]),
            ("诊断与机会", json.dumps(r["options"], ensure_ascii=False, indent=2)),
            (
                "首个安全候选",
                r["candidate"]["candidate"] if r["candidate"] else "无候选通过核验。",
            ),
            ("逐段差异", r["diff"] or "无可比较差异。"),
            ("本机最后保留全文", r["final"]),
            (
                "安全核验、检索和成本",
                json.dumps(
                    {
                        "候选核验次数": r["candidate_attempts"],
                        "保留状态": r["retained"],
                        "原稿证据": r["BM25_512_literal_before"],
                        "候选证据": r["BM25_512_literal_candidate"],
                        "费用口径": r["cost"],
                        "本案例生成式引用": None,
                        "外部发布": False,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
            ),
        ]
        for title, body in fields:
            md.append(f"\n### {title}\n\n~~~~text\n{body}\n~~~~\n")
            html.append(
                f"<details><summary>{title}</summary><pre>{escape(body)}</pre></details>"
            )
        html.append("</section>")
    html.append("</body></html>")
    (out / "完整文章优化效果对照.html").write_text("".join(html), encoding="utf8")
    (out / "完整文章优化效果对照.md").write_text("".join(md), encoding="utf8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus", type=Path)
    p.add_argument("partitions", type=Path)
    p.add_argument("competitors", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    corpus = json.loads(
        (args.corpus / "natural-corpus-private-local.json").read_text(encoding="utf8")
    )
    queries = json.loads(
        (args.partitions / "original-only-annotations-private-local.json").read_text(
            encoding="utf8"
        )
    )
    design = json.loads(
        (args.competitors / "design-private-local.json").read_text(encoding="utf8")
    )
    peers = {r["sector"]: r["peers"][:5] for r in design}
    reviewed = [
        section(page, q, peers[page["sector"]]) for page, q in choose(corpus, queries)
    ]
    store(args.out / "complete-showcase-private-local.json", reviewed)
    display(reviewed, args.out)
    report = {
        "natural_original_comparisons": len(reviewed),
        "topic_counts": dict(Counter(r["topic"] for r in reviewed)),
        "candidate_documents_wp13_pass": sum(
            r["candidate"] is not None for r in reviewed
        ),
        "isolated_retained_modified": sum(r["source"] != r["final"] for r in reviewed),
        "source_type": "public page HTML prose projection derived from natural documents",
        "model_answer_probes_reported_separately": True,
        "real_business_evidence": None,
        "publications": 0,
    }
    store(args.out / "aggregate.json", report)
    if args.aggregate:
        store(args.aggregate, report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
