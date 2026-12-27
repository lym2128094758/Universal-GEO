"""Explicit Chromium exercise, limited to the ephemeral Studio fixture."""

import json
import os
import subprocess
from pathlib import Path

from geo.studio.store import Store
from tests.integration.studio_draft30_browser import isolated_studio

SCRIPT = r"""
const {chromium}=require('playwright'), assert=require('node:assert/strict'),fs=require('node:fs');
const [origin,out]=process.argv.slice(1);
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.GEO_CHROMIUM});
 try {
  const p=await browser.newPage({viewport:{width:1440,height:960}});
  p.setDefaultTimeout(12000);
  const errors=[];p.on("pageerror",e=>errors.push(e.message));
  await p.route("**/*",route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
  await p.goto(origin+"/");await p.waitForSelector("#project");
  await p.selectOption("#project",{label:"研究草稿"});
  await p.locator("[data-act=article]").filter({hasText:"联调库存"}).first().click();
  await p.waitForSelector("#editor");
  await p.locator('nav [data-act=go][data-k="2"]').click();
  await p.locator('[data-act=deepOpen]').click();
  await p.locator('#deepResult h2').first().waitFor();
  const response=p.waitForResponse(r=>r.url().endsWith("/api/flow/candidate-review"));
  await p.locator('[data-act=compareLocal]').click();
  const r=await response;assert.equal(r.status(),200);
  const body=await r.json();assert.equal(body.candidates.length,2);
  await p.locator('[data-act=openLocal][data-k="1"]').click();
  await p.locator("aside h3 + pre:visible").filter({hasText:"乙仓有一件，甲仓有三件"}).first().waitFor();
  assert.equal(body.recommended,0);assert.equal(body.publication,false);
  const results=await p.evaluate(async()=>{
    let list=[];
    for(const name of ["教育","消费电子","工业","软件","生活","旅游","长篇","表格","代码","冲突","不可回答","无需优化"]){
      const call=async(revision)=>fetch("/api/flow/candidate-review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({space:"研究草稿",name,revision,queries:["乙仓有多少件？"]})});
      const res=await call(1);if(!res.ok)throw Error(name+" "+res.status);
      const x=await res.json();
      list.push({name,original:x.retained===x.candidates[0].text,hold:x.hold,edits:x.candidates.length-1,stale:(await call(2)).status,publication:x.publication});
    }
    return list;
  });
  assert.ok(results.every(row=>row.original&&row.stale===409&&!row.publication));
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out,JSON.stringify({ui:true,authored:true,results,errors},null,2));
 } catch(e){console.error(e.message);throw e;}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


def test_candidate_browser(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        inventory = "甲仓有三件，乙仓有一件。"
        docs = {
            "联调库存": inventory,
            "教育": "学校课程介绍。",
            "消费电子": "耳机支持蓝牙连接。",
            "工业": "机械参数仅限试用。",
            "软件": "企业软件安装指南。",
            "生活": "本店提供预约服务。",
            "旅游": "步行可达景点。",
            "长篇": "观测站记录每日温度。" * 1100,
            "表格": "|参数|值|\n|---|---|\n|温度|30℃|",
            "代码": "~~~js\nconst x=1\n~~~\n\n" + inventory,
            "冲突": "甲公司的价格为5元。甲公司的价格为6元。",
            "不可回答": "文章只描述果园。",
            "无需优化": "乙仓有一件，甲仓有三件。",
        }
        for name, text in docs.items():
            store.save(
                "研究草稿",
                "article",
                name,
                {
                    "name": name,
                    "text": text,
                    "queries": ["乙仓有多少件？"],
                    "query": "乙仓有多少件？",
                    "format": "markdown",
                    "frozen": [],
                },
            )
        path = Path(os.environ["GEO_BROWSER_EVIDENCE"]) / "browser-rd2.json"
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(path)],
            check=True,
            timeout=100,
        )
        assert len(json.loads(path.read_text(encoding="utf8"))["results"]) == 12
