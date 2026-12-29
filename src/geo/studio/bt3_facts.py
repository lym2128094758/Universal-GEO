"""Source-anchored Chinese relation observations. No write or approval authority."""

import itertools
import re
from collections import defaultdict
from datetime import date

from geo.build_strategy import fingerprint
from geo.studio.engine_v4_oava import DEPEND, LIFE, RICH

VERSION = "bt3-facts.2"
# Prefer longest operators at the same offset. Keep the literal operator for audit.
RELATIONS = {
    "identity": "担任|擔任|出任|任职于|任職於|就任|当选为|當選為",
    "achievement": "获得|獲得|荣获|榮獲|发明|發明|创立|創立|发现|發現|完成|撰写|撰寫",
    "time": "出生于|出生於|生于|生於|逝世于|逝世於|成立于|成立於|开始于|開始於|建于|建於",
    "location": "位于|位於|设在|設在|坐落在|坐落于|坐落於|地处|地處|发生在|發生在|举行于|舉行於|驻于|駐於|分布于|分布於",
    "participant": "参与|參與|参加|參加|承办|承辦|主办|主辦|举办|舉辦|主持|组织了|組織了",
    "service": "不提供|提供|开设|開設|专责|專責|负责|負責|服务于|服務於",
    "attribute": "具有|具备|具備|采用|採用|配备|配備|拥有|擁有|特色是|特点是|特點是",
    "definition": "定义为|定義為|是指|指的是|通常指|是|为|為|即",
    "alias": "简称为|簡稱為|简称|簡稱|缩写为|縮寫為|亦称|亦稱|又称为|又稱為|又称|又稱|别名为|別名為|别名|別名|原名|笔名|筆名|全称|全稱|俗称|俗稱|也稱為|也称为|或称|或稱",
    "part": "由以下部分组成|由以下部分組成|包含|包括|涵盖|涵蓋|不包括|不包含|组成部分|組成部分",
    "member": "属于|屬於|隶属于|隸屬於|归类为|歸類為",
    "cause": "导致|導致|引发|引發|造成|源于|源於|因为|因為|促使",
    "procedure": "步骤为|步驟為|第一步是|首先|依次为|依次為|通过|通過",
    "condition": "必须|必須|需要|方可|才可|前提是|条件是|條件是",
    "audience": "适用于|適用於|适合|適合|面向|仅限|僅限|不适用于|不適用於",
    "state": "原为|原為|曾为|曾為|改为|改為|变为|變為|更名为|更名為|现为|現為|目前为|目前為|一度是",
    "comparison": "高于|高於|低于|低於|大于|大於|小于|小於|不同于|不同於|优于|優於|不高于|不低于",
    "limitation": "支持|不支持|无法|無法|不能|禁止|不得|允许|允許|能够|能夠|可以|仅可|僅可",
    "attribution": "指出|认为|認為|表示|声称|聲稱|主张|主張|记载|記載|证实|證實|显示|顯示",
    "statistic": "占比为|佔比為|占比|佔比|占|佔|总计|總計|共有|样本量为|樣本量為",
    "price": "价格|價格|费用|費用|售价|售價|票价|票價|月费|月費",
    "parameter": "功率|容量|重量|人口|长度|長度|高度|面积|面積|时长|時長|数量|數量|速度|覆盖率|覆蓋率|距离|距離",
}
TYPES = {word: key for key, words in RELATIONS.items() for word in words.split("|")}
OPERATOR = re.compile("|".join(sorted(TYPES, key=len, reverse=True)))
DATE = re.compile(
    r"(?:公元前)?(?:\d{3,4}|[零〇一二三四五六七八九]{4})年(?:\d{1,2}月(?:\d{1,2}日)?)?"
)
EVENT = re.compile(
    r"(.{1,32}?)(?:于|於|在)("
    + DATE.pattern
    + r")(?:在|於|于)?(.{0,24}?)(成立|建成|开放|開放|设立|設立|举行|舉行|召开|召開|出生|去世|发射升空|發射升空|开幕|開幕|发布|發布)"
)
QUANTITY = re.compile(
    r"(\d+(?:\.\d+)?|[零〇一二两兩三四五六七八九十百千万萬]{1,12})(平方公里|千瓦|公里|小时|小時|分钟|分鐘|万元|萬元|台|元|瓦|米|人|名|处|處|次|%|％|年|月|日|户|戶|套|家)"
)
NEGATION = re.compile(
    "未曾|并非|並非|不(?:再|得|能|是|可|提供|支持|适用|適用|包括|包含|高于|低于)|禁止|无法|無法|从未|從未|没有|沒有|无权|無權|未获|未獲"
)
QUALIFIER = re.compile(
    r"(?:仅限|僅限|适用于|適用於|面向|除外|除非|例外|只有|仅在|僅在|若|如果|在[^，。]{1,20}条件下)[^，。；\n]{0,35}"
)
SOURCE = re.compile(r"^(?:根据|根據|据|據)([^，。：:]{1,36})[，：:]")
MODES = {
    "prohibited": "禁止|不得|严禁|嚴禁",
    "suggested": "建议|建議|提议|提議|应当|應當",
    "planned": "计划|計劃|計畫|拟于|擬於|打算|拟建|将于|將於",
    "forecast": "预计|預計|预期|預期|有望",
    "possible": "可能|或许|或許|疑似|也许|也許|据说|據說",
    "reported": "声称|聲稱|表示|认为|認為|指出|主张|主張|传闻|傳聞",
    "confirmed_in_source": "已证实|已證實|确认|確認|经核验|經核驗",
    "historical": "曾经|曾經|一度|过去|過去|原为|原為|曾任|曾为|曾為|旧版|舊版",
    "current_claim": "现任|現任|目前|当前|當前|现为|現為|现在|現在",
    "completed": "已经|已經|已于|已於|已完成|已发生|已發生",
    "partial": "部分|部份|少数|少數|有些|有的|一些",
    "general": "普遍|通常|所有|全部|一般|多數|多数|均为|均為",
}
DIGITS = str.maketrans("零〇一二两兩三四五六七八九", "0012223456789")


