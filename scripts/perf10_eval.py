"""One fresh worker per length. Instrument the real local functions, never their data."""

from __future__ import annotations

import csv
import ctypes
import json
import platform
import subprocess
import sys
from collections import Counter
from contextlib import ExitStack
from functools import wraps
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch
from uuid import UUID

from sqlalchemy import Engine, event

from geo.application.hybrid_retrieval import bm25
from geo.build_strategy import engine
from geo.build_verify import verify
from geo.studio import article, deep3, docgraph3, flow

SIZES = (500, 2000, 5000, 10000, 30000, 100000)
QUERY = "青岚图书馆预约条件"
REQUIRED = ("diagnosis", "recall", "planning", "retrieval", "verification")


def article_of_size(size):
    if type(size) is not int or not 500 <= size <= 100000:
        raise ValueError("unsupported document length")
    head = "# 青岚图书馆使用指南\n\n#### 预约须知\n\n"
    parts = [head]
    left = size - len(head)
    i = 1
    while left:
        line = (
            f"青岚图书馆第{i}阅览区仅限预约读者使用，每日提供{20 + i % 80}个座位。"
            "请先在服务台登记，再出示相应的预约凭证。读者如需调整时段，请在开放前办理变更。\n\n"
        )
        if i and i % 4 == 0:
            line = f"## 馆内分区{i}\n\n" + line
        parts.append(line[:left])
        left -= len(parts[-1])
        i += 1
    return "".join(parts)


