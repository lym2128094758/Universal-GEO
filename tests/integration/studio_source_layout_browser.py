"""Invoke this file with the official isolated Chromium acceptance environment."""

import json
import os
import subprocess
from pathlib import Path

from geo.studio.store import Store
from tests.integration.studio_draft30_browser import isolated_studio

SCRIPT = r"""
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const [origin, articleJson, output] = process.argv.slice(1);
const article = JSON.parse(articleJson);
async function run(){
 const browser = await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 try{
   const page = await browser.newPage();
   const errors=[];
   page.on("pageerror", e=>errors.push(e.message));
   await page.route("**/*", route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
   assert.equal((await page.goto(origin + "/")).status(),200);
   const check=await page.evaluate(async row=>{
     const send=revision=>fetch("/api/flow/source-layout",{
       method:"POST",headers:{"Content-Type":"application/json"},
       body:JSON.stringify({space:row.space,name:row.name,revision,queries:row.queries})
     });
     const version=await send(1);
     const stale=await send(9);
     return {status:version.status,body:await version.json(),stale:stale.status};
   },article);
   assert.equal(check.status,200);
   assert.equal(check.stale,409);
   assert.equal(check.body.layout.source_sha256,createHash("sha256").update(article.text).digest("hex"));
   const points=[...article.text];
   const bytes=Buffer.from(article.text);
   const {layout}=check.body;
   for(const row of [...layout.blocks.filter(b=>b.bytes),...layout.sentences]){
     assert.equal(points.slice(...row.codepoints).join(""),bytes.subarray(...row.bytes).toString());
   }
   assert.ok(layout.sentences.length>=3);
   assert.equal(check.body.query_interpretations.length,article.queries.length);
   assert.equal(check.body.evidence_matches.length,article.queries.length);
   assert.deepEqual(errors,[]);
   fs.writeFileSync(output,JSON.stringify({
     browser_navigation:true,layout_block_count:layout.blocks.length,
     independently_recovered_sentences:layout.sentences.length,
     queries:article.queries.length,stale_submit_rejected:check.stale===409,
     exact_byte_reconstruction:true,no_browser_js_errors:true,formal_writes:0,
     fixture_data:"AUTHORED"
   },null,2),{encoding:"utf8"});
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
"""


def test_source_layout_route_in_real_browser(db, tmp_path, monkeypatch):
    article = {
        "space": "研究草稿",
        "name": "原件坐标中文演练",
        "text": "# 离线预约 🧪\r\n\r\n借阅台位于图书馆西楼。仅在白天办理。\r\n\r\n## 现场咨询\r\n\r\n请提供预约编号。",
        "format": "markdown",
        "frozen": [],
        "queries": ["借阅台在哪里？", "什么时候办理？"],
    }
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        store.save(article["space"], "article", article["name"], article)
        evidence = (
            Path(os.environ["GEO_BROWSER_EVIDENCE"]) / "source-layout-browser.json"
        )
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "-e",
                SCRIPT,
                origin,
                json.dumps(article, ensure_ascii=False),
                str(evidence),
            ],
            check=True,
            timeout=75,
        )
        version_history = store.read(
            article["space"], "article", article["name"], history=True
        )
        assert len(version_history) == 1
        assert version_history[0]["body"]["text"] == article["text"]
