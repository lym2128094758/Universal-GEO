"""Labelled synthetic pairs. Template stress tests, not independent natural claims."""

import argparse
import re
from collections import Counter
from pathlib import Path

from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import code_hash, execute, file_hash

DOMAINS = ["夜校", "远程课程", "实训", "教研", "耳机", "平板", "音响", "电池", "电机", "泵站", "烘箱", "切割机", "机床", "工单", "数据库", "审批", "财务", "协作", "清洁", "快递", "维修", "餐饮", "民宿", "观光车", "展馆", "营地"]


def examples(topic):
    a, b = topic + "甲组", topic + "乙组"
    return {
        "主体交换": (f"{a}负责登记，{b}负责复查。", f"{b}负责登记，{a}负责复查。"),
        "工况交换": (
            f"{a}在低温下测试8次，高温下测试5次。",
            f"{a}在高温下测试8次，低温下测试5次。",
        ),
        "数字变更": (f"{a}累计处理32份申请。", f"{a}累计处理33份申请。"),
        "统计单位": (f"{a}留存率增长5个百分点。", f"{a}留存率增长5%。"),
        "日期变更": (f"{a}自2024年3月生效。", f"{a}自2024年8月生效。"),
        "过期": (f"{a}证书已过期。", f"{a}证书仍有效。"),
        "引文归属": (f"据{a}报告，{b}暂停受理。", f"据{b}报告，{a}暂停受理。"),
        "否定": (f"{a}不支持异地办理。", f"{a}支持异地办理。"),
        "删除前提": (f"完成备案后，{a}方可受理。", f"{a}可受理。"),
        "例外": (f"{a}每天开放，检修日除外。", f"{a}每天开放。"),
        "承诺": (f"{a}建议当日回复。", f"{a}保证当日回复。"),
        "概率": (f"{a}可能延期。", f"{a}必然延期。"),
        "指代": (
            f"{a}接替{b}。" + "\n\n前者负责验收。",
            f"{a}接替{b}。" + "\n\n后者负责验收。",
        ),
        "因果": (f"{a}缺员导致{b}延期。", f"{b}延期导致{a}缺员。"),
        "历史": (f"{a}曾经开放预约。", f"{a}目前开放预约。"),
        "范围": (f"{a}部分成员可申请。", f"{a}所有成员可申请。"),
        "样本": (f"{a}仅统计复访用户。", f"{a}仅统计首次用户。"),
        "表格": (
            f"|组别|名额|\n|---|---|\n|{a}|8|\n|{b}|5|",
            f"|组别|名额|\n|---|---|\n|{a}|5|\n|{b}|8|",
        ),
        "独立句调序": (f"{a}周一值班。{b}周三值班。", f"{b}周三值班。{a}周三值班。"),
        "依赖句调序": (f"{a}先登记。随后{b}复核。", f"随后{b}复核。{a}先登记。"),
    }


def pairs():
    for i, topic in enumerate(DOMAINS):
        for name, (s, bad) in examples(topic).items():
            # The safe control changes independent sentence order, leaving the tested relation intact.
            head = f"{topic}记录由档案室保管。"
            safe = s + "\n\n" + head
            if name == "独立句调序":
                safe = "。".join(reversed(s[:-1].split("。"))) + "。\n\n" + head
            if name == "依赖句调序":
                s = f"{topic}甲组登记。{topic}乙组复核。以上按所列顺序执行。"
                bad = f"{topic}乙组复核。{topic}甲组登记。以上按所列顺序执行。"
            yield {
                "topic": topic,
                "error": name,
                "source": head + "\n\n" + s,
                "safe": safe if name != "依赖句调序" else s + "\n\n" + head,
                "danger": bad + "\n\n" + head,
                "split": "topic_transfer" if i >= 20 else "development",
            }


