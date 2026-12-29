"""Chromium against a disposable real database. Private case data stays local."""

import json
import os
import subprocess
from pathlib import Path

from geo.studio import models8
from geo.studio.store import Store
from tests.integration.studio_draft30_browser import isolated_studio
from tests.integration.studio_engine_browser import SCRIPT as BASE
from tests.integration.studio_v4_browser import samples

SCRIPT = (
    BASE.split("const article=")[0]
    + r"""
const input=JSON.parse(fs.readFileSync(path.join(out,"input.json"),"utf8"));
const results=[];
const v=(k,status=200)=>post(k,"flow/engine-v4",status);
const deep=async()=>{await p.locator('nav [data-act=go][data-k="2"]').click();await act("deepOpen");await p.locator("#deepResult h2").first().waitFor()};
const view=async n=>{await p.locator("[data-act=v4View]").nth(n).click();await p.locator("#v4Pair h3").first().waitFor()};
try {
  await p.goto(origin+"/");await p.waitForSelector("#project");
  await p.locator('nav [data-act=go][data-k="0"]').click();
  await act("project");await p.fill("#name","专项修复验收");await post("submit","projects");
  await p.waitForFunction(()=>document.querySelector("footer").innerText.includes("专项修复验收"));
  for (const [i,[sector,kind,article,qs]] of input.entries()){
    if(i)await p.locator('nav [data-act=go][data-k="0"]').click();
    await act("new");await p.fill("#name","复验原稿"+(i+1));await act("submit");await p.locator("#editor").waitFor();
    await p.locator("#file").setInputFiles({name:"文章"+(i+1)+".md",mimeType:"text/markdown",buffer:Buffer.from(article)});
    await p.waitForFunction(t=>document.querySelector("#editor")?.value===t,article);
    await act("editQueries");await p.fill("#targets",qs.join("\n"));await act("submit");
    await p.getByRole("button",{name:qs[1],exact:true}).first().waitFor();
    await post("save","save");await p.waitForFunction(()=>document.querySelector("footer").innerText.includes("已保存 v1"));
    await deep();await p.check("#eGrant");const plan=await post("ePlan");
    const base={task:plan.task,name:plan.name,revision:plan.revision,space:"专项修复验收"};
    const call=async(other,status=200)=>{
      const r=await p.request.post(origin+"/api/flow/engine-v4",{data:{...base,...other}});
      assert.equal(r.status(),status,JSON.stringify(other));return r.json()
    };
    const z=await v("v4Run");
    assert.equal(z.body.original,article);
    assert.equal(z.body.selector_version,"V4-FIX001.1");
    assert.ok(z.body.candidates.every(r=>r.level<4&&!r.authorized_for_save));
    await p.waitForSelector("[data-act=v4View]");
    const risky=z.body.candidates.findIndex(r=>r.restricted);
    const permitted=z.body.candidates.findIndex(r=>r.draft);
    const result={sector,kind,candidates:z.body.candidates.length,eligible:z.body.candidates.filter(r=>r.draft).length,selected:z.body.selected_id};
    if(i===0){
      await shot("01-candidates");
      const duplicate=await Promise.all([call({action:"run"}),call({action:"run"})]);
      assert.ok(duplicate.every(a=>a.run===z.run));
    }
    if(risky>=0){
      await view(risky);
      assert.equal(await p.locator("#v4Pair").getByRole("heading",{name:"完整候选"}).count(),0);
      assert.equal(await p.locator("[data-act=v4Draft]").count(),0);
      await call({action:"draft",run:z.run,index:risky,base:0},403);
      if(z.body.candidates[risky].level===2)await call({action:"inspect",run:z.run,index:risky,code:"未授权"},403);
      if(i===0)await shot("02-isolation");
    }
    if(permitted>=0){
      await view(permitted);const x=z.body.candidates[permitted];
      assert.equal(await p.locator("#v4Pair pre").nth(1).textContent(),x.text);
      assert.equal((await v("v4Sim")).measures.length,qs.length*4);
      const saved=await v("v4Draft");
      assert.equal(saved.body.text,x.text);
      assert.notEqual(saved.body.status,"APPROVED");
      result.draft=true;
      if(i<3){
        const second=await browser.newPage();
        try{
          const stale=await second.request.post(origin+"/api/flow/engine-v4",{data:{...base,action:"draft",run:z.run,index:permitted,base:0}});
          assert.equal(stale.status(),409);
        }finally{await second.close()}
        await p.fill("#eReviewReason","审核演练");await p.check("#eConfirm");
        await post("eApprove","flow/engine",403);
      }
      if(i===0)await shot("03-draft");
      if(process.env.GEO_FIX_INFER==="1"&&!results.some(r=>r.machine)){
        const review=await v("v4Judge");
        assert.equal(review.evaluation.machine_only,true);
        assert.ok(review.evaluation.fix_review && !review.evaluation.fix_review.approval);
        assert.equal(review.evaluation.origins.AC.device_requested,"CPU");
        result.machine=review.evaluation.fix_review.status;
        await shot("04-review");
      }
    }
    await view(0);await p.locator("#v4Feedback summary").click();await p.fill("#v4Memo","本机复验 "+i);
    assert.equal((await v("v4Note")).training,false);
    assert.ok((await v("v4Note")).duplicate);
    const down=p.waitForEvent("download");
    const exp=await v("v4Export");
    assert.ok(!exp.body.original&&exp.body.candidates.every(x=>!("text" in x)));
    await (await down).saveAs(path.join(out,"compare-"+i+".json"));
    if(i===0){
      await p.reload();await p.waitForSelector("#project");await deep();await post("eOpen");
      const hist=await v("v4History");assert.ok(hist.runs.length);
      const historical=await call({action:"read",run:z.run});assert.equal(historical.body.original,article);
      await call({action:"history",space:"另一租户"},403);
      await post("eRevoke");await call({action:"history"},403);
    }
    if(i===1){
      await post("eTicket");await post("eRun");
      const layout=await post("eSave");assert.equal(layout.state,"SAVED_LAYOUT");
      const download=p.waitForEvent("download");await post("eDownload");
      await (await download).saveAs(path.join(out,"layout.docx"));
      await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);
      result.restored=true;
      await call({action:"history"},403);
    }
    if(i===2){
      await p.fill("#eProtect","1");await post("ePlan");
      const frozen=await v("v4Run");
      assert.equal(frozen.body.selected_id,"noop");
      assert.ok(frozen.body.candidates.every(r=>!r.draft));
      result.frozen=true;
    }
    results.push(result);
  }
  assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);
  save("proof",{events,results,errors,routes});
} catch(e) {
  save("failed",{events,results,errors,routes});await shot("failed");throw e
} finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def test_fix001_browser(db, tmp_path, monkeypatch):
    out = Path(os.environ["GEO_ENGINE_OUTPUT"])
    out.mkdir(parents=True, exist_ok=True)
    data = list(samples())
    if os.environ.get("GEO_FIX_BROWSER_INPUT"):
        p = Path(os.environ["GEO_FIX_BROWSER_INPUT"])
        data += json.loads(p.read_text(encoding="utf8"))
    assert len({a[0] for a in data[:18]}) == 6
    (out / "input.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf8"
    )
    monkeypatch.setattr(models8, "_device", lambda **kw: "CPU")
    monkeypatch.delenv("GEO_STUDIO_REVIEW_CODE", raising=False)
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(out), "fix"],
            check=True,
            timeout=1200,
        )
        st = Store(db)
        assert len(st.read("专项修复验收", "v4_note")) == len(data)
        assert len(st.read("专项修复验收", "article")) == len(data)
        assert not st.read("专项修复验收", "engine_feedback")
