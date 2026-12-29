"""BT-14 workbench acceptance with complete historical articles and authored controls."""

import json
import os
import secrets
import subprocess
from collections import Counter
from pathlib import Path

from geo.studio import models8
from geo.studio.store import Store
from tests.integration.studio_draft30_browser import isolated_studio
from tests.integration.studio_engine_browser import SCRIPT as BASE
from tests.integration.studio_v4_browser import samples

CONTROL = (
    "松江学院是一所铁路工程学校。青枫公园位于中山北路。古城公园位于东海路。"
    "\n\n城西档案室保管地方文献。北苑阅览亭位于站前路。澄湖文化馆每周核对借阅记录。"
    "\n\n申请借阅可先选择资料分类。资料索引分为交通、地理和教育三个栏目。"
    "目录所列开放时间由登记处发布。"
)
CONTROL_Q = ["松江学院开设什么专业？", "青枫公园在哪里？"]
PAID_CONTROL = (
    "青云套餐价格为100元。红枫套餐价格为350元。城西档案室保管地方文献。"
    "北苑阅览亭位于站前路。"
)
PAID_QUESTIONS = ["青云套餐价格是多少元？", "红枫套餐价格是多少元？"]

SCRIPT = (
    BASE.split("const article=")[0]
    + r"""
const input=JSON.parse(fs.readFileSync(path.join(out,"input.json"),"utf8"));
const results=[];
const v=(k,status=200)=>post(k,"flow/engine-bt2",status);
const deep=async()=>{
  await p.locator('nav [data-act=go][data-k="2"]').click();
  await act("deepOpen");await p.locator("#deepResult h2").first().waitFor();
};
const view=async n=>{
  const target=p.locator("[data-act=v4View]").nth(n);
  const pages=p.locator("#v4Panel > .table9").last();
  if(!(await target.isVisible())){
    const active=Number((await pages.locator("span").innerText()).split("/")[0]);
    const desired=Math.floor(n/20)+1;
    for(let j=0;j<Math.abs(desired-active);j++)
      await pages.getByRole("button",{name:desired>active?"下一页":"上一页"}).click();
  }
  await target.click();
  await p.locator("#v4Pair h3").first().waitFor();
};
const checkCitation=(text,c)=>{
  assert.ok(c.slice && c.span.length===2);
  assert.equal([...text].slice(...c.span).join(""),c.quote);
};
try{
  await p.goto(origin+"/");await p.waitForSelector("#project");
  await p.locator('nav [data-act=go][data-k="0"]').click();
  await act("project");await p.fill("#name","事实组件验收");await post("submit","projects");
  await p.waitForFunction(()=>document.querySelector("footer").innerText.includes("事实组件验收"));
  for(const [i,[topic,kind,article,qs]] of input.entries()){
    if(i)await p.locator('nav [data-act=go][data-k="0"]').click();
    await act("new");await p.fill("#name","全文验收"+(i+1));await act("submit");await p.locator("#editor").waitFor();
    await p.locator("#file").setInputFiles({name:"原文"+(i+1)+".md",mimeType:"text/markdown",buffer:Buffer.from(article)});
    await p.waitForFunction(t=>document.querySelector("#editor")?.value===t,article);
    await act("editQueries");await p.fill("#targets",qs.join("\n"));await act("submit");
    await p.getByRole("button",{name:qs[1],exact:true}).first().waitFor();
    await post("save","save");await p.waitForFunction(()=>document.querySelector("footer").innerText.includes("已保存 v1"));
    await deep();await p.check("#eGrant");const plan=await post("ePlan");
    const base={task:plan.task,name:plan.name,revision:plan.revision,space:"事实组件验收"};
    const send=async(payload,status=200)=>{
      const r=await p.request.post(origin+"/api/flow/engine-bt2",{data:{...base,...payload}});
      assert.equal(r.status(),status,JSON.stringify(payload));return r.json();
    };
    let z=await v("bt2Run");
    const first=z.run, body=z.body;
    assert.equal(body.selector_version,"V4-BT003.5");assert.ok(body.scope_review);await p.waitForSelector("#scopeWarning",{state:"attached"});
    assert.equal(body.original,article);
    assert.equal(body.semantic_bindings.length,qs.length);
    for(const fact of body.relations.facts)assert.equal([...article].slice(...fact.source_span).join(""),fact.text);
    if(i===0){await p.locator("#bt3Relations > summary").click();await shot("00-relations");}
    const pass=body.candidates.filter(x=>x.draft), risks=body.candidates.filter(x=>x.restricted);
    await p.locator("#v4Panel").getByRole("heading",{name:/事实驱动优化/}).waitFor();
    assert.equal(body.query_bindings.length,qs.length);
    for(const fact of body.facts.facts)assert.equal([...article].slice(...fact.source_span).join(""),fact.text);
    for(const x of risks){
      assert.ok(!("text" in x)&&!("diff" in x)&&!("search" in x));
      assert.equal(x.authorized_for_save,false);
    }
    assert.ok(body.candidates.every(x=>x.level<4&&x.authorized_for_save===false));
    const result={topic,kind,chars:[...article].length,facts:body.facts.facts.length,components:body.components.length,candidates:body.candidates.length,
      eligible:pass.length,risk:risks.length,selected:body.selected_id, changed:body.selected_id!=="noop",
      substantial:Boolean(body.candidates.find(x=>x.id===body.selected_id)?.identity?.substantive)};
    if(i===0){
      await p.locator("#bt2Facts > summary").click();await shot("01-facts");
      await p.locator("#bt2Bindings > summary").click();await shot("02-bindings");
      assert.ok(body.components.length>=2);
      const possible=body.components.findIndex(x=>x.mode==="summary");
      assert.ok(possible>=0);
      await p.locator("#bt2Components").scrollIntoViewIfNeeded();await shot("03-components");
      await send({action:"assemble",components:["C01-A-99999"]},403);
      await send({action:"assemble",components:[{id:body.components[0].id,text:"注入事实"}]},422);
      await send({action:"assemble",components:[body.components[0].id],qualification:3},422);
      await send({action:"assemble",components:[body.components[0].id,body.components[0].id]},422);
      const repeat=await Promise.all([send({action:"run"}),send({action:"run"})]);
      assert.ok(repeat.every(x=>x.run===first));
      const singleButton=p.locator('[data-act="bt2Single"]').nth(possible);
      const waiting=p.waitForResponse(r=>new URL(r.url()).pathname==="/api/flow/engine-bt2");
      await singleButton.click();const done=await waiting;assert.equal(done.status(),200);
      const single=await done.json();
      assert.ok(single.body.candidates.some(x=>x.id===body.components[possible].id));
      result.single=true;
      await p.locator("#v4Panel").getByRole("heading",{name:"事实驱动优化 · 第 "+single.run+" 次比较"}).waitFor();
      result.combine=false;
      const choices=body.components.map((x,j)=>({x,j})).filter(({x})=>x.id.includes("-V")&&["qa","derived"].includes(x.mode));
      const distinct=choices.find(y=>y.x.ranges[0][0]!==choices[0]?.x.ranges[0][0]);
      if(distinct){
        await p.locator(".bt2Pick").nth(choices[0].j).check();
        await p.locator(".bt2Pick").nth(distinct.j).check();
        const combined=await v("bt2Assemble");
        assert.ok(combined.body.candidates.some(x=>x.id.startsWith("combo-")));
        result.combine=true;
        await p.locator("#v4Panel").getByRole("heading",{name:"事实驱动优化 · 第 "+combined.run+" 次比较"}).waitFor();
      }
      z=await v("bt2Run");
      await p.locator("#v4Panel").getByRole("heading",{name:"事实驱动优化 · 第 "+z.run+" 次比较"}).waitFor();
    }
    if(i===1){
      await post("eTicket");await post("eRun");
      const layout=await post("eSave");assert.equal(layout.state,"SAVED_LAYOUT");
      const download=p.waitForEvent("download");await post("eDownload");
      await (await download).saveAs(path.join(out,"approved-layout.docx"));
      await post("eRestore");await p.locator("#editor").waitFor();
      assert.equal(await p.inputValue("#editor"),article);
      await send({action:"history"},403);
      result.restored=true;
      results.push(result);continue;
    }
    const auditIndex=z.body.candidates.findIndex(x=>x.restricted);
    if(auditIndex!==-1){
      await view(auditIndex);
      assert.equal(await p.locator("#v4Pair").getByRole("heading",{name:"完整候选"}).count(),0);
      await send({action:"draft",run:z.run,index:auditIndex,base:0},403);
      const edited=z.body.candidates[auditIndex];
      const proof=await send({action:"read",run:z.run});
      assert.ok(!("text" in proof.body.candidates[auditIndex]));
      if(edited.level===2)await send({action:"inspect",run:z.run,index:auditIndex,code:"无效"},403);
    }
    const selected=z.body.candidates.findIndex(x=>x.draft&&x.identity?.substantive);
    const allowed=selected>=0?selected:z.body.candidates.findIndex(x=>x.draft);
    if(allowed!==-1){
      const x=z.body.candidates[allowed];
      await view(allowed);
      assert.equal(await p.locator("#v4Pair pre").nth(1).textContent(),x.text);
      if(i===0)await shot("04-complete-candidate");
      const probe=await v("v4Sim");assert.equal(probe.measures.length,qs.length*4);
      for(const [name,rows] of Object.entries(probe.answers)){
        assert.equal(rows.length,qs.length);
        for(const row of rows)if(row.citation)checkCitation(name==="original"?article:x.text,row.citation);
      }
      result.quoted=probe.answers.candidate.filter(r=>r.citation).length;
      if(i===0){
        await p.locator("#v4Trial").scrollIntoViewIfNeeded();await shot("05-local-citation");
        if(process.env.GEO_BT2_INFER==="1"){
          const event=await v("v4Judge");
          assert.ok(event.evaluation.machine_only && !event.approved);
          assert.equal(event.evaluation.origins.AC.device_requested,"CPU");
          result.machine=event.evaluation.status;
          assert.ok(event.evaluation.fix_review && !event.evaluation.fix_review.approval);
        }
      }
      const draft=await v("v4Draft");
      assert.equal(draft.body.text,x.text);assert.notEqual(draft.body.status,"APPROVED");
      result.draftStatus=draft.body.status;result.draft=true;result.draftSubstantive=x.identity.substantive;
      if(i===2 || (kind==="历史自然全文"&&selected>=0&&draft.body.status==="PENDING"&&!results.some(y=>y.kind===kind&&y.approvalDrill))){
        assert.equal(draft.body.status,"PENDING");
        await p.fill("#eReviewReason","隔离自动审批流程演练，核对原文及证据位置");
        await p.check("#eConfirm");await p.fill("#eCode",process.env.GEO_STUDIO_REVIEW_CODE);
        const signed=await post("eApprove");assert.equal(signed.body.status,"APPROVED");
        await p.waitForSelector("[data-act=eDownload]");
        const download=p.waitForEvent("download");await post("eDownload");
        await (await download).saveAs(path.join(out,i===2?"reviewed-short-answer.docx":"natural-reviewed.docx"));
        await p.locator("#eActions").scrollIntoViewIfNeeded();await shot("06-approval");
        await post("eRestore");await p.locator("#editor").waitFor();
        assert.equal(await p.inputValue("#editor"),article);
        await send({action:"history"},403);
        result.approvalDrill=true;result.restored=true;
        results.push(result);continue;
      }
      if(i===0){
        const p2=await browser.newPage();
        try{
          const stale=await p2.request.post(origin+"/api/flow/engine-bt2",{data:{...base,action:"draft",run:z.run,index:allowed,base:0}});
          assert.equal(stale.status(),409);
        }finally{await p2.close();}
        await p.fill("#eReviewReason","工作台验收");await p.check("#eConfirm");await post("eApprove","flow/engine",403);
      }
    }
    await view(0);assert.equal(await p.locator("#v4Pair pre").first().textContent(),article);
    await p.locator("#v4Feedback summary").click();await p.fill("#v4Memo","隔离记录 "+i);
    assert.equal((await v("v4Note")).training,false);assert.ok((await v("v4Note")).duplicate);
    if([0,2,26].includes(i)){
      const download=p.waitForEvent("download");const exp=await v("v4Export");
      assert.ok(!exp.body.facts&&!exp.body.query_bindings&&!exp.body.original);
      assert.ok(exp.body.candidates.every(x=>!("text" in x)&&!("proof" in x)));
      await (await download).saveAs(path.join(out,"metadata-"+i+".json"));
    }
    if(i===0){
      await p.reload();await p.waitForSelector("#project");await deep();await post("eOpen");
      await v("bt2Run");
      const h=await v("v4History");assert.ok(h.runs.some(r=>r.run===first));
      const read=await send({action:"read",run:first});assert.equal(read.body.original,article);
      await send({action:"history",space:"另一个租户"},403);
      await post("eRevoke");await send({action:"read",run:first},403);result.restoredSession=true;
    }
    if(i===3){
      await p.fill("#eProtect","1");await post("ePlan");
      const frozen=await v("bt2Run");
      assert.equal(frozen.body.selected_id,"noop");
      assert.equal(frozen.body.components.length,0);
      assert.ok(frozen.body.candidates.every(x=>!x.draft));
      result.frozen=true;
    }
    results.push(result);
    fs.writeFileSync(path.join(out,"live.json"),JSON.stringify({events,results,errors,routes},null,2));
  }
  assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);
  save("proof",{events,results,errors,routes});
} catch(e){
  save("failed",{events,results,errors,routes});await shot("failed");throw e;
} finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def article_cases(path):
    docs = json.loads(path.read_text(encoding="utf8"))
    topics = Counter()
    natural = []
    for row in docs:
        topic = row["sector"]
        if topics[topic] == 5:
            continue
        topics[topic] += 1
        natural.append([topic, "历史自然全文", row["text"], row["questions"]])
        if len(natural) == 24:
            break
    assert len(natural) == 24
    assert all(len(body) > 190 for _, _, body, _ in natural)
    return [
        ["教育与地理", "独立演练稿", CONTROL, CONTROL_Q],
        list(samples())[1],
        ["价格说明", "项目审核演练", PAID_CONTROL, PAID_QUESTIONS],
        *natural,
    ]


def test_bt2_browser(db, tmp_path, monkeypatch):
    out = Path(os.environ["GEO_BT2_BROWSER_OUTPUT"])
    out.mkdir(parents=True, exist_ok=True)
    cases = article_cases(Path(os.environ["GEO_BT2_BROWSER_SOURCE"]))
    (out / "input.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf8"
    )
    monkeypatch.setattr(models8, "_device", lambda **kw: "CPU")
    monkeypatch.setenv("GEO_STUDIO_REVIEW_CODE", secrets.token_urlsafe(32))
    monkeypatch.setenv("GEO_STUDIO_REVIEW_SPACE", "事实组件验收")
    monkeypatch.setenv("GEO_STUDIO_REVIEWER", "isolated-bt2-drill")
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(out), "bt2"],
            check=True,
            timeout=1800,
        )
        st = Store(db)
        assert len(st.read("事实组件验收", "article")) == len(cases)
        assert len(st.read("事实组件验收", "bt2_note")) == len(cases) - 1 - sum(
            bool(r.get("approvalDrill"))
            for r in json.loads((out / "proof.json").read_text(encoding="utf8"))[
                "results"
            ]
        )
        assert not st.read("事实组件验收", "v4_trial")
        assert not st.read("事实组件验收", "engine_feedback")
