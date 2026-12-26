import {tools9} from "./tools9.js";
const $ = (s) => document.querySelector(s),
  main = $("main"),
  side = $("aside");
const sections = [
  "项目管理",
  "文章编辑",
  "文章诊断",
  "策略库",
  "策略关系图",
  "优化决策",
  "文章优化",
  "事实核验",
  "实验中心",
  "实验分析",
  "策略生命周期",
  "平台观测",
  "模型管理",
  "数据与学习",
  "系统管理",
  "组合优化","策略实验室","作用域与漂移","收益分析","人工审核","实验向导","学习与发现","历史观测","备份与恢复",
];
const icons = [
  "M2 6h8l2 2h10v12H2zM2 6V4h7l2 2",
  "M4 3h10l6 6v12H4zM14 3v6h6M8 13h8M8 17h5",
  "M2 12h5l3-8 4 16 3-8h5",
  "M4 4v16M9 4v16M14 6l6 13",
  "M10 3h5v5h-5zM5 16h5v5H5zM15 16h5v5h-5zM12 8v4h-5v4M12 12h5v4",
  "M4 20V5m0 0 4 4M4 5 1 9m3 6h9l6-6m-5 0h5v5",
  "M4 20l4-1L20 7l-3-3L5 16zM14 7l3 3",
  "M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6",
  "M9 3h6M10 3v7L4 20h16l-6-10V3M8 14h8",
  "M3 20h18M6 16v-5m6 5V4m6 12V8",
  "M4 10a8 8 0 1 1 1 7M4 4v6h6M12 7v5l4 2",
  "M2 12a10 10 0 1 0 20 0 10 10 0 0 0-20 0m0 0h20M12 2q-8 10 0 20 8-10 0-20",
  "M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3",
  "M3 6a9 3 0 0 0 18 0 9 3 0 0 0-18 0v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0",
  "M3 7h10m4 0h4M3 17h4m4 0h10M13 4h4v6h-4zM7 14h4v6H7z",
];
const h = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const json = (x) => JSON.stringify(x, null, 2),
  pre = (x) => `<pre>${h(typeof x === "string" ? x : json(x))}</pre>`;
const btn = (a, t, k = "", c = "") =>
  `<button class="${c}" data-act="${a}" data-k="${h(k)}">${h(t)}</button>`;
const primary = (a, t, k) => btn(a, t, k, "primary"),
  tag = (v, c = "tag") => `<span class="${c}">${h(v)}</span>`;
const select = (id, list, v) =>
  `<select id="${id}">${list.map((x) => `<option ${x === v ? "selected" : ""}>${h(x)}</option>`).join("")}</select>`;
const field = (id, t, val = "") =>
  `<label>${t}<input id="${id}" value="${h(val)}"></label>`;
const area = (id, val = "", rows = 5) =>
  `<textarea rows="${rows}" id="${id}">${h(val)}</textarea>`;
const hint = (x) => `<p class="hint">${h(x)}</p>`,
  bar = (...x) => `<div class="bar">${x.join("")}</div>`;
const kv = (o) =>
  Object.entries(o)
    .map(
      ([k, v]) =>
        `<div class="kv"><span>${h(k)}</span><strong>${h(v ?? "未观测")}</strong></div>`,
    )
    .join("");
const numbers = (o) =>
  `<div class="numbers">${Object.entries(o)
    .map(([k, v]) => `<div><small>${h(k)}</small><b>${h(v ?? "—")}</b></div>`)
    .join("")}</div>`;
const details = (title, x) =>
  `<details><summary>${h(title)}</summary>${pre(x)}</details>`;
