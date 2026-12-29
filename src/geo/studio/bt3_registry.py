"""Operation-specific proof predicates over exact source sentences, never model labels."""

import itertools
import re
from dataclasses import dataclass, replace

from geo.studio.bt2_binding import relation
from geo.studio.bt2_components import BLOCKED_POLICY, CONTEXT
from geo.studio.bt2_source import derive
from geo.studio.engine_v3_guard import spans

OWNER = r"[\u3400-\u9fffA-Za-z·]{2,24}?"
INTRO = re.compile(
    rf"(?P<owner>{OWNER})[，,]?(?P<verb>又被稱作|又稱為|又称为|又稱|又称|"
    r"亦稱|亦称|或稱|或称|簡稱|简称|別名|别名|縮寫為|缩写为|原名|全稱|全称|"
    r"定義為|定义为|是指|指的是|通常指|是|為|为|位於|位于|屬於|属于|包括|"
    r"成立於|成立于|創立於|创立于|提供|負責|负责|隸屬於|隶属于|適用於|适用于)"
    r"(?P<value>[^。！？\n]{2,300})。"
)
UNSAFE_OWNER = re.compile(
    r"^(?:在|据|據|有|由于|由於|當|当|如果|若|可能|例如|位于|位於|所謂|所谓|對|对|於|于|為|为|自|只|因|与|與|由|除|并|並|及|则|則|也|但|從|从|以|又|而|被|是|為|原本|每|其中|這|这|其|他|她|該|该|它|前者|后者)|"
    r"並非|并非|曾|現在|目前|过去|過去|認為|认为|指出|表示|聲稱|声称|可能|被指|原本|如果|不是|似乎|不是|建議|建议|不|沒有|没有|已經|已经|仍然|一旦|必須|必须|之一$|所$|並$|並不|应当|应该|應該|則$|都$|也$|尚$"
)
ALIAS = re.compile("稱|称|名|寫|写")
INVALID = re.compile(
    r"[<>|\x60\x00{}]|(?:更正|撤回|已废止|已廢止|取消|另计|老方案|仍有效|旧版|旧方案|舊方案|"
    r"已作废|误写|誤寫|下文为准|以.+为准|尚未生效|另付|另收|过时|反例|谣言|謠言|并非|傳言|传言)"
)
SENSITIVE = re.compile(r"价格|價格|售价|售價|费用|費用|保證|保证|利率|押金|月费|月費")
NUMBER = re.compile(
    r"([一-鿿A-Za-z]{2,16})在([^，。]{1,16}下)(功率|容量|时长|速度)为(\d+(?:\.\d+)?)(千瓦|升|小时|公里)。"
)
PATTERNS = {
    "C07": r"^[一-鿿A-Za-z]{2,22}?(?:仅|只|仅限)?(?:适用|適用|面向|限于|服务对象)[^。]+。",
    "C08": r"^[一-鿿A-Za-z]{2,22}?(?:提供|包含|不包含|不包括|包括|可选|另收费)[^。]*(?:服务|服務|送餐|咨询|保修|清洗|托管)[^。]*。",
    "C10": r"^(?:如果[^。]+(?:则|就|才)|[^。]+(?:除外|除非|例外|仅在|只有|不得|须满足|否则|不适用|必须|禁止))",
    "C11": r"^(?:据|據|根据|根據)?(?:《[^《》]{2,30}》|[一-鿿]{2,20}(?:报告|报告书|登记册|资料|公报|公告))(?:指出|载明|称|記載|显示|記錄|表示|記述|，|：)",
}
QUESTIONS = {
    "C07": "原文对适用对象有哪些说明？",
    "C08": "原文如何说明服务内容？",
    "C10": "原文如何限定适用条件或例外？",
    "C11": "原文引用了什么来源和说法？",
}


def topic(sentence):
    match = INTRO.fullmatch(sentence.strip())
    if (
        not match
        or INVALID.search(sentence)
        or CONTEXT.search(sentence)
        or UNSAFE_OWNER.search(match["owner"])
        or len(match["owner"]) > 15
        or re.search(
            r"^(?:除此|這|这|其中|前述|上述|上句|前句|示例|下述|雖然|虽然|大部分|有些|一般|通常|若|主要|因為|因为|根據|根据|據說|据说|當時|當地|古代|直至|多數|部分|利用|使用|現存|当前|現時)|(?:原|主要|通常|常|作|认|認|身|较|較|多|多數|多为|居|大多|常常|常被|曾經|發展|发展|變|变|称|稱|有|就|又|後|后|則|叫|只|可|稱之|名|亦|逐漸|常務|大約|大约|仍|及|与|與|能|才|通常都|視|视|誉|譽|應|应|即|上|下)$|曾經|負責|宣佈|宣布|規定|规定|進行|进行|為了|认为|認為|引起|比較|高於|低於|設於|歸屬|認定|可以|大約|雖|虽然|由於|由于|稱為|得名|包括|成立於|所謂|使用|作為|作為|使得|定為|作爲|簡稱|原為|分布|分佈|受訪|表示|表明",
            match["owner"],
        )
        or re.search("^[否非]|不确定|未必", match["value"])
    ):
        return None
    if re.search(
        r"^(?:否|不|未|否认|否認|传说|傳說|尚未|未知|否定|否定的|否決|否决)",
        match["value"],
    ):
        return None
    return match["owner"], match["verb"]


