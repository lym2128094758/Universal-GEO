"""Opt-in live Chromium and isolated database drill for the evidence review actions."""

import json
import os
import subprocess
from pathlib import Path

from geo.studio.store import Store
from tests.integration.studio_bt5_browser import SCRIPT as BASE
from tests.integration.studio_draft30_browser import isolated_studio

SCRIPT = (
    BASE.replace('if(kind!=="历史自然全文")await p.check("#eGrant");', "").split(
        '    const z=await call("b5Run");'
    )[0]
    + r"""
    const z=await call("b5Run");
    assert.equal(z.web_slots.length,0);assert.equal(z.original,article);assert.equal(z.approved,false);assert.equal(z.publish,false);
    if(i===2){assert.ok(z.stopped);await deny({action:"evidence_options"});x.stopped=true;results.push(x);continue}
    assert.ok(!z.stopped);await p.waitForSelector("#b5Body");
    const opt=await call("r1Options");
    assert.equal(opt.publish,false);assert.equal(opt.authorized_for_save,false);
    const keys=Object.keys(opt.options);x.methods=keys;x.suggestion=opt.suggestion;
    if(i===0)assert.deepEqual(keys.sort(),["FOCUS","MOVE"]);
    if(i===1)assert.ok(!keys.includes("MOVE"));
    await deny({action:"evidence_options",revision:999});
    await deny({action:"evidence_options",approved:true},422);
    for(const [j,r] of Object.values(opt.options).entries()){
      await p.locator("[data-act=r1Choose]").nth(j).click();
      assert.equal(await p.inputValue("#b5Body"),r.text);
      assert.ok((await p.innerText("#b5Proof")).includes(r.evidence[0].text));
      const c=await call("b5Check");assert.equal(c.state,r.state);
      assert.equal(c.approved,false);
      await act("b5Undo");assert.equal(await p.inputValue("#b5Body"),article);
    }
    if(i===1){
      const bad=article.replace("参加过","通过");assert.notEqual(article,bad);
      await p.fill("#b5Body",bad);const check=await call("b5Check");
      assert.equal(check.state,"HARD_BLOCK");
      assert.ok(check.proof.clause_alerts.some(a=>a.code==="ELIGIBILITY_DRIFT"));
      await p.getByText("报名或资格条件变化",{exact:false}).first().waitFor();
      await p.locator("#b5State").scrollIntoViewIfNeeded();await shot("qualifier");
      await act("b5Undo");assert.equal(await p.inputValue("#b5Body"),article);x.denial=true
    }else if(!i){
      await p.locator("[data-act=r1Choose]").first().click();
      await p.locator("#b5Body").scrollIntoViewIfNeeded();await shot("proposal");
      await act("b5Undo");assert.equal(await p.inputValue("#b5Body"),article)
    }
    results.push(x);save("live",{events,results,errors,routes});
  }
  assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save("proof",{events,results,errors,routes});
}catch(e){save("failed",{events,results,errors,routes});await shot("failed");throw e}
finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def test_evidence_options(db, tmp_path, monkeypatch):
    if db.url.port != 55745 or db.url.host != "127.0.0.1":
        raise RuntimeError("isolated database only")
    out = Path(os.environ["GEO_BT2_BROWSER_OUTPUT"]) / "review"
    out.mkdir(parents=True, exist_ok=True)
    cases = [
        [
            "展馆",
            "自建流程",
            "松江学院是一所铁路工程学校。青枫公园位于中山北路。古城公园位于东海路。",
            ["青枫公园在哪里？", "松江学院开设什么专业？"],
        ],
        [
            "报名",
            "自建流程",
            "澄川夜校提供写作课程。澄川夜校周末班价格为118元，仅限参加过基础测评的学员。费用包含教材和线上答疑，不含线下一对一辅导。",
            ["澄川夜校周末班多少钱？", "周末班包括哪些服务？"],
        ],
        [
            "课程",
            "自建流程",
            "青山学堂开设写作班。每期安排八次课。仅限本期学员参加。",
            ["青山学堂开设什么课？", "每期多少次课？"],
        ],
    ]
    (out / "input.json").write_text(
        json.dumps(cases, ensure_ascii=False), encoding="utf8"
    )
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(out), "review"],
            check=True,
            timeout=300,
        )
        st = Store(db)
        assert len(st.read("事实组件验收", "article")) == len(cases)
        for key in ("engine_review", "engine_feedback", "bt5_sandbox"):
            assert not st.read("事实组件验收", key)
