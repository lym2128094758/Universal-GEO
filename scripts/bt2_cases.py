"""Build local-only comparative cases from historical articles and measured receipts."""

import json
import sys
from collections import Counter
from difflib import unified_diff
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from geo.studio.bt2_engine import preview
from scripts.bt_infer import peers, search
from scripts.rd2_audit225 import read
from scripts.rd4_score471 import score
from scripts.v4_trial import designs

ARMS = ("B0", "B1", "rawGEO", "NEW")


def run(root, out, count=36):
    docs = designs(root)
    hidden = read(root / "sealed/hidden-local.json")
    rows = []
    for d in docs[:count]:
        n = d["id"]
        t = d["text"]
        qs = d["questions"]
        known = read(root / "chosen" / (n + ".json"))
        z = preview(t, qs, article_id=n)
        selected = next(r for r in z["candidates"] if r["id"] == z["selected_id"])
        versions = {a: known["versions"][a] for a in ARMS[:-1]} | {
            "NEW": selected["text"]
        }
        archived = {
            (r["role"], known["versions"][r["arm"]]): r
            for r in read(root / "qwen25_15b" / (n + ".json"))
        }
        result = []
        for j, ref in enumerate(hidden[n]["hidden"][:2]):
            arms = {}
            for a, v in versions.items():
                row = archived.get((j, v))
                if row is None:
                    arms[a] = {"state": "unmeasured"}
                    continue
                r = read(root / "cache" / (row["request"] + ".json"))
                context = search(v, peers(d, docs), ref)
                assert prompt(ref["query"], context) == r["prompt"]
                rebuilt = score(r["raw"], r["finish"], context, ref)
                assert row["adopted"] == int(rebuilt["adopted"]) and row[
                    "correct"
                ] == int(rebuilt["correct"])
                arms[a] = {
                    k: rebuilt[k]
                    for k in (
                        "answer",
                        "quote",
                        "source",
                        "adopted",
                        "correct",
                        "parsed",
                    )
                }
            result.append({"question": ref["query"], "answers": arms})
        case = {
            "id": n,
            "topic": d["sector"],
            "source": t,
            "queries": qs,
            "graph": z["facts"],
            "binding": z["query_bindings"],
            "components": z["components"],
            "versions": versions,
            "results": result,
            "winner": z["selected_id"],
            "reason": z["reason"],
            "instruction": selected.get("instruction"),
            "proof": selected["proof"],
            "candidates": z["candidates"],
            "diff": {
                a: list(unified_diff(t.splitlines(), v.splitlines(), lineterm=""))
                for a, v in versions.items()
            },
        }
        rows.append(case)
        print(n, z["selected_id"], flush=True)
    pack = json.dumps(rows, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    page = """<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'"><title>完整文章对照 · Universal GEO</title>
<style>body{margin:0 auto;max-width:1100px;padding:clamp(16px,4vw,48px);background:#f5f3ed;color:#162b26;font:16px/1.55 system-ui}h1{font-size:clamp(1.6rem,4vw,2.8rem)}label,select{margin-right:.75rem}select{max-width:90%;padding:.5rem;background:white;border:1px solid #576d61;border-radius:5px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:1rem}section,details{padding:1rem;margin-top:.7rem;background:#fff;border:1px solid #baccc2;border-radius:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:50vh;overflow:auto;margin:0}summary{cursor:pointer}</style>
<h1>从原文事实到完整改稿</h1><p id="scope"></p><label for="article">文章</label><select id="article"></select><label for="arm">版本</label><select id="arm"><option value="NEW">本轮推荐</option><option value="B1">历史合规固定短答</option><option value="rawGEO">普通 GEO</option><option value="B0">原稿</option></select>
<p id="reason"></p><div class="grid"><section><h2>完整原文</h2><pre id="old"></pre></section><section><h2>当前版本</h2><pre id="new"></pre></section></div><details open><summary>答复与引用</summary><pre id="answers"></pre></details><details><summary>正文差异</summary><pre id="diff"></pre></details><details><summary>事实、证据与设计问题</summary><pre id="facts"></pre></details><details><summary>组件、编辑指令与核验</summary><pre id="proof"></pre></details>
<script type="application/json" id="payload">PAYLOAD</script>
<script>
const by=id=>document.getElementById(id); const data=JSON.parse(by('payload').textContent);const a=by('article'),v=by('arm');
by('scope').textContent=data.length+' 篇历史开发文章。作答仅复用正文和检索提示逐字匹配的历史请求。材料仅供本机获准使用。';
for(const [i,x] of data.entries())a.append(new Option(x.id+' · '+x.topic,i));
function show(){const x=data[Number(a.value)],key=v.value; by('reason').textContent=x.reason;by('old').textContent=x.source;by('new').textContent=x.versions[key];
by('diff').textContent=x.diff[key].join('\\n')||'全文一致';by('answers').textContent=x.results.map(y=>y.question+'\\n'+JSON.stringify(y.answers[key],null,2)).join('\\n\\n');
by('facts').textContent=JSON.stringify({queries:x.queries,binding:x.binding,facts:x.graph},null,2);by('proof').textContent=JSON.stringify({winner:x.winner,components:x.components,instruction:x.instruction,proof:x.proof},null,2)}
a.addEventListener('change',show);v.addEventListener('change',show);show();
</script>"""
    (out / "index.html").write_text(page.replace("PAYLOAD", pack), encoding="utf8")
    info = {
        "families": len(rows),
        "selected": dict(
            Counter(r["winner"] == "noop" and "original" or "edited" for r in rows)
        ),
        "questions": sum(len(r["results"]) for r in rows),
        "arm_positions": sum(len(q["answers"]) for r in rows for q in r["results"]),
        "unmeasured": sum(
            x.get("state") == "unmeasured"
            for r in rows
            for q in r["results"]
            for x in q["answers"].values()
        ),
    }
    (out / "bt14-cases.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf8"
    )
    print(info)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
