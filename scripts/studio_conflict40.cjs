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
   const name="冲突转存"+action;
   const open=async()=>{
    const p=await browser.newPage();
    p.setDefaultTimeout(6500);
    p.on("pageerror",e=>errors.push(e.name));
    await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
    await p.goto(origin+"/");await p.selectOption("#project",{label:"研究草稿"});
    const ready=p.waitForResponse(r=>r.url().includes("/api/flow/draft?")&&!r.url().includes("expected="));
    await p.locator('main [data-act="openNewDraft"]').filter({hasText:name}).click();
    await ready;await p.waitForSelector("#editor");
    return p;
   };
   const a=await open(), b=await open();
   const post=(p,endpoint)=>p.waitForResponse(r=>r.url().endsWith("/api/"+endpoint)&&r.request().method()==="POST");
   await b.fill("#query","第二窗口查询");
   const updated=post(b,"flow/draft");
   await b.locator("[data-act=keepDraft]").click();assert.equal(await (await updated).json(),2);
   await a.fill("#query","第一窗口查询");
   if(action==="save")await a.fill("#editor","本地追加的独立正文");
   const conflict=post(a,action==="save"?"save":"flow/draft");
   await a.locator("[data-act="+action+"]").click();
   assert.equal((await conflict).status(),409);
   const fork=a.locator("[data-act=forkLocal]");
   await a.locator("main .error").waitFor();
   if(!await fork.count()){
    cases.push({action,offered:false});await a.close();await b.close();continue;
   }
   await fork.click();
   const draftName=a.locator("#forkName");
   const proposed=await draftName.inputValue();
   if(action==="keepDraft")await a.screenshot({path:path.join(out,"冲突另存.png")});
   await draftName.fill("已占用的名称");
   const refused=post(a,"flow/draft");
   await a.locator("dialog [data-act=submit]").click();
   assert.equal((await refused).status(),409);
   await a.locator("dialog .error").waitFor();
   assert.equal(await a.inputValue("#query"),"第一窗口查询");
   await draftName.fill(proposed);
   const written=post(a,"flow/draft");
   await a.locator("dialog [data-act=submit]").click();
   assert.equal((await written).status(),200);
   await a.waitForFunction(s=>document.querySelector("main h1")?.innerText.includes(s)&&!document.querySelector("dialog").open,proposed);
   assert.equal(await a.inputValue("#query"),"第一窗口查询");
   await a.reload();await a.locator('main [data-act="openNewDraft"]').filter({hasText:proposed}).click();
   await a.waitForSelector("#editor");
   assert.equal(await a.inputValue("#query"),"第一窗口查询");
   await a.getByRole("button",{name:"如何取消",exact:true}).waitFor();
   cases.push({action,offered:true,collision:409,reopened:true});
   await a.close();await b.close();
  }
  fs.writeFileSync(path.join(out,"冲突转存.json"),JSON.stringify({cases,errors},null,2),{flag:"wx"});
  assert.deepEqual(errors,[]);
  assert(cases.every(x=>x.offered&&x.reopened));
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,520));process.exitCode=1});
