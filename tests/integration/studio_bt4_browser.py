"""Opt-in reviewer sandbox exercise, historical projections and authored drills."""

import json
import os
import secrets
import subprocess
from pathlib import Path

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
    const old=await v("bt2Run");
    const result={topic,kind,i,chars:[...article].length,oldDraft:old.body.candidates.filter(x=>x.draft).length,oldSelected:old.body.selected_id,original:article,queries:qs};
    const open=async()=>{await p.locator("#bt4Review > summary").click();await p.fill("#bt4Code",process.env.GEO_STUDIO_REVIEW_CODE)};
    await open();
    if(i===0)await send({action:"semantic",code:"invalid"},403);
    if(plan.frozen.length || plan.reasons.length || !plan.external && kind!=="历史自然全文")result.scope=plan.reasons;
    const wait=p.waitForResponse(r=>new URL(r.url()).pathname==="/api/flow/engine-bt2",{timeout:60000});await act("bt4Run");const response=await wait;
    result.status=response.status();events.push(["bt4Run",response.status()]);
    if(response.status()===403){result.stopped=true;result.reason=plan.reasons;results.push(result);continue}
    assert.equal(response.status(),200);const z=await response.json(),b=z.body;
    assert.equal(b.original,article);assert.equal(b.approved,false);
    assert.deepEqual(b.graph.bindings.map(x=>x.question),qs);
    await p.waitForSelector("#bt4Body");
    result.evidence=b.graph.bindings;result.candidates=b.candidates.map(({text,...r})=>r);
    if(kind==="历史自然全文")assert.equal(b.instruction,null);
    if(i===0||i===9){await p.locator("#bt4Out").scrollIntoViewIfNeeded();await shot("evidence-"+i)}
    if(b.instruction&&kind!=="历史自然全文"&&!results.some(x=>x.handoff)){
      await v("bt4Copy");await p.waitForFunction(async x=>await navigator.clipboard.readText()===x,b.instruction);
      const slot=[...article].slice(...b.slot).join("");
      for(const s of [slot,"```markdown\n"+slot+"\n```",JSON.stringify({text:slot})]){
       await p.fill("#bt4Return",s);const back=await v("bt4Paste");assert.equal(back.body.text,article);assert.equal(back.body.approved,false);
      }
      await p.fill("#bt4Return",JSON.stringify({text:slot+"现承诺收益提高999%。"}));
      const danger=await v("bt4Paste");assert.notEqual(danger.body.whole,"PASS");
      result.handoff="SIMULATED_3_FORMATS";result.danger=danger.body.status;
    }
    let saved=false;
    for(const [k,x] of b.candidates.entries()){
      if(!k)continue;
      await p.locator("[data-act=bt4Pick]").nth(k).click();assert.equal(await p.inputValue("#bt4Body"),x.text);
      const check=await v("bt4Check");assert.equal(check.body.text,x.text);assert.equal(check.body.approved,false);
      result.candidates[k].gate=check.body.status;
      if(!saved&&check.body.status==="REVIEW_REQUIRED"){
        const draft=await v("bt4Save");assert.equal(draft.body.status,"REVIEW_REQUIRED");result.saved=draft.base;
        const past=await v("bt4Past");assert.equal(past.versions[0].body.text,x.text);
        await p.waitForFunction(x=>document.querySelector("#bt4Body")?.value===x,x.text);
        result.savedBody=x.text;result.diff=check.body.diff;saved=true;
        await act("bt4Reject");assert.equal(await p.inputValue("#bt4Body"),article);result.reset=true;
        if(!results.some(x=>x.saved))await shot("sandbox");
        await v("bt4Run");await p.waitForFunction(n=>document.querySelectorAll("[data-act=bt4Pick]").length===n,b.candidates.length);
      }
    }
    await act("bt4Close");assert.equal(await p.inputValue("#bt4Code"),"");
    if(i===1){
      await post("eTicket");await post("eRun");const layout=await post("eSave");assert.equal(layout.state,"SAVED_LAYOUT");
      const download=p.waitForEvent("download");await post("eDownload");await (await download).saveAs(path.join(out,"approved-layout.docx"));
      await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);result.layoutRestored=true;
    }else if(i===2){
      const k=old.body.candidates.findIndex(x=>x.draft&&x.identity?.substantive);assert.ok(k>=0);await view(k);
      const draft=await v("v4Draft");assert.equal(draft.body.status,"PENDING");
      await p.fill("#eReviewReason","隔离自动化签审演练，未作人工批准");await p.check("#eConfirm");await p.fill("#eCode",process.env.GEO_STUDIO_REVIEW_CODE);
      const approved=await post("eApprove");assert.equal(approved.body.status,"APPROVED");await p.waitForSelector("[data-act=eDownload]");
      const dl=p.waitForEvent("download");await post("eDownload");await (await dl).saveAs(path.join(out,"reviewed-drill.docx"));
      await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);result.approvalDrill=true;
    }else{
      await view(0);await p.locator("#v4Feedback summary").click();await p.fill("#v4Memo","隔离对照 "+i);assert.equal((await v("v4Note")).training,false);
      if(i===0){await post("eRevoke");await send({action:"semantic_history",code:process.env.GEO_STUDIO_REVIEW_CODE},403)}
    }
    results.push(result);save("live",{events,results,errors,routes});
  }
  assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save("proof",{events,results,errors,routes});
}catch(e){save("failed",{events,results,errors,routes});await shot("failed");throw e}
finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def test_bt4_browser(db, tmp_path, monkeypatch):
    out = Path(os.environ["GEO_BT2_BROWSER_OUTPUT"])
    out.mkdir(parents=True, exist_ok=True)
    path = Path(os.environ["GEO_BT2_BROWSER_SOURCE"])
    docs = json.loads(path.read_text(encoding="utf8"))
    natural = [
        [x["sector"], "历史自然全文", x["text"], x["questions"]]
        for x in docs
        if len(x["text"]) > 190
    ][:30]
    controls = list(samples())[12:18]
    assert len(natural) == 30 and len({x[0] for x in controls}) == 6
    cases = article_cases(path)[:3] + controls + natural
    (out / "input.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf8"
    )
    monkeypatch.setenv("GEO_STUDIO_REVIEW_CODE", secrets.token_urlsafe(32))
    monkeypatch.setenv("GEO_STUDIO_REVIEW_SPACE", "事实组件验收")
    monkeypatch.setenv("GEO_STUDIO_REVIEWER", "isolated-bt4-drill")
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(out), "bt4"],
            check=True,
            timeout=1800,
        )
        st = Store(db)
        counts = {
            k: len(st.read("事实组件验收", k))
            for k in (
                "article",
                "bt4_sandbox",
                "engine_review",
                "bt2_note",
                "engine_feedback",
            )
        }
        (out / "db.json").write_text(json.dumps(counts), encoding="utf8")
        rows = json.loads((out / "proof.json").read_text(encoding="utf8"))["results"]
        assert counts["article"] == len(rows) == 39
        assert counts["bt4_sandbox"] == sum(bool(r.get("saved")) for r in rows)
        assert all(
            not r["body"]["approved"] and not r["body"]["training"]
            for r in st.read("事实组件验收", "bt4_sandbox")
        )
        assert any(r.get("handoff") for r in rows)
        assert any(r.get("approvalDrill") for r in rows)
