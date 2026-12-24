// Run against a dedicated offline Studio server. No third-party requests.
const fs = require("node:fs"),
  path = require("node:path"),
  assert = require("node:assert/strict");
const { chromium } = require("playwright");
const root = process.argv[2],
  folder = path.join(root, "08_工作台真实截图");
fs.mkdirSync(folder, { recursive: true });
async function suite() {
  const browser = await chromium.launch({
    executablePath: process.env.GEO_CHROMIUM,
    headless: true,
  });
  const p = await browser.newPage({ viewport: { width: 1480, height: 950 } });
  const errors = [],
    screens = [],
    actions = [];
  try {
    p.setDefaultTimeout(6500);
    p.on("pageerror", (e) => {
      console.error(e);
      errors.push(e.message);
    });
    p.on("response", (r) => {
      if (r.status() >= 400) {
        console.error(r.url(), r.status());
        errors.push(r.url());
      }
    });
    await p.route("**/*", (r) =>
      new URL(r.request().url()).origin === "http://127.0.0.1:8763"
        ? r.continue()
        : r.abort(),
    );
    const click = (a) =>
      p
        .locator('[data-act="' + a + '"]')
        .first()
        .click();
    const fill = (id, v) => p.locator("#" + id).fill(v);
    const go = async (i) => {
      await p.locator("nav button").nth(i).click();
      await p.locator('main[data-ready="' + i + '"]').waitFor();
    };
    async function shot(i) {
      const name = await p.locator("nav button").nth(i).getAttribute("title");
      assert.equal(await p.locator(".error").count(), 0);
      const bounds = await p.evaluate(() =>
        ["body", "main", "aside", "header"].map((t) => {
          const e = document.querySelector(t);
          return [t, e.clientWidth, e.scrollWidth];
        }),
      );
      await p.screenshot({
        path: path.join(
          folder,
          String(i + 1).padStart(2, "0") + "_" + name + ".png",
        ),
      });
      console.log(
        i,
        name,
        bounds.filter(([t, c, s]) => s > c + 4),
      );
      screens.push({ name, bounds });
    }
    await p.goto("http://127.0.0.1:8763/?demo=1");
    await p.locator("#editor").waitFor();
    await go(0);
    await shot(0);
    await go(1);
    await shot(1);
    await click("jump");
    await click("read");
    await p.locator("main .paper").waitFor();
    await go(2);
    await shot(2);
    await go(3);
    await fill("filter", "OP_01A");
    assert.equal(await p.locator("tbody tr").count(), 1);
    await fill("filter", "");
    await shot(3);
    await go(4);
    await click("zoom");
    const rect = p.locator('g[data-node="4"] rect');
    const before = await rect.boundingBox();
    await p.mouse.move(before.x + 64, before.y + 15);
    await p.mouse.down();
    await p.mouse.move(before.x + 95, before.y + 31, { steps: 4 });
    await p.mouse.up();
    assert.notEqual((await rect.boundingBox()).x, before.x);
    await shot(4);
    const downloaded = p.waitForEvent("download");
    await click("snapshot");
    const file = await downloaded;
    const snapshot = JSON.parse(fs.readFileSync(await file.path(), "utf8"));
    assert.equal(snapshot.strategies.length, 18);
    const compare = async (data, expected) => {
      const open = p.waitForEvent("filechooser");
      await click("compareCatalog");
      await (await open).setFiles({
        name: "test.json", mimeType: "application/json",
        buffer: Buffer.from(JSON.stringify(data)),
      });
      await p.locator("#comparison").getByText(expected).first().waitFor();
    };
    await compare(snapshot, /· 0 项差异/);
    snapshot.strategies[0].version = "合成旧版";
    snapshot.operations.pop();
    snapshot.operations.push({ operation_id: "OP_SYNTH", name: "<b>样例</b>" });
    await compare(snapshot, /· 3 项差异/);
    for (const label of ["新增", "移除", "变更"])
      assert.equal(await p.locator("#comparison").getByText(label, {exact:true}).count(), 1);
    assert.equal(await p.locator("#comparison details pre b").count(), 0);
    snapshot.strategies.push(snapshot.strategies[0]);
    await compare(snapshot, /无法比较/);
    await compare({}, /无法比较/);
    await file.delete();
    actions.push("快照导出、只读差异与异常拒绝");
    actions.push("定位与预览", "策略筛选", "关系缩放与拖动");
    await go(5);
    await shot(5);
    await p.selectOption("#algorithm", { label: "GREEDY" });
    await p.getByText(/NO_OP ·/).waitFor();
    await p.selectOption("#algorithm", { label: "ROLLING_H2" });
    await p.getByText(/2　OP_01A/).waitFor();
    await go(6);
    await click("generate");
    await p.locator("ins").first().waitFor();
    await shot(6);
    await go(7);
    await shot(7);
    await click("review");
    await fill("reason", "合成演示，核对跨段限定");
    await click("submit");
    await p.locator("dialog").waitFor({ state: "hidden" });
    actions.push("切换规划器", "候选差异", "核验裁决");
    await go(8);
    await click("run");
    await p.locator("#jobs tr:first-child td .tag").first().waitFor();
    await p.waitForFunction(
      () =>
        document.querySelector("#jobs tbody tr .tag")?.textContent === "done",
      null,
      { timeout: 25000 },
    );
    await click("jobRow");
    await p.locator("[data-act=download]").waitFor();
    await shot(8);
    await go(9);
    await shot(9);
    await p.locator("button[data-k=industry]").click();
    await go(10);
    await shot(10);
    await go(11);
    await click("importObs");
    await fill("q", "示例查询");
    await fill("content", "澄江图书馆提供预约服务 [1]。");
    await fill("brand", "澄江图书馆");
    await fill("urls", "https://example.org/library");
    await fill("origin", "合成导入测试");
    await p.check("#auth");
    await click("submit");
    await p.locator("dialog").waitFor({ state: "hidden" });
    await shot(11);
    await go(12);
    await shot(12);
    await go(13);
    await p.locator("[data-k=train]").click();
    await p.waitForFunction(
      () =>
        document.querySelector("#jobs tbody tr .tag")?.textContent === "done",
      null,
      { timeout: 25000 },
    );
    await click("jobRow");
    await p.locator("[data-act=download]").waitFor();
    await shot(13);
    await go(14);
    await click("backup");
    await p.getByText(/TEMP_TABLE_MATCH/).waitFor();
    await shot(14);
    actions.push(
      "运行实验",
      "历史分行业查询",
      "授权回答导入",
      "合成训练",
      "临时表恢复演练",
    );
    await click("theme");
    await go(9);
    await p.screenshot({ path: path.join(folder, "16_深色分析.png") });
    await click("aside");
    await p.setViewportSize({ width: 1180, height: 780 });
    await go(2);
    await p.screenshot({ path: path.join(folder, "17_折叠详情.png") });
    await click("aside");
    await click("theme");
    await go(0);
    await click("project");
    const project = "界面验证-" + Date.now();
    await fill("name", project);
    await click("submit");
    await p.locator("dialog").waitFor({ state: "hidden" });
    await click("new");
    await fill("name", "合成文章");
    await click("submit");
    await fill("editor", "# 合成文章\n\n只限测试使用 3 天。");
    await click("save");
    await p.getByText("已保存 v1").waitFor();
    await p.locator("#editor").evaluate((e) => e.setSelectionRange(8, 13));
    await click("freeze");
    await p.getByText("1 处冻结").waitFor();
    await click("save");
    await p.getByText("已保存 v2").waitFor();
    await click("versions");
    await p.getByText("恢复 v1").click();
    await p.getByText("0 处冻结").waitFor();
    actions.push("创建隔离项目", "保存文章", "冻结与版本回退");
    assert.deepEqual(errors, []);
  } catch (e) {
    console.error(
      await p
        .locator("main")
        .innerText()
        .then((s) => s.slice(0, 290)),
    );
    console.error(await p.locator(".error").allTextContents());
    throw e;
  } finally {
    fs.writeFileSync(
      path.join(root, "11_自动化测试报告", "browser.json"),
      JSON.stringify(
        { browser: browser.version(), errors, screens, actions },
        null,
        2,
      ),
    );
    await browser.close();
  }
}
suite().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
