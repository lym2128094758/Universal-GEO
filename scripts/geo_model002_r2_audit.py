"""Read-only verification of Pilot-002 evidence and intent routing."""

import argparse
import re
from collections import Counter
from pathlib import Path

from geo.verification.evidence_alignment import classify
from scripts.geo_model002_r1_corpus import canonical, checked_cases, manifest
from scripts.geo_model002_r1_report import markdown, table
from scripts.geo_model002_r1_run import PREPARED, saved


def quality(body, offsets):
    paragraphs = [
        line
        for line in body.splitlines()
        if line.strip() and not line.startswith(("#", "|"))
    ]
    tokens = [{p[i : i + 3] for i in range(len(p) - 2)} for p in paragraphs]
    near = sum(
        any(
            p != paragraphs[j] and len(words & other) >= 0.8 * len(words | other)
            for j, other in enumerate(tokens[:i])
            if words and other
        )
        for i, (p, words) in enumerate(zip(paragraphs, tokens, strict=True))
    )
    n = len(paragraphs)
    return {
        "unicode": len(body),
        "han": len(re.findall(r"[\u4e00-\u9fff]", body)),
        "tokens": len(offsets(body)),
        "headings": len(re.findall(r"(?m)^#+ ", body)),
        "paragraphs": n,
        "tables": len(re.findall(r"(?m)^\|---", body)),
        "ledger_rows": len(re.findall(r"(?m)^\|.+-\d{3}\|", body)),
        "repeated": (n - len(set(paragraphs))) / n,
        "near_duplicate": near / n,
    }


