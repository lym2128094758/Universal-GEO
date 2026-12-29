"""Cross-check local Chromium evidence. Only emit counts and enumerated labels."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

STATES = {"UNCHANGED", "REVIEW_REQUIRED", "HARD_BLOCK"}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def downgraded(rows):
    return sum(
        r["proposals"] > 0
        and r["reviewable"] == 0
        and r.get("rechecked") == "REVIEW_REQUIRED"
        for r in rows
    )


def counts(rows):
    return {
        "articles": len(rows),
        "with_edits": sum(r["proposals"] > 0 for r in rows),
        "with_reviewable_edits": sum(r["reviewable"] > 0 for r in rows),
        "only_blocked": sum(r["blocked"] > 0 and not r["reviewable"] for r in rows),
        "stopped": sum(bool(r["stopped"]) for r in rows),
        **{k: sum(r[k] for r in rows) for k in ("proposals", "reviewable", "blocked")},
        "blocked_recheck_and_save_denial": sum(bool(r.get("vetoKept")) for r in rows),
        "undo": sum(bool(r.get("undo")) for r in rows),
    }


def run(attempt, public=None):
    if not __debug__:
        raise RuntimeError("audit requires assertions")
    src = Path(attempt)
    suite = ET.parse(src.with_suffix(".xml")).find("testsuite")
    assert suite.get("tests") == "1"
    assert all(suite.get(k) == "0" for k in ("failures", "skipped", "errors"))
    assert suite.find("testcase").get("name") == "test_bt5_browser"
    proof = read(src / "proof.json")
    inputs = read(src / "input.json")
    rows = proof["results"]
    assert proof["errors"] == proof["routes"] == []
    db = read(src / "db.json")
    expected = {
        "article": 39,
        "engine_plan": 40,
        "engine_review": 1,
        "bt5_sandbox": 1,
        "engine_feedback": 0,
    }
    assert db == expected and len(inputs) == len(rows) == 39
    events = Counter(map(tuple, proof["events"]))
    for action, code, n in (
        ("save", 200, 39),
        ("ePlan", 200, 40),
        ("b5Copy", 200, 1),
        ("b5Run", 200, 42),
        ("b5Paste", 200, 4),
        ("b5Paste", 422, 1),
        ("b5Apply", 200, 1),
        ("b5Save", 200, 1),
        ("b5History", 200, 1),
        ("b5Read", 200, 1),
        ("eApprove", 403, 1),
        ("eApprove", 200, 1),
        ("eDownload", 200, 2),
        ("eRestore", 200, 2),
        ("eRevoke", 200, 1),
    ):
        assert events[action, code] == n, action
    assert rows[0]["handoff"] == "SIMULATED_3_FORMATS" and rows[0]["questionsChanged"]
    assert rows[0]["fallback"] and rows[0]["modes"] and rows[1]["layoutRestored"]
    drill = rows[2]
    assert drill["restored"] and drill["reopened"] and drill["saved"] == 1
    assert drill["approvalDrill"] and drill["partial"] == drill["original"].replace(
        "。", "。\n\n", 1
    )
    reviewed = drill["reviewedBody"]
    assert reviewed != drill["original"]
    assert (src / "reviewed-drill.md").read_text(
        encoding="utf-8-sig"
    ).rstrip() == reviewed.rstrip()
    with ZipFile(src / "reviewed-drill.docx") as f:
        root = ET.fromstring(f.read("word/document.xml"))
        assert (
            "\n".join("".join(p.itertext()) for p in root.findall(".//{*}p"))
            == reviewed
        )
    assert len({r["topic"] for r in rows[3:9]}) == 6
    assert len({r["original"] for r in rows[9:]}) == 30
    table = []
    for i, (r, inp) in enumerate(zip(rows, inputs, strict=True)):
        assert i == r["i"] and inp == [
            r[k] for k in ("topic", "kind", "original", "qs")
        ]
        assert (r["kind"] == "历史自然全文") == (i >= 9)
        assert r["chars"] == len(r["original"])
        assert all(
            type(r[k]) is int and r[k] >= 0
            for k in ("proposals", "reviewable", "blocked")
        )
        assert r["proposals"] == r["reviewable"] + r["blocked"]
        if not r["stopped"]:
            assert r["plan"] and [e["question"] for e in r["evidence"]] == r["qs"]
            assert all(t in r["original"] for e in r["evidence"] for t in e["quotes"])
            if i >= 3:
                assert r["rechecked"] in STATES and r["undo"]
                assert bool(r["blocked"]) == bool(r.get("vetoKept"))
        table.append(
            {
                "case": i + 1,
                "group": "natural" if i >= 9 else "industry" if i >= 3 else "workflow",
                "proposals": r["proposals"],
                "reviewable": r["reviewable"],
                "blocked": r["blocked"],
                "stopped": int(bool(r["stopped"])),
                "rechecked": r.get("rechecked", "") if i >= 3 else "",
                "veto_retested": int(bool(r.get("vetoKept"))),
            }
        )
    assert not downgraded(rows)
    before = read(src.parent / "browser-attempt-2" / "proof.json")["results"]
    assert [r["original"] for r in before] == [r["original"] for r in rows]
    assert "INSUFFICIENT_EVIDENCE" in (src.parent / "browser-attempt-1.log").read_text(
        encoding="utf8"
    )
    local = {"completed": False}
    if "local" in drill:
        m = drill["local"]
        assert (
            m["originalRestored"]
            and m["rawRetained"]
            and m["manualRisk"] == "HARD_BLOCK"
        )
        reply = read(src / "local-response.json")
        assert reply["state"] == m["state"] in STATES and reply["status"] == "complete"
        assert reply["origin"] == "local" and not reply["approved"]
        assert m["changed"] == (reply["text"] != drill["original"])
        tokens = sum(r["usage"]["completion_tokens"] for r in reply["usage"])
        assert type(tokens) is int and tokens > 0 and (src / "local-8b.png").is_file()
        local = {
            "completed": True,
            "model": "Qwen3 8B",
            "state": m["state"],
            "changed": bool(m["changed"]),
            "generation_completion_tokens": tokens,
            "raw_reviewed": True,
            "manual_risk_blocked": True,
            "restored": True,
        }
    assert events["b5Local", 200] == 1 + int(local["completed"])
    result = {
        "workflow": counts(rows[:3]),
        "industry": counts(rows[3:9]),
        "natural": counts(rows[9:]),
        "browser_post_events": sum(events.values()),
        "browser_external_requests": 0,
        "page_errors": 0,
        "isolated_database": expected,
        "web_handoff": "SIMULATED_3_FORMATS",
        "local_generation": local,
        "unavailable_fallback_tested": True,
        "all_blocked_but_recheck_downgraded": {
            "before": downgraded(before),
            "after": downgraded(rows),
        },
        "controlled_approval_drills": 1,
        "production_approvals": 0,
        "human_evaluations": 0,
    }
    natural = result["natural"]
    model_note = (
        f"在一篇独立演练稿上点击本机 Qwen3 8B，生成完成，初次核验为 {local['state']}。{'返回文本有变化，未作批准。' if local['changed'] else '返回全文与输入逐字一致，不计为实质改写。'}可展开查看未采纳的模型返回稿。在其末尾手工添加无依据的承诺后，重新核验阻断，撤销可逐字恢复原文，原始改稿仍可查看。"
        if local["completed"]
        else "本次未执行本机模型真实推理。"
    )
    method = f"""# 受监督编辑工作台验收