def number(raw):
    """Preserve uncertain colloquial quantities, e.g. 一万二."""
    value = raw.translate(DIGITS)
    if value.isascii():
        return value
    if "万" in value or "萬" in value:
        parts = re.split("[万萬]", value)
        if len(parts) != 2 or not parts[0] or re.fullmatch(r"\d", parts[1]):
            return raw
        high = number(parts[0])
        low = number(parts[1] or "0")
        if high.isdigit() and low.isdigit() and int(low) < 10000:
            return str(int(high) * 10000 + int(low))
        return raw
    weights = {"十": 10, "百": 100, "千": 1000}
    if not re.fullmatch(r"(?:\d千)?(?:0?\d百)?(?:0?\d?十)?0?\d?", value):
        return raw
    if re.search(r"[万萬千百]\d$", value):
        return raw
    total = digit = 0
    for c in value:
        if c.isdigit():
            digit = int(c)
        else:
            total += (digit or 1) * weights[c]
            digit = 0
    return str(total + digit)


def _parse(clause, topic):
    if (
        topic
        and re.match(r"^(?:于|於|在)" + DATE.pattern, clause)
        and (event := EVENT.fullmatch(topic + clause))
    ):
        yield topic, "time", event[4], event[2], True
        if event[3]:
            yield topic, "location", event[4], event[3], True
        return
    if event := EVENT.fullmatch(clause):
        who, when, place, action = event.groups()
        yield who, "time", action, when, False
        if place:
            yield who, "location", action, place, False
        return
    if event := re.fullmatch(
        r"(.{1,32}?)在(.{1,24}?)(举行|舉行|召开|召開|发生|發生|开幕|開幕)", clause
    ):
        yield event[1], "location", event[3], event[2], False
        return
    if whole := re.fullmatch(r"(.{1,32}?)由(.{1,60}?)(组成|組成|构成|構成)", clause):
        yield whole[1], "part", whole[3], whole[2], False
        return
    if scoped := re.fullmatch(
        r"(.{1,20}(?:样本中|樣本中|受访者中|受訪者中|人中|户中))，(.{1,28}?)(占|佔|占比|佔比)(.{1,20})",
        clause,
    ):
        yield scoped[2], "statistic", scoped[3], scoped[4], False
        return
    if condition := re.fullmatch(
        r"(只有|若|如果|当|當|除非)(.{1,40}?)，(.{1,75})", clause
    ):
        yield condition[2], "condition", condition[1], condition[3], False
        return
    if reason := re.fullmatch(
        r"(因为|因為|由于|由於)(.{1,48}?)，(?:所以|因此)?(.{1,75})", clause
    ):
        yield reason[2], "cause", reason[1], reason[3], False
        return
    # 票价格 contains overlapping 票价 and 价格. Prefer the predicate immediately
    # preceding the supplied value, so the trailing 票 stays with its owner.
    m = re.search(
        r"(?:价格|價格|票价|票價|售价|售價|费用|費用|月费|月費)(?=[为為是：:]?\d)",
        clause,
    ) or OPERATOR.search(clause)
    if not m:
        return
    verb = m.group()
    kind = TYPES[verb]
    owner = clause[: m.start()].strip()
    obj = clause[m.end() :].strip(" ：:")
    if kind in ("price", "parameter", "statistic"):
        owner = owner.removesuffix("的")
        obj = re.sub(r"^[是为為]", "", obj)
    if kind == "time" and not DATE.match(obj) and verb.startswith(("生", "出生")):
        kind = "location"
    if kind == "time" and not DATE.match(obj):
        return
    if (
        kind == "definition"
        and verb in ("为", "為", "是")
        and obj.startswith(("了", "使", "何", "否", "什么", "什麼"))
    ):
        return
    if kind == "definition" and re.search(
        r"(?:教授|作家|工程师|工程師|研究员|研究員|主任|校长|校長|科学家|科學家|诗人|詩人)$",
        obj,
    ):
        kind = "identity"
    if not obj:
        return
    yield owner or topic, kind, verb, obj, not owner


