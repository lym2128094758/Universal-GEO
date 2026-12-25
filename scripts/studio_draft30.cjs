// Only run from the disposable DB fixture, never against the Studio desktop port.
const assert=require("node:assert/strict"), path=require("node:path"), fs=require("node:fs");
const {chromium}=require("playwright");
const [origin,out]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
async function run(){
 const errors=[];
 const name="新稿恢复演练", text="# 自习室预约\n\n前往借阅台登记。临时变更请提前取消。";
 for (const phase of ["create","restore"]){
  const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
  try{
   const p=await browser.newPage({viewport:{width:1440,height:940}});
   p.setDefaultTimeout(8500);
   p.on("pageerror",e=>errors.push(e.name));
   p.on("response",r=>{if(r.status()>=400)errors.push([new URL(r.url()).pathname,r.status()])});
   await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
   const click=key=>p.locator("[data-act="+key+"]").first().click();
   await p.goto(origin+"/");
   await p.waitForSelector("#project");
   await p.selectOption("#project",{label:"研究草稿"});
   await p.waitForFunction(()=>document.querySelector("main")?.dataset.ready==="0"&&document.querySelector("footer")?.innerText.includes("研究草稿"));
   if(phase==="create"){
    await click("new");await p.fill("#name",name);await click("submit");
    await p.fill("#editor",text);await click("editQueries");await p.fill("#targets","如何预约\n怎样取消");
    await click("submit");await p.getByRole("button",{name:"怎样取消",exact:true}).waitFor();
    const written=p.waitForResponse(r=>new URL(r.url()).pathname==="/api/flow/draft"&&r.request().method()==="POST"&&r.ok());
    await click("keepDraft");await written;
    const state=await (await p.request.get(origin+"/api/project?space="+encodeURIComponent("研究草稿"))).json();
    assert.equal(state.articles.length,0);assert.equal(state.new_drafts.length,1);
   }else{
    await p.locator("[data-act=openNewDraft]").waitFor();
    await p.screenshot({path:path.join(out,"未提交的新稿.png")});
    await click("openNewDraft");
    assert.equal(await p.inputValue("#editor"),text);
    assert.equal(await p.inputValue("#query"),"如何预约");
    await p.getByRole("button",{name:"怎样取消",exact:true}).waitFor();
    await click("save");await p.waitForFunction(()=>document.querySelector("footer")?.innerText.includes("已保存 v1"));
    await p.locator('nav button[data-k="0"]').click();
    await p.locator('main[data-ready="0"]').waitFor();
    assert.equal(await p.locator("[data-act=openNewDraft]").count(),0);
    assert.equal(await p.locator("[data-act=article]").filter({hasText:name}).count(),1);
    await p.screenshot({path:path.join(out,"首版已保存.png")});
    await click("article");await p.waitForSelector("#editor");
    await click("versions");await p.locator("[data-act=copyDraft]").first().waitFor();
    await p.screenshot({path:path.join(out,"历史草稿.png")});
    await click("copyDraft");
    await p.waitForFunction(()=>document.querySelector("main h1")?.innerText.includes("草稿 v") && document.querySelector("footer")?.innerText.includes("草稿已保存"));
    assert.equal(await p.inputValue("#editor"),text);
    assert.equal(await p.inputValue("#query"),"如何预约");
    const result=await (await p.request.get(origin+"/api/project?space="+encodeURIComponent("研究草稿"))).json();
    assert.equal(result.articles.length,1);assert.equal(result.new_drafts.length,1);
    assert(result.new_drafts[0].name.includes("草稿 v"));
   }
  }finally{await browser.close()}
 }
 assert.deepEqual(errors,[]);
 fs.writeFileSync(path.join(out,"重启恢复.json"),JSON.stringify({browserStarts:2,fixture:"synthetic",draftOnlyBeforeRestart:true,queries:2,articleVersions:1,separateDraftCopy:true,errors},null,2));
}
run().catch(e=>{console.error(e.stack.slice(0,560));process.exitCode=1});
