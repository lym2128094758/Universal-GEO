"""Private review builder. Never publish this script's output files."""

import difflib
import json
import sys
from pathlib import Path

from geo.studio.engine_v3_guard import spans
from scripts.bt_history import table
from scripts.engine_v3_blind import PAGE
from scripts.engine_v3_blind_check import SCRIPT
from scripts.rd2_audit225 import read, store


def build(base, out):
    v = base / "GEO-ENGINE-V3"
    prior = next(v.glob("20_*/review.html")).read_text(encoding="utf8")
    original = json.JSONDecoder().raw_decode(prior.split("const data=", 1)[1])[0]
    assert len(original) == 102
    old = next(base.glob("GEO-ENGINE-V2/10_*"))
    docs = {d["id"]: d for d in read(old / "sealed/design.json")}
    root = next(v.glob("18_*"))
    more = {d["id"]: d for d in read(root / "sealed/design.json")}
    review = next(out.parent.glob("05_*"))
    pool = read(review / "summary-local.json") + read(review / "lead-local.json")
    data = []
    mapping = []

    def add(k, a, b, qs, why):
        if a == b or any(x["family"] == k for x in mapping):
            return
        data.append({"a": a, "b": b, "source": a, "questions": qs})
        mapping.append({"family": k, "reason": why})

    for why, op, wp, proof in [
        ("summary_disagreement", "summary", False, True),
        ("reverse", "lead", True, False),
        ("move", "lead", False, True),
    ]:
        opts = sorted(
            [
                x
                for x in pool
                if x["operation"] == op
                and (x["wp13"] == "PASS") == wp
                and (x["proof"] == "PROVED") == proof
            ],
            key=lambda x: len(x["before"]),
        )
        for r in opts:
            k = r["family"]
            if any(x["family"] == k for x in mapping):
                continue
            add(k, r["before"], r["after"], docs[k]["questions"], why)
            break
    scores = {
        (r["family"], r["arm"]): r
        for r in table(Path("research/review/engine-v3-c/scores.csv"))
        if r["model"] == "qwen25_15b" and r["role"] == "0"
    }
    for reason, arm in [
        ("citation_gain", "A3"),
        ("raw_unverified", "rawA2"),
        ("miss", "A3"),
        ("citation_loss", "A3"),
    ]:
        for k, d in sorted(more.items(), key=lambda z: len(z[1]["text"])):
            if any(x["family"] == k for x in mapping):
                continue
            delta = int(scores[k, arm]["adopted"]) - int(scores[k, "A0"]["adopted"])
            b = read(root / "choices3" / (k + ".json"))["texts"]
            if b[arm] == d["text"]:
                continue
            if reason in ("citation_gain", "miss") and (
                delta <= 0 or b["V3"] != d["text"]
            ):
                continue
            if reason == "citation_loss" and delta >= 0:
                continue
            add(k, d["text"], b[arm], d["questions"], reason)
            break
    assert len(data) == 7
    store(out / "mapping-local.json", mapping)
    data.extend(original)
    for i, x in enumerate(data):
        x["id"] = f"R{i + 1:03}"
        a, b = x["a"], x["b"]
        x["marks"] = [[], []]
        for tag, i0, i1, j0, j1 in difflib.SequenceMatcher(
            None, a, b, autojunk=False
        ).get_opcodes():
            for n, s in enumerate((a[i0:i1], b[j0:j1])):
                if s:
                    x["marks"][n].append([tag != "equal", s])
        src = x["source"]
        units = [src[a:b] for a, b in spans(src)]
        x["evidence"] = sorted(
            units, key=lambda z: -len(set(z) & set("".join(x["questions"])))
        )[:2]
    page = (
        PAGE.replace("review.v3.", "review.bt1.")
        .replace("version:3", "version:4")
        .replace("version!==3", "version!==4")
    )
    page = (
        page.replace('value="30">标准 · 30', 'value="20">标准 · 20')
        .replace("102", str(len(data)))
        .replace("[5,10,30,", "[5,10,20,")
    )
    page = page.replace(
        "'可读性','修改必要','整体偏好'", "'阅读自然度','是否接受改稿','整体偏好'"
    ).replace(
        "原稿可能在任意一侧。",
        "原稿可能在任意一侧。黄色表示差异。接受项请选择可采用的一侧。",
    )
    page = page.replace("展开原文依据", "展开完整原文与相关句").replace(
        "fields.forEach((f,i)=>el('f'+i).value",
        """for(const [id,n] of [['left',flip?1:0],['right',flip?0:1]]){
 const p=el(id);p.replaceChildren();for(const [changed,s]of x.marks[n]){const node=document.createElement(changed?'mark':'span');node.textContent=s;p.appendChild(node)}}
 el('source').textContent='相关句（仅供定位）\\n'+x.evidence.join('\\n')+'\\n\\n完整原文\\n'+x.source;
 fields.forEach((f,i)=>el('f'+i).value""",
    )
    page = page.replace(
        "__PRIVATE_DATA__",
        json.dumps(data, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e"),
    )
    (out / "review.html").write_text(page, encoding="utf8")
    return len(data)


def test(out, n):
    import os
    import subprocess

    code = (
        SCRIPT.replace("'30'", "'20'")
        .replace("10,30,", "10,20,")
        .replace("102", str(n))
        .replace(
            "await p.click('summary');",
            "assert.ok(await p.locator('mark').count()>0);await p.click('summary');",
        )
    )
    subprocess.run(
        [
            os.environ["GEO_BROWSER_NODE"],
            "-e",
            code,
            (out / "review.html").resolve().as_uri(),
            str(out),
        ],
        check=True,
        timeout=100,
    )


if __name__ == "__main__":
    b, d = map(Path, sys.argv[1:])
    test(d, build(b, d))
