const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const [origin, article] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+$/.test(origin) && new URL(origin).port !== "8763");

async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.GEO_CHROMIUM,
    headless: true,
  });
  try {
    const page = await browser.newPage();
    const errors = [];
    const action = (name) => page.locator('[data-act="' + name + '"]').first();
    const showRound = () => page.locator('[data-act="inspectRound"][data-k="1"]').click();
    const interceptPost = (name) => page.waitForResponse(
      (response) => new URL(response.url()).pathname === "/api/" + name
        && response.request().method() === "POST",
    );
    page.setDefaultTimeout(12000);
    page.on("pageerror", (error) => errors.push(error.name));
    await page.route("**/*", (route) => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort());

    await page.goto(origin + "/");
    await page.selectOption("#project", { label: "研究草稿" });
    await page.locator('nav [data-k="0"]').click();
    await page.locator('main [data-act="article"]').filter({ hasText: article }).click();
    await page.locator('nav [data-k="15"]').click();
    await page.selectOption("#flowMode", "单策略实验");
    await page.selectOption("#flowAlgo", "GREEDY");
    await page.locator("#flowCards summary").click();
    await page.locator('#flowCards input[value="STR_CORE_0004"]').check();
    await action("flowPlan").click();
    const executed = interceptPost("flow/run");
    await action("oneStep").click();
    const response = await executed;
    assert.equal(response.status(), 200);
    const run = await response.json();
    const [step] = run.rounds;
    assert.equal(run.best, 0);
    assert.equal(step.postcheck.status, "PASS");
    await page.locator("#flowResult").getByText("原稿 · 推荐", { exact: true }).waitFor();
    assert.equal(await page.locator("#parameterTableProof").count(), 0);

    const ranges = step.postcheck.source_spans;
    const expected = ranges.map(([start, end]) => [
      Array.from(run.original).slice(start, end).join(""),
      start + "–" + end,
    ]);
    assert.notEqual(expected[0][0], run.original.slice(...ranges[0]));
    const panel = page.locator("#parameterTableProof");
    const inspectRows = async () => {
      await panel.getByRole("heading", { name: "参数表逐行来源" }).waitFor();
      await panel.getByText("对应原稿 v1", { exact: true }).waitFor();
      const cells = await panel.locator("tbody").locator("tr").evaluateAll(
        (rows) => rows.map((row) => [...row.cells].map((cell) => cell.textContent)),
      );
      assert.deepEqual(cells.map((row) => row.slice(2)), expected);
      assert.deepEqual(cells.map((row) => row[0] + row[1]), expected.map((row) => row[0]));
    };
    await showRound();
    await inspectRows();

    const accepted = interceptPost("flow/feedback");
    await action("flowAccept").click();
    const written = await accepted;
    assert.equal(written.status(), 200);
    assert.equal((await written.json()).result_revision, 2);
    await page.getByText("已另存审核版本 · 可从版本记录回退", { exact: true }).waitFor();
    await page.locator('nav [data-k="15"]').click();
    await action("oldRun").click();
    await page.getByText("已接受至第 1 轮 · 文章 v2", { exact: true }).waitFor();
    await showRound();
    await inspectRows();
    assert.equal(await page.locator('[data-act="flowAccept"]').count(), 0);
    assert.deepEqual(errors, []);
    process.stdout.write(JSON.stringify({
      row_count: expected.length,
      ranges,
      source_revision: 1,
      accepted_revision: 2,
      recommended_round: run.best,
      historical_rows_match: true,
      unicode_offsets_checked: true,
    }));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error.stack);
  process.exitCode = 1;
});