def peak_rss_bytes():
    """Peak resident process memory, including native allocations and imports."""
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("rest", ctypes.c_size_t * 6),
            ]

        counters = Counters()
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        get = psapi.GetProcessMemoryInfo
        get.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
        counters.cb = ctypes.sizeof(counters)
        if not get(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize
    import resource

    amount = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return amount if sys.platform == "darwin" else amount * 1024


class Meter:
    def __init__(self, text):
        self.text = text
        self.ns = Counter()
        self.calls = Counter()

    def attach(self, stack, module, name, key):
        original = getattr(module, name)

        @wraps(original)
        def measured(*args, **kwargs):
            self.calls[key] += 1
            if key == "hash" and args and args[0] is self.text:
                self.calls["original_hash"] += 1
            start = perf_counter_ns()
            try:
                return original(*args, **kwargs)
            finally:
                self.ns[key] += perf_counter_ns() - start

        stack.enter_context(patch.object(module, name, measured))

    def instrument(self, stack):
        def count_sql(*args):
            self.calls["sql"] += 1

        event.listen(Engine, "before_cursor_execute", count_sql)
        stack.callback(event.remove, Engine, "before_cursor_execute", count_sql)
        for module, name, key in (
            (article, "parse_document", "parse_frozen"),
            (docgraph3, "parse_document", "parse_graph"),
            (article, "extract_features", "features"),
            (deep3, "build_graph", "graph"),
            (deep3, "analyze", "frozen"),
            (flow, "choices", "recall"),
            (flow, "execute", "execute"),
            (engine, "fingerprint", "hash"),
            (flow, "adaptive_plan", "planning"),
        ):
            if hasattr(module, name):
                self.attach(stack, module, name, key)


def measure(size, progress=None):
    body = article_of_size(size)
    meter = Meter(body)
    row = {
        "chars": size,
        "utf8_bytes": len(body.encode()),
        "sha256": sha256(body.encode()).hexdigest(),
        "rss_baseline_bytes": peak_rss_bytes(),
        "status": "STARTED",
        "stage": "setup",
    }

    def mark(stage):
        row["stage"] = stage
        row["rss_peak_bytes"] = peak_rss_bytes()
        row["sqlalchemy_statements"] = meter.calls["sql"]
        for key, num in meter.ns.items():
            row[key + "_ms"] = round(num / 1e6, 4)
        for key, num in meter.calls.items():
            row[key + "_calls"] = num
        if progress:
            progress(row)

    with ExitStack() as stack:
        meter.instrument(stack)
        cpu = process_time_ns()
        start = perf_counter_ns()
        mark("diagnosis")
        diagnostic = deep3.diagnose(
            body, [QUERY], industry="公共服务", glossary={"青岚图书馆": []}
        )
        meter.ns["diagnosis"] = perf_counter_ns() - start
        graph = diagnostic["graph"]
        features = diagnostic["frozen_features"]
        row.update(
            paragraphs=len(graph["paragraphs"]),
            sentences=len(graph["sentences"]),
            frozen_features=len(features),
            research_features=len(diagnostic["candidate_features"]),
            frozen_errors=sum(v["status"] == "ERROR" for v in features.values()),
            missing=json.dumps(
                [k for k, v in features.items() if v["value"] is None],
                ensure_ascii=False,
            ),
            slowest_feature=max(features, key=lambda k: features[k]["elapsed_ms"]),
            parse_calls=meter.calls["parse_frozen"] + meter.calls["parse_graph"],
            parse_ms=round(
                (meter.ns["parse_frozen"] + meter.ns["parse_graph"]) / 1e6, 4
            ),
        )
        mark("retrieval")
        docs = {UUID(p["id"]): p["text"] for p in graph["paragraphs"]}
        t = perf_counter_ns()
        scores = bm25(QUERY, docs, k1=1.2, b=0.75)
        meter.ns["retrieval"] = perf_counter_ns() - t
        row["retrieval_hits"] = len(scores)
        mark("recall_and_planning")
        state = {
            "text": body,
            "frozen": [],
            "edited": [],
            "done": [],
            "format": "markdown",
        }
        ctx = {
            "space": "perf10",
            "queries": [QUERY],
            "strategies": [],
            "facts": [],
            "paused": [],
            "algorithm": "AUTO",
        }
        t = perf_counter_ns()
        report, picks, omitted = flow.decide(state, ctx, 3, set())
        meter.ns["decision"] = perf_counter_ns() - t
        row.update(
            actions=len(picks),
            omissions=len(omitted),
            policy=report["algorithm"],
            visits=report["nodes"],
            original_hash_calls=meter.calls["original_hash"],
            original_hashed_chars=size * meter.calls["original_hash"],
        )
        if not report["operations"]:
            raise ValueError("no executable edit for this document")
        pick = picks[report["operations"][0]]
        result = pick["output"]
        candidate = result["text"]
        if body == candidate:
            raise ValueError("unchanged candidate")
        row.update(
            operation=pick["operation"],
            candidate_sha256=sha256(candidate.encode()).hexdigest(),
        )
        patches = [
            {"start": a, "end": b, "before": body[a:b], "after": replacement}
            for a, b, replacement in result["details"]["edits"]
        ]
        mark("verification")
        t = perf_counter_ns()
        audit = verify(body, candidate, patches=patches, source_sha256=row["sha256"])
        meter.ns["verification"] = perf_counter_ns() - t
        elapsed = perf_counter_ns() - start
        used = process_time_ns() - cpu
        row.update(
            status="MEASURED",
            verdict=audit["status"],
            patch_status=audit["patch_status"],
            findings=len(audit["findings"]),
            cpu_ms=round(used / 1e6, 4),
            wall_ms=round(elapsed / 1e6, 4),
            one_core_pct=round(100 * used / elapsed, 2),
        )
        mark("complete")
    return row


def store_progress(target, row):
    data = json.dumps(row, ensure_ascii=False, allow_nan=False, indent=2)
    temp = target.with_suffix(".tmp")
    temp.write_text(data, encoding="utf8")
    temp.replace(target)


def worker(size, path):
    return measure(size, lambda r: store_progress(path, r))


def read_tier(size, path, *, timeout=90):
    if path.exists():
        raise FileExistsError(
            "use a fresh output directory to preserve previous measurements"
        )
    try:
        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--worker",
                str(size),
                str(path),
            ],
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        status = "TIMEOUT"
    else:
        status = "MEASURED" if proc.returncode == 0 else "ERROR"
        if proc.returncode:
            print(proc.stderr.decode(errors="replace")[-1200:], file=sys.stderr)
    row = (
        json.loads(path.read_text(encoding="utf8"))
        if path.exists()
        else {"chars": size, "stage": "import"}
    )
    if status != "MEASURED":
        row["status"] = status
        store_progress(path, row)
    return row


