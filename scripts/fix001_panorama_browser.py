"""Headless Chromium acceptance for the local-only FIX-13 viewer."""

import os
import subprocess
import sys
from pathlib import Path

TEST = r"""
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright");
(async()=>{
 const dir=path.resolve(process.argv[1]);
 const browser=await chromium.launch({headless:true,args:["--disable-gpu"],executablePath:process.env.GEO_CHROMIUM});
 try{
  const page=await browser.newPage({viewport:{width:1450,height:1000}});
  const errors=[],external=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("request",req=>{if(!req.url().startsWith("file:"))external.push(req.url())});
  await page.route("**/*",r=>r.request().url().startsWith("file:")?r.continue():r.abort());
  await page.goto(pathToFileURL(path.join(dir,"index.html")).href);
  page.setDefaultTimeout(5000);
  await page.waitForSelector("#variant");
  const summary=await page.evaluate(()=>stats);
  const preview=process.argv[2]==="preview";
  if(!preview){assert.ok(summary.cases>=30);assert.equal(summary.reviews,summary.cases*3)}
  assert.equal(await page.locator("#list option").count(),summary.cases);
  const answerURL=new URL(page.url());answerURL.hash=(await page.evaluate(()=>rows[1].id))+"/rawGEO";
  await page.goto(answerURL.href);await page.waitForFunction(()=>$("variant").value==="rawGEO"&&$("list").value==="1");
  await page.fill("#search",await page.evaluate(()=>rows[1].id));
  assert.equal(await page.locator("#list option").count(),1);
  await page.selectOption("#variant","rawGEO");await page.click("#locate-ref");
  assert.ok(await page.locator("#left mark").count());
  await page.screenshot({path:path.join(dir,"evidence.png")});
  await page.click("#reset");await page.click("#next");await page.click("#prev");
  await page.selectOption("#panel","G");assert.ok(await page.locator("#list option").count());
  await page.selectOption("#level","2");assert.ok(await page.locator("#variant option").count());
  assert.ok(await page.evaluate(()=>Array.from($("variant").options).every(z=>z.textContent.startsWith("L2"))));
  await page.click("#reset");
  await page.selectOption("#op","E06");assert.ok(await page.evaluate(()=>$("variant").value.startsWith("candidate:")));
  await page.click("#down");assert.ok((await page.textContent("#position")).includes("/"));
  await page.locator("#checks summary").first().click();assert.ok(await page.locator("#checks details[open]").count());
  await page.click("#reset");await page.fill("#search","NO_SUCH_DOCUMENT_XYZ");assert.equal(await page.locator("#list option").count(),0);
  await page.click("#reset");await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(dir,"overview.png")});
  const result=await page.evaluate(()=>{
    let seen=0,variants=0,questions=0,unrun=0,comparisons=0,reviews=0;
    const full=id=>Array.from($(id).children).map(z=>Array.from(z.childNodes).slice(1).map(y=>y.textContent).join("")).join("\n");
    for(const [i,x]of rows.entries()){
      const menu=$("list");menu.value=String(i);menu.dispatchEvent(new Event("change"));
      const target=$("variant");
      for(const k of Object.keys(x.options)){
        target.value=k;target.dispatchEvent(new Event("change"));
        if(full("left")!==x.original||full("right")!==x.options[k])throw Error("text drift "+x.id+" "+k);
        const available=x.questions[0].results[k]!=null;
        if(!available)unrun++;
        if(available===$("ask").innerText.includes("没有独立作答"))throw Error("missingness");
        variants++;
      }
      for(const [j,q] of x.questions.entries()){
        document.querySelectorAll("[data-ask]")[j].click();$("locate-ref").click();
        if(Array.from(document.querySelectorAll("#left mark"),z=>z.textContent).join("")!==q.fact.replaceAll("\n",""))throw Error("reference drift "+x.id);
        for(const [n,a] of arms.entries()){
          const card=document.querySelectorAll(".answer")[n],y=q.results[a];
          if(card.querySelector("p").textContent!==(y.answer||"未作答")||card.querySelector("blockquote").textContent!==(y.quote||"无引文")||card.querySelectorAll(".indicator")[1].textContent!==(y.adopted?"严格引用":"未严格引用"))throw Error("answer drift "+x.id+" "+a);
          comparisons++;
        }
        questions++;
      }
      const count=document.querySelectorAll("#main .scroll tr").length;
      if(count)reviews+=count-1;
      seen++;
    }
    return {seen,variants,questions,unrun,comparisons,reviews};
  });
  assert.equal(result.seen,summary.cases);assert.equal(result.questions,summary.questions);
  assert.equal(result.comparisons,6*summary.questions);assert.equal(result.reviews,summary.reviews);
  assert.equal(result.variants,summary.candidates+6*summary.cases);
  await page.click("#rounds > summary");assert.equal(await page.locator("#steps > details").count(),12);
  await page.setViewportSize({width:390,height:820});await page.click("#reset");await page.evaluate(()=>window.scrollTo(0,0));
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2));
  await page.screenshot({path:path.join(dir,"mobile.png")});
  assert.deepEqual(external,[]);assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(dir,"browser-result.json"),JSON.stringify({...result,preview,errors,external},null,2));console.log(result);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


def run(path, *, preview=False):
    subprocess.run(
        [
            os.environ.get("GEO_BROWSER_NODE", "node"),
            "-e",
            TEST,
            str(path.resolve()),
            "preview" if preview else "full",
        ],
        check=True,
        timeout=300,
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), preview="--preview" in sys.argv[2:])
