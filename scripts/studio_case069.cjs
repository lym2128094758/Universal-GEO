// Read-only UI acceptance against the disposable Studio instance of the CASE-001 test.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("playwright");
const [origin,out]=process.argv.slice(2);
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
  await p.locator('nav [data-k="2"]').click();
  await p.locator("[data-act=deepOpen]").click();
  for(const [index,count] of [[2,3],[3,6]]){
    await p.locator('[data-act="deepQuestion"][data-k="'+index+'"]').click();
    await p.getByText("原文支持 · "+count+" 条原文定位",{exact:true}).waitFor();
    assert.equal(await p.getByRole("button",{name:/定位第 .* 条原文/}).count(),count);
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,"真实文章浏览器核对.json"),JSON.stringify({questions:5,q3:3,q4:6,errors},null,2),{flag:"wx"});
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,430));process.exitCode=1});
