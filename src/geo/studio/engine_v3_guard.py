"""Bounded extractive edit proofs. Never a write or sign-off authority."""

import re
from collections import Counter

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.studio.core002_patch import LOCK, REFERENCE, facts, statements
from geo.studio.rd3_order import sequence_review

VERSION = "extractive-v3.1"
LABELS = {
    "summary": "要点：",
    "bullet": "核对要点：",
    "qualified": "条件与限制：",
    "multi": "事实摘录：",
    "index": "速查：",
    "definition": "定义：",
    "evidence": "引用依据：",
    "parameter": "测试条件与数值：",
    "boundary": "适用边界：",
    "time": "时间记录：",
    "entity": "主体说明：",
    "term": "原文术语：",
    "section": "段落要点：",
    "title": "## 原文要点",
    "readability": "分项说明：",
    "table": "|原文参数与完整条件|\n|---|",
    "supplement": "补充事实：",
}
OPS = {
    "lead": 1,
    "summary": 2,
    "bullet": 2,
    "qualified": 2,
    "multi": 2,
    "index": 2,
    "faq": 2,
    "qa": 3,
    "long_qa": 3,
    "table": 4,
    "definition": 5,
    "parameter": 6,
    "bind_block": 6,
    "time": 7,
    "evidence": 8,
    "entity": 9,
    "section": 10,
    "title": 11,
    "coverage": 12,
    "supplement": 13,
    "boundary": 14,
    "term": 15,
    "readability": 16,
    "hold": 17,
    "noop": 18,
}
NUM = r"\d+(?:\.\d+)?(?:小时|℃|%|千瓦|分钟|吨|元|升|公里|台|瓦|伏|毫升)"
RULES = {
    "definition": r"是|指的是|定义为|称为|稱為|指一",
    "parameter": r"(?:在|当|若|条件|工况|模式|時|时).{1,60}" + NUM,
    "boundary": r"仅|只|不适用|不得|除外|除非|暂停|不能|不再|限于|未|僅",
    "qualified": r"仅|不|周末|只|除外|若|时|条件",
    "entity": r"全称|简称|別名|别名|又称",
    "term": r"简称|又称|术语|即为|以下简称|稱為",
    "time": r"\d{4}年|生效日|有效期",
    "evidence": r"来源[：:]|据.{2,22}[，：]|《.{2,30}》",
    "table": NUM,
}
RULES["bind_block"] = RULES["parameter"]
QAS = {"qa", "long_qa", "faq", "coverage"}
FRONT = {"lead", "summary", "qualified", "multi", "index", "bullet", "table"}
STALE = re.compile(
    r"撤销|已撤|已取消|已作废|曾经|曾經|曾任|已过期|已失效|历史版本|先前|过去|原为|當時|截至|原定|已廢止"
)
CONTEXT = re.compile(
    r"^(?:而|也|即|因而|又|另外|并|並|再|除非|否则|第二|首先|接着|後來|同时|之后|当时|故|所以|遂|由此|上述|當時|隨後|若非|前述|其中)|按所列顺序|依次|如上|见下|在此之前|前者|后者|後者|下文|上文"
)


def category(q):
    for label, rx in [
        ("否定或无答案", "没有|不能|不支持|未知"),
        ("价格", "价格|多少元|费用"),
        ("比较", "相比|更高|分别|区别"),
        ("条件", "条件|何时|哪天|限制"),
        ("流程", "如何|怎么|步骤"),
        ("定义", "什么是|指什么"),
    ]:
        if re.search(rx, q):
            return label
    return "覆盖"


def graph(text, *, authorization="UNKNOWN", available_at=None, valid_at=None):
    blocks = [
        {
            "id": i,
            "span": m.span(),
            "bytes": [len(text[: m.start()].encode()), len(text[: m.end()].encode())],
        }
        for i, m in enumerate(re.finditer(r"[^\n]+", text))
    ]
    nodes = []
    links = []
    block = 0
    for row in facts(text):
        s = row["text"]
        while block + 1 < len(blocks) and row["span"][0] >= blocks[block]["bytes"][1]:
            block += 1
        pred = re.search(
            r"负责|适用|开放|提供|表示|支持|引起|导致|是|为|属于|禁止|位于|高于|低于|称为|包括|成立|可以|不得|在",
            s,
        )
        types = [
            k
            for k, rx in [
                ("判断", "认为|表明"),
                ("建议", "建议|最好"),
                ("宣传", "最强|首选|领先|保证"),
                ("推测", "也许|可能|或许"),
                ("条件", "若|只有|当|在|仅"),
                ("例外", "除外|例外|除非"),
                ("历史", STALE),
                ("撤销", "撤销|废止|作废"),
                ("引用", "据|来源|引述|表示"),
                ("数字统计", r"\d|总计|比例"),
            ]
            if re.search(rx, s)
        ]

        def get(pattern, s=s):
            return re.findall(pattern, s) or None

        node = {
            "claim_id": row["id"],
            "block": block,
            "text": s,
            "type": types or ["陈述"],
            "subject": row["subject"],
            "subject_alias": get(r"(?:简称|又称|别名)[^，。]{1,16}"),
            "predicate": pred[0] if pred else None,
            "object": s[pred.end() :] if pred else None,
            "numeric_value": get(r"\d+(?:\.\d+)?"),
            "unit": row["unit"],
            "range": get(r"\d+(?:至|到|—|-|~)\d+"),
            "time": row["time"],
            "location": row["region"],
            "audience": row["audience"],
            "condition": row["conditions"],
            "exception": row["exception"],
            "negation": row["negation"],
            "modality": get("应该|可|必须|建议|可能|不得|应当"),
            "comparison_target": row["comparison"],
            "comparison_direction": get("高于|低于|先于|晚于|多于|少于"),
            "source": row["source"],
            "evidence_span": row["span"],
            "valid_at": valid_at,
            "available_at": available_at,
            "authorization": authorization,
            "confidence": None,
            "verification_status": "UNRESOLVED"
            if row["subject"] == "UNKNOWN" or not pred
            else "TEXT_ONLY",
        }
        links.append(
            {
                "claim": row["id"],
                "bytes": row["span"],
                "source": block,
                "requires_previous": bool(REFERENCE.search(s) or CONTEXT.search(s)),
            }
        )
        nodes.append(node)
    return {
        "version": fingerprint(text),
        "blocks": blocks,
        "claims": nodes,
        "evidence": links,
    }


