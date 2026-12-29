"""Opt-in supervised editing in a disposable PostgreSQL studio, opt-in local 8B only."""

import json
import os
import secrets
import subprocess
from pathlib import Path
from zipfile import ZipFile

from geo.studio.store import Store
from tests.integration.studio_bt2_browser import SCRIPT as BASE
from tests.integration.studio_bt2_browser import article_cases
from tests.integration.studio_draft30_browser import isolated_studio
from tests.integration.studio_v4_browser import samples

SCRIPT = (
    BASE.split('    let z=await v("bt2Run");')[0].replace(
        'await p.check("#eGrant");',
        'if(kind!=="历史自然全文")await p.check("#eGrant");',
    )
    + r"""
    const call=(act,status=200)=>post(act,"flow/supervised",status);
    const deny=async(extra,expected=403)=>{
      const r=await p.request.post(origin+"/api/flow/supervised",{data:{...base,mode:"faithful",selection:"auto",...extra}});
      assert.equal(r.status(),expected,extra.action);
    };
    const x={i,topic,kind,chars:[...article].length,original:article,qs};
    const z=await call("b5Run");
    assert.equal(z.original,article);assert.deepEqual(z.questions,qs);assert.equal(z.publish,false);
    if(kind==="历史自然全文"){assert.equal(z.web_slots.length,0)}
    x.stopped=z.stopped||"";x.proposals=z.candidates.length?z.candidates.length-1:0;
    x.reviewable=z.candidates.filter(c=>c.reviewable).length;
    x.blocked=z.candidates.filter(c=>c.state==="HARD_BLOCK").length;
    if(z.stopped){results.push(x);save("live",{events,results,errors,routes});continue}
    await p.waitForSelector("#b5Body");x.plan=z.human_plan;x.evidence=z.evidence;
    assert.deepEqual(z.evidence.map(r=>r.question),qs);
    if(i===0||i===9){await p.locator("#bt5").scrollIntoViewIfNeeded();await shot("plan-"+i)}
    if(i===0){
      await deny({action:"past_reviews",code:"wrong"});
      await deny({action:"local_generation",confirm:false});
      await deny({action:"save_review",raw:article,base:0,code:"invalid",approved:true},422);
      await deny({action:"optimize",space:"其他项目"});
      await deny({action:"web_instruction",slot:"invalid"});
      await deny({action:"optimize",revision:2});
      if(z.web_slots.length){
        const prompt=await call("b5Copy");
        await p.waitForFunction(x=>document.querySelector("#b5Prompt")?.value===x,prompt.instruction);
        const slot=z.web_slots[0].text;
        assert.ok(prompt.instruction.includes(slot));
        assert.ok(!prompt.instruction.includes(article));
        const read=await p.evaluate(()=>navigator.clipboard.readText());
        assert.equal(read.replaceAll("\r\n","\n"),prompt.instruction);
        for(const raw of [slot,"~~~".replaceAll("~","`")+"markdown\n"+slot+"\n"+"~~~".replaceAll("~","`"),JSON.stringify({text:slot})]){
          await p.fill("#b5Raw",raw);const result=await call("b5Paste");assert.equal(result.text,article);
        }
        await p.fill("#b5Raw",JSON.stringify({text:slot+"承诺收益增长999%。"}));
        const bad=await call("b5Paste");assert.equal(bad.state,"HARD_BLOCK");x.handoff="SIMULATED_3_FORMATS";
        await p.fill("#b5Raw",JSON.stringify({text:slot,approved:true}));await call("b5Paste",422);
      }
      await p.selectOption("#b5Mode",{index:1});await p.selectOption("#b5Select",{index:1});
      const deepPlan=await call("b5Run");assert.notEqual(deepPlan.human_plan,z.human_plan);
      await p.selectOption("#b5Mode",{index:2});await p.selectOption("#b5Select",{index:3});await call("b5Run");
      const untouched=await p.inputValue("#b5Body");const fallback=await call("b5Local");
      assert.equal(fallback.status,"unavailable");assert.equal(fallback.text,article);assert.equal(await p.inputValue("#b5Body"),untouched);
      x.fallback=true;x.modes=true;
      const revised=["青枫公园位于哪里？",qs[0]];
      await p.fill("#dq",revised.join("\n"));const newPlan=await post("ePlan");const after=await call("b5Run");assert.deepEqual(after.questions,revised);x.questionsChanged=true;
      await post("eRevoke");await deny({action:"optimize",task:newPlan.task});
    }else if(i===1){
      await post("eTicket");await post("eRun");const saved=await post("eSave");assert.equal(saved.state,"SAVED_LAYOUT");
      await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);x.layoutRestored=true;
    }else if(i===2){
      if(process.env.GEO_BT5_BROWSER_LOCAL==="1"){
        const model=await call("b5Local");save("local-response",model);
        assert.equal(model.status,"complete");assert.equal(model.approved,false);assert.equal(model.origin,"local");
        assert.ok(model.usage.length&&model.usage.every(r=>r.status==="complete"&&r.usage.completion_tokens>0));
        await p.waitForSelector("#b5Model summary");await p.locator("#b5Model summary").click();
        assert.equal(await p.locator("#b5Model pre").textContent(),model.text);
        assert.equal(await p.inputValue("#b5Body"),model.text);await shot("local-8b");
        await p.fill("#b5Body",model.text+"\n承诺收益增长999%。");const changed=await call("b5Check");
        assert.equal(changed.state,"HARD_BLOCK");assert.equal(changed.approved,false);
        await act("b5Undo");assert.equal(await p.inputValue("#b5Body"),article);
        assert.equal(await p.locator("#b5Model pre").textContent(),model.text);
        x.local={state:model.state,changed:model.text!==article,manualRisk:changed.state,originalRestored:true,rawRetained:true};
      }
      const edit=article.replace("。","。\n\n").replace("350元。","350元。\n\n");
      await p.fill("#b5Body",edit);const z1=await call("b5Check");
      assert.equal(z1.items.length,2);await p.waitForSelector("#b5Choice1");
      await p.selectOption("#b5Choice0",{index:1});await p.selectOption("#b5Choice1",{index:2});
      const merged=await call("b5Apply");assert.equal(merged.text,article.replace("。","。\n\n"));x.partial=merged.text;
      await p.locator("#b5Archive > summary").click();await p.fill("#b5Code",process.env.GEO_STUDIO_REVIEW_CODE);
      const saved=await call("b5Save");assert.equal(saved.base,1);x.saved=saved.base;
      await act("b5Undo");assert.equal(await p.inputValue("#b5Body"),article);
      await p.fill("#b5Code",process.env.GEO_STUDIO_REVIEW_CODE);
      const history=await call("b5History");assert.equal(history.versions[0].text,merged.text);
      await call("b5Read");assert.equal(await p.inputValue("#b5Body"),merged.text);x.reopened=true;
      const k=z.candidates.findIndex(c=>c.mechanism==="direct_answer");
      assert.ok(k>0);await p.locator("[data-act=b5Pick]").nth(k).click();
      await call("b5Submit");await p.locator("#eBody").waitFor();assert.equal(await p.inputValue("#eBody"),z.candidates[k].text);
      const draft=await post("eDraft");assert.equal(draft.body.status,"PENDING");
      await p.fill("#eReviewReason","隔离自动化工作流演练，不是人工审核结论");
      await p.check("#eConfirm");await p.fill("#eCode","wrong");await post("eApprove","flow/engine",403);
      await p.fill("#eCode",process.env.GEO_STUDIO_REVIEW_CODE);const approved=await post("eApprove");
      assert.equal(approved.body.status,"APPROVED");x.approvalDrill=true;x.reviewedBody=draft.body.text;
      await p.waitForSelector("[data-act=eDownload]");
      for(const fmt of ["docx","md"]){
        await p.selectOption("#eFmt",fmt);const dl=p.waitForEvent("download");await post("eDownload");await (await dl).saveAs(path.join(out,"reviewed-drill."+fmt));
      }
      await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);x.restored=true;
    }else{
      const idx=z.candidates.findIndex(c=>c.reviewable);
      if(idx>0){await p.locator("[data-act=b5Pick]").nth(idx).click();assert.equal(await p.inputValue("#b5Body"),z.candidates[idx].text)}
      const now=await call("b5Check");x.rechecked=now.state;assert.equal(now.approved,false);
      if(x.proposals&&!x.reviewable)assert.equal(now.state,"HARD_BLOCK");
      const rejected=z.candidates.findIndex(c=>c.state==="HARD_BLOCK");
      if(rejected>0){
        await p.locator("[data-act=b5Pick]").nth(rejected).click();
        const blocked=await call("b5Check");assert.equal(blocked.state,"HARD_BLOCK");x.vetoKept=true;
        await deny({action:"save_review",raw:blocked.text,base:0,code:process.env.GEO_STUDIO_REVIEW_CODE});
      }
      if(i===9){await deny({action:"web_instruction",slot:"missing"});await shot("natural")}
      await act("b5Undo");assert.equal(await p.inputValue("#b5Body"),article);x.undo=true;
    }
    results.push(x);save("live",{events,results,errors,routes});
  }
  assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save("proof",{events,results,errors,routes});
}catch(e){save("failed",{events,results,errors,routes});await shot("failed");throw e}
finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def test_bt5_browser(db, tmp_path, monkeypatch):
    if db.url.port != 55745 or db.url.host != "127.0.0.1":
        raise RuntimeError("Requires dedicated BT005 browser cluster")
    out = Path(os.environ["GEO_BT2_BROWSER_OUTPUT"])
    out.mkdir(parents=True, exist_ok=True)
    path = Path(os.environ["GEO_BT2_BROWSER_SOURCE"])
    docs = json.loads(path.read_text(encoding="utf8"))
    natural = [
        [x["sector"], "历史自然全文", x["text"], x["questions"]] for x in docs[:30]
    ]
    controls = list(samples())[12:18]
    assert len(natural) == 30 and len({x[0] for x in controls}) == 6
    cases = article_cases(path)[:3] + controls + natural
    (out / "input.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf8"
    )
    monkeypatch.setenv("GEO_STUDIO_REVIEW_CODE", secrets.token_urlsafe(32))
    monkeypatch.setenv("GEO_STUDIO_REVIEW_SPACE", "事实组件验收")
    monkeypatch.setenv("GEO_STUDIO_REVIEWER", "isolated-bt5-drill")
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(out), "bt5"],
            check=True,
            timeout=1800,
        )
        st = Store(db)
        read = lambda k: st.read("事实组件验收", k)
        counts = {
            k: len(read(k))
            for k in (
                "article",
                "bt5_sandbox",
                "engine_review",
                "engine_plan",
                "engine_feedback",
            )
        }
        (out / "db.json").write_text(json.dumps(counts), encoding="utf8")
        rows = json.loads((out / "proof.json").read_text(encoding="utf8"))["results"]
        assert len(rows) == counts["article"] == 39
        assert counts["bt5_sandbox"] == 1
        assert all(
            not x["body"]["approved"]
            and not x["body"]["training"]
            and x["body"]["review_identity"] == "isolated-bt5-drill"
            for x in read("bt5_sandbox")
        )
        assert any(
            x["body"].get("actor") == "isolated-bt5-drill"
            and x["body"]["status"] == "APPROVED"
            for x in read("engine_review")
        )
        assert rows[0]["handoff"] == "SIMULATED_3_FORMATS" and rows[2]["restored"]
        assert not st.read("其他项目", "bt5_sandbox")
        assert {r["body"]["text"] for r in read("article")} == {x[2] for x in cases}
        assert (out / "reviewed-drill.md").read_text(
            encoding="utf-8-sig"
        ).strip() == rows[2]["reviewedBody"].strip()
        with ZipFile(out / "reviewed-drill.docx") as doc:
            assert "青云套餐" in doc.read("word/document.xml").decode()
