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
  await p.fill("#dq","检测“检测”一节关于「温控设备」的功率是多少？");
  const pending=p.waitForResponse(r=>r.url().endsWith("/api/flow/evidence-trial"));
  await p.click("[data-act=evidenceTrial]");
  const r=await pending;assert.equal(r.status(),200);
  const body=await r.json();
  assert.equal(body.mode,"RESEARCH_ONLY");assert.equal(body.authorized_for_save,false);
  assert.ok(body.options.length>0);
  await p.locator("[data-act=trialDraft]").first().click();
  await p.locator("aside h3 + pre:visible").filter({hasText:"十二千瓦"}).first().waitFor();
  const download=p.waitForEvent("download");
  await p.locator("[data-act=exportTrial]").evaluate(e=>e.click());
  const file=await download;
  const archive=JSON.parse(fs.readFileSync(await file.path(),"utf8"));
  assert.equal(archive.retained,body.retained);
  const stale=await p.evaluate(async()=>{const x=await fetch("/api/flow/evidence-trial",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({space:"研究草稿",name:"联调库存",revision:2,queries:["功率？"]})});return x.status});
  assert.equal(stale,409);
  const results={mode:body.mode,stale,exported:true,operations:body.options.map(x=>x.operation),retained:body.retained.includes("十二千瓦")};
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out,JSON.stringify({ui:true,authored:true,results,errors},null,2));
 } catch(e){console.error(e.message);throw e;}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


def test_evidence_browser(db, tmp_path, monkeypatch):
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
        path = Path(os.environ["GEO_BROWSER_EVIDENCE"]) / "browser-rd3.json"
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(path)],
            check=True,
            timeout=100,
        )
        assert json.loads(path.read_text(encoding="utf8"))["results"]["retained"]
