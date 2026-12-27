"""Opt-in isolated browser path for handoff, replay, layout approval and rollback."""

import os
import subprocess
from pathlib import Path

from geo.studio.store import Store
from tests.integration.studio_draft30_browser import isolated_studio

SCRIPT = r"""
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const [origin,out,mode]=process.argv.slice(1);
(async()=>{
const browser=await chromium.launch({headless:true,executablePath:process.env.GEO_CHROMIUM});
const p=await browser.newPage({viewport:{width:1460,height:1030},permissions:['clipboard-read','clipboard-write']});
const errors=[],routes=[],events=[];
p.setDefaultTimeout(18000);p.on('pageerror',e=>errors.push(e.message));p.on('dialog',d=>d.accept());
await p.route('**/*',r=>{if(new URL(r.request().url()).origin===origin)return r.continue();routes.push(r.request().url());return r.abort()});
const act=k=>p.locator('[data-act='+k+']').first().click();
const post=async(k,route='flow/engine',expected=200)=>{const waiting=p.waitForResponse(r=>new URL(r.url()).pathname==='/api/'+route,{timeout:490000});await act(k);const r=await waiting;const z=await r.json();events.push([k,r.status()]);assert.equal(r.status(),expected,k+' '+(z.detail||''));return z};
const save=(name,v)=>fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(v,null,2));
const shot=name=>p.screenshot({path:path.join(out,name+'.png')});
const article=(process.env.GEO_LONG_FIXTURE==="1"?"维修站每周核对服务记录。值班室保存工单，住户可以在办理改期前核对预约内容。服务清单区分维修和预约。".repeat(5)+"\n\n":"")+"维修站接收上门维修预约。上门维修的预约取消入口位于订单详情页，师傅出发后该入口会关闭。改期成功后，新的上门时间以确认短信为准。";
const qs=["上门维修的预约取消入口在哪里？","改期后怎样确认新的上门时间？"];
try{
 await p.goto(origin+'/');await p.waitForSelector('#project');
 await p.locator('nav [data-act=go][data-k="0"]').click();await act('project');await p.fill('#name','隔离闭环');await post('submit','projects');
 await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('隔离闭环'));
 await act('new');await p.fill('#name','预约变更');await act('submit');await p.fill('#editor',article);
 await act('editQueries');await p.fill('#targets',qs.join('\n'));await act('submit');await p.getByRole('button',{name:qs[1],exact:true}).waitFor();
 await post('save','save');await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('已保存 v1'));
 const deep=async()=>{await p.locator('nav [data-act=go][data-k="2"]').click();await act('deepOpen');await p.locator('#deepResult h2').first().waitFor()};
 await deep();await p.check('#eGrant');const plan=await post('ePlan');assert.ok(plan.external);save('plan',plan);
 const ticket=await post('eTicket');save('handoff',ticket);await shot('plan');
 if(mode==='local'){
  const r=await post('eLocal','flow/engine',Number(process.env.GEO_LOCAL_EXPECT||200));save('local',r);
  assert.ok(r.options&&r.options.every(x=>!x.authorized_for_save));await shot('local');
 }else{
  await post('eCopy');await p.waitForFunction(()=>document.querySelector('#eNote').innerText.includes('已复制'));assert.equal((await p.evaluate(()=>navigator.clipboard.readText())).replaceAll('\r\n','\n'),ticket.instruction);
  const file=p.waitForEvent('download');await post('eFile');await (await file).saveAs(path.join(out,'export.json'));
  await p.fill('#eRaw','[{"status":"PASS"}]');await post('ePaste','flow/engine',422);assert.ok((await p.inputValue('#eRaw')).includes('PASS'));
  const text=ticket.example.map(x=>({...x,text:x.text.replace('位于','设在')}));
  await p.setInputFiles('#eInput',{name:'fixture.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(text))});
  await p.waitForFunction(()=>document.querySelector('#eRaw').value.includes('设在'));
  const r=await post('ePaste');save('fixture-result',r);assert.ok(!r.options[0].authorized_for_save);
  await p.locator('#eDiff').waitFor();await shot('paste');
  await p.fill('#eComment','工程演练，核对地点和出发时间');const trial=await post('eLog','flow/engine-feedback');assert.equal(trial.training,false);assert.equal((await post('eLog','flow/engine-feedback')).duplicate,true);
  const result=await post('eRun');save('deterministic',result);if(process.env.GEO_LONG_FIXTURE==='1')assert.equal(result.shadow.state,'SHADOW');
  await p.locator('[data-act=eReview]').first().waitFor();await post('eReview');
  await p.reload();await p.waitForSelector('#project');await deep();const opened=await post('eOpen');assert.equal(opened.history.length,2);
  const slots=p.locator('.eSlot');if(await slots.count()>1)await slots.last().uncheck();
  await post('eTicket');if(ticket.slots.length>1)await post('eRun');else throw Error("need multi-slot example");
  const saved=await post('eSave');assert.equal(saved.state,'SAVED_LAYOUT');
  const final=p.waitForEvent('download');await post('eFinal');await (await final).saveAs(path.join(out,'confirmed.json'));
  await post('eRestore');await p.locator('#editor').waitFor();assert.equal(await p.inputValue('#editor'),article);
 }
 assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save('proof',{mode,events,errors,routes,external_calls:0});
}catch(e){await shot('failure');console.error(e.message,errors,events);throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""


def test_engine_browser(db, tmp_path, monkeypatch):
    mode = os.environ.get("GEO_ENGINE_MODE", "manual")
    target = Path(os.environ["GEO_ENGINE_OUTPUT"]) / mode
    target.mkdir(parents=True, exist_ok=True)
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(target), mode],
            check=True,
            timeout=620,
        )
        store = Store(db)
        hist = store.read("隔离闭环", "article", "预约变更", history=True)
        assert len(hist) == (3 if mode == "manual" else 1)
        assert hist[0]["body"]["text"] == hist[-1]["body"]["text"]
