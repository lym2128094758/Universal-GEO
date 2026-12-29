"""Offline research feedback. No user authentication, operational decisions or publishing."""

import json
import re
import sys
from pathlib import Path

from geo.studio.bt5_gateway import fingerprint

FACT = ("支持", "冲突", "依据不足")
USE = ("建议采用", "建议修改", "保留原稿")
ITEM = {"id", "binding", "fact", "use", "quote", "note"}


def bind(key, source, text, questions):
    if source == text or not source.strip() or not text.strip():
        raise ValueError("仅收录有改动的文章")
    return {
        "id": key,
        "original": source,
        "candidate": text,
        "questions": questions,
        "binding": fingerprint([key, source, text, questions]),
    }


def load(text):
    def pairs(items):
        out = dict(items)
        if len(out) != len(items):
            raise ValueError("重复字段")
        return out

    return json.loads(text, object_pairs_hook=pairs)


def validate(cases, ballot, slot):
    if (
        not isinstance(ballot, dict)
        or set(ballot) != {"reviewer", "slot", "rows", "version"}
        or ballot["slot"] != slot
        or ballot["version"] != "review-1"
    ):
        raise ValueError("评阅批次或角色不匹配")
    who = ballot["reviewer"]
    if not isinstance(who, str) or not re.fullmatch("[A-Za-z0-9_-]{3,32}", who):
        raise ValueError("使用匿名评阅编号")
    rows = ballot["rows"]
    if (
        not cases
        or not isinstance(rows, list)
        or len(rows) != len(cases)
        or len({d["id"] for d in cases}) != len(cases)
    ):
        raise ValueError("每篇只允许一份评价")
    for c, r in zip(cases, rows, strict=True):
        if c != bind(c["id"], c["original"], c["candidate"], c["questions"]):
            raise ValueError("复核材料已变化")
        if (
            not isinstance(r, dict)
            or set(r) != ITEM
            or not all(isinstance(v, str) for v in r.values())
            or r["binding"] != c["binding"]
            or r["id"] != c["id"]
        ):
            raise ValueError("文章版本或顺序已变化")
        if (
            r["fact"] not in FACT
            or r["use"] not in USE
            or (r["use"] == USE[0] and r["fact"] != FACT[0])
        ):
            raise ValueError("判断不完整或矛盾")
        if (
            len(r["quote"].strip()) < 4
            or len(r["quote"]) > 500
            or c["original"].count(r["quote"]) != 1
            or not 3 <= len(r["note"].strip()) <= 500
        ):
            raise ValueError("请标出唯一原句并写明理由")
    return who.casefold()


def reconcile(cases, a, b):
    if validate(cases, a, "A") == validate(cases, b, "B"):
        raise ValueError("两份意见使用了相同编号")
    rows = []
    for c, x, y in zip(cases, a["rows"], b["rows"], strict=True):
        diff = [k for k in ("fact", "use", "quote") if x[k] != y[k]]
        rows.append(
            {
                "id": c["id"],
                "differences": diff,
                "status": "需第三人裁决" if diff else "两份记录一致，待核实身份",
                "approved": False,
            }
        )
    return {
        "rows": rows,
        "approved": False,
        "identity_verified": False,
        "training": False,
    }


