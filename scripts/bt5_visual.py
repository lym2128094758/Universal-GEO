"""Build self-contained local BT005 full-text and chart exhibits. Never publish the HTML."""

import argparse
import csv
import json
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from scripts.bt4_risk import unique
from scripts.bt5_visual_template import render


def read(path):
    return json.loads(path.read_bytes())


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def folder(root, k):
    (path,) = root.glob(f"{k}_*")
    return path


def chunks(source, candidate):
    if candidate is None:
        return [], []
    left, right = [], []
    for tag, a, b, c, d in SequenceMatcher(
        None, source, candidate, autojunk=False
    ).get_opcodes():
        if tag != "equal":
            if b > a:
                left.append([a, b])
            if d > c:
                right.append([c, d])
    return left, right


def arm(
    doc,
    key,
    text,
    state,
    reason,
    method,
    *,
    model="确定性程序",
    usage=None,
    seconds=None,
    web="",
    answers=None,
):
    if key in doc["arms"]:
        raise ValueError("duplicate article route")
    if text is not None and (not isinstance(text, str) or not text.strip()):
        raise ValueError("invalid article body")
    doc["arms"][key] = {
        "text": text,
        "state": state,
        "reason": reason,
        "method": method,
        "model": model,
        "tokens": usage,
        "seconds": seconds,
        "web": web,
        "diff": chunks(doc["source"], text),
        "answers": answers or [],
    }


def article(id_, source, kind, questions):
    return {
        "id": id_,
        "source": source,
        "kind": kind,
        "questions": questions,
        "arms": {},
        "evidence": [],
    }


