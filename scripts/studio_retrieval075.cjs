// End-to-end local retrieval tied to a saved article/run in a disposable DB.
const assert=require("node:assert/strict");
const {chromium}=require("playwright");
const fs=require("node:fs"),path=require("node:path");
const [origin,out]=process.argv.slice(2);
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
  await p.locator('main [data-act="article"]').filter({hasText:"固定对照馆"}).click();
  await p.locator('nav [data-k="15"]').click();
  await click("flowPlan");
  await click("flowRun");
  await p.locator("#retrievalPanel summary").click();
  await p.locator("[data-study-peer]").first().check();
  await p.fill("#retrievalRequired","自习室预约须使用本人读者证。");
  if(process.env.GEO_RETRIEVAL075_DENSE==="1")await p.check("#retrievalDense");
  const receipt=p.waitForResponse(r=>r.url().endsWith("/api/flow/retrieval-study")&&r.request().method()==="POST");
  await click("runRetrieval");
  const response=await receipt;
  assert.equal(response.status(),200);
  const record=await response.json();
  await p.locator("#retrievalResult").getByText("BM25",{exact:true}).waitFor();
  await p.locator('nav [data-k="1"]').click();
  await p.locator('nav [data-k="15"]').click();
  await click("oldRun");
  await p.locator("#retrievalPanel summary").click();
  await click("retrievalHistory");
  await click("openRetrieval");
  await p.locator("#retrievalResult").getByText("BM25",{exact:true}).waitFor();
  assert.equal(record.round,0);
  assert.equal(record.required_count,1);
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,"工作台配对回读.json"),JSON.stringify({record,errors},null,2),{flag:"wx"});
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,720));process.exitCode=1});
