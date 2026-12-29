"""Execute a real Chromium smoke test for generated local exhibits. No network or server."""

import argparse
import os
import subprocess
from pathlib import Path

JS = r"""
const {chromium}=require("playwright"),fs=require("node:fs"),assert=require("node:assert/strict");
(async()=>{
 const [reader,chart,out]=process.argv.slice(1);
 const browser=await chromium.launch({headless:true,executablePath:process.env.GEO_CHROMIUM||undefined});
 try{
 const page=await browser.newPage({viewport:{width:1360,height:940},offline:true});
 const errors=[],requests=[];page.on('pageerror',e=>errors.push(e.message));page.on("request",r=>{if(!r.url().startsWith("file:"))requests.push(r.url())});
 page.setDefaultTimeout(5000);
 await page.goto(reader);
 const txt=id=>page.locator("#"+id).textContent();
 const pick=async title=>{await page.getByRole("button",{name:title,exact:true}).click()};
 const n=await page.locator("#doc option").count();assert(n>4,JSON.stringify({errors,title:await page.title(),redirect:page.url().startsWith("file:")}));
 assert((await txt("left")).length>0);assert((await txt("right")).length>0);
 const original=await txt("left");
 assert(await page.locator("del,ins").count()>0);
 await pick("增删高亮");assert.equal(await page.locator("del,ins").count(),0);assert.equal(await txt("left"),original);
 await pick("增删高亮");await pick("展开全文");assert.equal(await page.locator("#left").evaluate(x=>getComputedStyle(x).maxHeight),"none");await pick("收起全文");
 await page.locator("#locate button").first().click();assert(await page.locator("#left mark").count()>0);
 await pick("清除定位");assert.equal(await page.locator("#left mark").count(),0);
 await page.locator("#prompt summary").click();assert((await page.locator("#web").inputValue()).length>50);
 await pick("复制指令");await page.waitForFunction(()=>document.querySelector("#copied").textContent.length>0);
 const copied=await txt("copied");
 await page.locator("#prompt summary").click();
 for(const v of ["B","C","short","program","STATIC","D","SINGLE","STRONG","E","final"]){await page.selectOption("#route",v);assert((await txt("right")).length>0)}
 await pick("有效改稿");assert((await txt("questions")).includes("严格引用 通过"));
 await pick("负收益");assert((await txt("questions")).includes("严格引用 未通过"));
 await pick("误拒摘录");assert((await txt("method")).includes("限定范围"));
 await pick("危险改稿");assert((await txt("verdict")).includes("阻断"));
 await pick("合理 NO_OP");assert.equal(await txt("left"),await txt("right"));
 await pick("长文");assert((await txt("left")).length>2000);
 await pick("恢复初始对照");assert.equal(await txt("left"),original);
 await page.screenshot({path:out+"/reader.png"});
 const narrow=async()=>{await page.setViewportSize({width:375,height:790});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))};
 await narrow();await page.screenshot({path:out+"/reader-mobile.png"});
 await page.setViewportSize({width:1360,height:940});await page.goto(chart);
 const first=await txt("bars");assert(first.includes("92.50%"));await page.selectOption("#budget","120");assert.notEqual(first,await txt("bars"));
 await page.selectOption("#scenario","strong");await page.selectOption("#metric","minimal");assert((await txt("bars")).includes("分母 4"));
 for(const [name,n] of [["切片与竞争",4],["长文双证据",6],["程序编辑",12],["安全门禁",3],["本机生成",7],["六引擎",6]]){
   await pick(name);assert.equal(await page.locator(".bar").count(),n);
   assert((await page.locator("#values").inputValue()).split("\n").length===n+1);
 }
 await page.screenshot({path:out+"/chart.png"});await narrow();await page.screenshot({path:out+"/chart-mobile.png"});
 assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
 const report={documents:n,article_options:10,charts:6,case_checks:5,copy_status:copied,widths:[1360,375],external_requests:requests.length,page_errors:errors.length,manual_approval:false,chromium:browser.version()};
 fs.writeFileSync(out+"/visual-browser.json",JSON.stringify(report,null,2)+"\n");console.log(JSON.stringify(report));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""


def run(root):
    files = [
        next(root.glob(f"{code}_*/index.html")).resolve().as_uri() for code in (33, 34)
    ]
    out = next(root.glob("33_*")) / "browser"
    out.mkdir(exist_ok=True)
    subprocess.run(
        [os.environ.get("GEO_BROWSER_NODE", "node"), "-e", JS, *files, str(out)],
        check=True,
        timeout=120,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    run(parser.parse_args().root)
