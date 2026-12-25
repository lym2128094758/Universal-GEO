const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("playwright");
const [out,space,stage="3"]=process.argv.slice(2);
async function main(){
 assert(/^联合验收-\d+$/.test(space),"Synthetic acceptance space required");
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 try{
 const p=await browser.newPage({viewport:{width:1500,height:990}});
 const errors=[];
 p.setDefaultTimeout(12000);
 p.on("pageerror",e=>{errors.push(e.message);console.error(e.message.slice(0,120))});
 p.on("response",r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname])});
 await p.route("**/*",r=>new URL(r.request().url()).origin==="http://127.0.0.1:8763"?r.continue():r.abort());
 const click=a=>p.locator('[data-act="'+a+'"]').first().click();
 const go=async i=>{await p.locator("nav button").nth(i).click();await p.waitForSelector('main[data-ready="'+i+'"]')};
 const shot=async name=>{await p.screenshot({path:path.join(out,name+".png")});assert(await p.locator("body").evaluate(x=>x.scrollWidth<=x.clientWidth+2))};
 await p.goto("http://127.0.0.1:8763/?demo=1");await p.waitForSelector("#editor");
 await p.selectOption("#project",{label:space});
 await p.waitForFunction(s=>document.querySelector("footer")?.innerText.includes(s)&&document.querySelector("#project")?.value===s&&document.querySelector("#editor")?.value.includes("图书馆"),space);
 if(stage==="9"){
    const editor=p.locator("#editor"),initial=await editor.inputValue();
    await editor.evaluate(el=>{el.focus();el.setSelectionRange(2,6)});
    await click("md9");assert.notEqual(await editor.inputValue(),initial);
    await click("undoText");assert.equal((await editor.inputValue())===initial,true,"Undo must restore original");
    await shot("编辑与格式");
    await p.keyboard.press("Control+k");await p.getByLabel("输入页面名称").fill("文章诊断");await p.keyboard.press("Enter");
    await p.waitForSelector('main[data-ready="2"]');
    const grid=p.locator(".table9").first();
    await grid.locator("input").fill("F_ART_01");
    assert.equal(await p.locator("table[data-tools] tbody tr:visible").count(),1);
    await grid.locator("input").fill("");await p.locator("table[data-tools] th button").first().click();
    const dl=p.waitForEvent("download");await grid.getByText("导出筛选结果").click();
    assert.equal(JSON.parse(fs.readFileSync(await (await dl).path(),"utf8")).rows.length,20);
    await click("theme");await p.locator("#grip9").press("ArrowLeft");await shot("特征排序与深色主题");
    await click("theme");await go(18);await p.waitForSelector(".table9");
    const next=p.locator(".table9 button").filter({hasText:"下一页"}).first();
    if(await next.isEnabled()){await next.click();assert.match(await p.locator(".table9 span").first().innerText(),/^2 /)}
    await shot("历史候选翻页");
    for(let i=0;i<24;i++){await go(i);assert.equal(await p.locator(".error").count(),0)}
 }
 if(stage==="3"){
   await go(2);await click("deepOpen");await p.waitForSelector("[data-act=deepQuestion]");
   await p.selectOption("#industry3",{label:"公共服务"});await p.locator("details:has(#terms3) summary").click();await p.fill("#terms3","澄江图书馆，澄江馆");await click("deepRun");
   await p.waitForSelector("[data-act=deepClaim]");await click("deepQuestion");await shot("查询与证据");
   await click("deepClaim");await shot("原句定位");
   const dl=p.waitForEvent("download");await click("deepExport");const f=await (await dl).path();
   const d=JSON.parse(fs.readFileSync(f,"utf8"));assert.equal(d.industry,"公共服务");
   assert.equal(Object.keys(d.frozen_features).length,20);assert.equal(d.production,false);
   await click("locate");await p.waitForSelector("#editor");
 }
 if(stage==="4"){
   await go(16);await click("sdkCheck");await p.waitForSelector("#sdkResult table");await shot("组合策略检查");
 }
 if(stage==="5"){
   await go(20);await click("lbOpen");await click("lbAudit");await p.waitForSelector("#qcAudit");
   assert((await p.locator("#qcAudit").innerText()).includes("MATCH"));await shot("实验复算");
   await click("lbQC");await p.waitForSelector("#qcSamples");await shot("样本质控");
 }
 if(stage==="7"){
  await go(17);
  if(await p.locator("[data-act=mCreate]").count())await click("mCreate");
  await click("mReplay");await p.getByText("回放一致",{exact:true}).waitFor();
  await shot("监测回放");
 }
 if(stage==="8"){
   await go(12);await click("localOpen");await p.locator("#localInputs").waitFor({timeout:45000});
   await p.fill("#localQuery","如何预约自习室？");await p.fill("#localInputs","通过图书馆预约自习座位。\n天气预报说明天气情况。");
   await click("localRun");await p.getByText("COMPLETED",{exact:true}).waitFor({timeout:150000});
   await shot("本机语义相似度");await click("localFree");await p.getByText("本机推理缓存已清空").waitFor();
 }
 if(stage==="18"){
   await go(20);await click("lbHistory");await click("lbReplay");
   await p.locator("[data-act=lbReplayExport]").waitFor({timeout:40000});
   assert.match(await p.locator("#replay18").innerText(),/112/);
   const dl=p.waitForEvent("download");await click("lbReplayExport");
   const rec=JSON.parse(fs.readFileSync(await(await dl).path(),"utf8"));
   assert.equal(rec.records.length,112);assert.equal(rec.requests,141);
   assert(rec.records.every(x=>x.byte_match&&!x.responses&&!x.reuse_for_new_article));
   await shot("历史逐稿回放");
 }
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({ok:true,stage,browser:browser.version(),errors}));
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e.stack.slice(0,480));process.exitCode=1})