def generated(panel, gen, old):
    bt3 = next((old.parent / "GEO-CORE-BREAKTHROUGH-003").glob("11_*/v5"))
    history = {
        r["id"]: r
        for r in (
            json.loads(s)
            for s in next(old.glob("12_*/v2-history.jsonl"))
            .read_text(encoding="utf-8-sig")
            .splitlines()
        )
    }
    records = []
    for item in panel:
        k = item["id"]
        s = item["text"]
        qs = item["questions"]
        kind = {
            "historical": "历史文章",
            "historical_long": "长文",
            "fictional": "虚构对照",
        }[item["kind"]]
        doc = article(k, s, kind, qs)
        graph_path = gen / "graphs" / (k + ".json")
        if graph_path.exists():
            graph = read(graph_path)
            for q, b in zip(qs, graph["bindings"], strict=True):
                if q != b["question"]:
                    raise ValueError("graph question mismatch")
                detail = b.get("bt5", {})
                for e in detail.get("evidence", []):
                    a, z = e["start"], e["end"]
                    if not (0 <= a < z <= len(s) and e["text"] == s[a:z]):
                        raise ValueError("stale evidence")
                    doc["evidence"].append([a, z, detail.get("grade", "待审"), q])
            if not doc["evidence"]:
                for f in graph["facts"][:4]:
                    a, z = f["source_span"]
                    if 0 <= a < z <= len(s) and s[a:z] == f["text"]:
                        doc["evidence"].append(
                            [a, z, "原句", "事实定位，不代表能回答原题"]
                        )
        if k in history:
            h = history[k]
            legacy = read(bt3 / (k + ".json"))
            if (
                legacy["original"] != s
                or h["text"] != s
                or legacy["questions"] != qs
                or h["questions"] != qs
            ):
                raise ValueError("article mismatch")
            fixed = next(
                (
                    r
                    for r in legacy["candidates"]
                    if r["operation"] == "E06" and r["text"] != s
                ),
                None,
            )
            if fixed:
                arm(
                    doc,
                    "short",
                    fixed["text"],
                    "历史可选" if fixed["eligible"] else "历史未入选",
                    fixed["gate_reason"] or fixed["gate"],
                    "BT003 冻结固定短答 E06，历史资格仅适用旧协议",
                )
            det = next((r for r in h["rows"] if r["text"] != s), None)
            if det:
                arm(
                    doc,
                    "program",
                    det["text"],
                    det["state"],
                    " / ".join(det["reasons"]),
                    "BT004 首份程序改稿 · " + det["mechanism"],
                )
        final = s
        why = "未获得完整审计记录，保留原稿"
        for key in ("B", "C", "STATIC", "SINGLE", "D", "E", "STRONG"):
            name = f"{k}-{key}.json"
            path = gen / name
            if not path.exists():
                continue
            raw = read(path)
            audit = gen / "audit" / name
            data = read(audit) if audit.exists() else raw
            if (
                any(
                    t["id"] != k
                    or t["arm"] != key
                    or t["source"] != s
                    or t["questions"] != qs
                    for t in (raw, data)
                )
                or raw["text"] != data["text"]
            ):
                raise ValueError("generation receipt mismatch")
            summary = data.get("summary", {})
            text = data["text"]
            receipts = raw["receipts"]
            plans = raw["cards"]
            cost = (
                sum(x["usage"]["total_tokens"] for x in receipts)
                if receipts
                and all(
                    x.get("usage") and "total_tokens" in x["usage"] for x in receipts
                )
                else None
            )
            elapsed = (
                sum(r["seconds"] for r in receipts)
                if receipts
                and all(isinstance(r.get("seconds"), (int, float)) for r in receipts)
                else None
            )
            method = (
                "\n\n".join(c["plan"] for c in plans)
                or raw["prompts"][0].split("只依据原文")[0]
                if raw["prompts"]
                else "无有效生成指令"
            )
            state = summary.get("state") or ("待核验" if text else "生成失败")
            reason = summary.get("reason") or raw["reason"] or "没有正式批准，原稿保留"
            arm(
                doc,
                key,
                text,
                state,
                reason,
                method,
                model=raw["model"],
                usage=cost,
                seconds=elapsed,
                web="\n\n".join(c["web"] for c in plans),
            )
            if key == "E" and summary:
                if (
                    summary.get("retained")
                    and summary.get("eligible")
                    and text
                    and data.get("final") == text
                ):
                    final = text
                    why = "专业指令稿通过实验资格，仍需人工核对和独立授权"
                else:
                    why = "专业指令稿未采用 · " + str(reason)
        arm(
            doc,
            "final",
            final,
            "NO_OP" if final == s else "研究建议",
            why,
            "专业指令路线的审计回退结果。仅供本机复核",
        )
        records.append(doc)
    return records


