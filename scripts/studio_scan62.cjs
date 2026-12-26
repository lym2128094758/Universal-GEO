// Chromium acceptance against an isolated disposable Studio database.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("playwright");
const [origin,fixture,out]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
async function run(){
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 try{
   const p=await browser.newPage();
   p.setDefaultTimeout(15000);
   const errors=[];
   p.on("pageerror",e=>errors.push(e.name));
   await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
   const click=key=>p.locator("[data-act="+key+"]").first().click();
   await p.goto(origin+"/");
   await p.selectOption("#project",{label:"研究草稿"});
   await p.locator('nav [data-k="12"]').click();
   await click("localOpen");
   await p.selectOption("#localTask","ocr");
   await p.locator("#localImage").setInputFiles(fixture);
   const seen=[];
   for(const [page,lang,expected] of [[1,"en-US","Library booking requires a reader card."],[2,"zh-Hans-CN","图书馆预约须出示借阅证。"]]){
     await p.selectOption("#ocrLanguage",lang);
     await p.fill("#ocrPage",String(page));
     const received=p.waitForResponse(r=>r.url().endsWith("/api/models8")&&r.request().method()==="POST");
     await click("localRun");
     const res=await received;
     assert.equal(res.status(),200);
     const result=await res.json();
     assert.equal(result.source.page,page);
     assert.equal(result.output[0].language,lang);
     assert.equal(result.output[0].text.replace(/\s/g,""),expected.replace(/\s/g,""));
     assert.equal(result.output[0].status,"PENDING_REVIEW");
     await p.getByText("来源 PDF · 第 "+page+" 页",{exact:true}).waitFor();
     seen.push(result.source);
   }
   assert.equal(seen[0].source_sha256,seen[1].source_sha256);
   assert.notEqual(seen[0].page_sha256,seen[1].page_sha256);
   await p.fill("#ocrPage","3");
   const missing=p.waitForResponse(r=>r.url().endsWith("/api/models8")&&r.request().method()==="POST");
   await click("localRun");
   assert.equal((await missing).status(),422);
   await p.locator("#localResult").getByText(/核对页码/).waitFor();
   assert.deepEqual(errors,[]);
   fs.writeFileSync(path.join(out,"工作台OCR.json"),JSON.stringify({seen,missing:422,errors},null,2),{flag:"wx"});
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,600));process.exitCode=1});
