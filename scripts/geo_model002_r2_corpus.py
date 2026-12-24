"""Pilot-003 isolated source, question, evidence and review stages."""

import argparse
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from geo.verification.evidence_alignment import classify, propositions
from scripts.geo_model002_corpus import DATA, canonical
from scripts.geo_model002_r1_corpus import BUDGETS, SPLITS
from scripts.geo_model002_r1_report import table
from scripts.geo_model002_r1_run import save
from scripts.geo_model002_r2_audit import quality

ROOT = DATA / "pilot003"
FREEZE = ROOT / "frozen.json"
INDUSTRIES = {
    "ed": "教育培训",
    "ce": "消费电子",
    "in_": "工业设备",
    "sw": "企业软件",
    "sv": "生活服务",
    "tr": "旅游服务",
}
OWNERS = {
    "ed1": "岩芥画室",
    "ed2": "雀桥夜校",
    "ed3": "松砚工坊",
    "ed4": "螺舟学堂",
    "ce1": "瓦雀",
    "ce2": "霜麦",
    "ce3": "竹缆",
    "ce4": "槐岬",
    "in1": "流槐",
    "in2": "冬渠",
    "in3": "丘纹",
    "in4": "禾轴工装厂",
    "sw1": "柳匣",
    "sw2": "檀页",
    "sw3": "山狸",
    "sw4": "枝屿",
    "sv1": "筛雨洗衣店",
    "sv2": "白篱搬家",
    "sv3": "清萤到家",
    "sv4": "纸檐",
    "tr1": "斑溪渡口",
    "tr2": "藤瓦古巷",
    "tr3": "青苇湾",
    "tr4": "砾桥村",
}
FOCUS = {
    "ed1": 1,
    "ed2": 4,
    "ed3": 1,
    "ed4": 1,
    "ce1": 1,
    "ce2": 3,
    "ce3": 1,
    "ce4": 2,
    "in1": 1,
    "in2": 2,
    "in3": 1,
    "in4": 1,
    "sw1": 2,
    "sw2": 1,
    "sw3": 3,
    "sw4": 1,
    "sv1": 3,
    "sv2": 2,
    "sv3": 1,
    "sv4": 2,
    "tr1": 3,
    "tr2": 1,
    "tr3": 1,
    "tr4": 2,
}
LOCKS = {
    "ed4": "夜间观测要求",
    "ce4": "裸机仅能",
    "in4": "拆开过滤器前",
    "sw4": "恢复时必须",
    "sv4": "代领人必须",
    "tr4": "托运服务不",
}
# Whole-sentence alternatives are fixed before generation. Keep quantities, scopes and negations.
ALIASES = {
    "没有学过素描也能报名。": "零基础也可以报名。",
    "访客无法修改源文件。": "访客不能修改源文件。",
    "内部备注对客户不可见。": "客户看不到内部备注。",
    "课程包寄给国内学员，里面有两块练习板和一卷描图纸。": "国内学员会收到两块练习板和一卷描图纸。",
    "裸机仅能防泼溅。": "裸机只能防泼溅。",
    "遇到雷雨，课程改在室内进行。": "雷雨天改为室内上课。",
    "开式水池不得直接接入机组。": "机组不能直接连接开式水池。",
    "活动不保证见到特定鸟种。": "无法保证看到某种特定的鸟。",
    "沿途没有上岸点。": "途中没有可以登岸的地点。",
    "单本取书需要提前一天预约。": "取单本书须提前一天预约。",
    "普通清洗包含去污和低温烘干。": "普通清洗包括去污和低温烘干。",
    "门店不接收标明禁止水洗的羽绒服。": "洗标注明禁止水洗的羽绒服不予接收。",
    "停用账号会释放席位。": "账号停用后会腾出席位。",
    "调好零点才可以打开取压阀。": "取压阀要在零点调整完成后开启。",
    "进阶班增加两次混音课。": "进阶班多两节混音课。",
    "托运服务不接收易碎品。": "易碎品不能托运。",
    "使用灯效时同一音量下的续航为五小时。": "开启灯效后，同等音量下可播放五小时。",
}
OPTIONAL = {
    "ed1-q1": "画室提供水彩纸",
    "ed2-q2": "老师先听人声",
    "ed3-q1": "普通班采用小组",
    "ed4-q1": "每名八岁以下",
    "ce1-q4": "插入音频线",
    "ce2-q3": "购买后一年内",
    "ce3-q1": "电脑的接口支持",
    "ce4-q3": "装壳前先检查",
    "in1-q1": "出水温度由",
    "in2-q1": "两端接反",
    "in3-q1": "两种型号都要求",
    "in4-q2": "车间里已有冷却塔",
    "sw1-q2": "访客无法修改",
    "sw2-q2": "工单列表里的颜色",
    "sw3-q3": "把需要更正",
    "sw4-q1": "两种授权都绑定",
    "sv1-q3": "加急服务",
    "sv2-q2": "搬运团队只",
    "sv3-q1": "客户如果想",
    "sv4-q2": "预约时选好",
    "tr1-q1": "沿途没有",
    "tr2-q1": "山巷线需要",
    "tr3-q2": "自带双筒",
    "tr4-q2": "路面干燥时",
}


