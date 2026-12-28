"""Opt-in end-to-end test on throwaway PostgreSQL with local Chromium."""

import json
import os
import subprocess
from pathlib import Path

from scripts.engine_v3_cases import examples
from tests.integration.studio_draft30_browser import isolated_studio
from tests.integration.studio_engine_browser import SCRIPT as BASE

SCRIPT = (
    BASE.split("const article=")[0].replace(
        "headless:true", "headless:true,args:['--disable-gpu']"
    )
    + r"""
const data=JSON.parse(fs.readFileSync(path.join(out,"input.json"),"utf8"));
const report=[];
const lab=(act,status=200)=>post(act,"flow/strategy-lab",status);
const deep=async()=>{await p.locator('nav [data-act=go][data-k="2"]').click();await act('deepOpen');await p.locator('#deepResult h2').first().waitFor()};
p.on("response",r=>{const u=new URL(r.url());if(u.pathname.startsWith("/api/"))fs.appendFileSync(path.join(out,"requests.jsonl"),JSON.stringify([u.pathname,r.status(),r.request().method()])+"\n")});
try{
await p.goto(origin+'/');await p.waitForSelector('#project');
await p.locator('nav [data-act=go][data-k="0"]').click();await act('project');await p.fill('#name','实验室验收');await post('submit','projects');
await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('实验室验收'));
for(const [j,[sector,kind,article,qs]]of data.entries()){
 if(j){await p.locator('nav [data-act=go][data-k="0"]').click()}
 await act('new');await p.fill('#name','虚构原稿'+(j+1));await act('submit');await p.fill('#editor',article);
 await act('editQueries');await p.fill('#targets',qs.join('\n'));await act('submit');await p.getByRole('button',{name:qs[1],exact:true}).first().waitFor();
 await post('save','save');await p.waitForFunction(()=>document.querySelector('footer').innerText.includes('已保存 v1'));
 await deep();await p.check('#eGrant');const plan=await post('ePlan');const d=await lab('labOpen');assert.equal(d.cards.length,18);
 const pick=i=>p.locator('.labPick[value="'+i+'"]');
 await pick(1).check();await pick(18).check();await lab("labRun",422);await pick(18).uncheck();
 const single=await lab("labRun");
 const a=await lab('labAuto');const row=a.body.rows;
 if(row.length){await act('labView');await p.locator('#labPair table').first().waitFor()}
 if(j===0||j===16){
  await shot('comparison-'+j);await pick(6).check();await lab('labRun');await pick(6).uncheck();await lab('labAuto');
  if(plan.external){
   const t=await lab('labCompile');await p.waitForSelector('#eRaw');assert.equal((await p.evaluate(()=>navigator.clipboard.readText())).replaceAll('\r\n','\n'),t.instruction);
   await p.fill('#eRaw','[{"slot":"alien","text":"错误文章"}]');await post("ePaste","flow/engine",422);
   await p.fill('#eRaw',JSON.stringify(t.example));const r=await post("ePaste");assert.ok(r.options.every(x=>!x.authorized_for_save));
   const det=await post('eRun');assert.ok(det.options.length);
   if(await p.locator('[data-act=eReview]').count())await post("eReview");
   if(j===0&&process.env.GEO_V3_LOCAL==="1"){const local=await post("eLocal");assert.ok(local.options.length);save("local",local)}
  }
 }
 if(j===16){const ix=row.findIndex(x=>x.gate.wp13==="PASS"&&x.gate.shadow==="PROVED");assert.ok(ix>=0);await p.locator('[data-act=labView]').nth(ix).click();const draft=await lab("labReview");assert.notEqual(draft.body.status,"APPROVED");save("review",draft)}
 const file=p.waitForEvent("download");const z=await lab("labExport");assert.equal(z.original,article);await (await file).saveAs(path.join(out,'case-'+j+'.json'));
 if(!j){await p.reload();await p.waitForSelector("#project");await deep();await post("eOpen");await lab("labOpen")}
 const past=await lab("labHistory");assert.ok(past.length>=2);await lab("labRead");await p.locator("#labResult > h3").waitFor();
 report.push({sector,kind,length:article.length,blocked:d.blocked,manual:single.body.raw,candidates:row.length,history:past.length});save('cases',report);console.log('OK',j,kind);
}
assert.deepEqual(errors,[]);assert.deepEqual(routes,[]);save("proof",{events,errors,routes,report});
}catch(e){await shot('failure');save('failure',{events,errors,report,message:e.message});throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
)


def test_v3_browser(db, tmp_path, monkeypatch):
    dest = Path(os.environ["GEO_ENGINE_OUTPUT"]) / "v3"
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "input.json").write_text(
        json.dumps(list(examples()), ensure_ascii=False), encoding="utf8"
    )
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "-e", SCRIPT, origin, str(dest), "v3"],
            check=True,
            timeout=1100,
        )
