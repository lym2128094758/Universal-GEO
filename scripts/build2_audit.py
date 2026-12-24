"""Read only the pinned BUILD-001 tree and its exported evidence."""

import ast
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

BASE = "01b589b13c93"
ROWS = [
    (
        "历史回放",
        "build_audit/ledger.py",
        "reconcile",
        "history",
        "实验分析",
        "回执与账本",
        "可追溯汇总，原接口不重放任意新文章",
    ),
    (
        "模型调度",
        "studio/gateway.py",
        "catalogue",
        "bootstrap",
        "模型管理",
        "价格、账本与能力元数据",
        "目录可读，研究 Governor 未绑定正式供应商或多进程预算",
    ),
    (
        "文章与知识库",
        "studio/article.py",
        "analyze",
        "diagnose",
        "文章诊断",
        "文章版本与证据区间",
        "解析实际运行，特征提取上下文 facts_available=False，授权事实未进入原规划",
    ),
    (
        "策略执行",
        "build_strategy/engine.py",
        "execute",
        "operation",
        "策略库",
        "按次试算",
        "旧入口过滤事实、模型和前置参数，无法完成多数有前置的动作",
    ),
    (
        "组合规划",
        "studio/service.py",
        "solve",
        "plan",
        "优化决策",
        "临时模拟",
        "构造 OP_09A 和可选 OP_01A，预算与搜索真实，0/2 为固定分",
    ),
    (
        "收益",
        "build_planning/historical.py",
        "",
        "history",
        "实验分析",
        "导出历史结果",
        "读取历史 CSV，未对新文章即时评价，空白不等于零",
    ),
    (
        "独立核验",
        "build_verify/__init__.py",
        "verify",
        "verify",
        "事实核验",
        "复核记录",
        "实际执行独立规则，缺双盲分配与争议处理",
    ),
    (
        "实验",
        "build_lab/runner.py",
        "",
        "jobs",
        "实验中心",
        "任务与冻结文件",
        "配置和断点可用，示例文章族与编辑区分离",
    ),
    (
        "生命周期",
        "build_lifecycle/__init__.py",
        "apply_event",
        "lifecycle",
        "策略生命周期",
        "本地研究投影",
        "可按项目扫描，未按平台和产品联合隔离",
    ),
    (
        "训练",
        "build_learning/research.py",
        "",
        "jobs",
        "数据与学习",
        "合成训练产物",
        "合成算法真实计算，未消费编辑反馈，不能将算法名视为有训练资格",
    ),
    (
        "观测",
        "studio/observe.py",
        "load_answers",
        "observe",
        "平台观测",
        "逐份快照",
        "导入和解析真实，缺 336 条授权数据证据",
    ),
    (
        "工作台",
        "studio/store.py",
        "run_one",
        "system",
        "系统管理",
        "记录、任务、事件",
        "数据库和轮询真实，原恢复演练只用临时表",
    ),
]


