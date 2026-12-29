"""Closed relation questions plus provenance-preserving review candidates."""

import re
from collections import defaultdict

from geo.build_strategy import fingerprint
from geo.studio.bt2_binding import relation as typed_relation
from geo.studio.bt3_facts import DATE, DIGITS, VERSION, build
from geo.studio.engine_v3_lab import grams
from geo.studio.engine_v4_oava import LIFE

INTENTS = {
    "identity": r"谁|誰|何人|哪一位|哪位|身份|職務|职务|哪個人|哪一个人",
    "definition": r"什么是|什麼是|是什么|是什麼|指什么|指什麼|定义|定義|是甚麼|哪一種|哪一种|怎樣的|怎样的",
    "time": r"何时|何時|什么时候|什麼時候|哪一年|何年|哪年|日期|时间|時間|幾月|几月|多久",
    "location": r"何地|何处|何處|哪里|哪裡|哪儿|哪个地方|哪個地|哪一地|哪座|哪一片|哪一個社區",
    "cause": r"为什么|為什麼|为何|為何|原因|因果|造成|导致|導致",
    "procedure": r"如何|怎样|怎樣|怎么|怎麼|步骤|步驟|流程",
    "part": r"有哪些|包含|包括|哪几|哪幾|部分|组成|組成",
    "comparison": r"区别|區別|差别|差異|差异|比較|比较|相比|更高|不同",
    "fact_check": r"是否|是不是|能否|可否|有无|有無|吗$|嗎$|真假|成立吗",
    "condition": r"条件|條件|前提|要求|例外|必须|必須|需要",
    "audience": r"适合|適合|适用|適用|人群|受众|受眾|哪些人|面向",
    "limitation": r"限制|不能|禁止|不得|不支持|不包含",
    "price": r"价|價|费用|費用|多少钱|多少錢|押金|票价|票價",
    "parameter": r"参数|參數|功率|数量|數量|容量|重量|速度|面积|面積|人口|覆盖率|覆蓋率|几家|幾家|多少|几人|幾人",
    "attribution": r"证据|證據|来源|來源|依据|依據|谁说|誰說|指出|声称|聲稱|认为|認為",
    "alias": r"别名|別名|简称|簡稱|全称|全稱|又称|又稱|称呼|稱呼|称为|稱為",
    "participant": r"參加|参加|参与|參與|承办|承辦|主办|主辦|举办|舉辦|主持",
    "service": r"提供|服务|服務|开设|開設",
    "member": r"隶属|隸屬|属于|屬於|归类|歸類|管辖|管轄",
    "achievement": r"成就|获得|獲得|荣获|榮獲|发明|發明|发现|發現",
}
QUALIFIERS = re.compile(
    r"只有|所有|各自|一定|永远|永久|当前|當前|现在|現在|现任|現任|仅|僅|未|不|从未|從未|例外|禁止|无条件|無條件|历史|歷史|免费|免費|已经|已經|必须|必須"
)
HISTORY = re.compile(
    r"老方案|旧方案|舊方案|旧版|舊版|仍有效|已过期|已過期|有误|有誤|错误|錯誤|误传|誤傳|并非|並非|撤銷|已取消|仅供|僅供|仅限|僅限|別信|勿信|不得|质疑|質疑|附加|限制为|才可|仅在|适用范围|適用範圍|暂停|另收|修订|修訂|以.+为准|例外|除外|前提|另付|附注|更正|現行|现行|需另"
)
CLOSED = {
    "definition": (
        "是什么",
        "是什麼",
        "的定义是什么",
        "的定義是什麼",
        "的定義",
        "的定义",
        "之定義",
        "之定义",
    ),
    "location": ("在哪里", "在哪裡", "位于哪里", "位於哪裡", "位于何处", "位於何處"),
    "alias": ("又叫什么", "又叫什麼", "还有什么别名", "還有什麼別名"),
    "identity": ("的身份是什么", "的身份是什麼", "是谁", "是誰"),
    "service": ("提供哪些服务", "提供哪些服務", "提供什么服务", "提供什麼服務"),
    "part": ("包括哪些部分", "包含哪些部分", "由什么组成", "由什麼組成"),
    "audience": ("适合哪些人", "適合哪些人", "适用于哪些人", "適用於哪些人"),
    "member": ("属于什么类别", "屬於什麼類別"),
    "achievement": ("有什么成就", "有什麼成就"),
    "attribute": ("有什么特点", "有什麼特點"),
}
EVENTS = re.compile(
    "出生|成立|落成|举办|舉辦|建成|开幕|開幕|开放|開放|召开|召開|發射升空|发射升空|去世|创立|創立|发布|發布|设立|設立"
)