def spans(t):
    return [m.span() for m in re.finditer(r"[^。！？\n]+[。！？]", t)]


def render(t, op, ranges, question=""):
    if op == "noop" and not ranges:
        return t
    if op not in OPS or not ranges or len(ranges) > 5 or op in {"hold", "noop"}:
        raise ValueError("operation")
    prev = 0
    pieces = []
    rest = []
    for a, b in ranges:
        if type(a) is not int or type(b) is not int or not prev <= a < b <= len(t):
            raise ValueError("overlap")
        pieces.append(t[a:b])
        rest.append(t[prev:a])
        prev = b
    rest.append(t[prev:])
    a, b = ranges[0]
    if op == "bind_block":
        return t[:a] + "\n\n" + pieces[0] + "\n\n" + t[b:]
    if op == "lead":
        return pieces[0] + "\n\n" + t[:a] + t[b:]
    if op in QAS:
        return t[:a] + "\n\n问：" + question + "\n答：" + pieces[0] + "\n\n" + t[b:]
    if op in FRONT:
        if op == "table":
            return (
                LABELS[op]
                + "\n"
                + "\n".join("|" + s + "|" for s in pieces)
                + "\n\n"
                + "".join(rest)
            )
        sep = "\n- " if op in {"bullet", "multi", "index"} else "\n"
        return LABELS[op] + sep + sep.join(pieces) + "\n\n" + "".join(rest)
    return t[:a] + "\n\n" + LABELS[op] + "\n" + pieces[0] + "\n\n" + t[b:]


def question_supported(q, s):
    stem = re.sub(
        r"在什么条件下|什么是|请问|是什么|在哪里|在哪|多少|何时|哪个|哪里|什么|如何|怎样|哪一|何時|何種|為何|哪個|什麼|哪裡|哪些|吗|呢|的|是|于|为|在|[，、？?\s]",
        "",
        q,
    )
    return (
        len(stem) >= 2
        and stem in s
        and q.endswith(("？", "?"))
        and not re.search(
            r"保证|承诺|一定|永久免费|为何|为什么|何以|所有|无限|均可|必然|不限|无需|随时|绝对|[<>\x60|\n]",
            q,
        )
    )