def reading(sentence):
    pair = topic(sentence)
    if not pair:
        return None
    name, verb = pair
    if ALIAS.search(verb):
        return f"文中提到「{name}」的什么名称或称呼？"
    if verb.startswith(("位", "成立", "創", "创")):
        return f"文中怎样记述「{name}」的" + (
            "位置？" if verb.startswith("位") else "成立时间？"
        )
    if verb == "包括":
        return f"文中提到「{name}」包括哪些部分？"
    if verb in ("提供", "負責", "负责"):
        return f"文中怎样描述「{name}」的内容或职责？"
    return f"文中如何介绍「{name}」？"


def _supported(source, ranges, questions, direct):
    if len(ranges) != len(questions) or len(set(questions)) != len(questions):
        return False
    for (a, b), q in zip(ranges, questions, strict=True):
        quote = source[a:b]
        if direct:
            if relation(source, a, b, q)["status"] != "SUPPORTED":
                return False
        elif q != reading(quote) and derive(source, a, b, q)["status"] != "SUPPORTED":
            return False
    return True


def _summary(quotes, questions):
    if not 2 <= len(quotes) <= 3 or len(questions) != 1:
        return False
    items = [topic(s) for s in quotes]
    if not all(items):
        return False
    names = list(dict.fromkeys(r[0] for r in items))
    return questions == ["原文怎样概括" + "、".join(f"「{s}」" for s in names) + "？"]


def _table(quotes):
    matches = [NUMBER.fullmatch(s) for s in quotes]
    return (
        len(matches) >= 2
        and all(matches)
        and len({m[1] for m in matches}) == len(matches)
        and len({(m[3], m[5]) for m in matches}) == 1
    )


def _prove(code, source, ranges, questions, visible):
    quotes = [source[a:b] for a, b in ranges]
    if code == "C01":
        return (
            len(quotes) == 1
            and all(q in visible for q in questions)
            and _supported(source, ranges, questions, True)
        )
    if code == "C02":
        return (
            len(quotes) == 1
            and ranges[0][0] > 0
            and not questions
            and all(
                re.fullmatch(r"[一-鿿A-Za-z]{2,16}记录由档案室保管。", s)
                for s in source.split("\n\n")
            )
            and quotes[0] in source.split("\n\n")
        )
    if code == "C03":
        return _summary(quotes, questions) and all(
            not source[b:c].strip() for (_, b), (c, _) in itertools.pairwise(ranges)
        )
    if code == "C04":
        return len(quotes) == 1 and _supported(source, ranges, questions, False)
    if code == "C05":
        return (
            len(quotes) > 1
            and all(q in visible for q in questions)
            and _supported(source, ranges, questions, True)
        )
    if code == "C06":
        return (
            len(quotes) >= 2
            and len(set(questions)) == len(quotes)
            and questions == [reading(s) for s in quotes]
            and all(questions)
        )
    if code == "C09":
        return not questions and _table(quotes)
    if code == "C12":
        pair = topic(quotes[0])
        return (
            len(quotes) == 1
            and pair
            and ALIAS.search(pair[1])
            and questions == [reading(quotes[0])]
        )
    return (
        len(quotes) == 1
        and questions == [QUESTIONS[code]]
        and re.search(PATTERNS[code], quotes[0])
    )


@dataclass(frozen=True)
class Rule:
    code: str
    version: str
    enabled: bool = True


class ComponentVerifierRegistry:
    def __init__(self):
        self.rules = {
            f"C{i:02}": Rule(f"C{i:02}", f"bt3-c{i:02}.3") for i in range(1, 13)
        }

    def disable(self, code):
        self.rules[code] = replace(self.rules[code], enabled=False)

    def inspect(self, source, code, ranges, questions, visible, grants):
        rule = self.rules[code]
        rr = [tuple(r) for r in ranges]
        allowed = {tuple(r) for r in grants}
        legal = set(spans(source))
        if not rule.enabled:
            return "REVIEW_REQUIRED", "VERSION_DISABLED"
        if not rr or any(
            len(r) != 2
            or any(type(n) is not int for n in r)
            or r not in legal
            or r not in allowed
            for r in rr
        ):
            return "HARD_BLOCK", "UNAUTHORIZED_RANGE"
        if rr != sorted(set(rr)) or any(q in source or not q for q in questions):
            return "HARD_BLOCK", "DUPLICATE_OR_ORDER"
        if INVALID.search(source) or BLOCKED_POLICY.search(source):
            return "REVIEW_REQUIRED", "REVISION_OR_MARKUP"
        for a, b in rr:
            quote = source[a:b]
            if re.match(
                r"^(?:除此|此外|這|这|由此|其中|上句|前句|上述|前述|紧接着|翌日|次日|其後|其后|然後|隨後|後來|因而|故此)",
                quote,
            ):
                return "REVIEW_REQUIRED", "CROSS_SENTENCE_ANTECEDENT"
            if source.count(quote) != 1 or CONTEXT.search(quote) or len(quote) > 360:
                return "REVIEW_REQUIRED", "AMBIGUOUS_OR_DEPENDENT"
            if SENSITIVE.search(quote) and code not in ("C01", "C05"):
                return "REVIEW_REQUIRED", "SENSITIVE_SCOPE"
        if (
            code == "C10"
            and not questions
            and len(rr) == 1
            and re.fullmatch(
                r"[一-鿿]{2,12}(?:不少于|不低于|不超过)\d+(?:人|台|份|次)。",
                source[slice(*rr[0])],
            )
        ):
            return "AUTO_PASS", "SINGLE_BOUND_ALIAS"
        if not _prove(code, source, rr, list(questions), visible):
            return "REVIEW_REQUIRED", "RELATION_OR_PREMISE_UNPROVED"
        return "AUTO_PASS", "BOUND_EVIDENCE"