def report(root, rows):
    with (root / "timings.csv").open("w", encoding="utf-8-sig", newline="") as fp:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(fp, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    def fmt(row, key):
        v = row.get(key)
        return (
            f"{v:.2f}"
            if isinstance(v, float)
            else str(v)
            if v is not None
            else "未完成"
        )

    def line(row):
        cols = [
            "chars",
            "parse_ms",
            "features_ms",
            "diagnosis_ms",
            "recall_ms",
            "planning_ms",
            "verification_ms",
            "retrieval_ms",
            "wall_ms",
            "cpu_ms",
            "one_core_pct",
            "rss_peak_bytes",
            "sqlalchemy_statements",
            "status",
        ]
        return "|" + "|".join(fmt(row, k) for k in cols) + "|"

    table = "\n".join(map(line, rows))
    observed = [r for r in rows if r["status"] == "MEASURED"]
    details = "\n".join(
        f"|{r['chars']}|{r['paragraphs']}|{r['parse_calls']}|{r['execute_calls']}|{r['original_hash_calls']}|"
        f"{r['original_hashed_chars']}|{r['hash_ms']:.2f}|{r['slowest_feature']}|{r['actions']}|{r['operation']}|{r['verdict']}|"
        for r in observed
    )
    doc = f"""# BUILD-010 本地长文性能抽测

Python {platform.python_version()} · {platform.system()} {platform.machine()}。六档完成 {len(observed)}/6，每档独立子进程，单次合成输入，一条查询。输入统一为图书馆使用指南，每四段插入一个章节，开头保留一个真实标题跳级。长度按 Python Unicode 码点精确计数。只记录输入摘要，未读取用户文章。运行结果见 timings.csv 和逐档 JSON。

## 实测时间和资源

除标明单位外时间均为毫秒。SQL 指当前进程内 SQLAlchemy 游标执行事件数。

|长度|解析合计|冻结特征|深度诊断总计|召回|规划|核验|BM25|墙钟|CPU|单核占比 %|峰值工作集 B|SQL|状态|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
{table}

- 真实调用 deep3.diagnose，包括事实图、查询、冻结特征和研究诊断。解析与冻结特征为嵌套计时，不再累加到诊断总计。features_ms 只计 extract_features。冻结特征值缺失项见 missing，保留缺失原因对应的原始代码约束。超过 300 个正文段时原有 F_ART 冗余比较设有保护上限，性能变化不能一律归因于提速。
- 召回经 flow.decide → choices → build_strategy.execute，规划调用 adaptive_plan。只核验建议的第一项真实补丁，未进行多轮写库。单一可用动作只反映该输入下的规划耗时，不代表高分支搜索性能。检索对文中各段调用项目 BM25，包含分词，不含向量模型或 PG 网络。核验实际执行 build_verify.verify，包含补丁回放和 WP13 保守裁决。
- 计时区间从文章生成和依赖导入完成后开始，到核验返回结束。包含少量计数包装和阶段状态记录。单核占比为进程 CPU 时间与墙钟之比，Windows 短任务计时粒度及多线程可能产生 0 或超过 100%。峰值为子进程启动以来整个 Working Set 高水位，含导入和原生库，基线列为导入后已有峰值，无内存泄漏推论。
- 这条路径只测内存算法，未开启数据库、HTTP、后台任务或浏览器，SQL 数为实测事件计数，不能据此证明完整页面不存在 N+1，亦不测连接池、锁和持久化延迟。单次测量不提供统计分位数。90 秒超时仅终止本次独立工作进程并保留已完成阶段，缺项不填零。

## 热点复核

|长度|段块|解析调用|执行器调用|原文哈希次数|哈希扫描字符|哈希耗时|最慢冻结特征|候选数|执行项|核验|
|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|
{details}

原文哈希次数仅统计执行器模块 fingerprint 对同一字符串对象的调用，扫描量为长度乘次数。哈希耗时含该模块内候选哈希，未计其他模块。该计数用于识别重复扫描。同次诊断共享一次解析，按版本、输入格式和摘要校验。非跳级标题在召回前筛除，真正执行的操作仍校验版本与权限。

工程目录下运行 \\`.venv\\Scripts\\python.exe scripts\\perf10_eval.py <新的输出目录>\\`。复测须保留原始记录。
"""
    (root / "长文性能.md").write_text(doc, encoding="utf8")


def run(root):
    root.mkdir(exist_ok=True, parents=True)
    rows = []
    for size in SIZES:
        row = read_tier(size, root / f"{size}.json")
        rows.append(row)
        print(size, row["status"], row.get("wall_ms"), row.get("stage"), flush=True)
    report(root, rows)
    if any(r["status"] != "MEASURED" for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        worker(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        run(Path(sys.argv[1]))
