const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const { writeFileSync } = require("node:fs");
const { join } = require("node:path");

const [origin, out, title, owner, fact, algorithm] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin) && new URL(origin).port !== "8763");

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.GEO_CHROMIUM, headless: true });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(12000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.name));
    await page.route("**/*", route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
    const action = (id, scope = page) => scope.locator('[data-act="' + id + '"]').first();
    const post = (name) => page.waitForResponse(response =>
      new URL(response.url()).pathname === "/api/" + name && response.request().method() === "POST"
    );

    await page.goto(origin + "/");
    await page.selectOption("#project", { label: "研究草稿" });
    await page.locator('nav [data-k="0"]').click();
    await action("knowledge").click();
    await page.fill("#src", "人工核对的合成档案目录");
    await page.fill("#subject", owner);
    await page.fill("#attr", "tier_AB_unique_fact");
    await page.fill("#val", fact);
    await page.fill("#quote", fact);
    await page.fill("#end", "2099-01-01");
    await page.fill("#grade", "A");
    await page.check("#auth");
    await page.check("#reviewed");
    await page.check("#exclusiveFact");
    if (process.env.GEO_REDACTED086_BROWSER === "1") await page.check("#redactedFact");
    const saved = post("save");
    await action("submit", page.locator("dialog")).click();
    assert.equal((await saved).status(), 200);
    await page.locator("dialog").waitFor({ state: "hidden" });

    await page.locator('main [data-act="article"]').filter({ hasText: title }).click();
    await page.locator('nav [data-k="15"]').click();
    await page.selectOption("#flowMode", "单策略实验");
    if (algorithm) await page.selectOption("#flowAlgo", algorithm);
    const runtime = process.env.GEO_COMMON_RUNTIME_MS;
    if (runtime) await page.fill("#flowRuntime", runtime);
    await page.locator("#flowCards summary").click();
    await page.locator('#flowCards input[value="STR_CORE_0013"]').check();
    await action("flowPlan").click();
    await page.getByText("授权前置 · OP_13A", { exact: true }).waitFor();
    const runResponse = post("flow/run");
    await action("flowRun").click();
    const response = await runResponse;
    assert.equal(response.status(), 200);
    const run = await response.json();
    assert.equal(run.rounds.length, 1);
    if (runtime) assert.equal(run.runtime.limit_ms, Number(runtime));
    if (algorithm) {
      assert.equal(run.rounds[0].plan.algorithm, algorithm);
      assert.equal(run.rounds[0].plan.status, "FEASIBLE");
      assert(run.rounds[0].plan.checkpoint_score > 0);
      assert.equal(run.last_document_plan.operations.length, 0);
    }
    assert.equal(run.rounds[0].verdict, "PASS");
    await page.locator('[data-act="inspectRound"][data-k="1"]').click();
    await page.getByText("授权前置 · OP_13A", { exact: true }).waitFor();
    assert((await page.locator("#flowResult .compare2").innerText()).includes(fact));

    const accepted = post("flow/feedback");
    await action("flowAccept").click();
    assert.equal((await accepted).status(), 200);

    await page.getByText("已另存审核版本 · 可从版本记录回退", { exact: true }).waitFor();
    await page.locator('nav [data-k="15"]').click();
    await action("oldRun").click();
    await page.getByText("已接受至第 1 轮 · 文章 v2", { exact: true }).waitFor();
    assert.deepEqual(errors, []);
    writeFileSync(join(out, "独家事实浏览器.json"), JSON.stringify({
      evidence: run.rounds[0].prerequisite,
      execution_id: run.execution_id,
      independent_verdict: run.rounds[0].verdict,
      operation: run.rounds[0].operation,
      algorithm: run.rounds[0].plan.algorithm,
      revision: 2,
      errors
    }, null, 2), { flag: "wx" });
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error.stack.slice(0, 800)); process.exitCode = 1; });