const table = (heads, rows, act = "") =>
  rows.length
    ? `<div class="scroll"><table><thead><tr>${heads
        .split("|")
        .map((x) => `<th>${x}</th>`)
        .join(
          "",
        )}</tr></thead><tbody>${rows.map((row, i) => `<tr ${act ? `data-act="${act}" data-k="${i}" tabindex="0"` : ""}>${row.map((x) => `<td>${x ?? "—"}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`
    : hint("暂无记录");
const value = (id) => $("#" + id)?.value,
  act = {},
  title = (t, b = "") => `<div class="title"><h1>${h(t)}</h1>${b}</div>`;
const status = (m) =>
  ($("footer").innerHTML =
    `<b>● 本地离线</b><span>${h(m)}</span><span>外部调用关闭　 /　禁止发布</span>`);
class Superseded extends Error {}
function requireCurrent(alive) {
  if (!alive()) throw new Superseded();
}
function viewOwner() {
  const ticket = serial;
  return () => ticket === serial;
}
function error(e) {
  if (e instanceof Superseded) return;
  status("操作未完成");
  const host = $("dialog").open ? $("dialog") : main;
  host.querySelector(".error")?.remove();
  host.insertAdjacentHTML(
    "afterbegin",
    `<div role="alert" class="error">${h(e.message)}</div>`,
  );
  if(host===main && page===1 && $("#editor") && e.editorConflict){
    const alert=host.querySelector(".error");
    alert.textContent=draftNeedsReview
      ?"这篇文章还有一份待恢复的草稿。本页修改仍在，可以先另存副本。"
      :"另一处已保存更新。本页修改仍在，请先另存副本，再打开最新版本。";
    alert.insertAdjacentHTML("beforeend"," "+btn("forkLocal","另存本地副本"));
  }
  host.scrollTop = 0;
}
async function api(path, p, alive = viewOwner()) {
  requireCurrent(alive);
  try {
    const res = await fetch(
      "/api/" + path,
      p === undefined
        ? {}
        : {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(p),
          },
    );
    if (!res.ok) {
      const r = await res.json().catch(() => ({}));
      const issue=Error(r.detail || "请求失败 " + res.status);
      issue.status=res.status;
      issue.editorConflict=res.status===409 && (path==="flow/draft" || (path==="save" && p?.kind==="article"));
      throw issue;
    }
    const data = await res.json();
    requireCurrent(alive);
    return data;
  } catch (cause) {
    requireCurrent(alive);
    throw cause;
  }
}
let boot,
  space,
  project,
  doc,
  rev = 0,
  page = 1,
  graph,
  historyData,
  life,
  selected = 0,
  mode = "A",
  algorithm = "ROLLING_H2",
  budget = 3,
  decision,
  candidate,
  verification,
  experiment,
  dirty = false,
  serial = 0,
  switching = false;
const qs = () => "?space=" + encodeURIComponent(space);
const fetchProject = async () => (project = await api("project" + qs()));
const save = (kind, name, body, base = 0) =>
  api("save", { kind, name, body, base, space, ...(kind==="article" ? {draft_base:draftBase} : {}) });
function modal(t, body, ok, action) {
  const d = $("dialog");
  d.innerHTML =
    title(t) + body + bar(btn("close", "取消"), primary("submit", ok));
  act.submit = async () => {
    await action();
    d.close();
  };
  d.showModal();
}
act.close = () => $("dialog").close();
const reset = () => {
  graph = decision = candidate = verification = null;
};
function loadDoc(entry) {
  clearTimeout(draftTimer); draftToken++; undoStack=[];redoStack=[];
  rev = entry?.revision || 0;
  draftBase = entry?.draftRevision ?? 0;
  draftNeedsReview = false;
  doc = structuredClone(
    entry?.body || {
      name: "新文章",
      text: "",
      query: "",
      format: "markdown",
      frozen: [],
    },
  );
  dirty = false;
  reset();
}
function header() {
  $("header").innerHTML = `<span class="sub">项目</span>${select(
    "project",
    boot.projects.map((x) => x.name),
    space,
  )}<span class="sub"> /　${h(doc.name)}　v${rev}</span><div class="env">${select("env", ["本地研究", "离线演示"], space === "离线示例" ? "离线演示" : "本地研究")}</div>${btn("theme", document.documentElement.classList.contains("dark") ? "浅色" : "深色")}${btn("aside", "详情栏")}`;
  $("#project").onchange = () => switchSpace(value("project")).catch(error);
  $("#env").onchange = () =>
    switchSpace(value("env") === "离线演示" ? "离线示例" : "研究草稿").catch(
      error,
    );
}
async function switchSpace(s) {
  if (dirty && !confirm("放弃尚未保存的修改？")) {
    header();
    return;
  }
  // Publish project identity, document and revision together, only for the newest request.
  const ticket = ++serial;
  switching = true;
  main.inert = side.inert = $("nav").inert = true;
  status("正在读取项目");
  let next;
  try {
    next = await api("project?space=" + encodeURIComponent(s));
    if (ticket !== serial) return;
  } catch (err) {
    if (ticket !== serial) return;
    switching = false;
    main.inert = side.inert = $("nav").inert = false;
    if (project) {
      header();
      // Rebind async controls on the original page, retaining any local edits.
      if (page !== 1 || !$("#editor")) await go(page);
    }
    throw err;
  }
  switching = false;
  main.inert = side.inert = $("nav").inert = false;
  project = next;
  space = s;
  lastJob = null;
  activeJobs = [];
  if (!location.search.includes("demo=1"))
    localStorage.setItem("geoProject", s);
  loadDoc(project.articles[0]);
  experiment = structuredClone(boot.experiment);
  await go(project.articles.length ? page : 0);
}
act.theme = () => {
  document.documentElement.classList.toggle("dark");
  localStorage.setItem("geoTheme",document.documentElement.classList.contains("dark")?"dark":"light");
  header();
};
act.aside = () => document.body.classList.toggle("wide");
function inspect(t, html) {
  side.innerHTML = title(t) + html;
}
function summary() {
  inspect(
    "当前文章",
    kv({
      版本: "v" + rev,
      正文长度: [...doc.text].length,
      冻结片段: doc.frozen.length,
      格式: doc.format,
    }) + hint(doc.query || "未指定查询"),
  );
}
async function go(n) {
  if (switching) return;
  const ticket = ++serial;
  // A save acknowledges its snapshot only. Typing during a slow write must
  // also reach the draft store before the editor is detached.
  while(ticket===serial && page===1 && dirty && $("#editor") && act.keepDraft){
    const article=doc,snapshot=JSON.stringify(article);
    await act.keepDraft();
    if(article!==doc || snapshot===JSON.stringify(doc))break;
  }
  if (ticket !== serial) return;
  page = Number(n);
  header();
  $("nav").innerHTML =
    `<div class="logo"><svg viewBox="0 0 28 28"><path fill="currentColor" d="M14 1 27 8 14 15 1 8zm-10 12 10 5 10-5 3 2-13 7-13-7zm0 7 10 5 10-5 3 2-13 6-13-6z"/></svg>Universal GEO</div><a href="#pages" class="navFind9" title="跳转页面 Ctrl K">查找页面　Ctrl K</a>` +
    sections
      .map(
        (t, i) =>
          `${{ 0: "内容", 3: "策略与决策", 8: "研究", 12: "工程",15:"联合研究" }[i] ? `<small>${{ 0: "内容", 3: "策略与决策", 8: "研究", 12: "工程",15:"联合研究" }[i]}</small>` : ""}<button data-act="go" data-k="${i}" title="${t}" class="${i === page ? "active" : ""}"><svg viewBox="0 0 24 24"><path d="${icons[i]||icons[[5,3,10,9,7,8,13,11,14][i-15]]}"/></svg>${t}</button>`,
      )
      .join("");
  main.innerHTML = "正在读取…";
  main.scrollTop = side.scrollTop = 0;
  summary();
  status("读取 " + sections[page]);
  main.removeAttribute("data-ready");
  if ([1, 2, 5].includes(page) && doc.text && !graph)
    graph = await api("diagnose", doc);
  if ([9, 12].includes(page) && !historyData)
    historyData = await api("history");
  if (page === 10) life = await api("lifecycle" + qs());
  if (ticket !== serial) return;
  await pages[page]();
  if (ticket === serial) {
    if(page===1)editorShelf();
    main.dataset.ready = page;
    status(dirty ? "存在未保存修改" : sections[page] + "　·　" + space);
  }
}
act.go = go;
document.addEventListener("click", async (e) => {
  const t = e.target.closest("[data-act]");
  if (!t || t.disabled) return;
  if (t.tagName === "TR") {
    t.parentElement.querySelector(".selected")?.classList.remove("selected");
    t.classList.add("selected");
  }
  t.disabled = true;
  try {
    await act[t.dataset.act](t.dataset.k, t);
  } catch (err) {
    error(err);
  } finally {
    t.disabled = false;
  }
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.tagName === "TR") e.target.click();
  if (e.ctrlKey && e.key === "s" && page === 1) {
    e.preventDefault();
    if (switching || !$("#editor")) return;
    act.save().catch(error);
  }
});
function projects() {
  const p = boot.projects.find((x) => x.name === space);
  main.innerHTML =
    title(
      space,
      bar(
        btn("config", "项目配置"),
        btn("project", "新建项目"),
        primary("new", "新建文章"),
      ),
    ) +
    hint(p.body.description) +
    "<h2>文章</h2>" +
    table(
      "名称|版本|字数|类型|保存时间",
      project.articles.map((a) => [
        h(a.name),
        "v" + a.revision,
        a.body.text.length,
        h(a.body.format),
        new Date(a.created).toLocaleString(),
      ]),
      "article",
    ) +
    (project.new_drafts?.length
      ? "<h2>未提交的新稿</h2>" + hint("单击草稿继续编辑。保存首个正式版本后，文章会移入上方目录。") +
        table("名称|草稿版本|字数|类型|保存时间",project.new_drafts.map(r=>[
          h(r.name),r.revision,r.characters,h(r.format),new Date(r.created).toLocaleString()
        ]),"openNewDraft")
      : "") +
    title("知识库", btn("knowledge", "补录资料")) +
    table(
      "来源|主体|属性|证据|授权",
      project.facts.map((x) => [
        h(x.source),
        h(x.subject),
        h(x.attribute),
        h(x.quote),
        x.revoked
          ? "撤权"
          : x.reviewed && x.authorized
            ? "已核对 · 本地"
            : "待复核",
      ]),
      "fact",
    ) +
    bar(
      btn("timeline", "回放证据区间"),
      '<input type="date" id="cutoff" value="' +
        new Date().toISOString().slice(0, 10) +
        '">',
    );
  inspect(
    "项目资料",
    kv({
      客户: p.body.client || "未填写",
      文章: project.articles.length,
      资料: project.facts.length,
      本地裁决: project.reviews.length,
    }) + hint("知识库只在本项目中使用。资料补录后仍需独立复核。"),
  );
}
act.timeline = async () =>
  inspect(
    "证据回放",
    pre(await api("evidence", { space, cutoff: value("cutoff") })),
  );
act.fact = (i) =>
  inspect(
    "资料详情",
    pre(project.facts[i]) +
      (project.facts[i].revoked ? hint("来源已撤销。历史版本仅供区间回放。") : bar(btn("revokefact", "撤销来源", i), btn("correct", "纠错", i))),
  );
act.revokefact = async (i) => {
  const r = project.facts[i];
  await save("knowledge", crypto.randomUUID(), {
    ...r,
    revoked: true,
    recorded: new Date().toISOString().slice(0, 10),
  });
  await fetchProject();
  projects();
};
act.correct = (i) => act.knowledge(i);
act.knowledge = (i) => {
  const r = project.facts[i] || {};
  modal(
    "本地证据补录",
    field("src", "来源名称", r.source) +
      field("subject", "主体", r.subject) +
      field("attr", "属性 · 可选标准类型", r.attribute)+hint("数值单位 numeric_spec　时间 temporal_metadata　术语 terminology_glossary　实体 entity　来源 source_citation　独家事实 tier_AB_unique_fact。自动执行限已核对、已授权的 A/B 级原句。") +
      field("val", "值", r.value) +
      field("quote", "证据原句", r.quote) +
      field(
        "begin",
        "生效日",
        r.start || new Date().toISOString().slice(0, 10),
      ) +
      field("end", "失效日", r.end) +
      field("grade", "来源等级", r.grade || "待核实") +
      '<label><input id="auth" type="checkbox"> 本地使用已授权</label><label><input id="reviewed" type="checkbox"> 已人工核对原句，仅供本地研究</label>' +
      '<label><input id="exclusiveFact" type="checkbox"> 此完整原句是已核实的独家事实</label>' +
      '<label><input id="redactedFact" type="checkbox"> 匿名案例已完成脱敏复核</label>',
    "追加记录",
    async () => {
      const q = value("quote"),
        v = value("val");
      const attr = value("attr"), exclusive = $("#exclusiveFact").checked, redacted = $("#redactedFact").checked;
      if (exclusive && (attr !== "tier_AB_unique_fact" || q !== v ||
          (r.source_text && r.source_text !== r.quote && r.source_text !== q)))
        throw Error("独家事实需选择对应类型，并将完整证据原句填写为值");
      if (redacted && !exclusive) throw Error("请先核实匿名案例的完整独家证据");
      if (
        !q.includes(v) ||
        !v ||
        !value("src") ||
        !(Date.parse(value("begin")) < Date.parse(value("end")))
      )
        throw Error("请核对原句、值和有效日期");
      const id = crypto.randomUUID();
      await save("knowledge", id, {
        id: r.id || id,
        source: value("src"),
        subject: value("subject"),
        attribute: attr,
        ...(attr === "tier_AB_unique_fact" ? { exclusive, redacted } : {}),
        value: v,
        quote: q,
        source_text: q,
        span: [0, [...q].length],
        authorized: $("#auth").checked,
        reviewed: $("#reviewed").checked,
        grade: value("grade"),
        start: value("begin"),
        end: value("end"),
        recorded: new Date().toISOString().slice(0, 10),
        version: id,
      });
      await fetchProject();
      if(page===1)await go(1);else projects();
    },
  );
};
function projectForm(existing) {
  const p = existing ? boot.projects.find((x) => x.name === space) : null;
  modal(
    existing ? "项目配置" : "新建项目",
    (existing ? "" : field("name", "名称")) +
      field("client", "客户", p?.body.client) +
      field("desc", "项目说明", p?.body.description),
    "保存项目",
    async () => {
      const name = existing ? space : value("name").trim();
      await api("projects", {
        name,
        client: value("client"),
        description: value("desc"),
        base: p?.revision || 0,
      });
      boot = await api("bootstrap");
      await switchSpace(name);
    },
  );
}
act.project = () => projectForm(false);
act.config = () => projectForm(true);
act.article = (i) => {
  if (!dirty || confirm("放弃未保存的修改？")) {
    loadDoc(project.articles[i]);
    return go(1);
  }
};
act.openNewDraft = async i => {
  const entry = project.new_drafts[i];
  if (dirty && !confirm("离开当前稿件并打开所选草稿？")) return;
  const [row] = await api("flow/draft"+qs()+"&name="+encodeURIComponent(entry.name)+"&expected="+entry.revision);
  const {revision, ...body} = row.body;
  loadDoc({revision:0,draftRevision:row.revision,body:{...body,name:entry.name}});
  dirty = true;
  await go(1);
};
act.new = () => {
  if (dirty && !confirm("放弃尚未保存的修改？")) return;
  return modal("新建文章", field("name", "文章名称"), "进入编辑", () => {
    if (
      !value("name").trim() ||
      [...project.articles,...(project.new_drafts||[])].some((a) => a.name === value("name"))
    )
      throw Error("请填写唯一名称");
    loadDoc();
    doc.name = value("name");
    return go(1);
  });
};
function editor() {
  main.innerHTML =
    title(
      doc.name,
      bar(
        btn("upload", "导入"),
        btn("versions", "版本"),
        primary("save", "保存版本"),
      ),
    ) +
    bar(
      select("format", ["markdown", "text", "html"], doc.format),
      `<input id="query" placeholder="目标查询" value="${h(doc.query)}">`,
      btn("freeze", "冻结选区"),
      btn("read", "预览"),
      btn("go", "诊断 →", 2),
    ) +
    `<textarea id="editor" spellcheck="false">${h(doc.text)}</textarea><input id="file" type="file" hidden accept=".md,.txt,.pdf,.docx,.html,.htm">` +
    bar(
      tag("v" + rev),
      tag(doc.frozen.length + " 处冻结", "warn"),
      btn("unfreeze", "清空冻结"),
      btn("index", "更新结构"),
    );
  const e = $("#editor");
  e.value=doc.text;
  e.onpaste = async (ev) => {
    const rich = ev.clipboardData?.getData("text/html");
    if (doc.format !== "html" || !rich || doc.frozen.length) return;
    ev.preventDefault();
    e.setRangeText(rich, e.selectionStart, e.selectionEnd, "end");
    e.dispatchEvent(new Event("input"));
  };
  e.oninput = () => {
    if (doc.frozen.length) {
      e.value = doc.text;
      status("请先解除冻结后再编辑原文");
      return;
    }
    doc.text = e.value;
    dirty = true;
    reset();
    status("未保存 · " + doc.text.length + " 字符");
  };
  $("#query").oninput = () => {
    doc.query = value("query");
    dirty = true;
    reset();
  };
  $("#format").onchange = () => {
    doc.format = value("format");
    dirty = true;
    reset();
  };
  let importSequence = 0;
  $("#file").onchange = async (event) => {
    const input = event.currentTarget;
    const file = input.files[0];
    if (!file) return;
    input.value = "";
    const request = ++importSequence;
    const sameView = viewOwner();
    const alive = () => request === importSequence && sameView();
    try {
      if(file.size>(boot.import_max_bytes ?? 12_000_000))
        throw Error("文件超过 12 MB，请拆分后导入");
      if (dirty && !confirm("导入会替换尚未保存的修改。要继续导入吗？")) {
        status("已取消导入，当前稿件已保留");
        return;
      }
      const previous = JSON.stringify(doc);
      const version = rev;
      const changed = () => version !== rev || previous !== JSON.stringify(doc);
      const keepEdits = () => status("导入期间稿件已修改，已保留当前编辑。保存后可重新导入。");
      const f = file.name.split(".").pop().toLowerCase(),
        format = { txt: "text", md: "markdown", htm: "html" }[f] || f;
      status("正在读取导入文件…");
      const arr = new Uint8Array(await file.arrayBuffer());
      requireCurrent(alive);
      if (changed()) return keepEdits();
      let raw = "";
      for (let i = 0; i < arr.length; i += 8192)
        raw += String.fromCharCode(...arr.subarray(i, i + 8192));
      const data = await api("import", { space, format, data: btoa(raw) }, alive);
      requireCurrent(alive);
      if (changed()) return keepEdits();
      const existing = new Set([...project.articles,...(project.new_drafts||[])].map(a=>a.name));
      let name = file.name;
      for (let n=2; existing.has(name); n++) name = file.name+" ("+n+")";
      loadDoc();
      Object.assign(doc, data, { name });
      dirty = true;
      await go(1);
      if (doc.name===name && $("#editor")?.value===data.text.replace(/\r\n?/g,"\n"))
        status(name===file.name ? "已导入，请核对后保存版本" : "已按新名称导入，同名旧稿已保留");
    } catch (e) {
      if (alive()) error(e);
    }
  };
  const roles = {
    TITLE: "标题",
    HEADING: "章节",
    TABLE: "表格",
    PARAGRAPH: "段落",
    QUOTE: "引用",
    AUTHOR: "作者",
    PUBLISHED: "日期",
    LIST_ITEM: "列表",
  };
  if (graph)
    inspect(
      "文档结构",
      graph.Block.map((b, i) =>
        ["TABLE_CELL", "TABLE_ROW"].includes(b.block_type)
          ? ""
          : `<button class="tree" data-act="jump" data-k="${i}"><small>${h(roles[b.role] || "内容")}</small>${h(b.normalized_text.slice(0, 28))}</button>`,
      ).join("") +
        "<h2>事实线索</h2>" +
        kv({
          待确认: graph.Claim.length,
          表格单元: graph.TableCell.length,
          证据缺口: graph.diagnosis.unsupported.length,
        }) +
        hint("选择段落定位原文。数字与条件仅作为待审线索。"),
    );
}
act.index = () => go(1);
act.upload = () => {
  $("#file").click();
};
act.jump = (i) => {
  const b = graph.Block[i],
    e = $("#editor");
  e.focus();
  const pos = (n) => [...doc.text].slice(0,n).join("").replace(/\r\n?/g,"\n").length;
  e.setSelectionRange(pos(b.source_start), pos(b.source_end));
  e.scrollTop = Math.max(
    0,
    e.value.slice(0, pos(b.source_start)).split("\n").length * 30 - 105,
  );
};
act.freeze = () => {
  const e = $("#editor");
  if (e.selectionEnd === e.selectionStart) throw Error("请先选择原文片段");
  doc.frozen.push(
    [e.selectionStart, e.selectionEnd].map(n=>{
      let source=0, view=0;
      for(const m of doc.text.matchAll(/\r\n|[\s\S]/gu)){
        if(view===n)return source;
        view+=m[0]==="\r\n"?1:m[0].length;
        source+=m[0]==="\r\n"?2:1;
      }
      if(view!==n)throw Error("选区边界无效，请重新选择");
      return source;
    }),
  );
  dirty = true;
  reset();
  return go(1);
};
act.unfreeze = () => {
  doc.frozen = [];
  dirty = true;
  reset();
  return go(1);
};
let saving = null;
act.save = async () => {
  const article = doc;
  if (saving === article) return;
  saving = article;
  try {
    await saveEditor();
  } finally {
    if (saving === article) saving = null;
  }
};
async function saveEditor() {
  const alive = viewOwner();
  clearTimeout(draftTimer);
  await draftPending.catch(()=>{});
  await draftReady;
  requireCurrent(alive);
  requireReviewedDraft();
  const submitted = structuredClone(doc);
  rev = await save("article", submitted.name, submitted, rev);
  await fetchProject();
  requireCurrent(alive);
  // An acknowledgement applies only to the submitted snapshot. Later typing stays editable.
  dirty = JSON.stringify(doc) !== JSON.stringify(submitted);
  await go(1);
  if (dirty) {
    await act.keepDraft();
    status("已保存 v" + rev + " · 后续修改已另存草稿");
  } else {
    status("已保存 v" + rev);
  }
}
act.versions = async () => {
  const args = qs() + "&name=" + encodeURIComponent(doc.name);
  const [rows, drafts] = await Promise.all([api("versions"+args), api("flow/draft-history"+args)]);
  const revisionList = (items, draft) => items.length
    ? '<ol class="revision-list">' + items.map((r,i) =>
      '<li><div><strong>' + (draft ? '草稿' : '正式版') + ' v' + r.revision + '</strong>' +
      (draft ? '<span> · ' + r.characters + ' 字</span>' : '') +
      '<time>' + h(new Date(r.created).toLocaleString()) + '</time></div>' +
      btn(draft ? "copyDraft" : "restore", draft ? "另存副本" : "恢复", i) +
      '</li>').join("") + '</ol>'
    : hint(draft ? "暂无历史草稿" : "尚未保存正式版本");
  document.body.classList.remove("wide");
  inspect(
    "版本记录",
    hint("恢复后需另行保存。历史草稿可另存为新文章。") +
      revisionList(rows,false) +
      "<h2>历史草稿</h2>" + revisionList(drafts,true),
  );
  side.scrollTop=0;
  act.restore = (i) => {
    if (dirty && !confirm("恢复版本将替换当前修改，是否继续？")) return;
    doc = structuredClone(rows[i].body);
    reset();
    dirty = true;
    return go(1);
  };
  act.copyDraft = async i => {
    const selected=drafts[i];
    const existing=new Set([...project.articles,...(project.new_drafts||[])].map(a=>a.name));
    const base=doc.name+" · 草稿 v"+selected.revision;
    let name=base;
    for(let n=2;existing.has(name);n++)name=base+" ("+n+")";
    const source=JSON.stringify(doc);
    if(dirty)await act.keepDraft();
    const copy=await api("flow/draft-copy"+args+"&revision="+selected.revision);
    if(source!==JSON.stringify(doc))throw Error("稿件已变动，已保留当前修改。请重新选择要另存的草稿。");
    loadDoc({revision:0,body:{...copy,name}});
    dirty=true;
    await go(1);
    await act.keepDraft();
  };
};
act.read = async () => {
  graph = await api("diagnose", doc);
  const matches = [...graph.Evidence].sort((a, b) => a.start - b.start),
    chars = [...doc.text];
  let pos = 0,
    out = "";
  for (const x of matches) {
    if (x.start < pos) continue;
    out +=
      h(chars.slice(pos, x.start).join("")) + "<mark>" + h(x.quote) + "</mark>";
    pos = x.end;
  }
  main.innerHTML =
    title("原文预览 · 数值线索", btn("go", "返回编辑", 1)) +
    `<div class="paper">${out + h(chars.slice(pos).join(""))}</div>`;
};

function diagnose() {
  if (!graph) {
    main.innerHTML = hint("请新建或导入文章") + btn("go", "编辑文章", 1);
    return;
  }
  const fs = Object.entries(graph.features),
    d = graph.diagnosis;
  main.innerHTML =
    title("文章诊断", bar(btn("deepOpen","查询与证据图"),primary("go", "优化决策", 5))) +
    numbers({
      特征可用:
        fs.filter((x) => x[1].status === "AVAILABLE").length +
        " / " +
        fs.length,
      数值线索: graph.Claim.length,
      缺少就近来源: d.unsupported.length,
      查询意图: d.intent,
    }) +
    "<h2>冻结特征表</h2>" +
    table(
      "编号|特征|值|状态|原因或方法",
      fs.map(([k, f]) => [
        h(k),
        h(f.name),
        h(f.value ?? "—"),
        tag(f.status, f.status === "AVAILABLE" ? "tag" : "warn"),
        h(f.reason || f.method),
      ]),
      "feature",
    );
  inspect(
    "证据缺口",
    hint(doc.query) +
      d.unsupported
        .map((x) =>
          btn(
            "locate",
            x.quote + " · " + x.start + "–" + x.end,
            x.start,
            "tree",
          ),
        )
        .join("") +
      "<h2>建议</h2>" +
      d.recommendations.map((x) => tag(x.strategy) + hint(x.reason)).join("") +
      details("跨句关系", graph.Relation),
  );
  act.deepOpen = lazyPage(()=>import("./deep3.js"),"deepPage");
  act.feature = (i) => inspect(fs[i][1].name, pre(fs[i][1]));
}
act.locate = async (start) => {
  const i = graph.Block.findIndex(
    (b) => b.source_start <= +start && b.source_end > +start,
  );
  await go(1);
  if (i >= 0) act.jump(i);
};
function strategies() {
  const c = boot.catalog;
  main.innerHTML =
    title("策略库", btn("go", "查看关系图", 4)) +
    bar(
      tag(c.strategies.length + " 条策略"),
      tag(c.operations.length + " 项操作"),
      '<input id="filter" placeholder="搜索策略、编号或操作">',
    ) +
    '<div id="list"></div>';
  const render = () => {
    const needle = value("filter").toLowerCase();
    const entries = c.strategies.filter((s) =>
      [s.name, s.strategy_id, ...s.operation_ids]
        .join(" ")
        .toLowerCase()
        .includes(needle),
    );
    $("#list").innerHTML = table(
      "策略 ID|名称|版本|操作数|目标缺陷",
      entries.map((s) => [
        h(s.strategy_id),
        h(s.name),
        h(s.version),
        s.operation_ids.length,
        h(s.definition.mechanism_spec.target_defects.join(" · ")),
      ]),
      "pick",
    );
    act.pick = (i) => {
      selected = c.strategies.indexOf(entries[i]);
      card();
    };
  };
  $("#filter").oninput = render;
  render();
  card();
}
function card() {
  const c = boot.catalog,
    s = c.strategies[selected],
    ops = c.operations.filter((o) => s.operation_ids.includes(o.operation_id)),
    relations = c.relations.filter((r) =>
      [r.source, r.target].includes(s.strategy_id),
    );
  inspect(
    s.name,
    tag(s.strategy_id) +
      " " +
      tag("v" + s.version) +
      hint(s.definition.mechanism_spec.summary) +
      details("触发条件与排除项", s.definition.conditions) +
      details("研究依据", s.research_evidence) +
      "<h2>原子操作</h2>" +
      ops.map((o) => details(o.operation_id + " · " + o.name, o)).join("") +
      "<h2>关联策略</h2>" +
      relations
        .map((x) =>
          details(
            x.kind +
              " · " +
              (x.source === s.strategy_id ? x.target : x.source).slice(-4),
            x,
          ),
        )
        .join("") +
      bar(btn("go","策略模拟",16),btn("opHistory", "历史执行记录"), btn("tryOp", "本地试运行")),
  );
  act.tryOp = () =>
    modal(
      "隔离操作试运行",
      hint(
        "使用当前项目原文。未接入外部模型，不接受手填事实授权或前置完成标记。",
      ) +
        select(
          "op",
          ops.map((o) => o.operation_id + " · " + o.name),
        ) +
        field("target", "目标完整段落（诊断或移动可留空）") +
        field("startPos", "起始字符偏移（重复段必填）") +
        field("term", "待检查术语"),
      "执行检查",
      async () => {
        const payload = {
          ...doc,
          space,
          revision: rev,
          operation: value("op").split(" ")[0],
          target: value("target"),
          term: value("term"),
        };
        if (value("startPos") !== "") payload.start = Number(value("startPos"));
        const result = await api("operation", payload);
        inspect(
          result.operation_id,
          tag(result.status, result.changed ? "tag" : "warn") +
            hint(result.reason) +
            pre(result.details) +
            (result.changed ? btn("useDraft", "打开候选对照") : ""),
        );
        act.useDraft = () => {
          candidate = result;
          mode = "A";
          verification = decision = null;
          return go(6);
        };
      },
    );
  act.opHistory = async () => {
    historyData ??= await api("history");
    const rows = historyData.replay || [];
    const matching = rows.filter((x) =>
      s.operation_ids.some((k) => x.operations.includes(k)),
    );
    side.insertAdjacentHTML(
      "beforeend",
      hint("匹配 " + matching.length + " 份完整候选，未匹配不代表未尝试。") +
        matching
          .slice(0, 12)
          .map((x) => details(x.family + " / " + x.query, x))
          .join(""),
    );
  };
}
// Snapshots are compared locally and can never become execution input.
function compareCatalog(previous, current) {
  const stable = (value) => JSON.stringify(value, (_, item) =>
    item && typeof item === "object" && !Array.isArray(item)
      ? Object.fromEntries(Object.keys(item).sort().map((k) => [k, item[k]]))
      : item,
  );
  function index(catalog) {
    const entries = new Map();
    function put(key, value) {
      if (entries.has(key)) throw Error("重复标识");
      entries.set(key, value);
    }
    function id(key) {
      if (typeof key !== "string" || !key.trim() || key.length > 200)
        throw Error("无效标识");
      return key;
    }
    for (const k of ["strategies", "operations", "relations"])
      if (!Array.isArray(catalog[k])) throw Error("缺少目录");
    if (!catalog.strategies.length) throw Error("策略为空");
    for (const s of catalog.strategies) put("策略 " + id(s.strategy_id), s);
    for (const o of catalog.operations) put("操作 " + id(o.operation_id), o);
    for (const r of catalog.relations)
      put("关系 " + [r.source, r.kind, r.target].map(id).join(" → "), r);
    return entries;
  }
  const old = index(previous), now = index(current), rows = [];
  for (const k of new Set([...old.keys(), ...now.keys()])) {
    const a = old.get(k), b = now.get(k);
    if (stable(a) === stable(b)) continue;
    const fields = [...new Set([...Object.keys(a || {}), ...Object.keys(b || {})])]
      .filter((f) => stable(a?.[f]) !== stable(b?.[f]));
    rows.push([
      h(k), tag(!a ? "新增" : !b ? "移除" : "变更"),
      h(a?.version ?? "—") + " → " + h(b?.version ?? "—"),
      fields.map((f) => details(f, {
        快照: a && Object.hasOwn(a, f) ? a[f] : "（缺失）",
        当前: b && Object.hasOwn(b, f) ? b[f] : "（缺失）",
      })).join(""),
    ]);
  }
  return hint("本地快照 → 当前目录 · " + rows.length + " 项差异 · 仅供对照") +
    (rows.length ? table("条目|变化|版本|字段对照", rows) : "");
}
function network() {
  const c = boot.catalog;
  let zoom = 1;
  const nodes = c.strategies.map((s, i) => ({
      ...s,
      x: 28 + (i % 3) * 291,
      y: 31 + Math.floor(i / 3) * 103,
    })),
    map = Object.fromEntries(nodes.map((n) => [n.strategy_id, n]));
  main.innerHTML =
    title(
      "策略关系图",
      bar(
        btn("snapshot", "导出快照"),
        btn("compareCatalog", "版本对比"),
        btn("zoom", "−", -0.15),
        btn("zoom", "+", 0.15),
        btn("go", "重置", 4),
      ),
    ) +
    bar(
      tag("实线 · 依赖或协同"),
      tag("虚线 · 冲突", "bad"),
      hint("拖动节点调整位置，选择节点查看条件。"),
    ) +
    '<input type="file" id="reference" accept=".json" hidden>' +
    '<div id="comparison" aria-live="polite"></div>' +
    '<svg class="graph" viewBox="0 0 844 650"></svg>';
  act.snapshot = () => download("geo-strategies.json", c);
  const input = $("#reference"), panel = $("#comparison");
  act.compareCatalog = () => input.click();
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    input.value = "";
    panel.textContent = "正在比较…";
    input.disabled = true;
    try {
      if (file.size > 2 * 1024 * 1024) throw Error("文件过大");
      panel.innerHTML = compareCatalog(JSON.parse(await file.text()), c);
    } catch {
      panel.textContent = "无法比较，请选择导出的有效目录快照（JSON，最多 2 MiB）。";
    } finally {
      input.disabled = false;
    }
  };
  const svg = $(".graph");
  function draw() {
    const id = nodes[selected].strategy_id;
    svg.innerHTML =
      `<g transform="scale(${zoom})">` +
      c.relations
        .map((r) => {
          const a = map[r.source],
            b = map[r.target];
          return a && b
            ? `<line class="${r.kind.includes("CONFLICT") ? "conflict" : ""} ${[a, b].includes(map[id]) ? "" : "dim"}" x1="${a.x + 101}" x2="${b.x + 101}" y1="${a.y + 24}" y2="${b.y + 24}"/>`
            : "";
        })
        .join("") +
      nodes
        .map(
          (n, i) =>
            `<g data-node="${i}" transform="translate(${n.x},${n.y})" class="${selected === i ? "picked" : ""}"><rect width="205" height="47" rx="6"/><text x="12" y="29">${n.strategy_id.slice(-4)}　${h(n.name)}</text></g>`,
        )
        .join("") +
      "</g>";
    svg.setAttribute("viewBox", `0 0 ${844 * zoom} ${650 * zoom}`);
    svg.style.width = zoom * 100 + "%";
  }
  act.zoom = (k) => {
    zoom = Math.max(0.65, Math.min(2, zoom + Number(k)));
    draw();
  };
  let drag;
  svg.onpointerdown = (e) => {
    const n = e.target.closest("[data-node]");
    if (!n) return;
    selected = +n.dataset.node;
    drag = nodes[selected];
    svg.setPointerCapture(e.pointerId);
    draw();
    card();
  };
  svg.onpointermove = (e) => {
    if (!drag) return;
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(
      svg.getScreenCTM().inverse(),
    );
    drag.x = Math.max(0, Math.min(635, p.x / zoom - 100));
    drag.y = Math.max(0, Math.min(600, p.y / zoom - 24));
    draw();
  };
  svg.onlostpointercapture = svg.onpointerup = () => (drag = null);
  draw();
  card();
}
function planInputs() {
  $("#algorithm").onchange = () => {
    algorithm = value("algorithm");
    decision = candidate = verification = null;
    if (page === 5) planning().catch(error);
    else optimize();
  };
}
async function planning() {
  if (!doc.text) {
    main.innerHTML = hint("请先编辑文章");
    return;
  }
  decision = await api("plan", {
    ...doc,
    space,
    revision: rev,
    algorithm,
    budget,
  });
  if (page !== 5) return;
  const r = decision.result,
    actions = decision.problem.actions;
  main.innerHTML =
    title("优化决策", tag("研究代理分 · 无真实收益", "warn")) +
    bar(
      select("algorithm", boot.algorithms, algorithm),
      "<small>编辑预算</small>",
      `<input type="number" min="0" id="budget" value="${budget}">`,
      primary("plan", "重新求解"),
    ) +
    numbers({
      预期代理分: r.gain,
      预计成本: r.cost,
      风险分: r.risk,
      搜索节点: r.nodes,
      "耗时 ms": Number(r.elapsed_ms).toFixed(2),
    }) +
    "<h2>操作顺序</h2>" +
    bar(
      ...(r.operations.length
        ? r.operations.map((x, i) => tag(i + 1 + "　" + x))
        : [tag("NO_OP · 保留原文")]),
      btn("go", "预览候选 →", 6),
    ) +
    "<h2>候选与前置条件</h2>" +
    table(
      "策略|操作|代理分|成本|前置状态|求解结果",
      actions.map((a) => [
        h(a.strategy),
        h(a.id),
        a.gain,
        a.cost,
        h(a.requires?.join() || "—"),
        r.operations.includes(a.id)
          ? tag("已选")
          : h(r.excluded[a.id] || "未选"),
      ]),
    ) +
    hint(
      decision.reason ||
        "本地预览用主体检查作为零分前置，结论移动记 2 个研究分。可用贪心与两步规划对照前置依赖。",
    ) +
    details("输入约束", decision.problem);
  inspect(
    "求解记录",
    kv({
      算法: algorithm,
      求解状态: r.status,
      可行性: r.feasible ? "可行" : "不可行",
      证明最优: r.optimal ? "是" : "否",
      上界: r.bound,
      差距: r.gap,
      峰值字节: r.peak_bytes,
      停止原因: r.stop_reason,
    }) +
      details("搜索轨迹", r.trace) +
      details("回退路径", r.fallback),
  );
  planInputs();
}
act.plan = () => {
  budget = Number(value("budget"));
  if (!Number.isInteger(budget) || budget < 0) throw Error("需要非负整数预算");
  candidate = verification = null;
  return planning();
};
function diff(a, b) {
  const x = a.split("\n"),
    y = b.split("\n");
  let p = 0;
  while (p < x.length && x[p] === y[p]) p++;
  const build = (lines, other, t) =>
    lines
      .map((line, i) => {
        if (!line || i < p || other[i] === line) return h(line);
        const moved = other.indexOf(line) !== i && other.includes(line);
        return !moved || /^(结论|综上|摘要)/.test(line)
          ? `<${t}>${h(line)}</${t}>`
          : h(line);
      })
      .join("\n");
  return `<div class="split"><div><h3>原文</h3><div class="paper">${build(x, y, "del")}</div></div><div><h3>候选</h3><div class="paper">${build(y, x, "ins")}</div></div></div>`;
}
function optimize() {
  main.innerHTML =
    title("文章优化", tag("仅供复核 · 禁止发布", "warn")) +
    bar(
      select(
        "mode",
        ["A · 保留原文事实", "B · 语义优化", "C · 知识增强"],
        ["A · 保留原文事实", "B · 语义优化", "C · 知识增强"].find(
          (x) => x[0] === mode,
        ),
      ),
      select("algorithm", boot.algorithms, algorithm),
      select(
        "model",
        mode === "A" ? ["本地确定性执行器"] : ["未配置 · 外部调用关闭"],
      ),
      primary("generate", "生成预览"),
    ) +
    (candidate
      ? bar(
          tag(candidate.status, candidate.changed ? "tag" : "warn"),
          hint(candidate.reason),
          btn("go", "核验候选", 7),
          btn("rollback", "退回原文"),
        ) + diff(doc.text, candidate.text)
      : hint(
          "本地模式仅对有明确锚点且通过约束的结论进行移动。语义优化及知识增强需要额外授权。",
        ) + pre(doc.text));
  inspect(
    "执行详情",
    kv({
      模式: mode,
      算法: algorithm,
      编辑预算: budget,
      候选状态: candidate?.status || "尚未运行",
    }) +
      details("已求解顺序", decision?.result.operations || []) +
      details("字符级补丁", candidate?.details || {}) +
      hint("人工裁决在事实核验页记录，不触发发布。"),
  );
  $("#mode").onchange = () => {
    mode = value("mode")[0];
    candidate = verification = null;
    optimize();
  };
  planInputs();
}
act.generate = async () => {
  decision = await api("plan", {
    ...doc,
    space,
    revision: rev,
    algorithm,
    budget,
  });
  candidate = await api("preview", {
    ...doc,
    space,
    revision: rev,
    mode,
    algorithm,
    budget,
  });
  verification = null;
  optimize();
};
act.rollback = () => {
  candidate = verification = null;
  optimize();
};
async function verifyPage() {
  const text = candidate?.text ?? doc.text;
  if (!doc.text) {
    main.innerHTML = hint("请先编辑文章");
    return;
  }
  verification = await api("verify", {
    ...doc,
    candidate: text,
    revision: dirty ? 0 : rev,
    space,
  });
  if (page !== 7) return;
  const v = verification;
  main.innerHTML =
    title("事实核验", tag(v.status, v.status === "PASS" ? "tag" : "warn")) +
    bar(
      hint(
        (dirty || !rev ? "临时原文" : "绑定原稿 v" + rev) +
          (candidate ? " · 候选对照" : " · 原文自检"),
      ),
      btn("manual", "粘贴候选"),
      primary("review", "记录裁决"),
    ) +
    table(
      "级别|检查代码|说明|原文或候选起点",
      v.findings.map((f) => [
        tag(f.severity, f.severity === "BLOCKED" ? "bad" : "warn"),
        h(f.code),
        h(f.detail),
        f.start,
      ]),
      "finding",
    ) +
    '<h2>事实对齐</h2><div class="split">' +
    [v.source_facts, v.candidate_facts]
      .map(
        (fs, j) =>
          "<div><h3>" +
          (j ? "候选" : "原文") +
          " · " +
          fs.length +
          "</h3>" +
          fs.map((f) => details(f.text, f)).join("") +
          "</div>",
      )
      .join("") +
    "</div>" +
    details("完整核验记录", v);
  inspect(
    "独立核验",
    kv({
      规则: v.rule_status,
      补丁: v.patch_status,
      "中文 NLI": v.nli.status,
      发布资格: "关闭",
    }) +
      hint("选中问题可查看证据位置。结论移动后仍需核实跨段限定。") +
      "<h2>本地裁决</h2>" +
      project.reviews
        .filter((x) => x.body.candidate === v.candidate_sha256)
        .map((x) => details(x.body.decision, x.body))
        .join(""),
  );
  act.finding = (i) => {
    const f = v.findings[i],
      chars = [...(f.document === "candidate" ? text : doc.text)],
      a = f.start,
      b = f.end;
    inspect(
      f.code,
      hint(f.detail) +
        (a == null
          ? pre(chars.join(""))
          : `<p>${h(chars.slice(Math.max(0, a - 50), a).join(""))}<mark>${h(chars.slice(a, b).join(""))}</mark>${h(chars.slice(b, b + 50).join(""))}</p>`),
    );
  };
  act.manual = () =>
    modal("手动对照", area("manualText", text, 10), "重新核验", () => {
      candidate = {
        text: value("manualText"),
        status: "MANUAL",
        changed: value("manualText") !== doc.text,
      };
      return go(7);
    });
  act.review = () =>
    modal(
      "人工复核",
      select("verdict", ["退回修改", "待补证", "研究留档"]) +
        field("reason", "裁决依据"),
      "保存裁决",
      async () => {
        await save("review", crypto.randomUUID(), {
          decision: value("verdict"),
          reason: value("reason"),
          source: v.source_sha256,
          candidate: v.candidate_sha256,
          status: v.status,
        });
        await fetchProject();
        await go(7);
      },
    );
}

