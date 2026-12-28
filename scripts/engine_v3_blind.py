"""Build a local-only offline blind review page. No votes, networking or identity mapping in the page."""

import csv
import json
import sys
from pathlib import Path

from scripts.rd2_audit225 import read

PAGE = """<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>独立盲审 · 本机</title>
<style>*{box-sizing:border-box}body{max-width:1320px;margin:auto;padding:24px;background:#f5f6f5;color:#183435;font:16px/1.65 system-ui}h1{font-size:25px;margin:0}h2{font-size:17px}header,article,section,details{padding:16px;background:white;border:1px solid #d9e1df;border-radius:8px;margin:12px 0}article{margin:0;min-width:0}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:12px}button,select,input,textarea{padding:8px;font:inherit;border:1px solid #9db2ae;border-radius:5px;margin:4px;max-width:100%}button{cursor:pointer;color:white;background:#116459}button:hover{background:#164141}textarea{display:block;width:96%}label{display:inline-block;max-width:100%;margin-right:12px;overflow-wrap:anywhere}label input,label select,label textarea{max-width:calc(100% - 8px)}@media(max-width:520px){body{padding:10px}header,article,section,details{padding:12px}label{display:block;margin-right:0}label input,label textarea{display:block}button{max-width:calc(100% - 8px)}strong{overflow-wrap:anywhere}}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}small{color:#506660}summary{cursor:pointer}</style>
<header><h1>文章盲审</h1>本机独立评审。请使用自己的评审代号。原稿可能在任意一侧。<br>
<label>评审代号<input id="who" maxlength="32" autocomplete="off"></label><label>任务量<select id="count"><option value="5">快速 · 5 组</option><option value="10">重点 · 10 组</option><option value="30">标准 · 30 组</option><option value="102">全部 · 102 组</option></select></label>
<button id="begin">开始或继续</button><button id="export">导出评审</button><label>恢复导出<input id="load" type="file" accept=".json"></label><br><small id="status" role="status">所有评价留空，保存在本页浏览器。请另行导出备份。</small></header>
<div id="card" hidden><section><strong id="progress"></strong><pre id="qs"></pre><button id="prev">上一组</button><button id="next">下一组</button></section>
<main><article><h2>左稿</h2><pre id="left"></pre></article><article><h2>右稿</h2><pre id="right"></pre></article></main>
<details><summary>展开原文依据</summary><pre id="source"></pre></details>
<section id="vote"><label>理由或疑点<textarea id="reason" rows="3" maxlength="2000"></textarea></label><button id="save">保存本组</button></section></div>
<script>
'use strict';
const data=__PRIVATE_DATA__,el=k=>document.getElementById(k),fields=['事实正确','条件保全','可读性','修改必要','整体偏好','争议'],choices=['','左稿','右稿','相当','均不可用','无法判断'];
let rec,key;const status=t=>el('status').textContent=t;
fields.forEach((f,i)=>{const label=document.createElement('label'),s=document.createElement('select');label.textContent=f;s.id='f'+i;for(const a of (i===5?['','有争议','无争议']:choices))s.add(new Option(a||'未评价',a));label.append(s);el('vote').insertBefore(label,el('vote').querySelector('label:last-of-type'))});
const persist=()=>{localStorage.setItem(key,JSON.stringify(rec))};
function draw(){const x=data[rec.pos],flip=rec.flip[rec.pos],a=rec.ratings[x.id]||{};el('card').hidden=false;
el('progress').textContent='第 '+(rec.pos+1)+' / '+rec.n+' 组 · '+rec.user+' · 已保存 '+Object.keys(rec.ratings).length+' 组';
for(const [id,v]of Object.entries({left:flip?x.b:x.a,right:flip?x.a:x.b,source:x.source,qs:x.questions.join(' / ')}))el(id).textContent=v;
fields.forEach((f,i)=>el('f'+i).value=a[f]||'');el('reason').value=a.reason||''}
function start(){const user=el('who').value.trim();if(!user||user.length>32)throw Error('请填写独立评审代号');key='universal-geo.review.v3.'+user;
rec=JSON.parse(localStorage.getItem(key)||'null')||{version:3,user,flip:Array.from(crypto.getRandomValues(new Uint8Array(data.length)),v=>v%2),ratings:{},pos:0};
rec.n=Number(el('count').value);rec.pos=Math.min(rec.pos,rec.n-1);persist();draw();status('当前评审已载入。先保存本组再切换。')}
el('begin').onclick=()=>{try{start()}catch(e){status(e.message)}};
el('save').onclick=()=>{const a=Object.fromEntries(fields.map((f,i)=>[f,el('f'+i).value]));a.reason=el('reason').value;if(!Object.values(a).some(x=>x.trim()))return status('没有评价，已保留空白');rec.ratings[data[rec.pos].id]=a;persist();draw();status('本组已保存')};
for(const [id,step]of [['prev',-1],['next',1]])el(id).onclick=()=>{rec.pos=Math.min(rec.n-1,Math.max(0,rec.pos+step));persist();draw()};
el('export').onclick=()=>{if(!rec)return;const a=document.createElement('a');a.download='独立评审.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(rec,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)};
el('load').onchange=async()=>{try{const f=el('load').files[0];if(!f||f.size>3000000)throw Error();const x=JSON.parse(await f.text());if(x.version!==3||!x.user||x.user!==el('who').value.trim()||!Array.isArray(x.flip)||x.flip.length!==data.length||!x.flip.every(k=>[0,1].includes(k))||![5,10,30,102].includes(x.n)||!Number.isInteger(x.pos)||x.pos<0||x.pos>=x.n||!x.ratings||!Object.keys(x.ratings).every(k=>data.some(y=>y.id===k)))throw Error();const dest='universal-geo.review.v3.'+x.user;if(localStorage.getItem(dest)&&!confirm('用文件恢复本代号的评审记录？'))return;localStorage.setItem(dest,JSON.stringify(x));el('count').value=x.n;start()}catch(e){status('请核对代号、版本和文件内容')}};
</script></html>"""


def read_csv(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def build(root, dest):
    trials = next(root.glob("10_*"))
    blank = read_csv(next(root.glob("13_*/*.csv")))
    mapping = {r["编号"]: r["族"] for r in read_csv(next(trials.glob("*映射*.csv")))}
    docs = {d["id"]: d for d in read(trials / "sealed/design.json")}
    scores = {
        (r["family"], r["arm"]): r
        for r in read_csv(trials / "scores.csv")
        if r["role"] == "0"
    }
    assert len(blank) == len(mapping) == 102

    def priority(row):
        k = mapping[row["编号"]]
        return -sum(
            abs(int(scores[k, "A0"][a]) - int(scores[k, "A7"][a]))
            for a in ("correct", "adopted", "hit")
        )

    data = []
    for r in sorted(blank, key=priority):
        assert all(not r[x] for x in ("事实", "可读性", "采用", "理由"))
        d = docs[mapping[r["编号"]]]
        data.append(
            {
                "id": r["编号"],
                "a": r["甲"],
                "b": r["乙"],
                "source": d["text"],
                "questions": d["questions"],
            }
        )
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "review.html").write_text(
        PAGE.replace(
            "__PRIVATE_DATA__",
            json.dumps(data, ensure_ascii=False)
            .replace("<", "\\u003c")
            .replace(">", "\\u003e"),
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