def audit(root):
    out = root / "01_BUILD001真实性复核"
    out.mkdir(exist_ok=True, parents=True)
    old = root.parent / "GEO-SYSTEM-BUILD-001"

    def get(path):
        return subprocess.check_output(["git", "show", BASE + ":" + path]).decode()

    paths = (
        subprocess.check_output(["git", "ls-tree", "-r", "--name-only", BASE])
        .decode()
        .splitlines()
    )
    code = {
        path: get(path)
        for path in paths
        if path.endswith((".py", ".js", ".cjs"))
        and (
            path.startswith(
                ("src/geo/build_", "src/geo/studio/", "tests/", "scripts/studio")
            )
        )
    }
    browser = json.loads((old / "11_自动化测试报告/browser.json").read_bytes())
    assert len(browser["screens"]) == 15 and not browser["errors"]
    assert "903 passed" in (old / "11_自动化测试报告/pytest-final.txt").read_text(
        encoding="utf-8"
    )
    confirmed = 0
    for line in (old / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines():
        h, path = line.split("  ", 1)
        assert hashlib.sha256((old / path).read_bytes()).hexdigest() == h, path
        confirmed += 1
    assert "0026_studio" in get("migrations/versions/0026_studio.py")
    modules = {}
    refs = []
    for path, src in code.items():
        if not path.endswith(".py"):
            continue
        for n in ast.walk(ast.parse(src)):
            if (
                isinstance(n, ast.ImportFrom)
                and n.module
                and n.module.startswith(("geo.build_", "geo.studio"))
            ):
                refs.extend((path, n.module, k.name) for k in n.names)
        if path.startswith("src/geo/build_"):
            for n in ast.parse(src).body:
                if isinstance(
                    n, (ast.FunctionDef, ast.ClassDef)
                ) and not n.name.startswith("_"):
                    modules[path + ":" + n.name] = [
                        q for q, s in code.items() if q != path and n.name + "(" in s
                    ]
    records = []
    for i, (title, file, entry, endpoint, view, input_, gap) in enumerate(ROWS, 1):
        path = "src/geo/" + file
        src = code[path]
        line = next(
            (j for j, v in enumerate(src.splitlines(), 1) if "def " + entry + "(" in v),
            1,
        )
        api = next(
            (
                j
                for j, v in enumerate(code["src/geo/studio/api.py"].splitlines(), 1)
                if '"/api/' + endpoint + '"' in v
            ),
            None,
        )
        assert api and view in code["src/geo/studio/web/app.js"]
        prefix = path.split("/")[2]
        match = "geo." + prefix + ("." + Path(file).stem if prefix == "studio" else "")
        tests = sorted(
            {f for f, m, k in refs if f.startswith("tests/") and m.startswith(match)}
        )
        records.append(
            {
                "工作包": i,
                "功能": title,
                "实现": path + ":" + str(line),
                "输入/持久化": input_,
                "API": "/api/" + endpoint,
                "API行": api,
                "工作台": view,
                "局限": gap,
                "异常结构计数": sum(
                    isinstance(x, (ast.Raise, ast.ExceptHandler))
                    for x in ast.walk(ast.parse(src))
                ),
                "权限": "单机环回和同源，未验证独立身份",
                "单测引用": [p for p in tests if "/unit/" in p],
                "联调引用": [p for p in tests if "/integration/" in p],
                "样例": next(
                    str(p.relative_to(old)) for p in old.glob(f"{i:02}_*/验收*.md")
                ),
            }
        )
    (out / "逐功能证据.json").write_text(
        json.dumps(
            {
                "baseline": BASE,
                "verified": confirmed,
                "packages": records,
                "references": modules,
                "imports": refs,
            },
            indent=1,
            ensure_ascii=False,
        ),
        encoding="utf8",
    )
    lines = [
        "# BUILD-001 工程真实性独立复核",
        f"固定提交 {BASE}。独立校验 {confirmed} 个归档摘要、903 项测试记录、15 个 Chromium 页面、迁移 0026_studio 及源码。以下各项冻结在该提交。",
        "|工作包|源码定位|API 和页面|数据来源或持久化|核查结论|",
        "|---|---|---|---|---|",
    ]
    for r in records:
        lines.append(
            f"|{r['工作包']} {r['功能']}|{r['实现']}|{r['API']} · {r['工作台']}|{r['输入/持久化']}|{r['局限']}|"
        )
    lines += [
        "",
        "逐功能证据.json 含各文件的异常处理计数、单元与集成导入、API 行号、演示索引及公开符号的外部调用候选。字符串同名可能产生误报，动态派发可能漏报，无直接导入不能推断无覆盖。工作台使用实库，但默认选离线示例，历史面板读取已有导出。原策略、研究路由和 WP13 契约不是同一层。研究收益与正式结算、合成搜索分值与正文变化、模板通过与真实提供方须分别检查。原有手工检查与重建脚本保留作对照。",
        "可复算入口 scripts/build2_audit.py，参数为本轮交付目录。",
    ]
    (out / "BUILD001_工程真实性独立复核.md").write_text(
        "\n".join(lines), encoding="utf8"
    )
    print(confirmed, len(records), len(modules), Counter(f.split("/")[0] for f in code))


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
