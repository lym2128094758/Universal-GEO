"""Explicit real-browser local-model acceptance, isolated PostgreSQL only."""

import json
import os
import subprocess
from pathlib import Path

from geo.studio.store import Store
from tests.integration.studio_draft30_browser import isolated_studio

SCRIPT = r"""
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const [origin,out,input]=process.argv.slice(1);
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.GEO_CHROMIUM});
 const p=await browser.newPage({viewport:{width:1440,height:1024}});
 p.setDefaultTimeout(16000);let index=0;
 try{
 const errors=[];p.on('pageerror',e=>errors.push(e.message));p.on('dialog',d=>d.accept());p.on('response',r=>{if(r.status()>=400)console.log(r.status(),r.url())});
 await p.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
 const click=k=>p.locator('[data-act='+k+']').first().click();
 const post=async (k,route)=>{let done=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+route,{timeout:440000});await click(k);let r=await done;assert.equal(r.status(),200,(await r.text()).slice(0,250));return r.json()};
 const rows=JSON.parse(fs.readFileSync(input,'utf8'));
 for(const [i,x] of rows.entries()){
    index=i+1;const project='本机验收'+index,folder=path.join(out,String(index).padStart(2,'0'));fs.mkdirSync(folder,{recursive:true});
    if(process.env.GEO_MVP_RESUME==='1'&&fs.existsSync(path.join(folder,'done.json')))continue;
    await p.goto(origin+'/');await p.waitForSelector('#project');
    await p.locator('nav [data-act=go][data-k="0"]').click();await click('project');await p.fill('#name',project);await post('submit','projects');
    await p.waitForFunction(t=>document.querySelector('footer').innerText.includes(t),project);
    await click('new');await p.fill('#name',x.title);await click('submit');await p.fill('#editor',x.text);
    await click('editQueries');await p.fill('#targets',x.queries.join('\n'));await click('submit');
    await p.getByRole('button',{name:x.queries[1],exact:true}).waitFor();
    await post('save','save');await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('已保存 v1'));
    await p.locator('nav [data-act=go][data-k="2"]').click();await click('deepOpen');await p.locator('#deepResult h2').first().waitFor();
    await p.selectOption('#mMode',{label:x.mode});await p.fill('#dq',x.queries.join('\n'));
    const shot=async name=>p.screenshot({path:path.join(folder,name+'.png')});
    await shot('input');const r=await post('mRun','flow/mvp');
    await p.locator('#mDone').waitFor();assert.equal(r.retained,x.text);assert.deepEqual(r.queries,x.queries);
    fs.writeFileSync(path.join(folder,'run.json'),JSON.stringify(r));
    await p.locator('#mDone').scrollIntoViewIfNeeded();await shot('result');
    const count=await p.locator('[data-act=mView]').count();
    for(let j=0;j<count;j++){await p.locator('[data-act=mView]').nth(j).click();await p.locator('#mDiff h3').first().waitFor()}
    const act=async(k,a)=>{const z=await post(k,'flow/mvp-decision');assert.equal(z.action,a);await p.waitForFunction(a=>document.querySelector('#mDecision').innerText.includes(a),a);return z};
    const review=await p.locator('[data-act=mSubmit]').count(),accept=await p.locator('[data-act=mAccept]').count();
    if(accept&&i<2){await act('mAccept','accept');await shot('accepted');await act('mRestore','restore')}
    else{if(review)await act('mSubmit','review');await act('mRetain','retain')}
    const pre=await post('mCheck','flow/mvp-record');assert.ok(pre.visible_length);
    await p.locator('#mOutput h3').first().waitFor();await shot('precheck');
    const wait=p.waitForEvent('download');await click('mExport');const file=await wait;await file.saveAs(path.join(folder,'report.json'));
    const report=JSON.parse(fs.readFileSync(path.join(folder,'report.json'),'utf8'));
    assert.equal(report.report.run,r.run);assert.equal(report.checks.length,1);assert.ok(report.decisions.length);assert.deepEqual(errors,[]);
    await click('mReload');await p.waitForSelector('#editor');assert.equal(await p.inputValue('#editor'),x.text);
    const proof={index,project,mode:x.mode,status:r.status,model:!!r.plan_response,answers:r.answer_calls,decisions:report.decisions.map(x=>x.action),errors};
    fs.writeFileSync(path.join(folder,'done.json'),JSON.stringify(proof));console.log(JSON.stringify(proof));
 }
 }catch(e){console.error(index,e.message,(await p.locator('footer').innerText()).slice(0,220));await p.screenshot({path:path.join(out,'error.png')});throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""


def test_mvp_browser(db, tmp_path, monkeypatch):
    path = Path(os.environ["GEO_MVP_CASES"])
    target = Path(os.environ["GEO_MVP_OUTPUT"])
    target.mkdir(parents=True, exist_ok=True)
    rows = json.loads(path.read_text(encoding="utf8"))
    assert len(rows) == 10
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "-e",
                SCRIPT,
                origin,
                str(target),
                str(path),
            ],
            timeout=4800,
            check=True,
        )
        st = Store(db)
        for i, r in enumerate(rows, 1):
            folder = target / f"{i:02}"
            proof = json.loads((folder / "done.json").read_text(encoding="utf8"))
            assert not proof["errors"]
            history = st.read(proof["project"], "article", r["title"], history=True)
            if not history and os.getenv("GEO_MVP_RESUME") == "1":
                assert (folder / "report.json").is_file()
                continue
            assert history[0]["body"]["text"] == r["text"]
            assert len(history) == (3 if "accept" in proof["decisions"] else 1)