def audit(old, out, offsets):
    corpus, plans, ranking = (
        old / name for name in ("08_Pilot002新增实验", PREPARED, "12_检索与证据覆盖")
    )
    assert (corpus / "preregistration.json").read_bytes() == canonical(manifest())
    rows, lengths, picks, split, differences = [], [], Counter(), Counter(), Counter()
    for case in checked_cases():
        fid = case["id"]
        assert (corpus / fid / "case.json").read_bytes() == canonical(case)
        assert (corpus / fid / "source.md").read_bytes() == case["source"].encode()
        lengths.append(dict(family=fid, **quality(case["source"], offsets)))
        choices = []
        for q in case["questions"]:
            qid = q["id"]
            report = saved(plans / fid / qid / "result.json")["offer"]["report"]
            assert report["query_intent_type"] == (
                "definition" if qid == "q1" else "howto"
            )
            chosen = report["selected_strategies"]
            choices.append(chosen)
            picks.update((qid, x) for x in chosen)
            for node in report["candidate_strategy_pool"]:
                for cond in node["conditions"]:
                    if cond["field"] == "query.intent_type":
                        differences[
                            (
                                node["strategy_id"],
                                qid,
                                cond["truth"],
                                tuple(node["missing_fact_types"]),
                            )
                        ] += 1
            record = next(
                r
                for r in saved(ranking / (fid + ".json"))["rows"]
                if (r["query_id"], r["arm"], r["split"], r["budget"], r["ranker"])
                == (qid, "A", "structure", 256, "rrf")
            )
            ok = record["full_rule_supported"]
            split[case["partition"], qid] += int(ok)
            split["total", qid] += int(ok)
            # Separate relevance screening from retrieval support.
            direct = fid in {
                "r1-svc-03",
                "r1-sw-03",
                "r1-svc-06",
                "r1-tour-04",
                "r1-tour-05",
            }
            relevance = (
                "条件与服务范围需核读"
                if qid == "q1"
                else ("含具体例外，仍需核读" if direct else "一般边界或其他事项")
            )
            outside = [
                x
                for x in q["required"]
                if classify(x, case["source"]) not in {"EXACT", "RULE_EQUIVALENT"}
            ]
            rows.append(
                {
                    "family": fid,
                    "partition": case["partition"],
                    "query": qid,
                    "question": q["query"],
                    "required": "｜".join(q["required"]),
                    "absent_from_source": "｜".join(outside),
                    "screen": relevance,
                    "rule_supported": ok,
                    "exact": record["full_lexical_match"],
                    "intent": report["query_intent_type"],
                    "selected": " ".join(chosen),
                }
            )
        differences["same_selection"] += choices[0] == choices[1]
    table(out / "01_R1独立复核/逐题核对.csv", rows)
    table(out / "03_实验语料质量审计/Pilot002.csv", lengths)
    table(
        out / "01_R1独立复核/意图条件.csv",
        [
            {
                "strategy": k[0],
                "query": k[1],
                "truth": k[2],
                "missing": " ".join(k[3]),
                "count": v,
            }
            for k, v in differences.items()
            if isinstance(k, tuple)
        ],
    )
    counts = "\n".join(
        f"|{part}|{split[part, 'q1']}|{split[part, 'q2']}|"
        for part in ("development", "challenge", "natural_holdout", "total")
    )
    gap = (split["total", "q1"] - split["total", "q2"]) / 36
    report = f"""# GEO-MODEL-002-R1 实验数据质量审计

逐字节复算 36 份原文、案例和预注册。逐题读取冻结决策及 A 组结构切分、RRF、256 token 结果，保留原评分。

## 查询与证据

1. 两种句式各出现 36 次。产品名变化，问法固定。首类问题把适用条件与服务范围捆绑，第二类把异常处理与补办捆绑。
2. 雾棱箱镜的第三方接驳登记、实习录像的宣传权限、电池容量与续充次数、校准读数、邮件同步、鸟类投喂分别对应服务范围、授权、参数解释、复检、同步、游览守则。它们都缺少所问的具体办理步骤。热餐超时后不能补领则直接对应例外。逐题表给出筛查理由。{sum(bool(r["absent_from_source"]) for r in rows)} 题把授权资料中的补办凭证要求列为必要证据，原文缺该项，A 组完整覆盖在这些题上先天受限。
3. 规则支持与问答相关性分开解释。下表为命中题数，每列各分区 12 题，总计 36 题。差距 {gap * 100:.2f} 个百分点。另有 {sum(r["rule_supported"] and not r["exact"] for r in rows)} 题依赖规则等价。查询、证据位置、答案来源及句式一起变化，无法单独归因给意图。

|分区|条件与范围|例外与补办|
|---|---:|---:|
{counts}

4. {sum(bool(x["ledger_rows"]) for x in lengths)} 族含附录，合计 {sum(x["ledger_rows"] for x in lengths)} 行登记。每页最多 12 行，从同一组 24 个事件轮换。表内变化主要来自编号、对象和归档路径。台账会改变切分、排序和摘要触发。另列正文段落重复与表格行数。
5. 36 条 information 均落为 definition。0005 的定义判断因而成立，仍需 official_definition。0004 需要 comparison。两组实际策略计数相同，逐族完全一致 {differences["same_selection"]}/36。这里同时改变了问题和意图。实际选择一致只能说明观察到的结果，不能证明映射没有影响。同文同题的实库对照见 01_R1独立复核。独立库允许 information 后，0005 的候选资格从 36/36 降到 0/36。原有授权和执行器门禁拦下全部 0005，36 族最终选择一致。

Pilot-002 仅用于工程审查。分离原文可答、授权补料、缺证及跨段问题后再评估优化能力。"""
    markdown(out / "GEO-MODEL-002-R1实验数据质量审计.md", report)
    markdown(out / "01_R1独立复核/README.md", report)
    print(counts, dict(picks))


if __name__ == "__main__":
    from tokenizers import Tokenizer

    p = argparse.ArgumentParser()
    for name in ("old", "out", "model"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    tokenizer = Tokenizer.from_file(str(args.model / "tokenizer.json"))
    audit(
        args.old,
        args.out,
        lambda text: tokenizer.encode(text, add_special_tokens=False).offsets,
    )
