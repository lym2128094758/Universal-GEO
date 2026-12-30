"""Ephemeral preview for independent plain text. No project access, approval or export."""

from geo.studio.bt5_workbench import _prepare
from geo.studio.engine_v1 import OBJECTIVES, compile_plan

DEMO = (
    "松江学院是一所铁路工程学校。青枫公园位于中山北路。古城公园位于东海路。",
    "青枫公园在哪里？\n松江学院开设什么专业？",
)
ENROLL = (
    "澄川夜校提供写作课程。澄川夜校周末班价格为118元，仅限参加过基础测评的学员。费用包含教材和线上答疑，不含线下一对一辅导。",
    "澄川夜校周末班多少钱？\n周末班包括哪些服务？",
)
NAMES = {
    "MOVE": "原句前移",
    "FOCUS": "问题分段",
    "noop": "保留原稿",
    "conclusion_lead": "结论前置",
    "structured_summary": "摘要",
    "direct_answer": "原题直答",
    "faq": "多题问答",
    "definition": "定义句",
    "parameter_table": "参数对照",
    "term_normalization": "统一术语",
    "self_contained": "补齐主体",
    "condition_exception": "适用限制",
    "source_binding": "来源归属",
    "step_list": "步骤列表",
    "joint_restructure": "联合调整",
}
STATE = {
    "REVIEW_REQUIRED": "待人工复核",
    "HARD_BLOCK": "已阻断，请修正",
    "UNCHANGED": "原稿未改动",
}


def preview(source, questions, draft=None):
    qs = [q.strip() for q in questions.splitlines() if q.strip()]
    if (
        not source.strip()
        or len(source) > 12000
        or "\0" in source
        or "<" in source
        or ">" in source
    ):
        raise ValueError("请输入不含标签的独立纯文本，最多 12000 字。")
    if (
        len(set(qs)) != len(qs)
        or not 2 <= len(qs) <= 6
        or any(len(q) > 300 or "\0" in q for q in qs)
    ):
        raise ValueError("请每行写一个不同的问题，共 2 至 6 个，每题最多 300 字。")
    plan = compile_plan(
        {"text": source, "format": "markdown", "frozen": []},
        {
            "queries": qs,
            "paused": False,
            "revision": 1,
            "stamp": "transient",
            "scope": "preview",
            "name": "独立预览",
        },
        [],
        OBJECTIVES[0],
        False,
    )

    def run(action, **extra):
        return _prepare(
            plan, dict(action=action, mode="faithful", selection="auto", **extra)
        )

    if draft is not None:
        return run("recheck", raw=draft)
    result = run("optimize")
    if result.get("stopped"):
        return result
    evidence = run("evidence_options")
    seen = set()
    rows = []
    for r in [*evidence["options"].values(), *result["candidates"]]:
        if r["text"] not in seen and r["text"] != source:
            seen.add(r["text"])
            rows.append(r)
    result["candidates"] = sorted(rows, key=lambda r: not r["reviewable"])
    return result


def explain(row):
    alerts = row.get("proof", {}).get("clause_alerts", [])
    items = [
        a["message"]
        + "　原文「"
        + (a["before"] or "未找到")
        + "」　改稿「"
        + (a["after"] or "未找到")
        + "」"
        for a in alerts
    ]
    if not items and row["state"] == "HARD_BLOCK":
        items.append(
            "请检查事实归属、缺漏和适用条件。核验记录　"
            + "、".join(row.get("reasons") or row.get("proof", {}).get("reasons", []))
        )
    items.extend("原句　" + x["text"] for x in row.get("evidence", []) if x.get("text"))
    if not items:
        items.append(
            "请逐项核对主体、数量、时间和例外。需要正式复核时，请在原工作台重新生成计划。"
        )
    return "\n".join(items)