def _fact(raw, span, relation, previous, authorized, key):
    subject, predicate, verb, obj, omitted = relation
    modes = [name for name, pattern in MODES.items() if re.search(pattern, raw)]
    origin = SOURCE.match(raw)
    claim = origin[1] if origin else subject if predicate == "attribution" else None
    if claim and "reported" not in modes:
        modes.append("reported")
    pronoun = bool(
        DEPEND.search(subject or "")
        or re.fullmatch(
            "主要|其中|具體|具体|通常|尤其|相傳|相传|分別|分别|大多|此外|例如|亦|则|則|均|全部|成|曾|一度|总|總",
            subject or "",
        )
    )
    implicit = omitted or pronoun or not subject
    conditions = QUALIFIER.findall(raw)
    if re.search(r"(?:例外|除外|除非|另行|另付|另计|另收|不包括|不包含)", raw):
        conditions.extend(
            x
            for x in re.split("[，。；]", raw)
            if re.search("例外|除外|除非|另行|另付|另计|另收|不包括|不包含", x)
        )
    if predicate == "condition" and subject:
        conditions.append(subject)
    scope = re.findall(
        r"(?:在|共|针对|針對)?[^，。；]{0,16}(?:样本中|樣本中|受访者中|受訪者中|名受访者|名受訪者|人中|户中)",
        raw,
    )
    quantities = QUANTITY.findall(re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", raw))
    issues = []
    for stamp in DATE.findall(raw):
        if stamp.startswith("公元前"):
            continue
        fields = [int(value) for value in re.findall(r"\d+", stamp.translate(DIGITS))]
        try:
            date(*(fields + [1] * (3 - len(fields))))
        except ValueError:
            issues.append("INVALID_DATE")
    if implicit:
        issues.append("IMPLICIT_SUBJECT")
    if (
        not raw.endswith("。")
        or RICH.search(raw)
        or re.search(
            r"疑问|[，；：“”「」]|转述|声称|傳言|据称|相传|传言|相傳|否认|否認|，据|據|仍有效|旧方案|老方案|另需|另付",
            raw,
        )
    ):
        issues.append("DEPENDENT_CONTEXT")
    if modes or claim or conditions or LIFE.search(raw) or NEGATION.search(raw):
        issues.append("SCOPED_CLAIM")
    if subject and (
        not 2 <= len(subject) <= 32
        or re.search(
            r"^\d|^(?:此外|尤其|例如|除|因此|另|在|由|而|相传|相傳|当时|當時|亦|如|今年|去年|故|自|同一日)|(?:仍|则|則|亦|還|还|就|主要|為|是|身|之後|從而|从而|也|後|成|通常|於|于)$|(?:改名|正式|任命|成为|成為|下令|提议|指出|聲稱|声称|计划|計劃|建议|建議|预计|預計|能够|能夠|同时|因此|过去|過去|所有|重新|目前|当时|當時|之后|之後|分別)",
            subject,
        )
        or re.search(
            "和|与|及|與|分别|分別|同时|同時|或者|以及|有的|因而|仅|僅|曾|将|將|[数數]个|在|并|並|不|未|按|因|由|、",
            subject,
        )
    ):
        issues.append("COMPLEX_OWNER")
    state = "review" if issues else "anchored"
    return {
        "fact_id": key,
        "roles": (
            {"effect": subject, "cause": obj}
            if verb in ("源于", "源於", "因为", "因為")
            and not raw.startswith(("因为", "因為"))
            else {"cause": subject, "effect": obj}
            if predicate == "cause"
            else {"speaker": subject, "statement": obj}
            if predicate == "attribution"
            else {"actor": subject, "event": obj}
            if predicate == "participant"
            else {"subject": subject, "object": obj}
        ),
        "subject": subject if not pronoun else None,
        "predicate": predicate,
        "verb": verb,
        "object": obj,
        "value": [number(v) for v, u in quantities],
        "unit": [u for v, u in quantities],
        "time": [v.translate(DIGITS) for v in DATE.findall(raw)],
        "location": [obj] if predicate == "location" else [],
        "scope": scope,
        "condition": conditions,
        "polarity": "negative_or_mixed" if NEGATION.search(raw) else "affirmed",
        "modality": modes or ["asserted"],
        "attribution": claim,
        "evidence": raw,
        "text": raw,
        "source_span": span,
        "supports": [span],
        "confidence": "literal_pattern" if not issues else "observation",
        "verification_status": state,
        "review_state": state,
        "authorization": authorized,
        "issues": issues,
        "coreference_candidates": [previous] if implicit and previous else [],
    }


def _table_cells(source):
    """One header, pipe-delimited data rows and following notes. Complex cells stay in review."""
    lines = list(re.finditer(r"[^\r\n]+", source))
    fields = None
    for i, line in enumerate(lines):
        if not re.fullmatch(r"\s*\|[^|]+(?:\|[^|]+)+\|\s*", line.group()):
            fields = None
            continue
        cells = [x.strip() for x in line.group().strip()[1:-1].split("|")]
        if not fields:
            fields = cells
            header = line.span()
            continue
        if len(cells) != len(fields) or all(re.fullmatch(r":?-+:?", x) for x in cells):
            continue
        notes = []
        for item in lines[i + 1 :]:
            if item.group().lstrip().startswith("|"):
                continue
            if not re.match(r"\s*(?:注|表注|备注|備註|说明|說明)[：:]", item.group()):
                break
            notes.append(item.span())
        for attribute, value in zip(fields[1:], cells[1:]):
            if attribute in TYPES and value:
                yield (
                    line.span(),
                    (cells[0], TYPES[attribute], attribute, value, False),
                    [header, line.span(), *notes],
                )


def build(source, source_id, *, authorized_spans=(), model_claims=()):
    if (
        not isinstance(source, str)
        or not source.strip()
        or not isinstance(source_id, str)
        or not source_id
    ):
        raise ValueError("source")
    grants = {
        tuple(r)
        for r in authorized_spans
        if isinstance(r, (list, tuple))
        and len(r) == 2
        and all(type(i) is int for i in r)
        and 0 <= r[0] < r[1] <= len(source)
    }
    version = fingerprint(source)
    facts = []
    edges = []
    previous = None
    topics = defaultdict(list)
    for match in re.finditer(r"[^。！？\r\n]+[。！？]?", source):
        span = match.span()
        raw = match.group()
        if raw.lstrip().startswith("|"):
            continue
        primary = raw.rstrip("。！？").strip()
        origin = SOURCE.match(primary)
        if origin:
            primary = primary[origin.end() :]
        clauses = re.split("[，；]", primary)
        if re.match(
            r"^(只有|若|如果|当|當|除非|因为|因為|由于|由於).+，|^.{1,20}(?:样本中|樣本中|受访者中|受訪者中|人中|户中)，.+(?:占|佔)",
            primary,
        ):
            clauses = [primary]
        topic = None
        for index, clause in enumerate(clauses):
            parsed = list(_parse(clause, topic))
            if (
                index == 0
                and not parsed
                and len(clauses) > 1
                and re.fullmatch(r"[\w·]{2,24}", clause)
            ):
                topic = clause
            for rel in parsed:
                key = f"{version[:12]}:{span[0]}:{len(facts)}"
                fact = _fact(raw, span, rel, previous, span in grants, key)
                fact["source_id"] = source_id
                subject = fact["subject"]
                if subject:
                    topic = subject
                    topics[subject].append(fact)
                facts.append(fact)
                if fact["coreference_candidates"]:
                    edges.append(
                        {
                            "kind": "possible_antecedent",
                            "fact": key,
                            "target": previous,
                            "source_span": span,
                            "proven": False,
                        }
                    )
                if subject and not rel[-1]:
                    previous = key
    for span, rel, support in _table_cells(source):
        key = f"{version[:12]}:{span[0]}:{len(facts)}"
        fact = _fact(
            source[slice(*span)],
            span,
            rel,
            None,
            all(p in grants for p in support),
            key,
        )
        fact.update(
            source_id=source_id,
            supports=support,
            condition=[source[slice(*p)] for p in support[2:]],
        )
        fact["issues"].append("TABLE_SCOPE")
        facts.append(fact)
        topics[rel[0]].append(fact)
    for rows in topics.values():
        resolved = defaultdict(list)
        for f in rows:
            if f["predicate"] in {
                "price",
                "parameter",
                "definition",
                "location",
                "time",
            }:
                resolved[f["predicate"], f["verb"]].append(f)
        for group in resolved.values():
            if len({f["object"] for f in group}) > 1:
                for f in group:
                    f["verification_status"] = f["review_state"] = "conflict"
                    f["issues"].append("ALTERNATIVE_VALUE")
        for left, right in itertools.pairwise(rows):
            edges.append(
                {
                    "kind": "same_literal_subject",
                    "fact": left["fact_id"],
                    "target": right["fact_id"],
                    "source_span": right["source_span"],
                    "proven": False,
                }
            )
    lookup = {
        (f["source_span"], f["predicate"], f["text"]): f["fact_id"] for f in facts
    }
    suggestions = []
    for claim in model_claims:
        if not isinstance(claim, dict) or not isinstance(
            claim.get("span"), (list, tuple)
        ):
            continue
        span = claim["span"]
        if (
            len(span) != 2
            or any(type(i) is not int for i in span)
            or not all(isinstance(claim.get(k), str) for k in ("type", "quote"))
        ):
            continue
        if key := lookup.get((tuple(span), claim["type"], claim["quote"])):
            suggestions.append(
                {"fact": key, "authorization": False, "review_state": "review"}
            )
    return {
        "version": VERSION,
        "source_id": source_id,
        "article_version": version,
        "facts": facts,
        "edges": edges,
        "suggestions": suggestions,
    }
