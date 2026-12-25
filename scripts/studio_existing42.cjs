// Real draft tests only against a disposable Studio PostgreSQL instance.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {chromium}=require("playwright");
const [origin,out]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
const post=(page,endpoint)=>page.waitForResponse(r=>r.url().endsWith("/api/"+endpoint)&&r.request().method()==="POST");
const deferred=()=>{let resolve;const wait=new Promise(r=>resolve=r);return {resolve,wait}};
async function run(){
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 const errors=[];
 try{
  async function editor(name,hold){
   const page=await browser.newPage();
   page.setDefaultTimeout(8500);
   page.on("pageerror",e=>errors.push(e.name));
   page.on("dialog",d=>d.accept());
   await page.route("**/*",async route=>{
    const url=new URL(route.request().url());
    if(url.origin!==origin)return route.abort();
    if(hold&&url.pathname==="/api/flow/draft"&&route.request().method()==="GET"){
     const response=await route.fetch();
     await hold.wait;
     return route.fulfill({response});
    }
    return route.continue();
   });
   await page.goto(origin+"/");
   await page.selectOption("#project",{label:"研究草稿"});
   const req=page.waitForResponse(r=>r.url().includes("/api/flow/draft?"));
   await page.locator('main [data-act="article"]').filter({hasText:name}).click();
   await page.waitForSelector("#editor");
   if(!hold)await req;
   return {page,req};
  }
  const hold=deferred();
  const {page:a,req}=await editor("已有草稿",hold);
  const posts=[];
  a.on("request",r=>{if(r.method()==="POST"&&r.url().endsWith("/api/flow/draft"))posts.push(r.postDataJSON().base)});
  await a.fill("#editor","本页新写");
  hold.resolve();await req;
  await a.locator("[data-act=loadDraft]").waitFor();
  await a.locator("[data-act=keepDraft]").click();
  await a.waitForFunction(()=>document.querySelector("main .error")||document.querySelector("footer")?.innerText.includes("草稿已保存"));
  const untouched=posts.length===0&&await a.inputValue("#editor")==="本页新写";
  if(untouched){
   const restored=post(a,"flow/draft");
   await a.locator("[data-act=loadDraft]").click();
   assert.equal((await restored).status(),200);
   await a.waitForFunction(()=>document.querySelector("#editor")?.value==="待恢复草稿");
   const written=post(a,"flow/draft");
   await a.fill("#editor","已恢复并编辑");
   await a.locator("[data-act=keepDraft]").click();
   assert.equal((await written).status(),200);
  }
  const {page:b}=await editor("另一窗口更新");
  const {page:c}=await editor("另一窗口更新");
  await c.fill("#editor","另一窗口新稿");
  const newest=post(c,"flow/draft");
  await c.locator("[data-act=keepDraft]").click();
  assert.equal((await newest).status(),200);
  await b.fill("#editor","本页提交旧稿");
  const sent=post(b,"save");
  await b.locator("[data-act=save]").click();
  const response=await sent;
  const first={protected:untouched,autosaveBases:posts};
  const second={status:response.status(),draftBase:response.request().postDataJSON().draft_base};
  fs.writeFileSync(path.join(out,"已有文章草稿.json"),JSON.stringify({first,second,errors},null,2),{flag:"wx"});
  assert(untouched&&posts.join(",")==="1,2");
  assert.equal(second.status,409);
  assert.equal(second.draftBase,0);
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,540));process.exitCode=1});
