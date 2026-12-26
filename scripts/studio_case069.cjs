// Read-only UI acceptance against the disposable Studio instance of the CASE-001 test.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("playwright");
const [origin,out,mode]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
async function run(){
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 try{
  const p=await browser.newPage();
  const errors=[];
  p.on("pageerror",e=>errors.push(e.name));
  p.setDefaultTimeout(12000);
  await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
  await p.goto(origin+"/");
  await p.selectOption("#project",{label:"研究草稿"});
  await p.locator('nav [data-k="0"]').click();
  await p.locator('main [data-act="article"]').filter({hasText:"授权本机案例"}).click();
  await p.locator('nav [data-k="2"]').click();
  await p.locator("[data-act=deepOpen]").click();
  for(const [index,count] of [[2,3],[3,6]]){
    await p.locator('[data-act="deepQuestion"][data-k="'+index+'"]').click();
    await p.getByText("原文支持 · "+count+" 条原文定位",{exact:true}).waitFor();
    assert.equal(await p.getByRole("button",{name:/定位第 .* 条原文/}).count(),count);
  }
  if(mode==="linked"){
    await p.locator('nav [data-k="15"]').click();
    await p.locator('[data-act="oldRun"]').first().click();
    await p.getByText("逐步决策轨迹",{exact:true}).waitFor();
    await p.getByText("已拒绝本次运行",{exact:true}).waitFor();
    await p.locator("#retrievalPanel summary").click();
    await p.locator('[data-act="retrievalHistory"]').click();
    await p.locator('[data-act="openRetrieval"]').nth(1).waitFor();
    assert.equal(await p.locator('[data-act="openRetrieval"]').count(),2);
    await p.locator('nav [data-k="21"]').click();
    await p.locator('[data-act="lbFeedback"]').first().click();
    await p.getByText("关联检索对照",{exact:true}).waitFor();
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,"真实文章浏览器核对.json"),JSON.stringify({questions:5,q3:3,q4:6,linked_history:mode==="linked",errors},null,2),{flag:"wx"});
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,430));process.exitCode=1});