def _prompts(fact):
    owner = fact["subject"]
    predicate = fact["predicate"]
    verb = fact["verb"]
    if not owner or len(owner) < 2:
        return set()
    forms = {owner + x for x in CLOSED.get(predicate, ())}
    if predicate == "definition":
        forms.update({"什么是" + owner, "什麼是" + owner})
        # Resolve a reversed class question only with an explicit class edge.
        # Subject and direction stay fixed. No unification across different head nouns.
        group = re.fullmatch(
            r"([一-鿿]{2,18})的(?:其中)?一(?:種|种|类|類)(?:形式|型態|形态|模式|类型|類型)?",
            fact["object"],
        )
        if group and verb in ("是", "为", "為"):
            for suffix in (
                "的一種型態",
                "的一種形式",
                "的其中一種形式",
                "的一种形式",
                "的一种类型",
                "的一种形态",
                "的一種模式",
            ):
                forms.update((owner + "是什麼" + suffix, owner + "是什么" + suffix))
    if predicate == "alias":
        forms.update(owner + "的" + verb + x for x in ("是什么", "是什麼"))
    if predicate == "time":
        action = verb.rstrip("于於")
        forms.update(
            owner + x + action
            for x in ("何时", "何時", "在哪一年", "哪一年", "什么时候", "什麼時候")
        )
    if predicate == "location" and EVENTS.fullmatch(verb):
        forms = {owner + x + verb for x in ("在哪里", "在哪裡", "在何处", "在何處")}
    if predicate in ("price", "parameter"):
        forms.update(
            owner + sep + verb + x
            for sep in ("", "的")
            for x in ("是多少", "为多少", "為多少", "多少")
        )
        if len(fact["unit"]) == 1:
            forms.update(x + fact["unit"][0] for x in tuple(forms))
    return forms


def _is_closed(source, question, fact):
    if fact["verification_status"] != "anchored" or fact["polarity"] != "affirmed":
        return False
    if question not in _prompts(fact) or HISTORY.search(source) or LIFE.search(source):
        return False
    a, b = fact["source_span"]
    if "取代" in source:
        # Changes invalidate a definition whenever they may replace the claim
        # itself. A separate, explicitly future, named substitution is scoped
        # to the object, with both the original and replacement preserved.
        if fact["predicate"] != "definition" or "取代" in fact["text"]:
            return False
        for sentence in re.split(r"[。！？\n]", source):
            if "取代" in sentence and (
                not re.search(r"(?:将|將|會|会).{0,12}(?:被|由).{2,20}取代", sentence)
                or re.search(
                    r"定义|定義|说法|說法|解释|解釋|原文|说明|說明|概念|作废|失效",
                    sentence,
                )
            ):
                return False
    if fact["predicate"] in ("price", "parameter"):
        return typed_relation(source, a, b, question + "？")["status"] == "SUPPORTED"
    if not re.fullmatch(r"[\w·]{2,32}", fact["subject"]):
        return False
    if re.search(
        r"或|反对|反對|未|并非|並非|但|除|不是|不再|否认|否認|暂|暫|目前|通常|疑|可能|推测|推測|预计|預計|所谓|所謂|据|據|据说|声称|聲稱|计划|計畫|曾|尚|无|無|错误|錯誤|取消|似乎",
        fact["text"],
    ):
        return False
    if fact["predicate"] == "service" and fact["verb"] not in ("提供", "开设", "開設"):
        return False
    if (
        fact["predicate"] == "identity"
        and fact["verb"] in ("是", "为", "為")
        and "谁" in question
    ):
        return False
    if fact["predicate"] == "time" and not DATE.fullmatch(fact["object"]):
        return False
    return source.count(fact["text"]) == 1


def _guards(question, fact):
    dates = DATE.findall(question.translate(DIGITS))
    if dates and any(date not in fact["text"].translate(DIGITS) for date in dates):
        return "DATE_MISMATCH"
    if any(event not in fact["text"] for event in EVENTS.findall(question)):
        return "EVENT_MISMATCH"
    if any(marker not in fact["text"] for marker in QUALIFIERS.findall(question)):
        return "QUALIFIER_MISMATCH"
    if fact["attribution"] and fact["attribution"] not in question:
        return "ATTRIBUTION_REQUIRED"
    return None


def _request(q, facts):
    intents = [k for k, p in INTENTS.items() if re.search(p, q)]
    if (
        "price" in intents
        and "parameter" in intents
        and not re.search(r"参数|參數|功率|数量|數量|容量|重量|速度|面积|面積", q)
    ):
        intents.remove("parameter")
    subjects = sorted(
        {f["subject"] for f in facts if f["subject"] and f["subject"] in q},
        key=lambda x: (-len(x), x),
    )
    subjects = [
        s for s in subjects if not any(s != other and s in other for other in subjects)
    ]
    return {
        "types": intents or ["unknown"],
        "subjects": subjects,
        "attributes": intents,
        "constraints": QUALIFIERS.findall(q),
        "time": DATE.findall(q.translate(DIGITS)),
        "required_object": re.findall(
            "谁|誰|什么|什麼|何地|何处|何處|何时|何時|多少|哪[一個个些種种年裡里]", q
        ),
        "events": EVENTS.findall(q),
        "multi_intent": bool(re.search(r"以及|并且|並且|同时|同時|和何|及何|、", q)),
    }


