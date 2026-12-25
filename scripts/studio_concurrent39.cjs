// Two real Chromium windows share only the isolated fixture's PostgreSQL database.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const {chromium}=require("playwright");
const [origin,out]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
async function run(){
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 const cases=[],errors=[];
 try{
  for(const action of ["keepDraft","save"]){
   const name="新稿并发"+action;
   const open=async()=>{
    const p=await browser.newPage();
    p.setDefaultTimeout(7000);
    p.on("pageerror",e=>errors.push(e.name));
    p.on("dialog",d=>d.accept());
    await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
    await p.goto(origin+"/");await p.selectOption("#project",{label:"研究草稿"});
    await p.locator('main [data-act="openNewDraft"]').filter({hasText:name}).waitFor();
    return p;
   };
   const older=await open(),newer=await open();
   let release,received;
   const blocked=new Promise(r=>release=r),started=new Promise(r=>received=r);
   await older.route("**/api/flow/draft?**",async route=>{
    if(!new URL(route.request().url()).searchParams.has("expected"))return route.continue();
    const res=await route.fetch();assert.equal(res.status(),200);received();await blocked;await route.fulfill({response:res});
   });
   const click=p=>p.locator('main [data-act="openNewDraft"]').filter({hasText:name}).click();
   await click(older);await started;
   await click(newer);await newer.fill("#editor","第二窗口更新");
   const ack=newer.waitForResponse(r=>r.url().endsWith("/flow/draft")&&r.request().method()==="POST");
   await newer.locator("[data-act=keepDraft]").click();assert.equal(await (await ack).json(),2);
   release();await older.waitForSelector("#editor");
   await older.waitForSelector("#draftHint button");
   assert.equal(await older.inputValue("#editor"),"第一窗口起点");
   await older.fill("#editor","第一窗口迟到");
   const reply=older.waitForResponse(r=>r.url().endsWith(action==="save"?"/api/save":"/api/flow/draft")&&r.request().method()==="POST");
   await older.locator("[data-act="+action+"]").click();
   const response=await reply;
   const params=response.request().postDataJSON();
   const result={action,status:response.status(),base:action==="save"?params.draft_base:params.base};
   if(result.status===409){
    await older.waitForSelector(".error");
    assert.equal(await older.inputValue("#editor"),"第一窗口迟到");
    await older.locator("#draftHint button").click();
    await older.waitForFunction(()=>document.querySelector("#editor")?.value==="第二窗口更新");
    result.reloaded=true;
   }
   cases.push(result);
   await older.close();await newer.close();
  }
  fs.writeFileSync(path.join(out,"并发窗口.json"),JSON.stringify({cases,errors},null,2),{flag:"wx"});
  assert.deepEqual(errors,[]);
  assert(cases.every(x=>x.status===409&&x.base===1&&x.reloaded));
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,520));process.exitCode=1});
