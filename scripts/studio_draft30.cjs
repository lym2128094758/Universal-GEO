// Only run from the disposable DB fixture, never against the Studio desktop port.
const assert=require("node:assert/strict"), path=require("node:path"), fs=require("node:fs");
const {chromium}=require("playwright");
const [origin,out]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
const record=process.env.GEO_BROWSER_VIDEO==="1";
const pause=(ms=950)=>record?new Promise(resolve=>setTimeout(resolve,ms)):Promise.resolve();
let frames=0, current, encoder, timer, finish;
const output=path.join(out,"草稿恢复与另存.webm");
function begin(){
 const exe=path.join(process.env.LOCALAPPDATA,"ms-playwright","ffmpeg-1013","ffmpeg-win64.exe");
 assert(!fs.existsSync(output));
 encoder=require("node:child_process").spawn(exe,["-loglevel","error","-f","image2pipe","-framerate","10","-vcodec","mjpeg","-i","pipe:0","-an","-c:v","libvpx-vp9","-deadline","realtime","-cpu-used","8","-threads","4","-b:v","2800k","-pix_fmt","yuv420p","-n",output],{windowsHide:true,stdio:["pipe","ignore","inherit"]});
 finish=new Promise((resolve,reject)=>{encoder.once("close",resolve);encoder.once("error",reject)});
 timer=setInterval(()=>{
   if(current&&encoder.stdin.writable&&!encoder.stdin.writableNeedDrain){encoder.stdin.write(current);frames++}
 },100);
}
async function capture(page){
 const cdp=await page.context().newCDPSession(page);
 cdp.on("Page.screencastFrame",e=>{
   if(e.metadata.deviceWidth===1440)current=Buffer.from(e.data,"base64");
   cdp.send("Page.screencastFrameAck",{sessionId:e.sessionId}).catch(()=>{});
 });
 await cdp.send("Page.startScreencast",{format:"jpeg",quality:92,everyNthFrame:1});
}
async function run(){
 const errors=[];
 const fromFile=process.env.GEO_BROWSER_IMPORT==="1";
 const name=fromFile?"新稿恢复演练.md":"新稿恢复演练", text="# 自习室预约\n\n前往借阅台登记。临时变更请提前取消。";
 for (const phase of ["create","restore"]){
  const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
  try{
   const p=await browser.newPage({viewport:{width:1440,height:940}});
   p.setDefaultTimeout(8500);
   p.on("pageerror",e=>errors.push(e.name));
   p.on("response",r=>{if(r.status()>=400)errors.push([new URL(r.url()).pathname,r.status()])});
   await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
   const click=async key=>{await pause();await p.locator("[data-act="+key+"]").first().click()};
   await p.goto(origin+"/");
   await p.waitForSelector("#project");
   await p.selectOption("#project",{label:"研究草稿"});
   await p.waitForFunction(()=>document.querySelector("main")?.dataset.ready==="0"&&document.querySelector("footer")?.innerText.includes("研究草稿"));
   if(record)await capture(p);
   if(phase==="create"){
    await click("new");await pause(500);await p.fill("#name",fromFile?"导入前空稿":name);await click("submit");
    await pause(600);
    if(fromFile){
      await p.locator("#file").setInputFiles({name,mimeType:"text/markdown",buffer:Buffer.from(text.replaceAll("\n","\r\n"))});
      await p.waitForFunction(t=>document.querySelector("#editor")?.value===t,text);
    }else await p.fill("#editor",text);
    await click("editQueries");await pause(500);await p.fill("#targets","如何预约\n怎样取消");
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
    await pause(1350);await p.locator('nav button[data-k="0"]').click();
    await p.locator('main[data-ready="0"]').waitFor();
    assert.equal(await p.locator("[data-act=openNewDraft]").count(),0);
    assert.equal(await p.locator("[data-act=article]").filter({hasText:name}).count(),1);
    await p.screenshot({path:path.join(out,"首版已保存.png")});
    await click("article");await p.waitForSelector("#editor");
    await click("versions");await p.locator("[data-act=copyDraft]").first().waitFor();
    for(const width of [1080,1440]){
      await p.setViewportSize({width,height:940});
      const fits=await p.locator("aside").evaluate(el=>{
        const right=el.getBoundingClientRect().right;
        return el.scrollWidth<=el.clientWidth+1 && [...el.querySelectorAll("[data-act=copyDraft]")].every(b=>b.getBoundingClientRect().right<=right&&b.offsetWidth>0);
      });
      assert(fits,"Draft actions must be visible at "+width);
    }
    await p.screenshot({path:path.join(out,"历史草稿.png")});
    await click("copyDraft");
    await p.waitForFunction(()=>document.querySelector("main h1")?.innerText.includes("草稿 v") && document.querySelector("footer")?.innerText.includes("草稿已保存"));
    assert.equal(await p.inputValue("#editor"),text);
    assert.equal(await p.inputValue("#query"),"如何预约");
    const result=await (await p.request.get(origin+"/api/project?space="+encodeURIComponent("研究草稿"))).json();
    assert.equal(result.articles.length,1);assert.equal(result.new_drafts.length,1);
    assert(result.new_drafts[0].name.includes("草稿 v"));
   }
   await pause(1500);
  }finally{await browser.close()}
 }
 assert.deepEqual(errors,[]);
 fs.writeFileSync(path.join(out,"重启恢复.json"),JSON.stringify({browserStarts:2,fixture:"synthetic",draftOnlyBeforeRestart:true,queries:2,articleVersions:1,separateDraftCopy:true,fromFile,errors},null,2));
}
async function main(){
 if(record)begin();
 try{await run()}
 finally{
   if(record){
     clearInterval(timer);encoder.stdin.end();
     assert.equal(await finish,0);assert(frames>120);
     fs.writeFileSync(path.join(out,"录制信息.json"),JSON.stringify({frames,fps:10,sound:false,fixture:"synthetic",viewport:[1440,940]}));
   }
 }
}
main().catch(e=>{console.error(e.stack.slice(0,560));process.exitCode=1});
