const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("playwright");
const out=process.argv[2],steps=[],errors=[],stamp=Date.now();
const dir=name=>{const d=path.join(out,name);fs.mkdirSync(d,{recursive:true});return d};
const dest=(d,n)=>path.join(dir(d),n);
const write=(d,n,v)=>fs.writeFileSync(dest(d,n),JSON.stringify(v,null,2));
const qa="15_完整自动化测试";
async function test(){
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 const context=await browser.newContext({viewport:{width:1540,height:960},acceptDownloads:true});
 const p=await context.newPage();
 const cdp=await context.newCDPSession(p);
 const ff=path.join(process.env.LOCALAPPDATA,"ms-playwright","ffmpeg-1013","ffmpeg-win64.exe");
 const video=dest("13_真实操作演示视频","工作台实录.webm");
 const {spawn}=require("node:child_process");
 const encoder=spawn(ff,["-loglevel","error","-f","image2pipe","-framerate","10","-vcodec","mjpeg","-i","pipe:0","-an","-c:v","libvpx-vp9","-deadline","realtime","-cpu-used","8","-threads","4","-b:v","3200k","-pix_fmt","yuv420p","-y",video],{windowsHide:true,stdio:["pipe","ignore","inherit"]});
 const finish=new Promise(resolve=>encoder.on("close",resolve));
 encoder.stdin.on("error",e=>errors.push(e.message));
 let frame,frames=0;
 cdp.on("Page.screencastFrame",e=>{frame=Buffer.from(e.data,"base64");cdp.send("Page.screencastFrameAck",{sessionId:e.sessionId}).catch(()=>{})});
 await cdp.send("Page.startScreencast",{format:"jpeg",quality:90,maxWidth:1540,maxHeight:960,everyNthFrame:1});
 const timer=setInterval(()=>{if(frame&&encoder.stdin.writable){encoder.stdin.write(frame);frames++}},100);
 p.setDefaultTimeout(10000);
 await p.route("**/*",r=>new URL(r.request().url()).origin==="http://127.0.0.1:8763"?r.continue():r.abort());
 p.on("pageerror",e=>errors.push(e.message));
 p.on("response",r=>{if(r.status()>=400)errors.push(r.status()+" "+new URL(r.url()).pathname)});
 const click=async(a,k)=>p.locator('[data-act="'+a+'"]'+(k==null?"":'[data-k="'+k+'"]')).first().click();
 const wait=s=>p.locator(s).first().waitFor({timeout:30000});
 const fill=(id,v)=>p.locator("#"+id).fill(v);
 const go=async i=>{await p.locator("nav button").nth(i).click();await wait('main[data-ready="'+i+'"]')};
 const get=async route=>{let r=await p.request.get("http://127.0.0.1:8763/api/"+route);assert(r.ok());return r.json()};
 const shot=async(name,action)=>{
   await p.waitForTimeout(550);
   const problems=await p.locator(".error").allTextContents();assert.deepEqual(problems,[]);
   const bounds=await p.evaluate(()=>["body","main","aside","header"].map(s=>{const e=document.querySelector(s);return[s,e.clientWidth,e.scrollWidth]}));
   await p.screenshot({path:dest("12_完整工作台截图",name+".png")});
   steps.push({name,action,bounds});console.log(name,bounds.filter(a=>a[2]>a[1]+4))
 };
 let ok=false;
 try{
  await p.goto("http://127.0.0.1:8763/?demo=1");await wait("#editor");
  await go(0);await click("project");const space="联合验收-"+stamp;
  await fill("name",space);await fill("client","本机研究演示");await click("submit");
  await p.locator("dialog").waitFor({state:"hidden"});
  await click("new");await fill("name","示例原件");await click("submit");await wait("#editor");
  const input=fs.readFileSync("configs/studio_flow_sample.md","utf8").trim();
  await p.locator("#file").setInputFiles({name:"澄江图书馆.md",mimeType:"text/markdown",buffer:Buffer.from(input)});
  await p.getByRole("heading",{name:"澄江图书馆.md",exact:true}).waitFor();
  await click("editQueries");await fill("targets","自习室预约\n资料阅览");await click("submit");
  await p.locator("dialog").waitFor({state:"hidden"});
  await click("save");await p.getByText("已保存 v1",{exact:true}).waitFor();
  await fill("editor",input+"\n草稿核对");await click("undoText");assert.equal(await p.locator("#editor").inputValue(),input);await click("redoText");await click("undoText");await click("index");await wait("#editor");await shot("01a_三栏文章编辑","新建研究项目，导入 Markdown，保存两个目标查询");
  await go(2);await shot("01b_完整诊断","读取 20 项特征和原文事实线索");
  await click("go",1);await wait("#editor");await click("versions");await click("restore",0);await click("save");await p.getByText("已保存 v2",{exact:true}).waitFor();await go(15);await click("flowPlan");await wait('[data-act=flowRun]');await shot("02_审批计划","按查询和已保存版本生成待审多步计划");
  await click("flowRun");await wait(".compare2");
  await shot("03a_逐字修改","查看逐字差异和逐轮安全裁决");
  await click("inspectRound",2);await shot("04a_第二轮","检查第二轮修改");
  await click("inspectRound",5);await shot("04b_第五轮","检查动态依赖及剩余预算");
  await p.getByText("局部指标与查询变化").scrollIntoViewIfNeeded();await shot("04c_收益观测","比较原稿与候选的研究指标及缺测维度");
  const qs="?space="+encodeURIComponent(space);
  const runs=await get("flow/runs"+qs+"&name="+encodeURIComponent("澄江图书馆.md"));
  assert.equal(runs[0].rounds.length,5);write("06_收益与安全裁决","article_runs.json",runs);
  await fill("flowNote","人工操作演练 · 仅接受已核验的标题层级修改");await click("flowAccept",5);
  await wait("#editor");await click("versions");await click("restore",1);await click("save");
  await p.getByText("已保存 v4",{exact:true}).waitFor();assert.equal((await p.locator("#editor").inputValue()).trim(),input);await click("versions");
  await shot("03b_审核与版本回退","接受五轮安全结果，恢复 v2 并追加 v4");
  for(const ext of ["md","html","docx"]){
   await click("exportDoc");await p.selectOption("#fileType",ext);const dl=p.waitForEvent("download");await click("submit");await (await dl).saveAs(dest("06_收益与安全裁决","版本回退."+ext))
  }
  await go(16);await wait("#verdict .tag");await click("rGroup",0);await wait("#ast .logic .logic");
  await click("saveRule");await wait("[data-act=loadRule]");await shot("05_候选策略","创建嵌套表达式并模拟后保存至隔离区");
  await go(17);await click("addScope");await click("submit");await wait("[data-act=drift]");await click("drift");await p.getByText("DRIFT_REVIEW",{exact:true}).first().waitFor();
  await shot("06_漂移工单","在独立作用域投放合成漂移，读取检测结果与复核工单");
  await go(9);await shot("07a_历史实验","读取原有五组历史实验和费用汇总");
  await go(18);await shot("07b_历史收益","对照 112 份历史安全与收益门控");
  await go(19);await shot("08a_待审核池","检查历史审核池，未产生历史标签");await click("rvDemo");await wait("#rvLabel");await shot("08b_独立审阅","只在隔离流程演练中逐项标注");
  for(const [who,idx] of [["甲",1],["乙",2],["裁决",1]]){
   if(who!=="甲"){await click("rvSwitch",who);await wait("#rvLabel")}
   for(const item of await p.locator("#rvTask select:not(#rvList),aside select").all()){
    const id=await item.getAttribute("id");
    await item.selectOption({index:id==="rvLabel"?idx:id==="rvQuality"?3:id.startsWith("rvAxis")?2:1});
   }
   await fill("rvWhy","独立演练，按示例原句核对条件与数值。");const res=p.waitForResponse(r=>r.url().endsWith("/api/review2/submit"));await click("rvSubmit");assert((await res).ok());
   await p.locator("#rvSubmit").waitFor({state:"hidden"});
  }
  await click("rvReport");await wait("[data-act=rvDownload]");await shot("08c_分歧裁决","两份独立演练判断不一致，经裁决后展示统计");
  await go(21);await click("lbTrain");await wait("[data-act=lbShadow]");await click("lbShadow","shadow");
  await fill("lbActor","研究演练员");await fill("lbReason","仅比较合成留出集，不参与正式决策");await click("submit");await p.locator("dialog").waitFor({state:"hidden"});
  await shot("09_影子学习","检查业务样本资格及合成训练，并选择研究影子版本");
  await go(20);await click("lbPreview");await wait("#lbArms input");await p.check("#lbReg");await shot("10a_预注册","实验向导检查数据集、研究臂和主指标");
  await click("lbRun");await wait("[data-act=lbOut]");await shot("10b_配对统计","通过租约队列运行实验并读取文章族配对统计");
  for(const ext of ["json","csv","md","tex","svg","pdf","png"]){const dl=p.waitForEvent("download");await click("lbOut",ext);await (await dl).saveAs(dest("09_实验控制台","配对结果."+ext))}
  await go(22);await p.check("#obConfirm");await click("obAdd");await wait("#obMsg .tag");await shot("11_观测导入","核对历史元数据，隔离导入八平台共 16 个合成快照");
  await go(23);await p.check("#drCheck");await click("drBackup");await p.getByText("已完成备份",{exact:true}).waitFor({timeout:60000});await wait("[data-act=drRestore]");
  await p.check("#drCheck");await click("drRestore",0);await p.getByText("恢复核对一致",{exact:true}).waitFor({timeout:45000});await shot("12_独立恢复","完整本机快照在新库恢复，核对版本和文件");
  const dl=p.waitForEvent("download");await click("drExport");await (await dl).saveAs(dest("14_数据库与恢复","独立恢复.json"));
  for(let i=0;i<24;i++){await go(i);assert.equal(await p.locator(".error").count(),0)}
  assert.deepEqual(errors,[]);ok=true;
 }catch(e){console.error(e.message.slice(0,390),errors,await p.locator(".error").allTextContents());console.error((await p.locator("main").innerText()).slice(0,180));throw e}
 finally{
  clearInterval(timer);await cdp.send("Page.stopScreencast");encoder.stdin.end();
  const rc=await finish;
  console.log("video",rc,frames);
  ok=ok&&rc===0&&frames>80;
  write(qa,ok?"浏览器.json":"浏览器失败-"+stamp+".json",{browser:browser.version(),steps,errors,ok,frames,frameRate:10});
  await context.close();await browser.close();
  assert(ok);
 }
}
test().catch(e=>{console.error(e.message.slice(0,300));process.exitCode=1})
