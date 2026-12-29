"""Create local-only review pages. Never publish the resulting articles."""

import collections
import csv
import difflib
import html
import json
import sys
from pathlib import Path


def main():
    O = Path(sys.argv[1])
    root = next(O.glob("11_*")) / "v5"
    model = next(O.glob("07_*")) / "isolated"
    out = next(O.glob("17_*")) / "final"
    out.mkdir(exist_ok=True)

    def esc(t):
        return html.escape(str(t))

    def detail(title, body):
        return "<details><summary>" + esc(title) + "</summary>" + body + "</details>"

    def para(t):
        return "<p>" + esc(t) + "</p>"

    style = """<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><style>body{background:#f4f5f1;color:#1e302e;margin:4% auto;width:92%;max-width:1390px;font:16px/1.8 system-ui}h1,h2{font-family:serif;line-height:1.35}a{color:#126057}header{color:#126057;letter-spacing:.1em}section,details,article{background:white;border:1px solid #dbe1dc;padding:1.2em;margin:.7em 0;border-radius:8px}.cols{display:grid;grid-template-columns:1fr 1fr;gap:1em}p{white-space:pre-wrap;overflow-wrap:anywhere}mark{background:#ccf2dc}del{background:#ffdacf}summary{cursor:pointer;color:#155449}small{color:#65766f}@media(max-width:800px){.cols{display:block}} </style>"""

    def compare(old, new):
        a = []
        b = []
        for tag, i, j, u, v in difflib.SequenceMatcher(
            None, old, new, autojunk=False
        ).get_opcodes():
            x = esc(old[i:j])
            y = esc(new[u:v])
            a.append(x if tag == "equal" else "<del>" + x + "</del>")
            b.append(y if tag == "equal" else "<mark>" + y + "</mark>")
        return (
            "<div class=cols><article><h2>原稿</h2><p>"
            + "".join(a)
            + "</p></article><article><h2>候选全文</h2><p>"
            + "".join(b)
            + "</p></article></div>"
        )

    rows = []
    c = collections.Counter()
    facts = []
    vis = next(O.glob("19_*"))
    search = """<input type="search" placeholder="搜索编号、关系或正文" aria-label="搜索" style="font:inherit;padding:8px;width:min(100%,32em)" oninput="for(const r of document.querySelectorAll('section'))r.hidden=!r.textContent.toLowerCase().includes(this.value.trim().toLowerCase())">"""
    for panel in ["dev48", "review152"]:
        for x in csv.DictReader((root / (panel + ".csv")).open(encoding="utf-8-sig")):
            f = x["family"]
            m = model / (f + ".json")
            b = json.loads((root / (f + ".json")).read_bytes())
            src = b["original"]
            sel = next(t for t in b["candidates"] if t["id"] == b["selected_id"])
            assert b["selector_version"] == "V4-BT003.5"
            changed = sel["text"] != src
            alt = next(
                (
                    v
                    for v in b["candidates"]
                    if v["rankable"] and v["substantive"] and v["id"] != "noop"
                ),
                None,
            )
            if not changed and not m.exists() and alt is None:
                continue
            if alt is not None:
                c["qualified"] += 1
            for t in b["relations"]["facts"]:
                a, e = t["source_span"]
                if src[a:e] != t["text"]:
                    raise ValueError("source drift")
                facts.append(
                    '<section><a href="../17_自然文章完整改稿对照/final/'
                    + f
                    + '.html#facts">'
                    + f
                    + "　"
                    + esc(t["predicate"])
                    + "</a>　"
                    + esc(t["review_state"])
                    + "<h3>"
                    + esc(t["subject"] or "主体待核")
                    + " → "
                    + esc(t["verb"])
                    + " → "
                    + esc(t["object"])
                    + "</h3>"
                    + para(t["text"])
                    + "<small>"
                    + esc([a, e])
                    + "　"
                    + esc([t["condition"], t["scope"], t["modality"], t["attribution"]])
                    + "</small></section>"
                )
            c["changed"] += changed
            c["model"] += m.exists()
            proofs = sum(t["complete_proof"] for t in b["semantic_bindings"])
            if changed:
                c["changed_proofs"] += proofs
                c["changed_queries"] += len(b["semantic_bindings"])
                c["changed_conflict"] += any(
                    t["status"] == "conflict" for t in b["semantic_bindings"]
                )
            z = (
                style
                + "<title>"
                + f
                + " · 全文核对</title><a href=index.html>← 全部文章</a><header>BT003 · "
                + panel
                + " / "
                + f
                + "</header><h1>"
                + esc(src[:32])
                + "…</h1>"
            )
            z += para("程序选稿　" + sel["operation"] + "　" + b["reason"]) + para(
                "自动核验仅限已执行的操作。原始查询完整证明 "
                + str(proofs)
                + "/"
                + str(len(b["questions"]))
                + "。本页无正式审批，未测此选稿的严格引用变化。"
            )
            for q, d in zip(b["semantic_bindings"], b["diagnosis"], strict=True):
                z += (
                    "<section><b>"
                    + esc(q["question"])
                    + "</b>"
                    + para("可见锚句　" + str(d["evidence"]))
                    + para("关系核验　" + q["status"] + " / " + q["reason"])
                    + "</section>"
                )
            z += para(
                "程序最终预览 · "
                + sel["id"]
                + " · "
                + sel["gate"]
                + " · 仅供研究。派生问题与目标题分开核对。"
            )
            z += compare(src, sel["text"])
            if not changed and alt is not None:
                z += (
                    "<h2>实质候选 · 未选中</h2>"
                    + para(alt["operation"])
                    + compare(src, alt["text"]).replace(
                        "class=cols", 'class="cols alt"'
                    )
                )
            z += '<div id="facts"></div>'
            z += detail(
                "逐段变化与原始证据",
                para(
                    "".join(
                        difflib.unified_diff(
                            src.splitlines(keepends=True),
                            sel["text"].splitlines(keepends=True),
                            fromfile="原稿",
                            tofile="选稿",
                        )
                    )
                    or "原稿保留"
                )
                + para(
                    json.dumps(b["semantic_bindings"], ensure_ascii=False, indent=1)
                ),
            )
            z += detail(
                "逐条事实及原文位置，共 " + str(len(b["relations"]["facts"])) + " 条",
                "".join(
                    para(
                        str(t["source_span"])
                        + "　"
                        + t["text"]
                        + "\n"
                        + str(t["subject"])
                        + " / "
                        + str(t["predicate"])
                        + " / "
                        + str(t["object"])
                        + "　"
                        + str(t["review_state"])
                    )
                    for t in b["relations"]["facts"]
                ),
            )
            z += detail(
                "生成、验证与拒绝记录",
                para(
                    json.dumps(
                        {
                            "attempts": b["attempts"],
                            "components": b["components"],
                            "proof": sel["proof"],
                        },
                        ensure_ascii=False,
                        indent=1,
                    )
                ),
            )
            if m.exists():
                v = json.loads(m.read_bytes())
                assert not v["recommend"]
                assert src.startswith(v.get("source", ""))
                z += detail(
                    "本机模型开头编辑 · 隔离 · "
                    + v["status"]
                    + " / "
                    + str(v.get("gate")),
                    para("不参与选稿。" + str(v.get("reason")))
                    + detail("提示词和输入证据", para(v["receipt"]["prompt"]))
                    + para(v.get("receipt", {}).get("raw", "无回包"))
                    + compare(src, v.get("candidate", src)),
                )
            for t in b["candidates"]:
                if t["id"] in ("noop", sel["id"]) or not t["substantive"]:
                    continue
                z += detail(
                    t["id"]
                    + "　"
                    + t["operation"]
                    + "　"
                    + ("可入排" if t["rankable"] else "未入排"),
                    para(str(t["proof"]["reasons"])) + compare(src, t["text"]),
                )
            (out / (f + ".html")).write_text(z + "</html>", encoding="utf8")
            rows.append((changed, f, sel["operation"], m.exists(), src[:36], proofs))
    idx = (
        style
        + "<title>自然文章核对</title><header>UNIVERSAL GEO　/　BT003 · V4-BT003.5</header><h1>自然文章改稿核对</h1>"
        + para(
            "历史开发资料，仅限本机核对。绿底为新增，红底为删除。原文与归档改稿均可直接阅读。模型实验单独展示，未参与正式交付。"
        )
    )
    idx += (
        para(
            f"实际选改 {c['changed']} 篇，含合格实质候选 {c['qualified']} 篇，模型试写 {c['model']} 篇。各组有重叠。"
        )
        + search
    )
    for changed, label in [
        (True, "程序选中改稿"),
        (False, "保留原稿 · 展开查看备选或模型试写"),
    ]:
        idx += "<h2>" + label + "</h2>"
        for yes, f, op, has, first, p in rows:
            if yes == changed:
                idx += (
                    '<section><a href="'
                    + f
                    + '.html">'
                    + f
                    + "　"
                    + esc(first)
                    + "…</a><br><small>"
                    + op
                    + ("　·　含模型原始回包" if has else "")
                    + "　·　完整查询证明 "
                    + str(p)
                    + "</small></section>"
                )
    (out / "index.html").write_text(idx + "</html>", encoding="utf8")
    (vis / "index.html").write_text(
        style
        + "<title>关系与证据</title><header>UNIVERSAL GEO　/　BT003 · V4-BT003.5</header><h1>原文关系与限定</h1>"
        + para(
            f"覆盖对照页 {len(rows)} 篇，{len(facts)} 条观察。点击编号查阅原句。主体、关系和归属均需复核。"
        )
        + search
        + "".join(facts)
        + "</html>",
        encoding="utf8",
    )
    print(c, len(rows), len(facts))


if __name__ == "__main__":
    main()
