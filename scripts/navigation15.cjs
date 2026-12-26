// Chromium regression against two synthetic acceptance projects. All writes intercepted.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const {chromium} = require("playwright");
const origin = "http://127.0.0.1:8763";
const [folder, label = "after"] = process.argv.slice(2);
assert(folder && /^[a-z0-9_-]+$/i.test(label));
const out = path.join(folder, label + ".json");
assert(!fs.existsSync(out), "Choose a new run label");
fs.mkdirSync(folder, {recursive:true});
const evidence={engine:"Chromium", data:"Two local synthetic projects with distinct in-browser sentinel texts", backendWrites:0, cases:[]};
function deferred(){
 let release;
 const done = new Promise(resolve=>release=resolve);
 return {release,done};
}
async function suite(){
 const browser = await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 try{
 const p=await browser.newPage({viewport:{width:1460,height:950}});
 p.setDefaultTimeout(7000);
 const boot=await (await p.request.get(origin+"/api/bootstrap")).json();
 const chosen=boot.projects.filter(x=>/^联合验收-\d+$/.test(x.name)).slice(-2);
 assert.equal(chosen.length,2);
 const [a,b]=chosen.map(x=>x.name);
 const ids=[a,b];
 const marker=s=>"图书馆 · 隔离测试 "+(s===a?"A":"B");
 const writes=[], errors=[];
 let confirmations=0, realFixture=false, decline=false, imports=0, articleName="";
 let hold=null, fail=false, draftPatch=null, baseDoc=null;
 const pause=match=>{
   const gate={match,hit:deferred(),send:deferred(),sent:deferred()};
   hold=gate;return gate;
 };
 const resume=async gate=>{
   gate.send.release();await gate.sent.done;
   await p.waitForFunction(()=>window.pending15===0);
   await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 };
 function record(name,pass,detail={}){
   evidence.cases.push({name,pass,...detail});console.log(name,pass);
 }
 let historyReads=0,historyLists=0,paginateHistory=false,scopeCalls=0,broadResearchCalls=0;
 const draftPosts=[];
 const flowWrites=[];
 const simulatedRun=id=>({execution_id:id,revision:baseDoc.revision,algorithm:"AUTO",original:"原稿",best:0,rejected:[],rounds:[],counts:{text_edits:0,simulated_nodes:1,replans:0,evaluated:0,model_calls:0}});
 let recommendation=null;
 function testRun(id){
   const run=simulatedRun(id);
   if(recommendation===null)return run;
   run.best=recommendation;
   run.rounds=["候选第一轮","候选第二轮"].map((text,i)=>({
     id:"step"+i,name:"实验候选",verdict:"PASS",remaining:1-i,
     diff:[["replace",i===0?"原稿":"候选第一轮",text]],
     reward:{base:{},current:{},delta:{},local_gain:i===0&&recommendation===1?0.25:-0.15},
     issues:[],blocks:1,plan:{},
   }));
   return run;
 }
 p.on("pageerror",e=>errors.push(e.name));
 p.on("dialog",d=>{confirmations++;return decline?d.dismiss():d.accept()});
 await p.addInitScript(s=>{
   localStorage.setItem("geoProject",s);
   window.pending15=0;
   window.importReadSizes=[];
   const readBuffer=File.prototype.arrayBuffer;
   File.prototype.arrayBuffer=function(...args){
     window.importReadSizes.push(this.size);
     return readBuffer.apply(this,args);
   };
   const client=window.fetch;
   window.fetch=async(...args)=>{
     window.pending15++;
     try {
       const res=await client(...args);
       await res.clone().arrayBuffer();
       return res;
     } finally { window.pending15-- }
   };
 },a);
 await p.route("**/*",async r=>{
   const req=r.request(),u=new URL(req.url()),verb=req.method(),url=u.pathname;
   if(u.origin!==origin)return r.abort();
   if(verb==="GET"&&!url.startsWith("/api/"))return r.continue();
   const s=u.searchParams.get("space");
   if(s!==null&&!ids.includes(s))return r.abort();
   const post=verb==="POST"?req.postDataJSON():{};
   const gate=hold?.match(url,s,verb,post)?hold:null;
   if(gate)hold=null;
   async function reply(args){
     if(gate){gate.hit.release();await gate.send.done}
     try{await r.fulfill(args)}finally{gate?.sent.release()}
   }
   if(url==="/api/research2"&&verb==="GET")broadResearchCalls++;
   if(!realFixture && url==="/api/research2/scope-options"&&verb==="GET"){
     scopeCalls++;
     return reply({json:[{key:"range-demo",platform:"测试平台",product:"测试产品",label:"测试范围"}]});
   }
   if(!realFixture && url==="/api/flow/run-history"&&verb==="GET"){
     historyLists++;
     const after=u.searchParams.get("after");
     const row=testRun(after?"后续存档":"历史存档");
     return reply({json:{items:[{execution_id:row.execution_id,revision:row.revision,algorithm:row.algorithm,rounds:row.rounds.length}],next:paginateHistory&&!after?row.execution_id:null}});
   }
   if(!realFixture && url==="/api/flow/run"&&verb==="GET"){
     historyReads++;
     return reply({json:testRun(u.searchParams.get("execution_id"))});
   }
   if(!realFixture && url==="/api/flow/plan"&&verb==="POST"){
     const id=post.queries[0]+"-"+post.budget;
     return reply({json:{execution_id:id,report:{operations:["one"],algorithm:"AUTO",nodes:1,cost:1},actions:[{id:"one",title:id,target:"示例",gain:1}],evidence:[],paused:[],excluded:[],model:"本机"}})
   }
   if(!realFixture && url==="/api/flow/run"&&verb==="POST"){
     flowWrites.push(post.plan);
     return reply({json:testRun(post.plan)})
   }
   if(url==="/api/import"&&verb==="POST"){
     assert(ids.includes(post.space));imports++;
     if(post.data.length>16000000) return reply({status:422,json:{detail:"文件超过 12 MB，请拆分后导入"}});

     return reply({json:{text:Buffer.from(post.data,"base64").toString("utf8"),format:post.format}});
   }
   if(url==="/api/bootstrap"&&verb==="GET")return reply({json:{...boot,projects:chosen}});
   if(url==="/api/project"&&verb==="GET"){
     if(fail&&s===b)return reply({status:503,json:{detail:"临时读取失败"}});
     const fixture=await (await r.fetch()).json();
     assert(fixture.articles.length);
     if(realFixture)return reply({json:fixture});
     fixture.articles=fixture.articles.slice(0,1);
     articleName=fixture.articles[0].name;
     fixture.articles[0].body.text="# "+marker(s)+"\n\n仅供复测。";
     fixture.articles[0].body.query=marker(s);
     fixture.articles[0].body.frozen=[];
     delete fixture.articles[0].body.queries;
     baseDoc={...fixture.articles[0].body,revision:fixture.articles[0].revision};
     return reply({json:fixture});
   }
   if(url==="/api/flow/draft"&&verb==="GET")return reply({json:[{revision:s===a?2:7,body:draftPatch?{...baseDoc,...draftPatch}:{revision:-1}}]});
   if(verb==="GET")return gate?reply({response:await r.fetch()}):r.continue();
   if(verb==="POST"&&(url==="/api/diagnose"||realFixture&&["/api/plan","/api/verify","/api/research2/dsl"].includes(url)&&!post.save&&ids.includes(post.space)))return reply({response:await r.fetch()});
   if(verb==="POST"&&["/api/flow/draft","/api/save"].includes(url)){
     if(url==="/api/flow/draft"){
       draftPosts.push(post);
       if(post.text.endsWith("新稿保存故障"))return reply({status:409,json:{detail:"合成冲突"}});
     }
     writes.push({kind:url,project:ids.indexOf(post.space),source:ids.findIndex(x=>(post.text||post.body?.text||"").includes(marker(x))),base:post.base});
     return reply({json:post.space===a?44:8});
   }
   return r.abort();
 });
 const change=async s=>p.locator("#project").evaluate((el,s)=>{el.value=s;el.dispatchEvent(new Event("change"))},s);
 const go=k=>p.locator('nav button[data-k="'+k+'"]').click();
 const click=k=>p.locator('[data-act="'+k+'"]').first().click();
 const editor=p.locator("#editor");
 const ready=async s=>p.waitForFunction(({s,t})=>document.querySelector("footer")?.innerText.includes(s)&&document.querySelector("#editor")?.value.includes(t),{s,t:marker(s)});
 async function load(){
   fail=false;
   await p.goto(origin+"/");await ready(a);await p.waitForFunction(()=>window.pending15===0);
 }
 await load();
 let gate=pause((u,s)=>u==="/api/project"&&s===b);
 await change(b);await gate.hit.done;
 await change(a);await p.waitForFunction(()=>window.pending15<=1);
 await resume(gate);
 const selected=await p.inputValue("#project");
 const text=await editor.inputValue();
 record("out_of_order_project",selected===a&&text.includes(marker(a)),{selector:ids.indexOf(selected),article:ids.findIndex(s=>text.includes(marker(s)))});
 await load();fail=true;await change(b);
 await p.waitForSelector(".error");
 const oldSelected=await p.inputValue("#project");
 await click("save");await p.waitForFunction(()=>window.pending15===0);
 const attempt=writes.at(-1);
 record("failed_switch_keeps_owner",oldSelected===a&&attempt?.project===0&&attempt?.source===0,{selector:ids.indexOf(oldSelected),attempt});
 await load();
 gate=pause((u,s,v)=>u==="/api/flow/draft"&&v==="POST");
 await editor.fill("# "+marker(a)+"\n\n草稿甲");await click("keepDraft");await gate.hit.done;
 await change(b);await ready(b);await p.waitForFunction(()=>window.pending15<=1);
 await resume(gate);
 await editor.fill("# "+marker(b)+"\n\n草稿乙");await click("keepDraft");await p.waitForFunction(()=>window.pending15===0);
 const draft=writes.at(-1);
 record("old_draft_revision",draft?.project===1&&draft?.source===1&&draft?.base===7,{draft});
 await load();
 gate=pause(u=>u==="/api/research2");
 await go(16);await gate.hit.done;await go(1);await ready(a);await resume(gate);
 record("stale_async_page",await editor.count()===1&&await p.locator("#ast").count()===0);
 await load();
 gate=pause(u=>u==="/api/system");
 await go(14);await gate.hit.done;await go(2);await p.waitForSelector('main[data-ready="2"]');await resume(gate);
 record("stale_system_page",await p.locator("main h1").first().innerText()==="文章诊断");
 await load();
 gate=pause((u,s,v)=>u==="/api/save"&&v==="POST");
 await editor.fill("# "+marker(a)+"\n\n新版本甲");await click("save");await gate.hit.done;
 await editor.fill("# "+marker(a)+"\n\n新版本乙");await resume(gate);
 const laterVisible=(await editor.inputValue()).endsWith("新版本乙");
 const beforeSwitch=confirmations;
 await change(b);await ready(b);
 record("edit_during_save_keeps_dirty",laterVisible&&confirmations===beforeSwitch+1,{laterVisible,confirmations:confirmations-beforeSwitch});
 await load();
 for(const field of ["editor","query","format","failure"]){
   await load();
   const start=draftPosts.length;
   await editor.fill("# "+marker(a)+"\n\n离页前快照");
   gate=pause((u,s,v)=>u==="/api/flow/draft"&&v==="POST");
   await go(0);await gate.hit.done;
   if(field==="query")await p.locator("#query").fill("离页时改查询");
   else if(field==="format")await p.selectOption("#format","text");
   else await editor.fill("# "+marker(a)+"\n\n"+(field==="failure"?"新稿保存故障":"离页时追加"));
   const expected=await p.evaluate(()=>({text:document.querySelector("#editor").value,query:document.querySelector("#query").value,format:document.querySelector("#format").value}));
   await resume(gate);
   const lastPost=draftPosts.at(-1),n=draftPosts.length-start;
   const current=Object.keys(expected).every(k=>lastPost[k]===expected[k]);
   const safe=field==="failure"?(await editor.count()===1&&(await editor.inputValue())===expected.text&&await p.locator(".error").count()===1):await p.locator('main[data-ready="0"]').count()===1;
   record("leave_during_draft_"+field,current&&safe&&n===2&&lastPost.base===44,{current,safe,writes:n});
 }
 await load();
 const together=draftPosts.length;
 await editor.fill("# "+marker(a)+"同时存稿和离页");
 gate=pause((u,s,v)=>u==="/api/flow/draft"&&v==="POST");
 await click("keepDraft");await gate.hit.done;await go(0);await resume(gate);
 record("coalesce_draft_and_departure",draftPosts.length===together+1&&await p.locator('main[data-ready="0"]').count()===1,{writes:draftPosts.length-together});
 await load();
 const pendingStart=draftPosts.length;
 await editor.fill("# "+marker(a)+"\n\n手工保存");
 gate=pause((u,s,v)=>u==="/api/flow/draft"&&v==="POST");
 await click("keepDraft");await gate.hit.done;await editor.fill("手工保存期间输入");await resume(gate);
 const misleading=(await p.locator("footer").innerText()).includes("草稿已保存");
 record("draft_ack_matches_current",!misleading&&draftPosts.length===pendingStart+1,{misleading});
 await load();
 const submitted=()=>writes.filter(x=>x.kind==="/api/save").length;
 const startCount=submitted();
 gate=pause((u,s,v)=>u==="/api/save"&&v==="POST");
 await editor.fill("# "+marker(a)+"\n\n保存第一段");
 await click("save");await gate.hit.done;
 await editor.fill("# "+marker(a)+"\n\n保存中追加");
 await p.keyboard.press("Control+s");await p.keyboard.press("Control+s");
 await p.waitForFunction(()=>window.pending15===1);
 await resume(gate);
 await p.waitForFunction(()=>document.querySelector("footer")?.innerText.includes("已保存"));
 const commits=submitted()-startCount;
 record("save_shortcut_dedup",commits===1&&(await editor.inputValue()).endsWith("保存中追加"),{commits});
 const last=submitted();
 await p.keyboard.press("Control+s");await p.waitForFunction(()=>window.pending15===0);
 record("next_save_enabled",submitted()===last+1);
 const choose=async (text,name="导入.md")=>p.locator("#file").setInputFiles({name,mimeType:"text/markdown",buffer:Buffer.from(text)});
 await load();
 gate=pause(u=>u==="/api/import");
 await choose("第一份导入");await gate.hit.done;
 await editor.fill("导入等待期间新写的稿件");await resume(gate);
 record("edit_during_import",(await editor.inputValue())==="导入等待期间新写的稿件");
 await load();await editor.fill("已修改待保存");decline=true;
 const asked=confirmations,prior=imports;
 await choose("放弃导入");
 await p.waitForFunction(n=>window.pending15===0&&(!document.querySelector("#file")?.value||document.querySelector("#editor")?.value!==n),"已修改待保存");
 decline=false;
 record("decline_import",confirmations===asked+1&&prior===imports&&(await editor.inputValue())==="已修改待保存");
 await load();gate=pause(u=>u==="/api/import");
 await choose("先选文件");await gate.hit.done;
 await choose("后选文件","后选.md");
 await p.waitForFunction(()=>document.querySelector("#editor")?.value==="后选文件");
 await resume(gate);
 record("later_file_wins",(await editor.inputValue())==="后选文件");
 await load();
 gate=pause(u=>u==="/api/import");
 await choose("先选先到");await gate.hit.done;
 const second=pause(u=>u==="/api/import");
 await choose("后选后到","后到.md");await second.hit.done;
 gate.send.release();await gate.sent.done;await p.waitForFunction(()=>window.pending15===1);
 await resume(second);
 record("later_file_wins_in_order",(await editor.inputValue())==="后选后到");
 await load();
 gate=pause(u=>u==="/api/import");
 await choose("导入覆盖查询");await gate.hit.done;
 await p.locator("#query").fill("刚输入的查询");await resume(gate);
 record("query_during_import",(await p.inputValue("#query"))==="刚输入的查询"&&(await editor.inputValue()).includes(marker(a)));
 await load();
 await editor.fill("确认前的原稿");
 const count=confirmations;
 const pick=p.waitForEvent("filechooser");await click("upload");
 await (await pick).setFiles({name:"正式导入.md",mimeType:"text/markdown",buffer:Buffer.from("确认后选取的材料")});
 await p.waitForFunction(()=>document.querySelector("#editor")?.value==="确认后选取的材料");
 record("ask_once_at_selection",confirmations===count+1);
 await load();
 await choose("同名文件另存",articleName);
 await p.waitForFunction(()=>document.querySelector("#editor")?.value==="同名文件另存");
 record("same_name_preserves_old", (await p.locator("main h1").first().innerText()).includes(articleName+" (2)"));
 for(const [key,patch] of Object.entries({
   query:{query:"查询修订"},more:{queries:[marker(a),"草稿第二问"]},format:{format:"text"},frozen:{frozen:[[0,1]]}
 })){
   draftPatch=patch;
   await load();await p.waitForSelector('main[data-ready="1"]');
   await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
   const offered=await p.locator("[data-act=loadDraft]").count();
   let restored=false;
   if(offered){
     await click("loadDraft");
     await p.waitForSelector('main[data-ready="1"]');
     await p.waitForFunction(()=>window.pending15===0);
     const content=await p.locator("main").innerText();
     restored=key==="query"?await p.inputValue("#query")==="查询修订":
          key==="more"?content.includes("草稿第二问"):
          key==="format"?await p.inputValue("#format")==="text":content.includes("1 处冻结");
   }
   record("recover_only_"+key,!!offered&&restored);
 }
 draftPatch=null;
 for(const field of ["focusQs","steps","history"]){
   await load();await go(15);await p.waitForSelector("#focusQs");
   await p.locator("#focusQs").fill("原先计划");
   gate=pause(u=>u==="/api/flow/plan");
   await click("flowPlan");await gate.hit.done;
   if(field==="history")await click("oldRun");
   else await p.locator("#"+field).fill(field==="steps"?"2":"后续查询");
   await resume(gate);
   const stale=await p.locator("[data-act=flowRun],[data-act=oneStep]").count();
   if(stale) {await click("flowRun");await p.waitForFunction(()=>window.pending15===0)}
   record("stale_plan_"+field,stale===0&&(field!=="history"||await p.locator("[data-act=runExport]").count()===1),{stale});
 }
 await p.locator("#focusQs").fill("新参数");
 await click("flowPlan");await p.waitForSelector("[data-act=flowRun]");await click("flowRun");
 await p.waitForSelector("[data-act=runExport]");
 record("approval_only_for_fresh_plan",flowWrites.length===1&&flowWrites[0]==="新参数-7",{approvalCount:flowWrites.length});
 await p.locator("#focusQs").fill("计划甲");
 await click("flowPlan");await p.waitForSelector("[data-act=flowRun]");
 await p.locator("#steps").evaluate(e=>e.value="3");
 await click("oneStep");await p.waitForFunction(()=>window.pending15===0);
 record("approval_rechecks_values",flowWrites.length===1&&await p.locator("[data-act=flowRun]").count()===0);
 await load();await go(15);await p.waitForSelector("#focusQs");
 await p.locator("#focusQs").fill("只执行一次");
 await click("flowPlan");await p.waitForSelector("[data-act=flowRun]");
 gate=pause(u=>u==="/api/flow/run");
 await click("flowRun");await gate.hit.done;await click("oneStep");
 await p.waitForFunction(()=>window.pending15===1);
 await p.locator("#steps").fill("6");await resume(gate);
 record("competing_approvals",flowWrites.length===2&&await p.locator("[data-act=runExport]").count()===0,{sent:flowWrites.length-1});
 await click("flowPlan");await p.waitForSelector("[data-act=flowRun]");
 gate=pause(u=>u==="/api/flow/plan");
 await click("flowPlan");await gate.hit.done;
 const retired=await p.locator("[data-act=flowRun]").count()===0;
 await resume(gate);
 record("retire_plan_during_replan",retired&&await p.locator("[data-act=flowRun]").count()===1);
 for(const best of [0,1]){
   recommendation=best;
   await load();await go(15);await p.waitForSelector("#focusQs");
   await click("flowPlan");await p.waitForSelector("[data-act=flowRun]");
   await click("flowRun");await p.waitForSelector(".compare2");
   const current=()=>p.locator(".compare2 section > div").last().innerText();
   const shown=(await current()).trim();
   const expected=best===0?"原稿":"候选第一轮";
   const approvals=()=>p.locator("[data-act=flowAccept]");
   const offered=await approvals().evaluateAll(xs=>xs.map(x=>Number(x.dataset.k)));
   record("recommendation_default_"+best,shown===expected&&offered.join(",")===(best?"1":""),{shown,offered});
   await p.locator('[data-act=inspectRound][data-k="2"]').first().click();
   const selected=await approvals().evaluateAll(xs=>xs.map(x=>Number(x.dataset.k)));
   record("manual_round_choice_"+best,(await current()).trim()==="候选第二轮"&&selected.join(",")==="2",{selected});
   await load();await go(15);await p.waitForSelector("#focusQs");await click("oldRun");
   record("historical_recommendation_"+best,(await current()).trim()===expected);
 }
 recommendation=null;
 await load();
 paginateHistory=true;
 const readsBeforeHistory=historyReads,listsBefore=historyLists;
 const beforePicker=scopeCalls,beforeResearch=broadResearchCalls;
 await go(15);await p.waitForSelector("#focusQs");
 const lazy=historyReads===readsBeforeHistory;
 const optionText=await p.locator('#flowScope option[value="range-demo"]').textContent({timeout:2500}).catch(()=>null);
 record("flow_scope_picker_is_lightweight",scopeCalls===beforePicker+1&&broadResearchCalls===beforeResearch&&optionText==="测试平台 · 测试产品 · 测试范围",{picker:scopeCalls-beforePicker,broad:broadResearchCalls-beforeResearch});
 await click("moreHistory");await p.waitForFunction(()=>document.querySelectorAll("[data-act=oldRun]").length===2);
 const later=historyLists===listsBefore+2&&historyReads===readsBeforeHistory&&await p.locator("[data-act=moreHistory]").count()===0;
 await p.locator("[data-act=oldRun]").last().click();await p.waitForSelector("[data-act=runExport]");
 record("history_paged_and_lazy",lazy&&later&&historyReads===readsBeforeHistory+1,{listCalls:historyLists-listsBefore,detailCalls:historyReads-readsBeforeHistory});
 await load();await go(15);await p.waitForSelector("#focusQs");
 gate=pause((u,s,v)=>u==="/api/flow/run"&&v==="GET");
 await click("oldRun");await gate.hit.done;
 await click("flowPlan");await p.waitForSelector("[data-act=flowRun]");
 await resume(gate);
 record("stale_history_cannot_replace_plan",await p.locator("[data-act=flowRun]").count()===1&&await p.locator("[data-act=runExport]").count()===0);
 paginateHistory=false;await load();
 const countBeforeLarge=imports;
 const original=await editor.inputValue();
 await choose(Buffer.alloc(12000001,65),"文件超限.md");
 await p.locator("main .error").waitFor();
 const largeReads=await p.evaluate(()=>window.importReadSizes.filter(n=>n>12000000).length);
 record("large_file_rejected_before_read",largeReads===0&&imports===countBeforeLarge&&await editor.inputValue()===original,{largeReads,requests:imports-countBeforeLarge});
 realFixture=true;fail=false;
 await p.goto(origin+"/");await p.waitForSelector('main[data-ready="1"]');
 const failedPages=[];
 for(let i=0;i<24;i++){
   await go(i);
   try {await p.waitForSelector('main[data-ready="'+i+'"]',{timeout:5000})}
   catch {failedPages.push(i);continue}
   if(await p.locator(".error").count())failedPages.push(i);
 }
 record("readonly_pages",failedPages.length===0,{visited:24,failedPages});
 const staging=await (await p.request.get(origin+"/api/dr2")).json();
 const panel=p.locator("#stagingStatus");
 const review=staging.import_staging;
 record("staging_count_visible",review?.status==="OK" && await panel.getByText("超过 24 小时",{exact:true}).count()===1, {review});
 record("uncaught_errors",errors.length===0,{errors});
 }finally{await browser.close()}
 evidence.passed=evidence.cases.filter(x=>x.pass).length;
 fs.writeFileSync(out,JSON.stringify(evidence,null,2),"utf8");
 if(evidence.passed!==evidence.cases.length)process.exitCode=1;
}
suite().catch(e=>{console.error(e.stack.slice(0,380));process.exitCode=1});