def page(cases, slot):
    if slot not in ("A", "B"):
        raise ValueError("slot")
    data = (
        json.dumps(cases, ensure_ascii=False)
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none';base-uri 'none'">
<title>逐篇独立复核</title><style>
*{box-sizing:border-box}body{margin:0 auto;padding:28px 4%;max-width:1280px;background:#f5f6f2;color:#193640;font:16px/1.72 system-ui}h1{font-size:28px}h2{font-size:18px;margin:0}nav,header{display:flex;align-items:center;gap:12px;flex-wrap:wrap}b{color:#0d675c}main{display:grid;grid-template-columns:1fr 1fr;gap:18px}article,section{background:white;border:1px solid #d2ded9;border-radius:12px;padding:20px;margin:10px 0}pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}article{min-width:0}button,select,input,textarea{max-width:100%;font:inherit;border:1px solid #9db6b2;padding:7px 12px;border-radius:7px;background:white;color:inherit}button{cursor:pointer}button:disabled{opacity:.5}#export{background:#145d52;color:white}label{display:block;margin:8px 0}textarea{width:100%}#notice{color:#923c19}small{display:block;color:#53666c}mark{background:#ffedaa}@media(max-width:700px){main{grid-template-columns:1fr}article,section{padding:14px}body{padding:12px}h1{font-size:24px}}
</style><header><b>Universal GEO　/　受限研究</b><span>评阅席位 SLOT</span></header>
<h1>逐篇核对事实与改稿价值</h1><p>请独立作答。仅在本机查看，勿外发。无自动提交或批准权限。关闭页面前请导出记录。</p>
<nav><label>匿名编号 <input id="who" maxlength="32" placeholder="3–32 位字母或数字"></label><button id="prev">上篇</button><strong id="pos"></strong><button id="next">下篇</button></nav>
<pre id="questions"></pre><main><article><h2>原稿</h2><pre id="source"></pre></article><article><h2>候选稿 · 未批准</h2><pre id="target"></pre></article></main>
<section><nav><label>原文依据 <select id="fact"><option value="">请选择</option><option>支持</option><option>冲突</option><option>依据不足</option></select></label><label>处理意见 <select id="use"><option value="">请选择</option><option>建议采用</option><option>建议修改</option><option>保留原稿</option></select></label></nav>
<label>在左侧原稿选中依据后，点击「取用原句」或直接填写原文。<button id="take">取用原句</button><textarea id="quote" rows="2" maxlength="500"></textarea></label>
<label>判断理由，注明改动与原句的关系<textarea id="note" rows="2" maxlength="500"></textarea></label>
<nav><button id="export">导出本席位记录</button><span id="notice" role="status"></span></nav><small>匿名编号仅用于区分记录。系统无法验证填表人的真实身份，意见相同也不自动保存到业务库。</small></section>
<script>
const cases=DATA,el=k=>document.getElementById(k),fields=['fact','use','quote','note'],rows=cases.map(c=>({id:c.id,binding:c.binding,fact:'',use:'',quote:'',note:''}));let i=0;
function show(j){i=j;const c=cases[i];el('source').textContent=c.original;el('target').textContent=c.candidate;el('questions').textContent=c.questions.join('\\n');el('pos').textContent=(i+1)+' / '+cases.length;el('prev').disabled=!i;el('next').disabled=i+1===cases.length;fields.forEach(k=>el(k).value=rows[i][k]);el('notice').textContent='';}
fields.forEach(k=>el(k).oninput=()=>{rows[i][k]=el(k).value});el('prev').onclick=()=>show(i-1);el('next').onclick=()=>show(i+1);
el('take').onmousedown=e=>e.preventDefault();el('take').onclick=()=>{const t=window.getSelection().toString();if(t&&cases[i].original.includes(t))el('quote').value=rows[i].quote=t};
el('export').onclick=()=>{const reviewer=el('who').value.trim();if(!/^[A-Za-z0-9_-]{3,32}$/.test(reviewer)){el('notice').textContent='请填写有效匿名编号';return}
const j=rows.findIndex((r,n)=>!r.fact||!r.use||(r.fact!=='支持'&&r.use==='建议采用')||r.note.trim().length<3||r.quote.trim().length<4||cases[n].original.split(r.quote).length!==2);
if(j>=0){show(j);el('notice').textContent='请检查本篇的两项判断、唯一原文依据及理由';return}
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({reviewer,slot:'SLOT',rows,version:'review-1'})],{type:'application/json'}));a.download='review-SLOT.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);el('notice').textContent='已导出研究意见，未批准或发布'};
show(0)</script></html>""".replace("SLOT", slot).replace("DATA", data)


if __name__ == "__main__":
    cases, a, b = [load(Path(x).read_text(encoding="utf-8-sig")) for x in sys.argv[1:]]
    print(json.dumps(reconcile(cases, a, b), ensure_ascii=False, indent=2))