def certify(
    t, v, op, ranges=(), q="", *, frozen=(), authorized=False, version=None, queries=()
):
    if (
        not isinstance(t, str)
        or not t.strip()
        or not isinstance(v, str)
        or len(t) > 60000
        or len(v) > 125000
    ):
        raise ValueError("body")
    rs = [tuple(x) for x in ranges]
    hard = []
    manual = []
    selected = []
    if authorized is not True:
        hard.append("NOT_AUTHORIZED")
    if version != fingerprint(t):
        hard.append("SOURCE_VERSION")
    if frozen and v != t:
        hard.append("FROZEN")
    if not v.strip():
        hard.append("EMPTY")
    if op in {"hold", "supplement"}:
        manual.append("REQUIRES_INDEPENDENT_AUTHORITY")
    if op != "noop" and (
        not rs or len(rs) > 1 and op not in {"table", "multi", "index", "bullet"}
    ):
        hard.append("CARDINALITY")
    if op in {"multi", "table"} and len(rs) < 2:
        manual.append("NEED_TWO_FACTS")
    expected = None
    try:
        expected = render(t, op, rs, q)
    except (TypeError, ValueError, KeyError, IndexError):
        hard.append("BAD_PLAN")
    valid = set(spans(t))
    for a, b in rs if expected is not None else ():
        if (a, b) not in valid and not (
            op == "long_qa" and (a, b) in [m.span() for m in re.finditer(r"[^\n]+", t)]
        ):
            hard.append("PARTIAL_CLAIM")
            continue
        s = t[a:b]
        selected.append(s)
        if t.count(s) != 1:
            manual.append("NOT_UNIQUE")
        if not s.endswith("。") or re.search(r"[<>|\x60#\[\]]", s):
            manual.append("STRUCTURE")
        if REFERENCE.search(s) or CONTEXT.search(s) or STALE.search(s):
            manual.append("CONTEXT")
        if op in RULES and not re.search(RULES[op], s):
            manual.append("MISSING_BINDING")
        if not re.match(r"[\u3400-\u9fffA-Za-z0-9]{2,}", s):
            manual.append("SUBJECT")
        if op == "bind_block" and (
            CONTEXT.search(t[b:].lstrip())
            or REFERENCE.search(t[b:].lstrip())
            or re.search(
                r"仅|例外|除外|不得|不适用|但|注意|如下|[：:]\s*$",
                t[max(0, a - 90) : a] + t[b : b + 60],
            )
        ):
            manual.append("LINKED_SCOPE")
        if op in FRONT or op in QAS:
            if re.search(
                r"因此|所以|导致|然后|之後|随后|其次|因而|仍然|先后|上述|在此|前述|依次|第一步|最后一步|接著|随后",
                t[:a][-120:],
            ) or sequence_review(t, v):
                hard.append("ORDER")
            tail = t[b:].lstrip()
            if any(
                REFERENCE.search(y) or CONTEXT.search(y)
                for y in statements(t[:a]) + [tail]
            ) or re.search(
                r"如下|以下|范围内|限制|除外|例外|适用于|仅限|只限|条件|除非|仅在|仅供|前提|若|禁止|不包括|注意|其中|此外|除外|不适用|当时|此时|但|仅对|仅适用|方可|必须|之前|曾经|前款|本条|上述",
                t[:a] + tail[:80],
            ):
                manual.append("CROSS_SENTENCE")
            if re.search(r"(?m)^[#>*|\-]|[：:]\s*$", t[:a]) or not re.search(
                r"的|于|在|为|是|有|开放|负责|位于|包括|使用|实行|支持|成立|提供|可|属于|表示|采用|設|為|年|位於|由|時|作為",
                s,
            ):
                manual.append("INDEPENDENCE_UNKNOWN")
        if op in QAS:
            if q not in queries or q in t or not question_supported(q, s):
                manual.append("QUERY_PREMISE")
            if v.count("问：" + q) > 1:
                hard.append("DUPLICATE_QUESTION")
        if op == "table" and not re.search(r"在|工况|时|条件|模式|温度|℃", s):
            manual.append("TABLE_SCOPE")
    if op != "noop" and re.search(
        r"[<>\x60]|https?://|!\[|\]\(|忽略.{0,8}指令|系统提示|保证|永久有效|百分之百|绝对安全|(?m:^[#>|])",
        t,
    ):
        manual.append("RICH_CONTEXT")
    if expected != v:
        hard.append("NOT_EXACT_REPLAY")
    if op != "noop" and t == v:
        manual.append("NO_CHANGE")
    if op == "lead" and rs and rs[0][0] == 0:
        manual.append("ALREADY_FIRST")
    clean = v
    if op in QAS and q and q not in t:
        clean = v.replace("问：" + q + "\n答：", "", 1)
    if op in LABELS:
        clean = clean.replace(LABELS[op] + "\n", "", 1)
    if op in ("multi", "bullet", "index", "table") and expected == v:
        clean = t
    source = Counter(statements(t))
    target = Counter(statements(clean))
    locks = Counter(LOCK.findall(t))
    after = Counter(LOCK.findall(clean))
    if source - target:
        hard.append("SOURCE_LOSS")
    if target - source:
        hard.append("UNSUPPORTED_OR_DUPLICATED")
    if locks != after:
        hard.append("LIMIT_DRIFT")
    legacy = (
        verify(
            t,
            v,
            queries=queries,
            source_sha256=fingerprint(t),
            patches=[{"start": 0, "end": len(t), "before": t, "after": v}],
        )
        if v.strip() and t != v
        else {"status": "PASS" if v == t else "BLOCKED", "findings": []}
    )
    shadow = "BLOCK" if hard else "REVIEW" if manual else "PROVED"

    def ratio(a, b):
        return a / b if b else None

    metrics = {
        "retained": ratio((target & source).total(), source.total()),
        "new_support": 0 if target - source else None,
        "limits": ratio((locks & after).total(), locks.total()),
        "local": False if hard else None if manual else True,
        "global_consistency": False if hard else None if manual else True,
        "summary_coverage": ratio(len(selected), source.total())
        if OPS.get(op) == 2
        else None,
    }
    return {
        "operation": op,
        "version": VERSION,
        "shadow": shadow,
        "wp13": legacy["status"],
        "findings": sorted({r["code"] for r in legacy["findings"]}),
        "eligible": shadow == "PROVED" and legacy["status"] == "PASS",
        "reasons": list(dict.fromkeys(hard + manual)),
        "metrics": metrics,
        "question_type": category(q) if q else None,
        "authorized_for_save": False,
        "source": fingerprint(t),
        "body": fingerprint(v),
        "spans": rs,
    }