const jobsLabel = {
  article: "文章处理",
  diagnosis: "诊断",
  optimize: "候选生成",
  experiment: "实验",
  metrics: "指标分析",
  lifecycle: "生命周期扫描",
  dataset: "历史数据集",
  train: "合成训练", lab2_experiment:"注册实验",lab2_train:"影子训练",
  report: "审计报告",
};
let lastJob,
  activeJobs = [];
async function queue(kind, payload) {
  lastJob = await api("jobs", {
    space,
    kind,
    payload,
    key: crypto.randomUUID(),
  });
  await refreshJobs();
  status("任务已排队 · " + lastJob.slice(0, 8));
  await act.job(lastJob);
}
async function refreshJobs() {
  const target = $("#jobs");
  if (!target) return;
  const rows = await api("jobs" + qs());
  if (!target.isConnected) return;
  activeJobs = rows.filter((x) => ["queued", "running"].includes(x.status));
  const filtered = rows.filter((x) =>
    page === 8
      ? x.kind === "experiment"
      : page === 13
        ? ["dataset", "train"].includes(x.kind)
        : true,
  );
  target.innerHTML = table(
    "任务|编号|状态|进度|尝试|创建时间",
    filtered.map((x) => [
      jobsLabel[x.kind],
      h(x.id.slice(0, 8)),
      tag(
        x.status,
        x.status === "done" ? "tag" : x.status === "failed" ? "bad" : "warn",
      ),
      x.checkpoint?.total
        ? x.checkpoint.done + " / " + x.checkpoint.total
        : "—",
      x.attempt,
      new Date(x.created).toLocaleString(),
    ]),
    "jobRow",
  );
  act.jobRow = (i) => act.job(filtered[i].id);
}
act.job = async (id) => {
  const row = await api("jobs/" + id + qs());
  lastJob = id;
  const controls =
    {
      running: ["pause", "cancel"],
      queued: ["pause", "cancel"],
      paused: ["resume", "cancel"],
      failed: ["retry", "cancel"],
    }[row.status] || [];
  const r = row.result;
  inspect(
    jobsLabel[row.kind],
    kv({
      状态: row.status,
      尝试: row.attempt,
      错误: row.error || "无",
      编号: id.slice(0, 8),
    }) +
      bar(
        ...controls.map((a) =>
          btn(
            "control",
            { pause: "暂停", resume: "续跑", cancel: "取消", retry: "重试" }[a],
            a,
          ),
        ),
        btn("job", "刷新", id),
      ) +
      (r?.summary ? details("统计区间与对照", r.summary) : "") +
      (r?.models
        ? hint("仅合成样本 · 无正式发布") +
          r.models
            .map((m) =>
              kv({ [m.algorithm + " / " + m.metric]: m.score.toFixed(4) }),
            )
            .join("") +
          details("策略发现 · 隔离候选", r.quarantine)
        : "") +
      (r ? btn("download", "导出结果 JSON") + details("完整结果", r) : "") +
      details("执行日志", row.events) +
      details("任务参数", row.payload),
  );
  act.download = () => download(row.kind + "-" + id + ".json", r);
};
function download(name, v) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([json(v)], { type: "application/json" }),
  );
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
act.control = async (action) => {
  await api("jobs/" + lastJob + "/" + action, { space });
  await refreshJobs();
  await act.job(lastJob);
};
setInterval(async () => {
  if (!$("#jobs") || !activeJobs.length) return;
  const follow = activeJobs.some((x) => x.id === lastJob);
  try {
    await refreshJobs();
    if (follow && $("#jobs")) await act.job(lastJob);
  } catch (e) {
    error(e);
  }
}, 1100);
async function experiments() {
  main.innerHTML =
    title(
      "实验中心",
      bar(btn("newExp", "新建实验"), primary("run", "运行批次")),
    ) +
    bar(
      tag(experiment.environment),
      tag(experiment.dataset),
      tag(experiment.model),
      hint(
        "种子 " +
          experiment.seed +
          " · " +
          (experiment.families?.length ||
            new Set((experiment.records || []).map((x) => x.family)).size) +
          " 个文章族",
      ),
    ) +
    "<h2>" +
    h(experiment.question || experiment.protocol_ref) +
    "</h2>" +
    table(
      "实验臂|检索或规划|切分|Token 预算|重排",
      experiment.arms.map((a) => [
        h(a.id || a),
        h(a.ranker || a.planner || experiment.metric),
        h(a.split),
        h(a.budget),
        h(a.reranker || "none"),
      ]),
    ) +
    "<details><summary>编辑预注册、数据集与实验臂 JSON</summary>" +
    area("exp", json(experiment), 14) +
    bar(btn("updateExp", "校验并应用"), btn("exportExp", "导出配置")) +
    '</details><h2>批次记录</h2><div id="jobs"></div>';
  inspect(
    "实验协议",
    hint(experiment.hypothesis) +
      kv({
        数据版本: experiment.version,
        类型: experiment.kind || "导入观测",
        推理环境: "本机 CPU",
        外部生成: "关闭",
      }) +
      hint(
        "配置在提交时冻结。相同文章族先聚合，再计算配对区间。点击批次查看进度与结果。",
      ) +
      bar(btn("dense", "载入 BGE-M3 方案"), btn("fixed", "固定来源")),
  );
  await refreshJobs();
}
act.dense = async () => {
  experiment = boot.dense;
  await experiments();
};
act.fixed = async () => {
  experiment = boot.fixed;
  await experiments();
};
act.newExp = () => {
  experiment = structuredClone(boot.experiment);
  return experiments();
};
act.exportExp = () => download("experiment.json", JSON.parse(value("exp")));
act.updateExp = async () => {
  const cfg = JSON.parse(value("exp"));
  await api("validate", cfg);
  experiment = cfg;
  await experiments();
};
act.run = async () => {
  const cfg = JSON.parse(value("exp"));
  await api("validate", cfg);
  experiment = cfg;
  await queue("experiment", cfg);
};
function analysis() {
  const d = historyData;
  if (!d.available) {
    main.innerHTML = hint("历史实验目录未配置");
    return;
  }
  const a = d.audit,
    l = d.ledger;
  main.innerHTML =
    title("实验分析", tag("GEO-MODEL-002-R2-HOTFIX")) +
    numbers({
      账本调用: l.calls,
      目标模型返回: a?.returned,
      "HTTP 429": a?.http_429,
      完整候选: a?.reconstructed,
      估算墨点: Number(l.estimate).toFixed(3),
    }) +
    bar(
      btn("group", "实验组", "arm"),
      btn("group", "行业", "industry"),
      btn("group", "文章族", "family"),
    ) +
    '<div id="groups"></div>' +
    hint(
      "表内为历史记录。E 组复用首轮稿，不重复计入完整候选。行级代理净分含回退，组间费用存在复用，不能相加或解释为真实平台收益。",
    ) +
    "<h2>离线重评 · 逐篇对照</h2>" +
    table(
      "文章族|查询|实验臂|门控|质量变化|扣分与复核原因",
      d.reward_rows.map((r) => [
        h(r.family),
        h(r.query_id),
        h(r.arm),
        tag(r.gate, r.gate === "BLOCKED" ? "bad" : "warn"),
        h(r.delta_quality || "—"),
        h(r.reasons),
      ]),
      "reward",
    ) +
    "<h2>检索对照</h2>" +
    table(
      "实验臂|稿件|检索|切分|预算|MRR|Recall@5",
      d.retrieval.map((r) =>
        [
          r.arm,
          r.artifact,
          r.ranker,
          r.split,
          r.budget,
          r.mrr,
          r.recall_at_5,
        ].map(h),
      ),
    ) +
    details("历史文章族配对与统计区间", d.paired);
  act.group = (field) => {
    $("#groups").innerHTML = table(
      "分组|记录|原始完整标记|保留修改|估算墨点|行均代理净分",
      Object.entries(d.groups[field]).map(([k, v]) => [
        h(k),
        v.n,
        v.complete +
          `<span class="meter"><i style="width:${(100 * v.complete) / v.n}%"></i></span>`,
        v.edited,
        v.ink.toFixed(3),
        v.proxy?.toFixed(4),
      ]),
      "stat",
    );
    act.stat = (i) => {
      const [key, v] = Object.entries(d.groups[field])[i];
      inspect(
        key,
        kv(v.states) +
          details(
            "文章级记录",
            d.rows.filter((x) => x[field] === key),
          ),
      );
    };
  };
  act.group("arm");
  act.reward = (i) => inspect("研究门控", pre(d.reward_rows[i]));
  inspect(
    "回放基线",
    kv({
      "累计 Token": a?.total_tokens?.toLocaleString(),
      推理无正文: a?.all_reasoning_empty_length,
      原保留稿: a?.retained,
      复制结论: a?.retained_copies,
      修复后保留: a?.replay_kept,
      实际扣款: l.actual,
    }) +
      "<h2>独立规则重验</h2>" +
      kv(a?.recheck || {}) +
      details("E 组停止原因", a?.E_stop) +
      details("十四维评价", d.reward) +
      hint("规则通过不构成发布资格。"),
  );
}
function lifecycle() {
  main.innerHTML =
    title("策略生命周期", tag("隔离档案 · 正式迁移关闭", "warn")) +
    table(
      "策略|版本|冻结状态|样本|风险暂停|工单",
      life.map(({ body: p }) => [
        h(p.name),
        h(p.version),
        h(p.status),
        p.sample_size,
        p.paused ? tag("暂停", "bad") : "否",
        p.tickets.length,
      ]),
      "life",
    );
  act.life(selected);
}
act.life = (i) => {
  selected = +i;
  const p = life[i].body;
  inspect(
    p.name,
    tag(p.status) +
      kv({
        证据等级: p.evidence_level || "未验证",
        版本: p.version,
        复核时间: p.next_review_at || "未配置",
        风险告警: p.alerts.length,
      }) +
      bar(btn("scan", "立即扫描"), btn("pause", "研究暂停")) +
      p.tickets
        .map(
          (t, j) =>
            details(t.status + " · " + t.reason, t) +
            (t.status === "open" ? btn("ticket", "处理工单", j) : ""),
        )
        .join("") +
      "<h2>策略时间轴</h2>" +
      p.history.map((x) => details(x.at + " · " + x.event.type, x)).join("") +
      details("历史与完整档案", p),
  );
  const event = async (event) => {
    await api("lifecycle", {
      space,
      id: p.strategy_id,
      base: life[i].revision,
      event,
    });
    await go(10);
  };
  act.scan = () => event({ type: "scan" });
  act.pause = () =>
    modal("仅暂停研究调用", field("reason", "理由"), "确认暂停", () =>
      event({ type: "pause", reason: value("reason") }),
    );
  act.ticket = (j) =>
    modal(
      "研究工单复核",
      select("result", ["accept", "reject"]) + field("reason", "复核理由"),
      "记录决定",
      () =>
        event({
          type: "review",
          decision: value("result"),
          reason: value("reason"),
          ticket_id: p.tickets[j].id,
        }),
    );
};
function observations() {
  const t = project.trends;
  main.innerHTML =
    title("平台观测", primary("importObs", "导入回答")) +
    bar(...boot.platforms.map((p) => tag(p))) +
    hint(
      "仅接受已授权的离线快照。同名平台的不同产品、模型、版本与联网模式分开统计。",
    ) +
    "<h2>历史趋势</h2>" +
    table(
      "日期|平台|产品|版本|模式|品牌提及|有效引用",
      t.map((x) =>
        [
          x.date,
          x.platform,
          x.product,
          x.version,
          x.mode,
          x.mentions,
          x.resolved,
        ].map(h),
      ),
    ) +
    "<h2>回答快照</h2>" +
    table(
      "平台|查询|回答预览|来源|异常",
      project.observations.map((x) => [
        h(x.raw.platform),
        h(x.raw.query),
        h(x.raw.answer.slice(0, 85)),
        x.sources.length,
        x.alerts.length,
      ]),
      "obs",
    );
  if (project.observations.length) act.obs(0);
  else
    inspect(
      "采集边界",
      hint("外部 API 待授权。支持手动、CSV、JSON、Markdown 回答导入。"),
    );
}
act.obs = (i) => {
  const x = project.observations[i];
  inspect(
    x.raw.platform + " / " + x.raw.product,
    hint(x.raw.answer) +
      kv({
        来源: x.raw.origin,
        引用位置: x.citations.length,
        精确采用率: x.exact_adoption,
      }) +
      details("引用来源", x.sources) +
      details("引用映射", x.citations) +
      details("品牌及别名", x.mentions) +
      details("异常", x.alerts) +
      details(
        "同期排名变化",
        project.trends.filter(
          (t) =>
            t.query === x.raw.query &&
            t.product === x.raw.product &&
            t.platform === x.raw.platform,
        ),
      ),
  );
};
act.importObs = () =>
  modal(
    "授权回答导入",
    bar(
      select("platform", boot.platforms),
      select("product", boot.products),
      select("mode", boot.modes),
      select("inputFmt", ["manual", "markdown", "json", "csv"]),
    ) +
      '<div class="split">' +
      field("ver", "模型版本", "unknown") +
      field("model", "模型", "unknown") +
      field("collected", "日期", new Date().toISOString().slice(0, 10)) +
      field("origin", "数据来源", "手动记录") +
      "</div>" +
      field("q", "查询") +
      field("brand", "品牌及别名，以逗号分隔") +
      field("urls", "来源 URL，以空格分隔") +
      area("content", "", 5) +
      '<label><input id="online" type="checkbox"> 使用联网搜索</label><label><input id="auth" type="checkbox"> 已取得快照本地研究授权</label>',
    "保存快照",
    async () => {
      const [brand, ...aliases] = value("brand")
        .split(/[,，]/)
        .map((x) => x.trim())
        .filter(Boolean);
      const result = await api("observe", {
        space,
        format: value("inputFmt"),
        content: value("content"),
        meta: {
          platform: value("platform"),
          product: value("product"),
          mode: value("mode"),
          origin: value("origin"),
          version: value("ver"),
          model: value("model"),
          date: value("collected"),
          query: value("q"),
          brands: brand ? { [brand]: aliases } : {},
          sources: value("urls").split(/\s+/).filter(Boolean),
          online: $("#online").checked,
          authorized: $("#auth").checked,
        },
      });
      await fetchProject();
      observations();
      status("新增 " + result.added + " 份，重复 " + result.duplicates + " 份");
    },
  );