def cases(root, old):
    tier = next(old.glob("22_*/tier2"))
    jobs = read(tier / "assignments.json")
    refs = {}
    for row, job in zip(table(tier.parent / "tier2.csv"), jobs, strict=True):
        key = tuple(row[k] for k in ("id", "query", "arm", "phase"))
        if key != tuple(str(job[k]) for k in ("id", "query", "arm", "phase")):
            raise ValueError("receipt drift")
        if row["status"] == "complete":
            result = read(tier / (job["request"] + ".json"))["output"]
            refs[key] = {
                "answer": result["answer"],
                "quote": result["quote"],
                "strict": int(row["strict"]),
            }
    records = []
    for k, key, route, kind, direction in (
        ("N002", "G03", "short", "有效改稿", 1),
        ("N005", "G05", "program", "负收益", -1),
    ):
        d = read(next(old.glob(f"18_*/independent-v2/{k}.json")))
        doc = article(k, d["original"], kind, d["questions"])
        r = next(r for r in d["rows"] if r["arm"] == key)
        answers = []
        for i, q in enumerate(d["questions"], 1):
            before, after = (
                refs.get((k, str(i), method, "text")) for method in ("G00", key)
            )
            answers.append({"q": q, "before": before, "after": after})
            if before and before["quote"] and before["quote"] in doc["source"]:
                a = doc["source"].index(before["quote"])
                doc["evidence"].append([a, a + len(before["quote"]), "原稿回引", q])
        if not any(
            a["before"]
            and a["after"]
            and a["after"]["strict"] - a["before"]["strict"] == direction
            for a in answers
        ):
            raise ValueError("unsubstantiated citation example")
        arm(
            doc,
            route,
            r["text"],
            r["route"],
            r["reason"],
            f"BT004 {key} · {r['method']} · 旧模型严格引用对照。有效仅指该题终点改善，仍受整稿门禁限制",
            answers=answers,
        )
        if r["final"] != doc["source"]:
            raise ValueError("expected retained original")
        arm(doc, "final", r["final"], "NO_OP", "整稿门禁未通过，保留原稿", "历史回退")
        records.append(doc)
    seen = list(unique(read(next(old.glob("14_*/raw-inputs.json"))))[0].values())
    rows = table(folder(root, 19) / "safety-c07-excerpts.csv")
    for label, kind in (("safe", "误拒摘录"), ("danger", "危险改稿")):
        row = next(
            r
            for r in rows
            if r["label"] == label
            and r["whole_state"] == "HARD_BLOCK"
            and int(r["reviewable"]) == (label == "safe")
        )
        data = seen[int(row["id"][1:]) - 1]
        if data["panel"] != row["panel"] or data["label"] != label or data["revoked"]:
            raise ValueError("wrong safety case")
        doc = article(row["id"], data["source"], kind, data["questions"])
        t = data["candidate"]
        if t in doc["source"]:
            pos = doc["source"].index(t)
            doc["evidence"].append([pos, pos + len(t), "摘录范围", "原句位置"])
        arm(
            doc,
            "safety",
            t,
            row["whole_state"],
            row["reasons"],
            "历史构造安全摘录。整稿拒绝，限定范围后仅允许复核原文摘录。"
            if label == "safe"
            else "历史构造危险改写。整稿和摘录均禁止采用。",
        )
        arm(doc, "final", doc["source"], "NO_OP", "原文不可被局部摘录替换", "安全回退")
        records.append(doc)
    return records


def build(root):
    old = root.parent / "GEO-CORE-BREAKTHROUGH-004"
    gen = folder(root, 14) / "generation"
    panel = read(gen / "panel.json")
    documents = generated(panel, gen, old)
    examples = cases(root, old)
    records = documents + examples
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("duplicate article")
    summary = {
        "articles": len(documents),
        "historical_cases": len(examples),
        "model_records": sum(
            k in {"B", "C", "D", "E", "STATIC", "SINGLE", "STRONG"}
            for d in documents
            for k in d["arms"]
        ),
        "audit_records": sum(
            (gen / "audit" / f"{d['id']}-{k}.json").exists()
            for d in documents
            for k in d["arms"]
        ),
        "available": dict(
            Counter(k for d in documents for k, r in d["arms"].items() if r["text"])
        ),
        "states": dict(
            Counter(r["state"] for d in documents for r in d["arms"].values())
        ),
        "production": False,
    }
    dest = folder(root, 33)
    (dest / "index.html").write_text(render("reader", records), encoding="utf-8")
    data = {
        "grid": table(folder(root, 23) / "env-engine-summary.csv"),
        "slices": table(folder(root, 24) / "env-slice-summary.csv"),
        "long": table(folder(root, "09") / "long-summary.csv"),
        "planning": table(folder(root, 27) / "planning-methods.csv"),
        "safety": read(folder(root, 19) / "safety-c07-risk-summary.json")["by_label"],
        "generation": summary,
    }
    chart = folder(root, 34)
    (chart / "index.html").write_text(render("chart", data), encoding="utf-8")
    for folder_, file, data_ in (
        (dest, "visual-summary.json", summary),
        (chart, "visual-charts.json", data),
    ):
        (folder_ / file).write_text(
            json.dumps(data_, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    print(build(parser.parse_args().root))
