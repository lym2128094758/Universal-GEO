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
  p.setDefaultTimeout(320000);
  const errors=[];p.on("pageerror",e=>errors.push(e.message));
  await p.route("**/*",route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
  await p.goto(origin+"/");await p.waitForSelector("#project");
  await p.selectOption("#project",{label:"研究草稿"});
  await p.locator("[data-act=article]").filter({hasText:"联调库存"}).first().click();
  await p.waitForSelector("#editor");
  await p.locator('nav [data-act=go][data-k="2"]').click();
  await p.locator('[data-act=deepOpen]').click();
  await p.locator('#deepResult h2').first().waitFor();
  await p.fill("#dq","温控设备在低温条件下的额定功率是多少？\n温控设备在高温条件下的运行限制是什么？");
  const run=async action=>{
    const pending=p.waitForResponse(r=>r.url().endsWith("/api/flow/multi-trial"));
    await p.click("[data-act="+action+"]");
    const r=await pending;assert.equal(r.status(),200,await r.text());
    const body=await r.json();
    assert.equal(body.mode,"RESEARCH_ONLY");assert.equal(body.authorized_for_save,false);
    assert.equal(body.decision,"NO_OP");assert.ok(body.proposals.length>0);
    assert.equal(body.proposals[0].delta.length,2);
    return body;
  };
  const baseline=await run("multiTrial");assert.equal(baseline.run,null);
  const body=await run("multiModel");assert.equal(body.run.status,"PLANNED");
  assert.ok(body.run.drafts.ours.response.usage.completion_tokens>0);
  await p.locator("[data-act=multiDraft]").last().click();
  await p.locator("aside h3 + pre:visible").filter({hasText:"十二千瓦"}).first().waitFor();
  const download=p.waitForEvent("download");
  await p.locator("[data-act=exportMulti]").evaluate(e=>e.click());
  const file=await download;
  const archive=JSON.parse(fs.readFileSync(await file.path(),"utf8"));
  assert.equal(archive.retained,body.retained);
  await p.locator("[data-act=multiReplay]").first().evaluate(e=>e.click());
  await p.waitForFunction(()=>document.querySelectorAll("[data-act=multiDraft]").length===4);
  const stale=await p.evaluate(async()=>{const x=await fetch("/api/flow/multi-trial",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({space:"研究草稿",name:"联调库存",revision:2,queries:["功率？","时间？"]})});return x.status});
  assert.equal(stale,409);
  const results={mode:body.mode,stale,exported:true,replay:true,operations:body.proposals.map(x=>x.id),retained:body.retained.includes("十二千瓦"),status:body.run.drafts.ours.status,calls:[body.run.plan_response,body.run.drafts.ours.response].map(({kind,elapsed,ttft,usage,backend,finish,limit,temperature,seed,ram_free_mib,prompt_hash})=>({kind,elapsed,ttft,usage,backend,finish,limit,temperature,seed,ram_free_mib,prompt_hash}))};
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out,JSON.stringify({ui:true,authored:true,results,errors},null,2));
 } catch(e){console.error(e.message);throw e;}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


def test_multi_trial_browser(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        docs = {
            "联调库存": "# 维护说明\n\n## 检测\n\n温控设备在低温条件下的额定功率为十二千瓦。供电单元的独立检测报告应妥善保管。\n\n## 其他\n\n温控设备在高温条件下不得连续运行超过一小时。"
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
        path = Path(os.environ["GEO_BROWSER_EVIDENCE"]) / "browser-rd4.json"
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(path)],
            check=True,
            timeout=400,
        )
        assert json.loads(path.read_text(encoding="utf8"))["results"]["retained"]
        assert store.read("研究草稿", "article", "联调库存")[0]["revision"] == 1