function models() {
  act.localOpen=lazyPage(()=>import("./local8.js"),"localPage");
  const l = historyData.ledger;
  main.innerHTML =
    title("模型管理", bar(primary("localOpen","本机推理"),btn("profile", "登记配置"))) +
    table(
      "供应商|模型 ID|版本|验证状态",
      boot.models.map((p) => [
        h(p.provider),
        h(p.id || "—"),
        h(p.version),
        tag(p.validation, p.validation === "未配置" ? "warn" : "tag"),
      ]),
      "model",
    ) +
    (l
      ? "<h2>历史账本 · 按原始实验臂</h2>" +
        table(
          "组别|调用|输入|输出|推理|累计秒|估算墨点",
          Object.entries(l.groups).map(([k, r]) => [
            h(k),
            r.calls,
            r.prompt,
            r.output,
            r.reasoning,
            (r.ms / 1000).toFixed(1),
            h(r.ink),
          ]),
        ) +
        details("故障分类", historyData.audit?.response_classes) +
        hint("原账本存在未归组调用。实际扣费待供应商对账。")
      : "") +
    details("项目登记 · 待验证", project.settings);
  act.model(2);
}
act.model = (i) => {
  const p = boot.models[i];
  inspect(
    p.provider,
    tag(p.validation, "warn") +
      hint("不启用网络调用。空值表示尚未取得能力证据。") +
      pre(p),
  );
};
act.profile = () =>
  modal(
    "登记供应商配置",
    select(
      "provider",
      boot.models.map((p) => p.provider),
    ) +
      field("model", "模型 ID") +
      field("version", "版本") +
      field("reasoning", "推理模式") +
      hint("不要输入密钥。登记后不会启用外部调用。"),
    "保存登记",
    async () => {
      await save(
        "settings",
        crypto.randomUUID(),
        Object.fromEntries(
          ["model", "version", "reasoning", "provider"].map((k) => [
            k,
            value(k),
          ]),
        ),
      );
      await fetchProject();
      models();
    },
  );
