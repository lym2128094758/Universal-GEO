const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require("playwright");
const previewPort = process.env.GEO_RESEARCH_PREVIEW_PORT || "8791";
if (!["8791", "8792"].includes(previewPort)) throw new Error("unknown preview port");
const fixed = "http://127.0.0.1:" + previewPort;
async function run() {
  const [input, output] = process.argv.slice(2);
  const rows = JSON.parse(fs.readFileSync(input, "utf8"));
  const browser = await chromium.launch({ executablePath: process.env.GEO_CHROMIUM, headless: true });
  try {
    const passed = [];
    for (const row of rows) {
      const page = await browser.newPage();
      const exceptions = [];
      page.on("pageerror", e => exceptions.push(e.name));
      await page.route("**/*", route => new URL(route.request().url()).origin === fixed ? route.continue() : route.abort());
      await page.goto(fixed + "/");
      await page.locator("#project").selectOption({label:row.project});
      await page.locator('nav [data-k="0"]').click();
      await page.locator('main [data-act="article"]').filter({hasText:row.name}).click();
      const versions = await page.evaluate(async data => {
        const base = "/api/versions?space="+encodeURIComponent(data.project)+"&name="+encodeURIComponent(data.name);
        const response = await fetch(base);
        if (!response.ok) throw new Error("version API");
        return response.json();
      }, row);
      assert.deepEqual(versions.map(r=>r.revision),[2,1]);
      assert.equal(versions[0].body.text,row.candidate);
      assert.equal(versions[1].body.text,row.source);
      assert.deepEqual(exceptions, []);
      await page.screenshot({path:output + "/" + row.industry + ".png", fullPage:true});
      passed.push({industry:row.industry, versions:[2,1], browser_readback:true});
      await page.close();
    }
    fs.writeFileSync(output + "/Chromium验收.json", JSON.stringify(passed,null,2), {encoding:"utf8",flag:"wx"});
  } finally { await browser.close(); }
}
run().catch(err => { console.error(err.message); process.exitCode=1; });