Chromium 在临时 PostgreSQL 中逐篇新建、上传 Markdown、输入问题、保存版本、打开文章诊断并生成计划，然后点击“生成改稿和证据”。从已配置的计划到预览为一次点击。日志计数仅含测试包装器记录的提交事件，不是全部点击次数。未开展真人易用性调查。

历史自然全文取本机上轮历史清单前 30 篇。{natural["with_edits"]} 篇产生改动，{natural["with_reviewable_edits"]} 篇至少有一份可复核改稿，{natural["only_blocked"]} 篇的候选全部受阻。未把原稿算作优化。另有六行业控制稿和三篇独立流程稿。逐篇结果见 [脱敏明细](workbench-cases.csv)，数据库和流程计数见 [汇总](workbench-summary.json)。可复核不等于事实全部正确、可发布或已证明收益。

普通身份可切换三种模式、看计划和原文证据、选择候选、手调、逐项接受或拒绝、重组复核、换题及撤销。网页交接限已授权原句，剪贴板和纯文本、Markdown、JSON 回贴均为模拟，无真实商业网页调用。工作台不接收外部事实授权。选择授权资料增强时，本机生成请求返回不可用，保留当前编辑内容。{model_note}

隔离版本需项目审核身份。自动化演练使用临时审核码，错误身份被拒。一次隔离版本保存和读回，一次受控待审稿批准，Word、Markdown 正文与审核稿核对，另测版式保存和恢复。没有真实人工签名、生产授权或业务入训。浏览器拦截跨源网络，原始文章、服务响应、截图和导出均留本机。

初次演练转编辑器时丢失开头换行，单句证明失败。改为显式设置编辑器值并逐字核对。第二次演练中有 {downgraded(before)} 篇只有受阻候选，重新核验却变成可复核。现由服务端重建操作否决并复核全文，同一批次降级为零。对每篇存在阻断候选的自然稿或行业稿抽取一份重核，并用受控身份验证保存被拒。本次共覆盖 {natural["blocked_recheck_and_save_denial"]} 篇自然稿，行业稿没有受阻候选。

在隔离数据库中按路径运行 tests/integration/studio_bt5_browser.py。仅在显式设置 GEO_BT5_BROWSER_LOCAL=1 后尝试本机真实推理。保留前两次记录，运行 python -m scripts.bt5_workbench_audit <本次演练目录> [脱敏目录] 复算。未经授权不得分发原始证据。
"""
    for dest in [src.parent] + ([Path(public)] if public else []):
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "workbench-summary.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
        (dest / "workbench-method.md").write_text(method, encoding="utf8")
        with (dest / "workbench-cases.csv").open("w", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
    print(json.dumps(result))


if __name__ == "__main__":
    run(*sys.argv[1:])
