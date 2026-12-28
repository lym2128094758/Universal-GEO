"""Exercise review navigation in an ephemeral Chromium profile. No voting."""

import os
import subprocess
import sys
from pathlib import Path

SCRIPT = r"""
const {chromium}=require('playwright'),fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
(async()=>{
const browser=await chromium.launch({executablePath:process.env.GEO_CHROMIUM,headless:true,args:['--disable-gpu']});
try{
const p=await browser.newPage({viewport:{width:1320,height:980}}),errors=[],requests=[];
const [url,out]=process.argv.slice(1);
p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(!r.url().startsWith("file:"))requests.push(r.url())});
const narrow=async()=>{await p.setViewportSize({width:375,height:830});assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);await p.setViewportSize({width:1320,height:980})};
await p.goto(url);await narrow();await p.fill('#who','QA-empty-A');await p.click('#begin');
for(const n of ['5','10','30','102']){
 await p.selectOption('#count',n);await p.click('#begin');assert.ok((await p.innerText('#progress')).includes(' / '+n+' '));assert.ok((await p.innerText('#left')).length>10)
}
await p.click('summary');assert.ok((await p.innerText('#source')).length>10);
await p.click('#save');assert.ok((await p.innerText('#status')).includes('空白'));
await p.click('#next');let left=await p.innerText('#left');
const ev=p.waitForEvent('download');await p.click('#export');const file=await ev;const obj=JSON.parse(fs.readFileSync(await file.path(),'utf8'));assert.deepEqual(obj.ratings,{});
await p.reload();await p.fill('#who','QA-empty-B');await p.click('#begin');assert.ok((await p.innerText('#progress')).includes('第 1 '));
await p.fill('#who','QA-empty-A');await p.click('#begin');assert.equal(await p.innerText('#left'),left);
p.on('dialog',d=>d.accept());await p.setInputFiles('#load',await file.path());await p.waitForFunction(()=>document.getElementById("count").value==="102");
assert.equal(await p.inputValue('#f0'),'');assert.equal(await p.inputValue('#reason'),'');assert.deepEqual(errors,[]);assert.deepEqual(requests,[]);
await narrow();await p.screenshot({path:path.join(out,"blank-review-local.png")});
fs.writeFileSync(path.join(out,'review-proof.json'),JSON.stringify({mobile_width:375,overflow:0,groups:obj.flip.length,sizes:[5,10,30,102],resume:true,independent:true,export_import:true,blank:true,ratings:0,errors,requests}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""


def verify(page, dest):
    dest.mkdir(exist_ok=True, parents=True)
    subprocess.run(
        [
            os.environ["GEO_BROWSER_NODE"],
            "-e",
            SCRIPT,
            page.resolve().as_uri(),
            str(dest),
        ],
        check=True,
        timeout=100,
    )


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