def read_sources():
    return {
        key: (ROOT / f"{key}.md").read_text(encoding="utf8").strip() for key in OWNERS
    }


def label(key, source, record, number):
    qid = f"{key}-q{number}"
    kind = record["type"]
    intent = {
        "对比": "comparison",
        "比较": "comparison",
        "流程": "howto",
        "安装": "howto",
        "报名": "howto",
    }.get(kind, "information")
    mode = {"缺证": "UNANSWERABLE", "补料": "AUTHORIZED_ONLY"}.get(kind, "SOURCE")
    spans = []
    for sentence, need in zip(
        record["evidence"], record["needs"], strict=mode == "SOURCE"
    ):
        text = source if mode == "SOURCE" else sentence
        if text.count(sentence) != 1 or sentence not in propositions(text):
            raise ValueError(f"Unbound evidence for {qid}")
        start = text.index(sentence)
        end = start + len(sentence)
        if text[start:end] != sentence or (
            mode == "AUTHORIZED_ONLY" and sentence in source
        ):
            raise ValueError(qid)
        spans.append(
            {
                "fact_id": f"{key}-f{sha256(sentence.encode()).hexdigest()[:10]}",
                "start": start,
                "end": end,
                "quote": sentence,
                "version": "source-v1" if mode == "SOURCE" else "supplement-v1",
                "paragraph": text[:start].count("\n\n") + 1,
                "necessary_for": need,
                "without_it_complete": False,
                "alternatives_in_source": 0,
                "scope": "整句保留主体、时间、条件和例外",
                "acceptable_paraphrases": [ALIASES[sentence]]
                if sentence in ALIASES
                else [],
            }
        )
    required = [s["fact_id"] for s in spans]
    optional = []
    if qid in OPTIONAL:
        (sentence,) = (x for x in propositions(source) if x.startswith(OPTIONAL[qid]))
        start = source.index(sentence)
        optional.append(
            {
                "fact_id": f"{key}-f{sha256(sentence.encode()).hexdigest()[:10]}",
                "quote": sentence,
                "start": start,
                "end": start + len(sentence),
                "version": "source-v1",
            }
        )
    return {
        "query_id": qid,
        "article_family_id": key,
        "query_text": record["text"],
        "intent": intent,
        "query_type": kind,
        "answerability": mode,
        "reference_answer": record["answer"],
        "required_fact_ids": required,
        "optional_fact_ids": [s["fact_id"] for s in optional],
        "optional_spans": optional,
        "required_conditions": [
            s["quote"]
            for s in spans
            if re.search(
                "前|后|时|只|须|至少|超过|仅|如果|条件|要求|需|在|适用|默认|每|当|下|禁止|期间",
                s["quote"],
            )
        ],
        "required_negations": [
            s["quote"]
            for s in spans
            if re.search("不|无|禁止|仅|不能|只|除外", s["quote"])
        ],
        "evidence_spans": spans,
        "evidence_source_version": spans[0]["version"] if spans else None,
        "acceptable_paraphrases": [
            a for s in spans for a in s["acceptable_paraphrases"]
        ],
        "forbidden_claims": [record["forbidden"]],
        "annotation_method": "SYNTHETIC_AUTHOR_SEPARATE_QUESTION_PASS",
        "review_status": "PROGRAM_CHECKED_PENDING_INDEPENDENT_REVIEW",
        "missing_topic": record["needs"][0] if not spans else None,
        "cross_paragraph": len({s["paragraph"] for s in spans}) > 1,
    }


def check(source, q):
    """Re-read the cited bytes and test removals without using generated candidates."""
    spans = q["evidence_spans"]
    for s in q["optional_spans"]:
        assert (
            source[s["start"] : s["end"]] == s["quote"]
            and s["fact_id"] not in q["required_fact_ids"]
        )
    if not spans:
        if q["reference_answer"] or q["required_fact_ids"]:
            raise ValueError(q["query_id"])
        return
    assert q["reference_answer"] and len({s["fact_id"] for s in spans}) == len(spans)
    for s in spans:
        quote = s["quote"]
        if s["version"] == "supplement-v1":
            assert quote not in source
            continue
        assert source[s["start"] : s["end"]] == quote
        removed = source[: s["start"]] + source[s["end"] :]
        if any(
            classify(x, removed) in {"EXACT", "RULE_EQUIVALENT"}
            for x in [quote, *s["acceptable_paraphrases"]]
        ):
            raise ValueError(f"Alternative evidence needs review {q['query_id']}")


