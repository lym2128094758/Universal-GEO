"""FIX-13. Rebuild local cases only after selection lock. Never release source texts."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check, facts
from geo.studio.fix001_plan import recover
from scripts.bt_infer import peers, search
from scripts.fix001_panorama_review import (
    ARMS,
    CATEGORIES,
    REVIEW,
    cards,
    chosen,
    documents,
    roots,
    select,
    tags,
)
from scripts.fix001_panorama_view import PAGE
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import grade
from scripts.rd4_score471 import score
from scripts.v4_machine_review import put, read
from scripts.v4_panorama import cache, diff

MODEL = "qwen25_15b"


def verify(root, key, model, kind, limit):
    r = cache(root, key)
    pin = fingerprint(
        json.dumps([model, kind, r["prompt"], limit, 137, 0], ensure_ascii=False)
    )
    if pin != key or (
        r["model_version"],
        r["kind"],
        r["limit"],
        r["seed"],
        r["temperature"],
    ) != (model, kind, limit, 137, 0):
        raise ValueError("receipt is not from this experiment")
    return r


def by_char(source):
    b = source.encode("utf8")
    ledger = []
    for row in facts(source):
        start, end = row["span"]
        if b[start:end].decode("utf8") != row["text"]:
            raise ValueError("fact offset mismatch")
        pos = len(b[:start].decode("utf8"))
        ledger.append(row | {"range": [pos, pos + len(row["text"])]})
    return ledger


def variants(record, d):
    v = record["versions"]
    p = record["preview"]
    t = d["text"]
    if v["B0"] != t or p["original"] != t or p["questions"] != d["questions"]:
        raise ValueError("wrong source")
    rows = {r["id"]: r for r in p["candidates"]}
    if len(rows) != len(p["candidates"]):
        raise ValueError("duplicate ID")
    selected = record["decisions"]["B8"]
    if (
        not rows[selected]["eligible"]
        or rows[selected]["qualification"]["level"] != 3
        or v["B8"] != rows[selected]["text"]
    ):
        raise ValueError("unqualified selection")
    options = {a: v[a] for a in ARMS}
    for k, r in rows.items():
        key = "candidate:" + k
        options[key] = r["text"]
        if key in v and (
            v[key] != r["text"] or not r["eligible"] or r["qualification"]["level"] != 3
        ):
            raise ValueError("invalid candidate comparison")
        q = r["qualification"]
        if (
            q["candidate_sha256"] != fingerprint(r["text"])
            or q["source_sha256"] != fingerprint(t)
            or any(q[field] for field in ("publish", "save", "export"))
        ):
            raise ValueError("qualification drift")
    return options, rows, selected


def replay(root, d, docs, versions, refs, answers, model):
    other = peers(d, docs)
    if not 1 <= len(refs) <= 2:
        raise ValueError("unexpected question count")
    lookup = {(r["role"], r["arm"]): r for r in answers}
    subset = [k for k in versions if k.startswith("candidate:") or k in ARMS]
    if (
        len(lookup) != len(answers)
        or any(r["family"] != d["id"] for r in answers)
        or set(lookup) != {(i, a) for i in range(len(refs)) for a in versions}
    ):
        raise ValueError("missing or duplicated score")
    records = {}
    questions = []
    for i, ref in enumerate(refs):
        left, right = ref["source_range"]
        if (
            not ref["fact"]
            or d["text"][left:right] != ref["fact"]
            or left < 0
            or right > len(d["text"])
        ):
            raise ValueError("bad reference")
        seen = {}
        scores = {}
        for a in subset:
            row = lookup[i, a]
            t = versions[a]
            req = row["request"]
            if t not in seen:
                snap = search(t, other, ref)
                r = verify(root, req, model, "answer", 165)
                if r["prompt"] != prompt(ref["query"], snap):
                    raise ValueError("wrong evidence")
                target = [
                    (snap["roles"][j], s)
                    for j, s in snap["parts"].items()
                    if snap["roles"][j].startswith("T")
                ]
                raw = score(r["raw"], r["finish"], snap, ref)
                met = grade(target, ref)
                seen[t] = (req, raw, met, snap)
                records[req] = {
                    "parts": snap["parts"],
                    "roles": snap["roles"],
                    "raw": r["raw"],
                    "finish": r["finish"],
                    "usage": r["usage"],
                }
            key, raw, met, snap = seen[t]
            expected = {
                k: int(raw[k])
                for k in (
                    "correct",
                    "adopted",
                    "target",
                    "fact",
                    "exact",
                    "supported",
                    "parsed",
                    "attribution_error",
                    "quote_without_use",
                    "abstain",
                    "named",
                )
            }
            expected.update(
                hit=met["hit"],
                conditional=met["conditional"],
                used=snap["used"],
                changed=int(t != d["text"]),
                request=key,
            )
            if any(row.get(k) != v for k, v in expected.items()):
                raise ValueError("score mismatch")
            scores[a] = {
                **raw,
                "local": key,
                "source_role": snap["roles"].get(raw["source"], ""),
                "hit": met["hit"],
            }
        questions.append(
            {
                "question": ref["query"],
                "fact": ref["fact"],
                "answers": ref["answers"],
                "range": [left, right],
                "results": scores,
            }
        )
    return questions, records


def rounds(out):
    path = next(out.parent.glob("15_*")) / "v3/paths"
    cases = []
    for f in sorted(path.glob("path-S*.json")):
        r = read(f)
        t = r["root"]["text"]
        if r["production"] or len(r["steps"]) < 2 or recover(t, r["steps"]) != t:
            raise ValueError("invalid multiround")
        steps = [
            {
                "text": e["after"]["text"],
                "operation": e["operation"],
                "audit": {
                    k: e[k]
                    for k in (
                        "remaining",
                        "delta_cost",
                        "inspect",
                        "path_eligible",
                        "layout_only",
                        "whole_reason",
                    )
                },
            }
            for e in r["steps"]
        ]
        cases.append(
            {
                "case": f.stem + " · " + r["case"],
                "questions": r["questions"],
                "original": t,
                "steps": steps,
            }
        )
    if len(cases) != 12 or len({r["case"] for r in cases}) != 12:
        raise ValueError("missing demonstrators")
    return cases


def material(root, d, docs, refs, title, out, model, supplement):
    k = d["id"]
    t = d["text"]
    record = chosen(root, k)
    p = record["preview"]
    options, candidates, selected = variants(record, d)
    answers = read(root / MODEL / (k + ".json"))
    q, records = replay(root, d, docs, record["versions"], refs, answers, model)
    ordinary = read(root / "ordinary" / (k + ".json"))["A2"]
    if ordinary["text"] != options["rawGEO"]:
        raise ValueError("ordinary mismatch")
    if ordinary["state"] == "NO_SLOT":
        if ordinary["text"] != t:
            raise ValueError("invalid fallback")
        instruction = "无可用编辑区间，未请求编辑，保留原稿。"
    else:
        instruction = verify(root, ordinary["request"], model, "geo", 256)["prompt"]
    info = {
        cid: {a: b for a, b in c.items() if a != "text"}
        for cid, c in candidates.items()
    }
    ratings = {}
    for arm in REVIEW:
        rating = read(out / "ratings" / (k + "-" + arm + ".json"))
        if cards(t, options[arm], d["questions"], out, model) != rating:
            raise ValueError("bad review")
        ratings[arm] = rating
    for diag in p["diagnosis"]:
        if diag["evidence"] and t[slice(*diag["span"])] != diag["evidence"]:
            raise ValueError("bad evidence")
    instructions = {
        "rawGEO": instruction,
        "B0": "保留原稿。",
        "B1": "历史合规固定短答，未获原有资格则保留原稿。",
        "R1": "按冻结版本的 V4-R1 选择策略。",
        "B3": "简单规则选择。",
    }
    reason = record.get("reason") or (
        p["reason"]
        if p["selected_id"] == selected
        else "按冻结 B8 规则从合格候选中选择。"
    )
    return {
        "id": k,
        "panel": k[0],
        "sector": d["sector"],
        "title": title,
        "tags": tags(record, answers),
        "original": t,
        "visible": d["questions"],
        "questions": q,
        "options": options,
        "candidates": info,
        "selected": selected,
        "reason": reason,
        "facts": by_char(t),
        "diagnosis": p["diagnosis"],
        "receipts": records,
        "audits": {a: check(t, options[a], d["questions"]) for a in ARMS},
        "instructions": instructions,
        "diff": {a: diff(t, v) for a, v in options.items()},
        "reviews": ratings,
        "supplement": supplement,
        "geo_state": ordinary["state"],
    }


def aggregate(rows):
    return {
        "cases": len(rows),
        "questions": sum(len(r["questions"]) for r in rows),
        "candidates": sum(len(r["candidates"]) for r in rows),
        "reviews": sum(len(r["reviews"]) for r in rows),
        "categories": {c: sum(c in r["tags"] for r in rows) for c in CATEGORIES},
        "ordinary": dict(Counter(r["geo_state"] for r in rows)),
        "variants": {
            a: {
                "changed": sum(r["options"][a] != r["original"] for r in rows),
                **{
                    x: sum(
                        int(q["results"][a][x]) for r in rows for q in r["questions"]
                    )
                    for x in ("adopted", "correct")
                },
            }
            for a in ARMS
        },
        "vs_ordinary": dict(
            Counter(
                int(q["results"]["B8"]["adopted"])
                - int(q["results"]["rawGEO"]["adopted"])
                for r in rows
                for q in r["questions"]
            )
        ),
    }


def html(data):
    js = (
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    return PAGE.replace("%%PAYLOAD%%", js)


def comparison(folder, rows):
    """Study-local paired ledger. Linked cases retain the actual prompts and text."""
    from html import escape
    from urllib.parse import quote

    blocks = []
    href = "../" + quote(folder) + "/index.html#"
    for panel, heading in [("F", "自然分布"), ("G", "机会富集")]:
        group = [r for r in rows if r["panel"] == panel and not r["supplement"]]
        info = aggregate(group)
        pairs = info["vs_ordinary"]
        blocks.append(
            f'<section class="sheet"><h2>{heading} · 固定展示组</h2><p>{len(group)} 篇文章，{info["questions"]} 个隐藏问题。修复版相较普通 GEO 的严格引用逐题比较为 {pairs.get(1, 0)} 胜、{pairs.get(-1, 0)} 负、{pairs.get(0, 0)} 平。</p></section>'
        )
    blocks.append(
        '<section class="sheet"><div class="scroll"><table><thead><tr><th>文章</th><th>分组</th><th>普通 GEO 编辑状态</th><th>普通 GEO</th><th>修复版</th><th>回答正确数<br>普通 / 修复</th><th>严格引用数<br>普通 / 修复</th></tr></thead><tbody>'
    )
    for r in rows:
        k = escape(r["id"])
        prefix = href + quote(r["id"]) + "/"
        label = (
            ("补例" if r["supplement"] else "固定")
            + " · "
            + ("自然" if r["panel"] == "F" else "机会")
        )

        def pair(field, r=r):
            return " / ".join(
                str(sum(int(q["results"][a][field]) for q in r["questions"]))
                for a in ("rawGEO", "B8")
            )

        links = "".join(
            '<td><a href="'
            + prefix
            + a
            + '">'
            + ("查看改稿" if r["options"][a] != r["original"] else "保留原稿")
            + "</a></td>"
            for a in ("rawGEO", "B8")
        )
        blocks.append(
            f"<tr><td>{k} · {escape(r['title'])}</td><td>{label}</td><td>{escape(r['geo_state'])}</td>{links}<td>{pair('correct')}</td><td>{pair('adopted')}</td></tr>"
        )
    return (
        PAGE.split("</head>", 1)[0].replace(
            "FIX-001 · 文章对照", "FIX-001 · 普通 GEO 对照"
        )
        + "</head><body><header><h1>普通 GEO 与修复版逐篇对照</h1><p>选择表中任一版本查看全文、回执和原句。固定展示组仅作描述，结果补例不计入组内数字。</p></header><main>"
        + "".join(blocks)
        + "</tbody></table></div></section></main></body></html>"
    )


def run(out, pub):
    ids = select(out)
    base = read(out / "display-lock.json")["base"]
    model = read(
        out.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )[MODEL]
    rows = {}
    for root in roots(out):
        docs = documents(root)
        pins = read(root / "protocol-v2-r1.json")["inputs"]
        for filename in ("hidden-local.json", "keys-local.json"):
            if file_hash(root / "sealed" / filename) != pins[filename]:
                raise ValueError("unbound metadata")
        refs = read(root / "sealed/hidden-local.json")
        names = read(root / "sealed/keys-local.json")
        for d in docs:
            k = d["id"]
            if k not in ids:
                continue
            rows[k] = material(
                root,
                d,
                docs,
                refs[k]["hidden"],
                names[k]["title"],
                out,
                model,
                k not in base,
            )
            put(out / "private-cases" / (k + ".json"), rows[k])
            print(k, len(rows[k]["options"]), flush=True)
    ordered = [rows[k] for k in ids]
    appendix = rounds(out)
    summary = aggregate(ordered)
    summary["base"] = {
        k: aggregate([r for r in ordered if r["id"] in base and r["panel"] == k])
        for k in ("F", "G")
    }
    requests = {
        key for row in ordered for r in row["reviews"].values() for key in r["requests"]
    }
    reviews = [read(out / "review-cache" / (k + ".json")) for k in sorted(requests)]
    summary.update(
        review_cache_hits=4 * summary["reviews"] - len(reviews),
        review_failures=sum(bool(z["error"]) for z in reviews),
        multiround=len(appendix),
        supplement=len(ids) - len(base),
        unique_reviews=len(reviews),
        human=0,
        errors=sum(len(v["errors"]) for r in ordered for v in r["reviews"].values()),
        review_tokens=sum(z["usage"]["total_tokens"] for z in reviews),
        review_seconds=sum(z["elapsed"] for z in reviews),
        review_uses=4 * summary["reviews"],
        scope="Descriptive display only. No human adjudication. Supplement chosen by outcomes.",
    )
    (out / "index.html").write_text(
        html({"summary": summary, "rounds": appendix, "rows": ordered}), encoding="utf8"
    )
    put(pub / "fix13-cases.json", json.loads(json.dumps(summary)))
    other = next(out.parent.glob("25_*"))
    put(other / "fix13-results.json", json.loads(json.dumps(summary)))
    (other / "index.html").write_text(comparison(out.name, ordered), encoding="utf8")
    print(summary)


if __name__ == "__main__":
    run(*[Path(p).resolve() for p in sys.argv[1:]])