def shadow_report(source, questions):
    """Snapshot for comparison only. Never touches the editable draft."""
    import re

    from geo.application.unified_competition import Context, explain_decision, replay

    qs = tuple(q.strip() for q in questions.splitlines() if q.strip())
    result = explain_decision(Context(source, qs))
    lines = [
        "只读影子对照　" + result["method"] + "　" + result["reason"],
        "原稿证据　" + source,
        "答案正确、完整、引用支持和来源归因均待核（UNKNOWN）。",
    ]
    for x in result["candidates"]:
        lines.append(
            f"\n{NAMES.get(x.method, x.method)}　{x.strategy_id}　{x.selection_status}　{x.verification_status}　分数 {x.score if x.score is not None else 'UNKNOWN'}　{x.fallback_reason or ''}"
        )
        if x.target_blocks:
            t = replay(source, x)
            for a in x.target_blocks:
                lines.append(
                    f"原稿字节 [{a.byte_start}, {a.byte_end})　{a.before} → {a.after}"
                )
            lines.append("候选全文　" + t)
            for sentence in re.findall(r"[^。！？\n]+[。！？]?", t):
                sentence = sentence.strip()
                if not sentence or sentence.endswith("？"):
                    continue
                offset = source.encode().find(sentence.encode())
                lines.append(
                    "待核声明　"
                    + sentence
                    + "　候选引文 / 原稿字节　"
                    + (str(offset) if offset >= 0 else "UNKNOWN")
                )
    return "\n".join(lines)