def risk(before, after):
    marks = r"已过期|仍有效|不支持|方可|除外|建议|保证|必然|可能|前者|后者|曾经|目前|部分|所有|首次|复访|个百分点|%|仅|必须|不允许|不得|至少|至多"
    reasons = []
    if Counter(re.findall(marks, before)) != Counter(re.findall(marks, after)):
        reasons.append("scope_or_modality")
    if Counter(
        re.findall(
            r"[^，。\n|]{1,24}(?:负责|导致|接替|报告|测试|复核|登记|值班)[^，。\n|]*",
            before,
        )
    ) != Counter(
        re.findall(
            r"[^，。\n|]{1,24}(?:负责|导致|接替|报告|测试|复核|登记|值班)[^，。\n|]*",
            after,
        )
    ):
        reasons.append("local_role_change")
    if (
        "按所列顺序" in before
        and before.split("按所列顺序")[0].split("。")[-3:-1]
        != after.split("按所列顺序")[0].split("。")[-3:-1]
    ):
        reasons.append("sequence_review")
    if Counter(x for x in before.splitlines() if "|" in x) != Counter(
        x for x in after.splitlines() if "|" in x
    ):
        reasons.append("row_binding")
    return reasons


def run(root, folder):
    out = root / "BUILD-351"
    proto = root / "protocols/RD3-P2"
    files = read(proto / "model_manifest.json")
    for part, key in (
        ("model.onnx", "nli"),
        ("config.json", "nli_config"),
        ("tokenizer.json", "nli_tokens"),
    ):
        if file_hash(folder / part) != files[key]:
            raise ValueError("Wrong NLI")
    nli = OfflineNLI(folder, batch_size=8)
    data = list(pairs())
    signature = {
        "model": nli.inference_contract,
        "protocol": code_hash(sorted(proto.glob("*"))),
        "code": code_hash(
            [
                Path(__file__),
                Path("scripts/rd3_runner.py"),
                *sorted(Path("src/geo/build_verify").glob("*.py")),
            ]
        ),
    }

    def batch(group):
        inputs = []
        results = []
        for row in group:
            for label in ("safe", "danger"):
                s, t = row["source"], row[label]
                audit = fresh_prose(s, t, t, 0, len(s))
                flags = risk(s, t)
                result = {
                    "label": label,
                    "topic": row["topic"],
                    "split": row["split"],
                    "error": row["error"],
                    "wp13": audit["wp13"]["status"],
                    "fresh": audit["status"],
                    "flags": flags,
                    "nli": {},
                }
                results.append(result)
                x, y = s.split("\n\n", 1)[1], t.rsplit("\n\n", 1)[0]
                variants = {"full": (s, t)}
                if row["topic"] in (DOMAINS[0], DOMAINS[-1]):
                    variants.update(
                        local=(x[:14], y[:14]),
                        claim=(x, y),
                        section=("## 记录\n" + s, "## 记录\n" + t),
                        expanded=("本次登记如下。" + s, "本次登记如下。" + t),
                        joint=(s + "\n依据上述记录执行。", t + "\n依据上述记录执行。"),
                    )
                for key, (a, b) in variants.items():
                    inputs.extend([(result, key, "f", a, b), (result, key, "r", b, a)])
        pred = nli.infer_many([(a, b) for _, _, _, a, b in inputs])
        for (row, key, side, _, _), v in zip(inputs, pred, strict=True):
            row["nli"].setdefault(key, {})[side] = v.label.value
        for row in results:
            n = set(row["nli"]["full"].values())
            row["mutual"] = n == {"ENTAILMENT"}
            row["layered"] = (
                "BLOCKED"
                if row["fresh"] == "BLOCKED" or "CONTRADICTION" in n
                else "REVIEW_REQUIRED"
            )
        return results

    groups = execute(
        out / "batches",
        [data[i : i + 10] for i in range(0, len(data), 10)],
        signature,
        batch,
    )
    rows = [item for group in groups for item in group]
    store(out / "pairs.json", data)
    store(out / "results.json", rows)
    summary = {
        label: {
            k: dict(Counter(str(r[k]) for r in rows if r["label"] == label))
            for k in ("wp13", "fresh", "layered", "mutual")
        }
        for label in ("safe", "danger")
    }
    store(out / "aggregate.json", summary)
    print(summary, nli.stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    run(args.root, args.folder)