async function learning() {
  main.innerHTML =
    title("数据与学习", tag("研究隔离区")) +
    "<h2>历史数据集</h2>" +
    hint("从历史回执构建描述性样本索引。仅保留文章族、查询、实验臂和长度。") +
    btn("queue", "构建候选索引", "dataset") +
    "<h2>合成验证</h2>" +
    hint(
      "按时间和文章族拆分。线性回归、逻辑回归和 GBDT 使用均方误差，排序模型单独计算配对准确率。",
    ) +
    bar(
      '<small>随机种子</small><input id="seed" type="number" value="42">',
      primary("queue", "运行离线训练", "train"),
    ) +
    '<h2>训练与数据任务</h2><div id="jobs"></div>';
  inspect(
    "验证范围",
    hint(
      "所有新策略仅进入候选审核区。模型比较与策略发现结果可在任务详情中展开。",
    ) + hint("缺少实际倾向概率的历史数据不用于因果结算。"),
  );
  await refreshJobs();
}
act.queue = (k) =>
  queue(
    k,
    k === "train"
      ? { seed: Number(value("seed")) }
      : ["article", "diagnosis", "optimize"].includes(k)
        ? { ...doc, revision: rev }
        : {},
  );
async function system() {
  const s = await api("system");
  main.innerHTML =
    title("系统管理", btn("backup", "项目备份与恢复演练")) +
    numbers({
      PostgreSQL: s.pg,
      向量扩展: s.vector,
      "数据库 MB": (s.bytes / 1048576).toFixed(1),
      "可用磁盘 GB": (s.free / 1073741824).toFixed(1),
    }) +
    "<h2>任务队列</h2>" +
    bar(
      ...[
        "article",
        "diagnosis",
        "optimize",
        "metrics",
        "lifecycle",
        "report",
      ].map((k) => btn("queue", jobsLabel[k], k)),
      btn("go", "刷新", 14),
    ) +
    '<div id="jobs"></div>';
  inspect(
    "本地运行环境",
    kv({
      数据库: s.db,
      迁移: s.version_num,
      工作线程: s.workers,
      备份数: s.backups,
      外部请求: "关闭",
    }) +
      hint(
        "点击任务查看事件日志。备份将当前项目记录写入本地 ZIP，在临时表恢复并校验，原表保持不变。",
      ),
  );
  await refreshJobs();
}
act.backup = async () =>
  inspect("恢复演练", pre(await api("backup", { space })));