def corpus():
    sources = read_sources()
    questions = json.loads((ROOT / "questions.json").read_bytes())
    if set(questions) != set(sources) or set(FOCUS) != set(sources):
        raise ValueError("Family set changed.")
    cases = []
    for key, body in sources.items():
        industry = INDUSTRIES[key[:2] if key[:2] != "in" else "in_"]
        labels = [label(key, body, q, i) for i, q in enumerate(questions[key], 1)]
        assert len(labels) == 5
        for q in labels:
            check(body, q)
        facts = [
            {
                "attribute": "verified_qa_fact",
                "value": {"question": q["query_text"]},
                "claim": q["evidence_spans"][0]["quote"],
            }
            for q in labels
            if q["answerability"] == "AUTHORIZED_ONLY"
        ]
        frozen = [
            s for s in propositions(body) if key in LOCKS and s.startswith(LOCKS[key])
        ]
        if key in LOCKS:
            assert len(frozen) == 1
        cases.append(
            {
                "id": key,
                "family": key,
                "industry": industry,
                "owner": OWNERS[key],
                "title": body.splitlines()[0][2:],
                "article_type": "部署或设备手册"
                if key in ("in4", "sw4")
                else "公开业务说明",
                "source": body,
                "frozen": frozen,
                "facts": facts,
                "questions": labels,
                "partition": "exploratory",
                "fact_inventory": list(propositions(body)),
                "focus": f"{key}-q{FOCUS[key]}",
            }
        )
    assert Counter(c["industry"] for c in cases) == {
        name: 4 for name in INDUSTRIES.values()
    }
    assert len({q["query_text"] for c in cases for q in c["questions"]}) == 120
    return cases


def protocol(cases):
    return {
        "version": "Pilot-003/R2-v1",
        "family_count": len(cases),
        "query_count": 120,
        "data_sha256": sha256(canonical(cases)).hexdigest(),
        "primary": {
            "ranker": "rrf",
            "split": "structure",
            "budget": 256,
            "stage": "delivered",
            "population": "SOURCE",
        },
        "splits": SPLITS,
        "budgets": BUDGETS,
        "arms": "ABCDE",
        "comparisons": ["D-A", "D-B", "D-C", "E-D", "E-C"],
        "design": "one focus question per family, score every source question; separate joint arm on all source questions",
        "joint": "all source questions, one shared article per family; no gold provided",
        "review": "program only; no human adjudication; keep unresolved cases visible",
        "supplemental": "authorized material evaluation separate from source; no invented answers",
        "competitors": "first 850 characters of three other same-industry articles, unchanged per family",
        "seed": 30203,
    }


def checked():
    cases = corpus()
    if FREEZE.read_text(encoding="utf8").encode() != canonical(protocol(cases)):
        raise ValueError("Frozen Pilot-003 mismatch.")
    return cases


def export(out, model, freeze):
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(str(model / "tokenizer.json"))
    cases = corpus()
    lengths = []
    evidence = []
    questions = []
    for c in cases:
        key = c["id"]
        body = c["source"]
        record = quality(
            body, lambda x: tok.encode(x, add_special_tokens=False).offsets
        )
        if record["repeated"] or record["near_duplicate"] or record["ledger_rows"]:
            raise ValueError(f"Check padding {key}")
        lengths.append(dict(family=key, industry=c["industry"], **record))
        folder = out / "04_Pilot003新增语料" / key
        save(folder / "case.json", c)
        (folder / "source.md").write_bytes(body.encode())
        for q in c["questions"]:
            questions.append(
                {
                    k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                    for k, v in q.items()
                    if k != "evidence_spans"
                }
            )
            evidence.extend(dict(query=q["query_id"], **s) for s in q["evidence_spans"])
    assert sum(row["han"] > 10000 for row in lengths) >= 2
    table(out / "03_实验语料质量审计/Pilot003.csv", lengths)
    table(out / "05_查询与参考答案/queries.csv", questions)
    table(out / "06_必要证据与金标审查/spans.csv", evidence)
    save(
        out / "06_必要证据与金标审查/annotations.json",
        [q for c in cases for q in c["questions"]],
    )
    # Record the preregistration review queue without claiming a human verdict.
    queue = [
        {
            "query_id": q["query_id"],
            "reason": "未给出信息，核对是否存在隐含答案"
            if not q["reference_answer"]
            else "核对补充材料授权"
            if q["answerability"] == "AUTHORIZED_ONLY"
            else "检查多项必要性及适用范围"
            if len(q["evidence_spans"]) > 1
            else "核对自然度、指代及可能同义表达",
            "human": "PENDING",
            "independent_model": "NOT_RUN",
        }
        for c in cases
        for q in c["questions"]
    ]
    table(out / "06_必要证据与金标审查/审核队列.csv", queue)
    if freeze:
        with FREEZE.open("xb") as f:
            f.write(canonical(protocol(cases)))
    checked()
    save(out / "04_Pilot003新增语料/preregistration.json", protocol(cases))
    print(
        len(cases),
        len(questions),
        len(evidence),
        Counter(q["answerability"] for q in questions),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    export(args.out, args.model, args.freeze)
