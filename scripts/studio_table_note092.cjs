const assert = require("node:assert/strict");
const { chromium } = require("playwright");

const [origin, article, noteQuery, note] = process.argv.slice(2);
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
    const flow = () => page.locator('nav [data-k="15"]').click();
    const focusRound = () => page.locator('[data-act="inspectRound"][data-k="1"]').click();
    const post = (name) => page.waitForResponse(
      (incoming) => new URL(incoming.url()).pathname === "/api/" + name
        && incoming.request().method() === "POST",
    );
    page.setDefaultTimeout(12000);
    page.on("pageerror", (error) => errors.push(error.message));
    await page.route("**/*", (route) => new URL(route.request().url()).origin === origin
      ? route.continue() : route.abort());

    const planAndRun = async (operation) => {
      await page.selectOption("#flowMode", "单策略实验");
      await page.selectOption("#flowAlgo", "GREEDY");
      await page.locator("#flowCards summary").click();
      await page.locator('#flowCards input[value="STR_CORE_0004"]').check();
      const planned = post("flow/plan");
      await action("flowPlan").click();
      const response = await planned;
      assert.equal(response.status(), 200);
      const plan = await response.json();
      const actions = plan.actions.filter((item) => item.operation === operation);
      assert.equal(actions.length, 1);
      const responsePromise = post("flow/run");
      await page.locator('[data-act="oneStep"][data-k="' + actions[0].id + '"]').click();
      const executed = await responsePromise;
      assert.equal(executed.status(), 200);
      const run = await executed.json();
      assert.equal(run.rounds.length, 1);
      assert.equal(run.rounds[0].operation, operation);
      assert.equal(run.rounds[0].verdict, "PASS");
      await focusRound();
      return run;
    };

    const accept = async (revision) => {
      const written = post("flow/feedback");
      await action("flowAccept").click();
      const result = await written;
      assert.equal(result.status(), 200);
      assert.equal((await result.json()).result_revision, revision);
      await page.getByText("已另存审核版本 · 可从版本记录回退", { exact: true }).waitFor();
    };

    await page.goto(origin + "/");
    await page.selectOption("#project", { label: "研究草稿" });
    await page.locator('nav [data-k="0"]').click();
    await page.locator('main [data-act="article"]').filter({ hasText: article }).click();
    await flow();
    const table = await planAndRun("OP_04A");
    assert.equal(table.rounds[0].prerequisite.operation, "OP_13A");
    await page.locator("#parameterTableProof").getByRole("heading").waitFor();
    await accept(2);

    await flow();
    await page.locator("#focusQs").fill(noteQuery);
    const annotated = await planAndRun("OP_04C");
    const [step] = annotated.rounds;
    assert.equal(step.prerequisite.execution_id, table.execution_id);
    assert.equal(step.postcheck.operation, "WP13_PARAMETER_NOTE");
    const panel = page.locator("#parameterNoteProof");
    await panel.getByText("对应已审核参数表 v2", { exact: true }).waitFor();
    await panel.getByText("注：" + note, { exact: true }).waitFor();
    await accept(3);

    await flow();
    await page.locator('[data-act="oldRun"]').filter({ hasText: "v2 ·" }).click();
    await page.getByText("已接受至第 1 轮 · 文章 v3", { exact: true }).waitFor();
    await focusRound();
    await panel.getByText("注：" + note, { exact: true }).waitFor();
    await flow();
    await page.locator('[data-act="oldRun"]').filter({ hasText: "v1 ·" }).click();
    await page.getByText("已接受至第 1 轮 · 文章 v2", { exact: true }).waitFor();
    await focusRound();
    await page.locator("#parameterTableProof").getByRole("heading").waitFor();
    assert.deepEqual(errors, []);
    process.stdout.write(JSON.stringify({
      accepted_revisions: [2, 3],
      accepted_operations: ["OP_04A", "OP_04C"],
      history_reopened: true,
      table_note_verdict: step.postcheck.status,
    }));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error.stack);
  process.exitCode = 1;
});