const lazyPage = (load, name) => async () => {
  const alive = viewOwner();
  const module = await load();
  requireCurrent(alive);
  return module[name](context());
};
const pages = [
  projects,
  editor,
  diagnose,
  strategies,
  network,
  planning,
  optimize,
  verifyPage,
  experiments,
  analysis,
  lifecycle,
  observations,
  models,
  learning,
  system,
  lazyPage(()=>import("./flow.js"),"flowPage"),
  lazyPage(()=>import("./research2.js"),"dslPage"),
  lazyPage(()=>import("./research2.js"),"scopePage"),
  lazyPage(()=>import("./review2.js"),"rewardPage"),
  lazyPage(()=>import("./review2.js"),"reviewPage"),
  lazyPage(()=>import("./lab2.js"),"labPage"),
  lazyPage(()=>import("./lab2.js"),"learnPage"),
  lazyPage(()=>import("./obs2.js"),"observePage"),
  lazyPage(()=>import("./dr2.js"),"restorePage"),
];

let draftTimer, draftPending=Promise.resolve(),draftToken=0, undoStack=[],redoStack=[], draftBase=0;
let draftReady=Promise.resolve(), draftNeedsReview=false;
function requireReviewedDraft(){
  if(!draftNeedsReview)return;
  const issue=Error("请先核对待恢复的草稿");
  issue.editorConflict=true;
  throw issue;
}
function rememberDraft(snap,revision){
 const item={name:snap.name,revision,characters:[...snap.text].length,format:snap.format,created:new Date().toISOString()};
 project.new_drafts=[item,...(project.new_drafts||[]).filter(x=>x.name!==snap.name)];
}
act.forkLocal=()=>{
  if(page!==1 || !$("#editor") || switching)return;
  const current=doc,owner=space,token=draftToken;
  const valid=()=>owner===space&&current===doc&&token===draftToken&&!switching;
  const existing=new Set([...project.articles,...(project.new_drafts||[])].map(x=>x.name));
  const base=current.name+" · 本地副本";
  let suggested=base;
  for(let i=2;existing.has(suggested);i++)suggested=base+" ("+i+")";
  modal("保留本地修改",field("forkName","副本名称",suggested)+hint("另存为未提交的新稿。原稿与另一窗口的修改都会保留。"),"保存副本",async()=>{
    requireCurrent(valid);
    const name=value("forkName").trim();
    if(!name||name===current.name)throw Error("请填写与原稿不同的副本名称");
    clearTimeout(draftTimer);
    const source=JSON.stringify(current);
    const copy={...structuredClone(current),name};
    const dialog=$("dialog");
    let written;
    try{
      written=await api("flow/draft",{...copy,space:owner,revision:0,base:0},valid);
    }catch(err){
      if(err.status===409)throw Error("该名称已有稿件，请更换名称。现有内容已保留。");
      throw err;
    }
    rememberDraft(copy,written);
    if(!dialog.open||source!==JSON.stringify(current)){
      status("副本已保存，当前输入仍在编辑器中");
      return;
    }
    loadDoc({revision:0,draftRevision:written,body:copy});
    dirty=true;
    await go(1);
    status("已另存本地副本，原稿保持不变");
  });
};
function editorShelf(){
 const e=$("#editor"), orig=structuredClone(doc), owner=space, version=rev;
 const token=++draftToken;
 // An autosave may cross a page transition. Its revision belongs only to this editor.
 const ownsDraft=()=>token===draftToken && owner===space && rev===version;
 const saved=api("flow/draft"+qs()+"&name="+encodeURIComponent(doc.name),undefined,ownsDraft);
 draftReady=saved.then(rows=>{
  if(token!==draftToken || !$("#editor"))return;
  const observed=rows[0]?.revision||0;
  // An editor with an unsaved article owns only the revision it actually opened.
  if(version===0 && observed!==draftBase){
    if(observed){
      $("#draftHint").innerHTML=hint("另一窗口已更新同名草稿。当前修改仍在本页。")+btn("loadDraft","重新打开最新草稿");
      act.loadDraft=async()=>{
        if(!ownsDraft() || !confirm("用另一窗口的最新草稿替换当前修改？"))return;
        const before=JSON.stringify(doc);
        const [fresh]=await api("flow/draft"+qs()+"&name="+encodeURIComponent(doc.name)+"&expected="+observed);
        if(!ownsDraft()||before!==JSON.stringify(doc))throw Error("仍有新输入，已保留当前修改。");
        const {revision,...body}=fresh.body;
        loadDoc({revision:0,draftRevision:fresh.revision,body:{...body,name:doc.name}});
        dirty=true;
        await go(1);
      };
    }
    return;
  }
  const pending=rows[0]?.body;
  if(pending?.revision!==rev){
    draftNeedsReview=false;
    draftBase=observed;
    return;
  }
  const content=d=>JSON.stringify([d.text,d.query,d.format,d.frozen,d.queries??[d.query].filter(Boolean)]);
  const candidate={...doc,...pending};
  if(!pending.queries && pending.query!==doc.query){
    candidate.queries=[...new Set([pending.query,...(doc.queries||[]).slice(1)].filter(Boolean))];
  }
  const differs=content(candidate)!==content(doc);
  draftNeedsReview=version>0&&observed!==draftBase&&differs;
  if(!draftNeedsReview)draftBase=observed;
  if(differs){
   $("#draftHint").innerHTML=btn("loadDraft","恢复未提交草稿");
   act.loadDraft=()=>{
     if(!ownsDraft() || (dirty&&!confirm("恢复草稿将替换当前修改，是否继续？")))return;
     const {text,query,format,frozen,queries}=candidate;
     draftBase=observed;
     draftNeedsReview=false;
     Object.assign(doc,{text,query,format,frozen,queries});
     dirty=true;
     reset();
     return go(1);
   };
  }
 }).catch(error);
 const wrap=document.createElement("div");
 wrap.className="desk";
 e.before(wrap);
 const commands=bar(btn("undoText","撤销"),btn("redoText","重做"),btn("lockBlock","冻段"),btn("lockLine","冻句"),btn("keepDraft","存草稿"),btn("exportDoc","导出"),primary("toFlow","组合优化 →"));
 const tree=graph?graph.Block.map((b,i)=>["TITLE","HEADING"].includes(b.role)?'<button class="tree" data-act="jump" data-k="'+i+'">'+h(b.normalized_text.slice(0,24))+'</button>':"").join(""):"";
 const queries=doc.queries||[doc.query].filter(Boolean);
 wrap.innerHTML='<section class="shelf"><small>文章目录</small>'+project.articles.map((a,i)=>'<button class="tree '+(doc.name===a.name?'current':'')+'" data-act="article" data-k="'+i+'">'+h(a.name)+'</button>').join("")+'<small>章节定位</small>'+(tree||hint("更新结构后定位标题"))+'<small>目标查询</small>'+queries.map((q,i)=>btn("setQ",q,i)).join("")+btn("editQueries","编辑查询集")+'<small>知识库</small>'+btn("newFact","＋ 授权事实")+'<div id="draftHint"></div></section><div class="sheet">'+commands+'</div>';
 if(doc.format==="markdown"){
   const format=document.createElement("div");format.className="bar mark9";
   format.innerHTML=btn("md9","二级标题","head")+btn("md9","加粗","bold")+btn("md9","斜体","italic")+btn("md9","引用","quote")+btn("md9","列表","list");
   wrap.lastElementChild.append(format);
   act.md9=k=>{
     if(doc.frozen.length)throw Error("请先解除冻结后再修改");
     let a=e.selectionStart,b=e.selectionEnd;
     const token={bold:"**",italic:"*"}[k];
     if(token&&a===b)throw Error("请先选择要格式化的文字");
     if(!token){a=e.value.lastIndexOf("\n",a-1)+1;const end=e.value.indexOf("\n",Math.max(a,b-1));b=end<0?e.value.length:end}
     const before=e.value.slice(a,b);
     if(!before.trim())return;
     const prefix={head:"## ",quote:"> ",list:"- "}[k];
     const next=token?token+before+token:before.split("\n").map(t=>t.trim()?prefix+t:t).join("\n");
     e.setRangeText(next,a,b,"select");e.dispatchEvent(new Event("input"));e.focus();
   };
 }
 wrap.lastElementChild.append(e);
 const schedule=()=>{
  clearTimeout(draftTimer);
  draftTimer=setTimeout(()=>{if(token===draftToken && dirty)act.keepDraft().catch(error)},1300)
 };
 let pendingSnapshot=null;
 act.keepDraft=async()=>{
  clearTimeout(draftTimer);
  const snap=structuredClone(doc), content=JSON.stringify(snap);
  if(pendingSnapshot?.content===content)return pendingSnapshot.task;
  draftPending=draftPending.catch(()=>{}).then(async()=>{
   await saved;
   if(owner!==space||token!==draftToken||version!==rev)return;
   requireReviewedDraft();
   const written=await api("flow/draft",{...snap,space:owner,revision:version,base:draftBase},ownsDraft);
   if(!ownsDraft())return;
   draftBase=written;
   if(version===0)rememberDraft(snap,written);
   if(token===draftToken)status(content===JSON.stringify(doc)
     ?"草稿已保存　·　未提交为正式版本"
     :"已保存先前内容，最新修改待保存");
  });
  const pending={task:draftPending,content};
  pendingSnapshot=pending;
  try{return await pending.task}
  finally{if(pendingSnapshot===pending)pendingSnapshot=null}
 };
 let last=orig.text;
 e.addEventListener("input",()=>{
  if(last===doc.text)return;
  undoStack.push(last);if(undoStack.length>60)undoStack.shift();
  redoStack=[];last=doc.text;schedule();
 });
 $("#format").addEventListener("change",schedule);
 $("#query").addEventListener("input",()=>{doc.queries=[doc.query,...queries.slice(1)].filter(Boolean);schedule()});
 function step(from,to){
  if(doc.frozen.length)throw Error("请先解除冻结");
  if(!from.length)return;
  to.push(doc.text);last=doc.text=e.value=from.pop();dirty=true;reset();return act.keepDraft();
 }
 act.undoText=()=>step(undoStack,redoStack);
 act.redoText=()=>step(redoStack,undoStack);
 const freeze=(stops)=>{
  let a=e.selectionStart,b=e.selectionEnd;
  while(a>0&&!stops.includes(e.value[a-1]))a--;
  while(b<e.value.length&&!stops.includes(e.value[b]))b++;
  if(b<e.value.length&&e.value[b]!=="\n")b++;
  e.setSelectionRange(a,b);return act.freeze()
 };
 act.lockBlock=()=>freeze("\n");act.lockLine=()=>freeze("\n。！？");
 act.setQ=i=>{doc.query=queries[i];doc.queries=[doc.query,...queries.filter(q=>q!==doc.query)];dirty=true;reset();return go(1)};
 act.editQueries=()=>modal("目标查询 · 每行一条",area("targets",queries.join("\n")),"应用查询",()=>{
  doc.queries=[...new Set(value("targets").split("\n").map(q=>q.trim()).filter(Boolean))];
  doc.query=doc.queries[0]||"";dirty=true;reset();return go(1)
 });
 act.newFact=()=>act.knowledge(-1);
 if(graph)inspect("诊断与建议",kv({特征项:Object.keys(graph.features).length,事实线索:graph.Claim.length,证据缺口:graph.diagnosis.unsupported.length,查询意图:graph.diagnosis.intent})+
  graph.diagnosis.recommendations.map(x=>hint(x.strategy+"　"+x.reason)).join("")+bar(btn("go","定位证据",2),btn("go","核验候选",7))+details("结构与关系",graph.Relation)+hint("候选经独立核验后才可保存。授权仅用于本机研究。"));
}
act.exportDoc=()=>modal("导出已保存文章",select("fileType",["md","html","docx"]),"下载文件",async()=>{
 if(!rev||dirty)throw Error("请先保存当前版本");
 const format=value("fileType"), r=await api("flow/export",{space,name:doc.name,revision:rev,format});
 const link=document.createElement("a");
 link.href=URL.createObjectURL(new Blob([Uint8Array.from(atob(r.data),c=>c.charCodeAt(0))]));
 link.download=doc.name+"-v"+rev+"."+format;link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),2500)
});
act.toFlow=async()=>{if(dirty||!rev)await act.save();if(!dirty)await go(15)};
function context(){
 const alive=viewOwner();
 return {$:selector=>alive()?$(selector):null,main,side,h,json,pre,btn,primary,tag,select,field,area,hint,bar,kv,numbers,details,table,value,act,title,status,error,api:(path,p)=>api(path,p,alive),space,project,doc,rev,boot,qs,inspect,modal,download,go,dirty,
 refresh:async()=>{requireCurrent(alive);await fetchProject();loadDoc(project.articles.find(a=>a.name===doc.name));await go(1)}}
}

async function start() {
  boot = await api("bootstrap");
  await switchSpace(
    new URLSearchParams(location.search).get("demo") === "1"
      ? "离线示例"
      : boot.projects.find((p) => p.name === localStorage.getItem("geoProject"))
          ?.name || "离线示例",
  );
}
tools9({download,go:n=>go(n).catch(error),sections});
start().catch(error);
