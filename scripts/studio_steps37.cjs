// Only run with the disposable database test fixture.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path");
const {chromium}=require("playwright");
const [origin,out]=process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)&&new URL(origin).port!=="8763");
async function run(){
 const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true});
 const errors=[];
 try{
  const p=await browser.newPage({viewport:{width:1440,height:940}});
  p.setDefaultTimeout(8500);
  p.on("pageerror",e=>errors.push(e.name));
  p.on("response",r=>{if(r.status()>=400)errors.push([new URL(r.url()).pathname,r.status()])});
  await p.route("**/*",r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
  const click=key=>p.locator("[data-act="+key+"]").first().click();
  await p.goto(origin+"/");
  await p.selectOption("#project",{label:"研究草稿"});
  await p.locator('main [data-act="article"]').filter({hasText:"逐轮对照"}).first().click();
  await p.waitForSelector("#editor");
  const go=()=>p.locator('nav [data-k="15"]').click();
  await go();
  await p.waitForSelector("#focusQs");
  assert.equal((await p.inputValue("#focusQs")).split("\n").length,3);
  await click("flowPlan");await click("flowRun");
  await p.waitForSelector("#stepChange");
  await p.locator('[data-act=inspectRound][data-k="2"]').first().click();
  const panel=p.locator("#stepChange");
  const text=await panel.innerText();
  for(const t of ["本轮相对第 1 轮","实际费用未观测","相对原稿","2 / 3","热带雨林植物","0 / 3"])assert(text.includes(t),t);
  assert(!text.includes("NaN"));
  const row=await panel.locator("tr").filter({hasText:"热带雨林植物"}).locator("td").allTextContents();
  assert.deepEqual(row,["热带雨林植物","—","—","—","0 / 3","—"]);
  await panel.scrollIntoViewIfNeeded();
  await panel.screenshot({path:path.join(out,"本轮指标.png")});
  const dl=p.waitForEvent("download");
  await click("runExport");
  const data=JSON.parse(fs.readFileSync(await (await dl).path(),"utf8"));
  const rounds=data.rounds.map(x=>({step:x.step_change.local_gain,cumulative:x.reward.local_gain,paired:x.step_change.paired.query,total:x.step_change.total_queries,actual_cost:x.step_change.actual_cost}));
  assert(rounds.length>=2&&rounds.every(x=>x.paired===2&&x.total===3&&x.actual_cost===null));
  await p.locator('nav [data-k="1"]').click();await p.waitForSelector("#editor");
  await go();await click("oldRun");
  await p.locator('[data-act=inspectRound][data-k="2"]').first().click();
  assert.equal(await panel.innerText(),text);
  assert.deepEqual(errors,[]);
  const other=await browser.newPage();
  const source=await (await other.request.get(origin+"/api/project?space="+encodeURIComponent("研究草稿"))).json();
  const article=source.articles.find(a=>a.name==="逐轮对照");
  const draft={...article.body,space:"研究草稿",name:article.name,revision:article.revision,base:0,
               queries:[...article.body.queries,"另一窗口追加问题"]};
  const saved=await other.request.post(origin+"/api/flow/draft",{data:draft});
  assert.equal(saved.status(),200);
  const waiting=p.waitForResponse(r=>r.url().endsWith("/api/flow/feedback"));
  await click("flowAccept");
  const refused=await waiting;
  assert.equal(refused.status(),409);
  assert.match(await p.locator("main .error").innerText(),/核对待恢复的草稿/);
  await other.close();
  fs.writeFileSync(path.join(out,"逐轮复核.json"),JSON.stringify({rounds,unmatched:row,historyMatches:true,competingDraftStatus:refused.status(),errors},null,2),{flag:"wx"});
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e.stack.slice(0,600));process.exitCode=1});