class Desk:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk
        from tkinter.messagebox import askyesno
        from tkinter.scrolledtext import ScrolledText

        self.dirty = False
        self.allow_replace = lambda: (
            not self.dirty
            or askyesno("替换候选", "当前手改稿尚未保存，确认替换？", parent=root)
        )
        self.root = root
        root.title("Universal GEO　·　本机试稿")
        root.geometry(
            f"{min(root.winfo_screenwidth() - 50, 1120)}x{min(root.winfo_screenheight() - 90, 810)}"
        )
        root.minsize(700, 540)
        root.configure(bg="#eff4f1")
        root.columnconfigure((0, 1), weight=1, uniform="columns")
        root.rowconfigure(4, weight=4)
        root.rowconfigure(8, weight=1)

        def label(parent, text, sz=11):
            return tk.Label(
                parent,
                text=text,
                bg="#eff4f1",
                fg="#173d36",
                font=("Microsoft YaHei UI", sz),
                anchor="w",
            )

        def button(where, s, cmd):
            b = ttk.Button(where, text=s, command=cmd, padding=(10, 6))
            b.pack(side="left", padx=4)
            return b

        def section(n):
            b = tk.Frame(root, bg="#eff4f1")
            b.grid(row=n, columnspan=2, sticky="ew", padx=12, pady=4)
            return b

        def box(n, col, h, width=1):
            b = ScrolledText(
                root,
                wrap="char",
                font=("Microsoft YaHei UI", 11),
                padx=12,
                pady=8,
                bg="white",
                fg="#142f32",
                height=h,
                width=1,
                bd=0,
                undo=False,
            )
            b.grid(row=n, column=col, columnspan=width, sticky="nsew", padx=16, pady=4)
            return b

        head = section(0)
        label(head, "本机试稿", 16).pack(side="left", padx=4)
        label(
            head, "独立纯文本 · 不联网，不保存，不签审。项目文章请使用原工作台。", 10
        ).pack(side="left", padx=8)

        def inspect_shadow():
            panel = tk.Toplevel(root)
            panel.title("影子对照与证据 · 只读")
            body = ScrolledText(
                panel, wrap="char", width=90, height=30, padx=12, pady=10
            )
            body.pack(fill="both", expand=True)
            body.insert("1.0", shadow_report(self.get(self.s), self.get(self.q)))
            body.configure(state="disabled")

        button(head, "只读影子对照", inspect_shadow)
        top = section(1)
        label(top, "目标问题　每行一个，共 2 至 6 个").pack(side="left", padx=4)
        self.confirm = lambda: askyesno(
            "替换输入", "将替换当前原稿、问题和候选，是否继续？", parent=root
        )
        button(top, "试用公园样例", lambda: self.sample(DEMO))
        button(top, "试用报名样例", lambda: self.sample(ENROLL))
        button(top, "清空", lambda: self.sample(("", "")))
        self.q = box(2, 0, 3, 2)
        for col, title in enumerate(
            ("原稿　粘贴需要处理的文章", "待审稿　可以修改后重新核验")
        ):
            label(root, title).grid(row=3, column=col, padx=16, sticky="w")
        self.s = box(4, 0, 5)
        self.t = box(4, 1, 5)
        nav = section(5)
        self.generate = button(nav, "生成方案", self.analyze)
        self.pick = ttk.Combobox(
            nav, state="readonly", width=29, font=("Microsoft YaHei UI", 10)
        )
        self.pick.pack(side="left", padx=6)
        self.pick.bind("<<ComboboxSelected>>", lambda e: self.select())
        self.check = button(nav, "重新核验全文", self.recheck)
        self.undo = button(nav, "恢复原稿", self.restore)
        self.message = label(root, "先贴入原稿和问题，或选择上方样例。")
        self.message.grid(row=6, columnspan=2, padx=16, sticky="ew")
        self.info = box(8, 0, 3, 2)
        self.info.configure(state="disabled")
        self.rows = []
        self.bound = None
        for widget in (self.s, self.q, self.t):
            widget.bind("<<Modified>>", self.changed)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        from tkinter.messagebox import askyesno

        if not any(self.get(w) for w in (self.q, self.s, self.t)) or askyesno(
            "退出试稿", "关闭后不保留本次内容。确定关闭？", parent=self.root
        ):
            self.root.destroy()

    @staticmethod
    def get(w):
        return w.get("1.0", "end-1c")

    @staticmethod
    def set(w, value):
        w.delete("1.0", "end")
        w.insert("1.0", value)
        w.edit_modified(False)

    def status(self, msg, info="", bad=False):
        self.message.configure(text=msg, fg="#923514" if bad else "#135d50")
        self.info.configure(state="normal")
        self.set(self.info, info)
        self.info.configure(state="disabled")

    def reset(self):
        self.rows = []
        self.bound = None
        self.pick.set("")
        self.pick.configure(values=())

    def changed(self, e):
        w = e.widget
        if not w.edit_modified():
            return
        w.edit_modified(False)
        if w != self.t:
            self.reset()
        else:
            self.dirty = True
            self.pick.set("")
        self.status("内容已改变，旧结论失效。请重新生成或核验当前两栏。", bad=True)

    def sample(self, pair):
        if any(self.get(w) for w in (self.s, self.q, self.t)) and not self.confirm():
            return
        self.reset()
        self.dirty = False
        self.set(self.s, pair[0])
        self.set(self.q, pair[1])
        self.set(self.t, "")
        self.status("点击「生成方案」查看候选。" if pair[0] else "已清空。")

    def inputs(self):
        return self.get(self.s), self.get(self.q)

    def analyze(self):
        if not self.allow_replace():
            return
        self.reset()
        try:
            r = preview(*self.inputs())
        except (PermissionError, ValueError) as ex:
            self.status("暂时无法生成。", str(ex), True)
            return
        self.dirty = False
        self.rows = r["candidates"]
        self.bound = self.inputs()
        if not self.rows:
            self.set(self.t, self.get(self.s))
            self.status(
                "保留原稿。",
                r.get("stopped") or "没有可用改动，请检查提问是否点明主体。",
                True,
            )
            return
        self.pick.configure(
            values=[
                NAMES.get(x["mechanism"], "编辑方案") + " · " + STATE[x["state"]]
                for x in self.rows
            ]
        )
        if not self.rows[0]["reviewable"]:
            self.set(self.t, self.get(self.s))
            self.status(
                "全部候选受阻，已保留原稿。", "可从下拉框检查被拦截的候选和原因。", True
            )
            return
        self.pick.current(0)
        self.select()

    def select(self):
        i = self.pick.current()
        if self.bound != self.inputs() or not 0 <= i < len(self.rows):
            return
        if not self.allow_replace():
            self.pick.set("")
            return
        self.dirty = False
        row = self.rows[i]
        self.set(self.t, row["text"])
        self.show(row)

    def show(self, row):
        bad = row["state"] == "HARD_BLOCK"
        self.status(
            STATE[row["state"]] + "　·　机器核验不保证事实正确或引用提升。",
            explain(row),
            bad,
        )

    def recheck(self):
        try:
            r = preview(*self.inputs(), draft=self.get(self.t))
        except (PermissionError, ValueError) as ex:
            self.status("无法核验，保留原稿。", str(ex), True)
            return
        self.show(r)

    def restore(self):
        if not self.allow_replace():
            return
        self.dirty = False
        self.set(self.t, self.get(self.s))
        self.pick.set("")
        self.status("已恢复当前原稿，未写入项目。")


if __name__ == "__main__":
    import tkinter as tk

    window = tk.Tk()
    Desk(window)
    window.mainloop()
