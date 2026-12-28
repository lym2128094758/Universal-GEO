"""Opt-in browser acceptance on synthetic documents and a disposable PostgreSQL DB."""

import json
import os
import subprocess
from pathlib import Path

from geo.studio import models8
from geo.studio.store import Store
from scripts.engine_v2_cases import SECTORS
from scripts.engine_v3_cases import examples
from tests.integration.studio_draft30_browser import isolated_studio
from tests.integration.studio_engine_browser import SCRIPT as BASE


def samples():
    yield from list(examples())[:12]
    for domain, n, *_ in SECTORS:
        yield (
            domain,
            "条件核对",
            f"{n}是独立登记机构。核验记录由档案室保存。{n}在标准模式下的演示时长为20分钟。青枝服务台位于北馆二楼。北馆开放日期由管理处发布。",
            [
                "青枝服务台在哪里？",
                f"{n}在标准模式下的演示时长是多少？",
                f"什么是{n}？",
            ],
        )


SCRIPT = (
    BASE.split("const article=")[0].replace(
        "headless:true", "headless:true,args:['--disable-gpu']"
    )
    + r"""
const data=JSON.parse(fs.readFileSync(path.join(out,"input.json"),"utf8"));
const report=[];
const v=(action,expected=200)=>post(action,"flow/engine-v4",expected);
const deep=async()=>{await p.locator('nav [data-act=go][data-k="2"]').click();await act('deepOpen');await p.locator('#deepResult h2').first().waitFor()};
const view=async i=>{await p.locator('[data-act=v4View]').nth(i).click();await p.locator("#v4Pair h3").first().waitFor()};
p.on("response",r=>{const u=new URL(r.url());if(u.pathname.startsWith("/api/"))fs.appendFileSync(path.join(out,"requests.jsonl"),JSON.stringify([u.pathname,r.status(),r.request().method()])+"\n")});
try{
await p.goto(origin+'/');await p.waitForSelector('#project');
await p.locator('nav [data-act=go][data-k="0"]').click();await act('project');await p.fill('#name','四代验收');await post('submit','projects');
await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('四代验收'));
for(const [j,[sector,kind,article,qs]]of data.entries()){
 if(j)await p.locator('nav [data-act=go][data-k="0"]').click();
 await act('new');await p.fill('#name','验收原稿'+(j+1));await act('submit');await p.locator("#editor").waitFor();
 await p.locator("#file").setInputFiles({name:'行业样本'+(j+1)+'.md',mimeType:"text/markdown",buffer:Buffer.from(article)});
 await p.waitForFunction(t=>document.querySelector("#editor")?.value===t,article);
 await act('editQueries');await p.fill('#targets',qs.join('\n'));await act('submit');await p.getByRole('button',{name:qs[1],exact:true}).first().waitFor();
 await post('save','save');await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('已保存 v1'));
 await deep();await p.check('#eGrant');const plan=await post('ePlan');
 const original=await v('v4Run');let result=original.body;
 assert.equal(result.original,article);assert.ok(result.diagnosis.length===qs.length);assert.ok(result.candidates.length>1);assert.equal(result.selector_version,"V4-S2");
 assert.ok(result.candidates.filter(x=>x.operation==="seam").every(x=>!x.external&&x.ranges.length===0));
 assert.ok(result.candidates.every(x=>!x.authorized_for_save&&!("prompt" in x)&&x.scores.length===qs.length));
 await p.waitForSelector('[data-act=v4View]');
 const idx=result.candidates.findIndex(x=>x.external&&x.text!==article);assert.ok(idx>0);
 await view(idx);
 assert.equal(await p.locator("#v4Pair pre").nth(0).textContent(),article);
 assert.equal(await p.locator("#v4Pair pre").nth(1).textContent(),result.candidates[idx].text);
 const probe=await v("v4Sim");assert.equal(probe.measures.length,qs.length*4);
 await p.locator("#v4Feedback summary").click();await p.fill("#v4Memo","合成演练，核对定位 "+j);const record=await v("v4Note");assert.equal(record.training,false);
 if(!j){
   assert.equal((await v("v4Note")).duplicate,true);
   await shot("01-simulation");
   await p.locator("#v4Panel h2").evaluate(el=>el.scrollIntoView({block:"start"}));await shot("01-candidates");
   await p.locator("#v4Pair h3").first().evaluate(el=>el.scrollIntoView({block:"start"}));await shot("01-side-by-side");
   const ticket=await v("v4Copy");await p.waitForSelector("#v4Raw");
   assert.equal((await p.evaluate(()=>navigator.clipboard.readText())).replaceAll('\r\n','\n'),ticket.instruction);
   await p.fill("#v4Raw",'[{"slot":false,"text":"异常"}]');await v("v4Paste",422);
   await p.fill("#v4Raw",JSON.stringify(ticket.example));const pasted=await v("v4Paste");assert.equal(pasted.body.original,article);
   await view(idx);await p.locator("#v4Transfer summary").click();await p.fill("#v4Raw",article+"另加费用900元。");
   const full=await v("v4Full");const rewrite=full.body.candidates.find(x=>x.id==="rewrite");
   assert.ok(!rewrite.eligible&&!rewrite.authorized_for_save);assert.notEqual(full.body.selected_id,"rewrite");
   await view(full.body.candidates.length-1);assert.equal(await p.locator("[data-act=v4Draft]").count(),0);await p.locator("#v4Pair h3").first().evaluate(el=>el.scrollIntoView({block:"start"}));await shot("02-risk");
   await p.reload();await p.waitForSelector("#project");await deep();await post("eOpen");
 }
 const previous=await v("v4History");assert.equal(previous.feedback.length,1);assert.equal(previous.simulations.length,1);
 await Promise.all([p.waitForResponse(r=>new URL(r.url()).pathname==="/api/flow/engine-v4"&&r.request().postDataJSON().action==="read"),p.locator("[data-act=v4Read]").last().click()]);await p.waitForFunction(()=>document.querySelector("#v4Panel h2")?.textContent.includes("第 1 次比较"));
 const file=p.waitForEvent("download");const exported=await v("v4Export");assert.equal(exported.body.original,article);
 const dest=path.join(out,'case-'+j+'.json');await (await file).saveAs(dest);
 assert.deepEqual(JSON.parse(fs.readFileSync(dest,'utf8')),exported);
 const approved=result.candidates.findIndex(x=>x.id==="conditional_qa"&&x.eligible);
 if(approved>=0){
   await view(approved);const draft=await v("v4Draft");assert.notEqual(draft.body.status,"APPROVED");assert.equal(draft.body.text,result.candidates[approved].text);
   const read=await post("eLoad");assert.equal(read.body.digest,draft.body.digest);
   if(j===12){
    await p.fill("#eReviewReason","无凭据时禁止授权");await p.check("#eConfirm");await post("eApprove","flow/engine",403);
    await shot("03-review-required");
   }
 }
 if(j===1){
  await post("eTicket");await post("eRun");
  const layout=await post("eSave");assert.equal(layout.state,"SAVED_LAYOUT");
  const download=p.waitForEvent("download");await post("eDownload");await (await download).saveAs(path.join(out,"layout.docx"));
  await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);
 }
 if(j===17&&process.env.GEO_V4_INFER==="1"){
   await view(result.candidates.findIndex(x=>x.id===result.selected_id));const review=await v("v4Judge");
   assert.equal(review.shadow_event.training,false);assert.equal(review.shadow_event.automatic_promotion,false);save("review",review);assert.equal(review.evaluation.machine_only,true);
   assert.deepEqual(review.evaluation.errors,{});assert.equal(review.evaluation.origins.AC.device_requested,"CPU");
   assert.ok(Object.values(review.evaluation.roles).every(r=>r.status!=="NOT_RUN"));await p.locator("#v4Review h3").scrollIntoViewIfNeeded();await shot("04-machine");
   const localWait=p.waitForResponse(r=>new URL(r.url()).pathname==="/api/flow/engine"&&r.request().postDataJSON().action==="local",{timeout:470000});
   await act("v4Local");const local=await localWait;assert.equal(local.status(),200);const r=await local.json();save("local",r);assert.ok(r.options.length>0&&r.options.every(x=>!x.authorized_for_save));
   const stale={action:"history",task:plan.task,name:plan.name,space:"四代验收",revision:plan.revision};
   await post("eRevoke");assert.equal((await p.request.post(origin+"/api/flow/engine-v4",{data:stale})).status(),403);
 }
 report.push({sector,kind,length:article.length,queries:qs.length,seam:result.candidates.filter(x=>x.operation==="seam").length,candidates:result.candidates.length,eligible:result.candidates.filter(x=>x.eligible&&x.text!==article).length,selected:result.selected_id,measures:probe.measures.length,draft:approved>=0,history:previous.runs.length});save('cases',report);console.log('OK',j,sector);
}
assert.equal(report.length,18);assert.equal(new Set(report.map(x=>x.sector)).size,6);assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save("proof",{events,errors,routes,report});
}catch(e){await shot("failure");save("failure",{events,errors,report,message:e.message});throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def test_v4_browser(db, tmp_path, monkeypatch):
    dest = Path(os.environ["GEO_ENGINE_OUTPUT"]) / "v4"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "input.json").write_text(
        json.dumps(list(samples()), ensure_ascii=False), encoding="utf8"
    )
    monkeypatch.setattr(models8, "_device", lambda **kw: "CPU")
    monkeypatch.delenv("GEO_STUDIO_REVIEW_CODE", raising=False)
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(dest), "v4"],
            check=True,
            timeout=1200,
        )
        st = Store(db)
        assert len(st.read("四代验收", "v4_trial")) == 18
        assert len(st.read("四代验收", "v4_note")) == 18
        assert len(st.read("四代验收", "v4_probe")) == 18
        assert len(st.read("四代验收", "article")) == 18
        assert len(st.read("四代验收", "article", history=True)) == 20
        assert not st.read("四代验收", "engine_feedback")
        if os.getenv("GEO_V4_INFER") == "1":
            assert len(st.read("四代验收", "v4_judge")) == 1
