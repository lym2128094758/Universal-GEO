"""Isolated desktop drill. Never supplies a production approval."""

import os
import secrets
import subprocess
from pathlib import Path

from tests.integration.studio_draft30_browser import isolated_studio
from tests.integration.studio_engine_browser import SCRIPT


def test_browser_review(db, tmp_path, monkeypatch):
    monkeypatch.setenv("GEO_STUDIO_REVIEW_CODE", secrets.token_urlsafe(32))
    monkeypatch.setenv("GEO_STUDIO_REVIEW_SPACE", "隔离闭环")
    monkeypatch.setenv("GEO_STUDIO_REVIEWER", "isolated-drill")
    target = Path(os.environ["GEO_ENGINE_OUTPUT"]) / "review"
    target.mkdir(exist_ok=True, parents=True)
    script = (
        SCRIPT.split(" if(mode===")[0]
        + r"""
 const r=await post("eRun");
 const i=r.options.findIndex(x=>x.method==="短答"&&x.wp13==="PASS"&&x.why==="SAME_ORDER");
 assert.ok(i>=0);
 await p.locator("[data-act=eView]").nth(i).click();
 const rev=await post("eDraft");assert.equal(rev.body.status,"PENDING");
 await p.reload();await p.waitForSelector("#project");await deep();await post("eOpen");await p.waitForSelector("#eBody");
 assert.equal(await p.inputValue("#eBody"),rev.body.text);await shot("draft");
 await p.fill("#eReviewReason","工程演练，核对原句、问题和适用条件");
 await p.check("#eConfirm");await p.fill("#eCode",process.env.GEO_STUDIO_REVIEW_CODE);
 const signed=await post("eApprove");assert.equal(signed.body.status,"APPROVED");
 await p.waitForSelector("[data-act=eDownload]");await shot("saved");
 const dl=p.waitForEvent("download");await post("eDownload");await (await dl).saveAs(path.join(out,"drill.docx"));
 await post("eRestore");await p.locator("#editor").waitFor();assert.equal(await p.inputValue("#editor"),article);
 assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save("proof",{events,errors,routes,simulation:true});
 }catch(e){await shot("failure");throw e}finally{await browser.close()}
 })().catch(e=>{console.error(e);process.exitCode=1})
 """
    )
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "-e",
                script,
                origin,
                str(target),
                "review",
            ],
            check=True,
            timeout=120,
        )