def _need(facts, request, q):
    # A disjunctive evidence candidate is never presented as an established answer.
    keys = grams(q)
    relevant = []
    for f in facts:
        overlap = len(keys & grams(f["text"]))
        subject = f["subject"] in request["subjects"]
        typed = f["predicate"] in request["types"]
        if overlap and (typed or subject or overlap > 1):
            relevant.append((subject and typed, subject, typed, overlap, f))
    relevant.sort(key=lambda r: (-r[0], -r[1], -r[2], -r[3], r[4]["source_span"]))
    return relevant


def _bind(source, q, facts):
    request = _request(q, facts)
    matches = _need(facts, request, q)
    exact = [f for f in facts if _is_closed(source, q, f)]
    groups = defaultdict(list)
    for f in exact:
        groups[tuple(f["source_span"])].append(f)
    matched = [f for joint, *_, f in matches if joint and not _guards(q, f)]
    reason = "RELATION_INCOMPLETE" if matches else "NO_EVIDENCE"
    status = "partial" if matches else "unanswerable"
    sufficient = []
    if len(groups) == 1:
        sufficient = exact
    elif len(groups) > 1:
        status, reason = "conflict", "MULTIPLE_PROOFS"
    else:
        # Require each conjunct to have its own independently supported relation.
        parts = re.split("以及|并且|並且|和|及|、", q)
        if len(parts) > 1 and len(request["subjects"]) == 1:
            owner = request["subjects"][0]
            for part in parts:
                sub = part if part.startswith(owner) else owner + part
                proofs = [f for f in facts if _is_closed(source, sub, f)]
                if len(proofs) != 1:
                    sufficient = []
                    break
                sufficient.extend(proofs)
        if not sufficient and matches:
            top = matches[0][-1]
            if top["verification_status"] == "conflict":
                status, reason = "conflict", "CONFLICTING_VALUES"
            elif matches[0][0] and not matched and (guard := _guards(q, top)):
                reason = guard
                if guard in {"DATE_MISMATCH", "QUALIFIER_MISMATCH"}:
                    status = "premise_mismatch"
            elif not request["subjects"]:
                reason = "SUBJECT_UNRESOLVED"
            elif matched:
                reason = "OPEN_SEMANTICS"
    if sufficient:
        status = (
            "complete"
            if all(f["authorization"] for f in sufficient)
            else "authorization_required"
        )
        reason = "CLOSED_RELATION"
        evidence = sufficient
    else:
        evidence = matched[:1] or [r[-1] for r in matches[:1]]
        if evidence:
            for f in facts:
                same = f["subject"] and f["subject"] == evidence[0]["subject"]
                if (
                    same
                    and f not in evidence
                    and (
                        f["predicate"] in request["types"]
                        or f["predicate"] in ("audience", "condition", "attribution")
                        or f["verification_status"] == "conflict"
                    )
                ):
                    evidence.append(f)
    spans = tuple(sorted({tuple(r) for f in evidence for r in f["supports"]}))
    return request | {
        "status": status,
        "reason": reason,
        "evidence_ids": list(dict.fromkeys(f["fact_id"] for f in evidence)),
        "spans": spans,
        "supported": bool(sufficient),
        "complete_proof": status == "complete",
        "relation_match": bool(matched or sufficient),
        "context_dependency": not sufficient,
        "boundary_risk": any(a // 450 != (b - 1) // 450 for a, b in spans),
        "minimal_evidence": spans if sufficient else (),
        "evidence_scope": "minimal" if sufficient else "review_only",
        "implicit_premises": request["events"]
        + request["constraints"]
        + request["time"],
        "evidence_distance": (spans[-1][1] - spans[0][0] - sum(b - a for a, b in spans))
        if spans
        else 0,
    }


def analyze(source, questions, graph):
    if not isinstance(questions, (tuple, list)) or not 1 <= len(questions) <= 6:
        raise ValueError("questions")
    if graph.get("version") != VERSION or graph.get("article_version") != fingerprint(
        source
    ):
        raise ValueError("graph version")
    # Reconstruct claims and supporting intervals instead of trusting serialized metadata.
    grants = {
        tuple(s) for f in graph["facts"] if f["authorization"] for s in f["supports"]
    }
    audited = build(source, graph["source_id"], authorized_spans=grants)
    if audited["facts"] != graph["facts"]:
        raise ValueError("source relation or scope changed")
    rows = []
    for question in questions:
        if not isinstance(question, str) or not question.strip() or len(question) > 180:
            raise ValueError("question")
        q = question.strip().rstrip("?？")
        rows.append({"question": question, **_bind(source, q, graph["facts"])})
    return rows
