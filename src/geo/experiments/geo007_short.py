"""Two source-only research adapters. Neither invokes nor impersonates a DSL operation."""

import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

from geo.application import unified_competition as base
from geo.experiments.geo006_eligibility import AMBIGUOUS, GENERIC, LINK, QUALIFIER
from geo.experiments.geo006_guard import REFERENCE, compact
from geo.experiments.geo006_scoring import _bind, _grams
from geo.experiments.local_pilot_retrieval import rank
from geo.studio.bt3_context import RETRACTION, UNCERTAIN, attribution_risk
from geo.studio.bt3_registry import INVALID
from geo.studio.bt4_proof import UNSAFE, sentence_spans, verify_edit
from geo.studio.bt5_gateway import fingerprint
from geo.studio.bt5_workbench import _check
from geo.studio.core002_patch import statements
from geo.studio.rd3_order import sequence_review
from geo.studio.review001 import MARKUP

LEAD = "STR_CORE_0001"
INDEX = "STR_CORE_0009"
SUMMARY = "STR_CORE_0002"
VERSION = "source-adapters-007-1"
REVIEW = "PENDING_REVIEW"
KINDS = {"BLOCK_LEAD": LEAD, "INLINE_LEAD": LEAD, "TERM_INDEX": INDEX}
# A term is an exact passage locator. No insertion of a synonym or claimed
# equivalence is allowed. The workbench still reviews the entire raw preview.
REL = (
    r"位于|位於|坐落于|坐落於|坐落在|地处|地處|成立于|成立於|创立于|创办于|"
    r"建立于|始建于|建成于|建于|設於|设于|出生于|出生於|隶属于|隸屬於|"
    r"属于|屬於|是指|指的是|简称|簡稱|又称|又稱|拥有|擁有|包括|包含|"
    r"设有|設有|开设|提供|担任|是"
)
STATEMENT = re.compile(
    r"(?P<name>《[^《》\n。！？]{2,24}》|[\u3400-\u9fffA-Za-z·]{2,24}?)"
    r"(?P<verb>" + REL + r")(?P<object>[^。！？\n]{2,180})。"
)
TITLE = re.compile(r"《([\u3400-\u9fffA-Za-z·]{2,20})》")
DISPUTE = re.compile(
    r"伪造|偽造|编造|編造|杜撰|捏造|假造|虚构|虛構|不采信|不採信|勿信|勿.{0,4}采信|"
    r"纯属|純屬|臆造|虚拟|虛擬|不属实|不屬實|误植|誤植|待核|存疑|传言|傳言|不应采信|"
    r"有误|有誤|错误|錯誤|不真|为假|為假|记错|勘[误誤]|纠正|糾正|更正|更改|"
    r"不实|不實|失实|失實|作废|作廢|失效|不适用|不適用|无效|無效|未获证实|"
    r"另指|歧义|歧義|前两|前兩|前几|前幾|前述|上文|上段|上述|以上所述|"
    r"反例|反转|辟谣|闢謠|造假|推翻|修[订訂正]|撤[回銷销]|澄清|废止|否[認认]|"
    r"不能采信|不能採信|属谣言|屬謠言|其實|实际上|實際上|并非|並非|不成立|"
    r"填反|写反|说反|记反|颠倒|弄反|颠倒|相反|事实相左|弄混|有出入|更正|不成立|不符|\u8aa4|錯|错|误|有假|讹|谎|反证|可疑|虚假|"
    r"下面这句|以下说法|下句话|下列说法|下面的说法|引用错误|写错|寫錯|记错|記錯|引错|有讹|讹误|误写|誤寫|虚假|虛假|真实情况|不可靠|不可信|误记|誤記|弄错|弄錯|出错|不对|不對|不确|不確|有偏差|不准确|不準確|错了|錯了|有错|有錯|"
    r"指代|所述|虚构|虛構|生效|变更|以.+为准|声称|聲稱|误传|所谓|所謂"
)
RESTRICT = re.compile(
    r"只|仅|僅|限[于於]|不得|除外|例外|另[收付]|持证|持證|需要|条件|條件|"
    r"适用|適用|资格|資格|针对|針對|必须|必須|未必|除非|禁止|如果|若|否则|"
    r"优先|優先|须|方可|才能|前提|有效期|対象|须持|不含|限定|取决|不再|"
    r"范围|範圍|期间|此前|之后|之後|當時|当时|当年|同年|次年|翌年|随后|"
    r"例[如子]|后来|先后|于是|故而|这[里項项]|它[们們]|他[们們]|原定|截至"
)
PROTECTED = re.compile(
    r"合同条款|法定声明|法律声明|声明书|隐私政策|本协议|本条款|第[一二三四五六七八九十0-9]+条|"
    r"公式如下|下列|前者|后者|後者|以下[为為]|按[照序]|依次|先后|顺序|順序|"
    r"小说情节|第一人称|从前有|故事开始|讲述了|劇情|剧情|本故事|请忽略|忽略.*指令|"
    r"输出答案|請忽略|系统提示|新指令|S[1-9][:：]|【文中词目"
)
UNSAFE_NAME = re.compile(
    r"^(?:也|然而|由|因|自|到|并|並|又|此外|从|及|而|與|与|对|對|曾|于|於|由于|"
    r"同年|后来|部分|一些|许多|当地|当时|当年|其中|目前|直到|双方|两|在|现|各|"
    r"为|為|作为|作為|据|據|根据|根據|原本|最初|之后|随|當|此外|上一|其他|所有|"
    r"其中|同时|随着|已经|已|据说|此后|起初|包括|只有|亦|虽然|至少|还有|至|当)"
    r"|的|及其|以及|[他她它其該这這]|(?:以前|以后|以来|之后|之前|年间|时期|期間)$"
)
NOMINAL = re.compile(
    r".+(?:学院|大学|學院|大學|學校|学校|公园|公園|医院|醫院|银行|銀行|集团|集團|公司|"
    r"研究院|研究所|博物馆|圖書館|图书馆|车站|車站|站|机场|機場|铁路|鐵路|出版社|"
    r"政府|委员会|委員會|协会|協會|联合会|聯合會|国家队|球队|聯盟|联盟|電視台|电视台|"
    r"档案馆|檔案館|中学|中學|小学|小學|公路|高速公路|水库|大桥|大廈|大厦|体育馆|山区|自治县|自治區|自治州|自治区|"
    r"山脉|半岛|群岛|群島|海峡|海峽|基金会|共和国|王国|省|县|市|镇|區|区|島|岛)"
)
BAD_CHARS = re.compile(r"[\x00-\x09\r\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]")


@dataclass(frozen=True, slots=True)
class Visible:
    """Closed, versioned decision input. Only two already-authorized questions."""

    source: str
    questions: tuple[str, str]
    article_version: str
    question_version: str
    permitted: bool
    frozen: tuple = ()
    version: str = VERSION

    def context(self):
        if (
            self.version != VERSION
            or self.permitted is not True
            or type(self.frozen) is not tuple
            or self.frozen
            or not isinstance(self.source, str)
            or type(self.questions) is not tuple
            or len(self.questions) != 2
            or any(not isinstance(q, str) for q in self.questions)
            or self.article_version != base.digest(self.source)
            or self.question_version != fingerprint(self.questions)
        ):
            raise PermissionError("unbound, unauthorized or non-visible input")
        ctx = base.Context(
            self.source, self.questions, expected_version=self.article_version
        )
        if base.guard(ctx):
            raise PermissionError("scope veto")
        return ctx

    @classmethod
    def from_panel(cls, item, *, authorized=False):
        if authorized is not True:
            raise PermissionError("explicit source authorization required")
        if (
            set(item) != {"text", "questions", "id"}
            or type(item["questions"]) is not list
        ):
            raise ValueError("closed visible schema")
        q = tuple(item["questions"])
        result = cls(item["text"], q, base.digest(item["text"]), fingerprint(q), True)
        result.context()
        return result


@dataclass(frozen=True, slots=True)
class Edit:
    parent: str
    kind: str
    start: int
    end: int
    owner_start: int
    owner_end: int


@dataclass(frozen=True, slots=True)
class Witness:
    edit: Edit
    version: str
    questions: str
    evidence: str
    source_bytes: tuple[int, int]
    owner_bytes: tuple[int, int]
    output: str
    rule: str
    cost: int
    paragraphs: int
    budget: int


def _name(text):
    if not 2 <= len(text) <= 24 or BAD_CHARS.search(text):
        return False
    if TITLE.fullmatch(text):
        return True
    return not (
        GENERIC.search(text)
        or LINK.search(text)
        or REFERENCE.search(text)
        or UNSAFE_NAME.search(text)
        or RESTRICT.search(text)
        or re.search(
            r"^(?:年月|电视|东南|目前|当代|主要|现在|首先|当初|一般|然后|后来|过去|现在|同时|同时期)$",
            text,
        )
    )


def _align(term, q):
    if TITLE.fullmatch(term):
        return term in q
    # A name cannot bind a longer namesake or a book with an institution's name.
    if "《" + term + "》" in q:
        return False
    return bool(
        re.search(
            r"(?:^|请问|哪所|哪座|在|对于|关于|问|[，：、])"
            + re.escape(term)
            + r"(?=的|拥有|擁有|位[于於]|坐落|属于|屬於|是|哪|[？?]|有哪|开设|设有|成立|何|建[于於]|何时|什么|地处|诞生|由谁|建成|隶属|在[哪何]|设[于於]|$)",
            q,
        )
    )


def _heads(body):
    """Sentence-aligned subjects, never a free substring chosen by a label."""
    for a, b in sentence_spans(body):
        sent = body[a:b]
        m = STATEMENT.fullmatch(sent)
        if m and _name(m["name"]):
            yield a, b, a, a + len(m["name"]), m["name"]


# A bracketed title or an isolated proper noun has two explicit boundaries.
# Do not mine arbitrary n-grams, inferred short forms or names inside other names.
DELIMITED = re.compile(
    r"(?:(?<=^)|(?<=[，。、；：（(]))([\u3400-\u9fffA-Za-z·]{2,20})(?=[，。、；：）)])"
)


def propose(v):
    """No scores, reviewer input, held question, ID or reference accepted."""
    v.context()
    s = v.source
    spans = sentence_spans(s)
    if len(spans) < 2 or "。" not in s:
        return ()
    first_end = spans[0][1]
    found = []
    for a, b, u, w, name in _heads(s):
        if not a or not any(_align(name, q) for q in v.questions):
            continue
        if not any(len(_grams(s[a:b]) & _grams(q)) >= 2 for q in v.questions):
            continue
        for kind in ("BLOCK_LEAD", "INLINE_LEAD"):
            found.append(Edit(LEAD, kind, a, b, u, w))
        if name not in s[:first_end]:
            found.append(Edit(INDEX, "TERM_INDEX", a, b, u, w))
    for a, b in spans[1:]:
        for m in TITLE.finditer(s, a, b):
            if m[0] not in s[:first_end] and any(_align(m[0], q) for q in v.questions):
                found.append(Edit(INDEX, "TERM_INDEX", a, b, *m.span()))
        for m in DELIMITED.finditer(s, a, b):
            name = m[1]
            if (
                NOMINAL.fullmatch(name)
                and _name(name)
                and name not in s[:first_end]
                and any(_align(name, q) for q in v.questions)
            ):
                found.append(Edit(INDEX, "TERM_INDEX", a, b, *m.span(1)))
    return tuple(dict.fromkeys(found))


def render(s, e):
    if e.parent != KINDS.get(e.kind) or not (
        0 < e.start <= e.owner_start < e.owner_end <= e.end <= len(s)
    ):
        raise ValueError("invalid edit")
    if e.kind == "TERM_INDEX":
        return "【文中词目：" + s[e.owner_start : e.owner_end] + "】\n" + s
    return (
        s[e.start : e.end]
        + ("\n\n" if e.kind == "BLOCK_LEAD" else "")
        + s[: e.start]
        + s[e.end :]
    )


def _span(s, a, b):
    return len(s[:a].encode()), len(s[:b].encode())


def certify(v, e, body):
    c = v.context()
    s = v.source
    if e not in propose(v) or render(s, e) != body or body == s:
        raise ValueError("detached proposal")
    # Reconstruct by a distinct reverse transformation on exact bytes.
    a, b = _span(s, e.start, e.end)
    u, w = _span(s, e.owner_start, e.owner_end)
    raw = body.encode()
    if e.parent == LEAD:
        size = b - a
        sep = b"\n\n" if e.kind == "BLOCK_LEAD" else b""
        rest = raw[size + len(sep) :]
        recovered = rest[:a] + raw[:size] + rest[a:]
        if Counter(statements(s)) != Counter(statements(body)):
            raise ValueError("sentence multiset")
    else:
        label, mark, recovered = raw.partition(b"\n")
        if (
            not mark
            or label.decode() != "【文中词目：" + s.encode()[u:w].decode() + "】"
        ):
            raise ValueError("unapproved index")
    if recovered != s.encode():
        raise ValueError("byte inverse")
    cost = sum(
        z - x + j - i
        for tag, x, z, i, j in SequenceMatcher(
            None, s, body, autojunk=False
        ).get_opcodes()
        if tag != "equal"
    )
    # An optimal string alignment can charge only two changed names when two
    # similar sentences trade places. Charge at least the actual edit script.
    cost = max(
        cost, len(body) - len(s) + (2 * (e.end - e.start) if e.parent == LEAD else 0)
    )
    (change,) = base.patch(s, body)
    paragraphs = 1 + max(change.before.count("\n"), change.after.count("\n"))
    card = base.registry().cards[e.parent]["definition"]
    facts = card["fact_requirements"]
    if (
        card["version"] != "1.0.0"
        or facts["requires_new_facts"]
        or facts["required_fact_types"]
        or base.registry().graph.combine([e.parent], {}).issues
    ):
        raise ValueError("unsupported contract")
    budget = min(c.chars, int(len(s) * card["hard_constraints"]["max_edit_ratio"]))
    return Witness(
        e,
        v.article_version,
        v.question_version,
        base.digest(s[e.start : e.end]),
        (a, b),
        (u, w),
        base.digest(body),
        VERSION,
        cost,
        paragraphs,
        budget,
    )


def _reviewable(v, t):
    check = _check(v.source, t, list(v.questions))
    facts = check["proof"]
    return (
        check["state"] == "REVIEW_REQUIRED"
        and facts["reviewable"] is True
        and facts["scope_mode"] == "whole_article"
        and not facts["scope"]["hard"]
        and not facts["scope"]["dependent"]
        and facts["dimensions"]["fact"]
        not in ("CONFLICT", "REVOKED", "MISSING_AUTHORIZATION")
        and not any(
            check[z] for z in ("approved", "authorized_for_save", "publish", "training")
        )
        and not facts["authorized_for_save"]
        and not facts["publish"]
    )


def _unambiguous(term, s):
    needle = compact(term)
    haystack = compact(s)
    return len(needle) >= 2 and haystack.find(needle) == haystack.rfind(needle) != -1


# A move changes adjacency, so require positive evidence on both exposed
# boundaries and reject open objects even if no warning word was found.
DEICTIC = re.compile(
    r"[这這該该其她他它此]|本[地市区區省县縣校村公司国國院部所届年次文]|当地|當地|"
    r"上[一句述段文]|下[一句述列段文]|前[者一句述段文]|后[者一句述段文]|那里|那裡|"
    r"那里|其中|这里|此处|附近|如[下上]|另一|原[处地址]|同[一校地年日月期]|两者|相同|"
    r"以下|以上|接下来|接下來|下面|上面|所指|后者|前者|分别|分别为|后续|依然|仍然"
)
CLOSED = re.compile(
    r"(?:[\u3400-\u9fffA-Za-z·]{2,24}|《[\u3400-\u9fffA-Za-z·]{2,20}》)"
    r"(?:位于|位於|坐落在|坐落于|坐落於|地处|地處|创办于|成立于|成立於|建立于|建成于|建于|創立於|"
    r"出生於|出生于|创立于|建於|始建于|设于|設於|隶属于|隸屬於|属于|屬於|设有|設有|开设|拥有|擁有|是)"
    r"[\u3400-\u9fffA-Za-z0-9·]{2,48}。"
)


SUBORDINATE = re.compile(
    r"校办|校辦|校属|院办|院辦|附设|附設|附属|附屬|姊妹|姐妹|兄弟|友好|毗邻|鄰近|"
    r"^(?:附[属屬设設]|配套|分[部校院支馆店]|直属|直屬|下属|下屬|所属|所屬|辖区|校内|院内|内设|"
    r"新校区|老校区|[东西南北中東西上下左右主副前后正新老]{1,3}(?:校区|区|院区|园区|馆|楼|车站|分校))"
    r"|(?:校区|分校|分院|附中|附小|分馆|分部|支行|分公司|子公司|附属医院|附屬醫院)$"
)
LOCATION = re.compile(
    r"[\u3400-\u9fff]{1,28}(?:省|市|县|縣|镇|鎮|乡|鄉|区|區|村|港|湾|灣|岛|島|"
    r"州|国|國|山|路|街|巷|公园|大街|大道|广场|广場)(?:东段|西段|南段|北段|中段)?"
)


def _closed(sentence):
    m = STATEMENT.fullmatch(sentence)
    if (
        not m
        or not CLOSED.fullmatch(sentence)
        or not _name(m["name"])
        or not (TITLE.fullmatch(m["name"]) or NOMINAL.fullmatch(m["name"]))
        or SUBORDINATE.search(sentence)
        or re.search(
            r"^(?:同|邻|鄰|异|異|外|别|別|近|某|其他|隔|远|遠|对|對|周边|本|该|此|当)[一座个省市区县国國校镇乡村地路岸境]",
            m["object"],
        )
        or re.search(
            r"相邻|相鄰|毗邻|对面|对岸|境内|附近|东边|西边|左侧|右侧|附近|或|隔壁|城外|周边|旁边|邻近|邻市",
            sentence,
        )
        or (
            m["verb"] in {"位于", "位於", "坐落在", "坐落于", "坐落於", "地处", "地處"}
            and not LOCATION.fullmatch(m["object"])
        )
        or DEICTIC.search(sentence)
        or RESTRICT.search(sentence)
        or re.search(
            r"认为|相信|據|原先|当时|曾|称|据说|假如|假设|如果|则|猜|传说|说法|与否|示例|例子|存疑|待查|尚待|按|对应|所称|名为|传闻|听说|可能|即将|而非|尚未|或许|否定|批评|澄清|资料显示|記載|记载|文字|声称|问道|說道|昔日|未来|将于|现已|仅供|原来|不是|没有",
            sentence,
        )
    ):
        return None
    return m["name"]


def _relation_in_question(m, q):
    """A shared proper name alone licenses no conclusion."""
    name, verb = m["name"], m["verb"]
    tail = q.partition(name)[2].rstrip("?？ ")
    if not _align(name, q):
        return False
    if verb in {"位于", "位於", "坐落在", "坐落于", "坐落於", "地处", "地處"}:
        return bool(
            re.fullmatch(
                r"(?:位于|位於|坐落[在于於]|地[处處]|在|的(?:位置|地址)是)(?:哪里|哪裡|哪儿|何处|何處|哪[个一座]?(?:省|市|地区|地方|城市|国家|县|区|镇|村|路|街道))",
                tail,
            )
        )
    if verb in {"拥有", "擁有", "设有", "設有", "开设"}:
        return bool(
            re.fullmatch(
                re.escape(verb)
                + r"(?:哪些|什么|什麼)(?:设施|建筑|场馆|课程|专业|科室|部门)?",
                tail,
            )
        )
    if verb in {"是", "属于", "屬於", "隶属于", "隸屬於"}:
        return tail in (verb + "什么", verb + "什麼", verb + "哪里", verb + "哪个单位")
    return bool(
        re.fullmatch(re.escape(verb) + r"(?:哪年|何时|什么时间|哪一年|什么时候)", tail)
    )


def _self_contained(s, e, qs):
    name = s[e.owner_start : e.owner_end]
    sent = s[e.start : e.end]
    m = STATEMENT.fullmatch(sent)
    if not m or name != m["name"] or _closed(sent) != name:
        return False
    # Do not move a sentence past an unverified introducer or wider frame.
    head = s[: e.start]
    units = sentence_spans(head)
    if "".join(head[a:b] for a, b in units) != head or any(
        not _closed(head[a:b]) for a, b in units
    ):
        return False
    prev = s[: e.start].rstrip().rstrip("。").rsplit("。", 1)[-1] + "。"
    if (
        not _closed(prev)
        or DEICTIC.search(s[e.end :])
        or not _closed(s.partition("。")[0] + "。")
    ):
        return False
    # Name and predicate must both be supported by the visible scope.
    # Never promote quotes, clauses containing a second speaker or a time
    # reference that could move across an antecedent.
    if any(r.search(sent) for r in (RESTRICT, QUALIFIER, LINK)) or re.search(
        r"[；：;:“”「」()（）]|[他她它其該這]|当时|曾|原名|最初|首[次先]|再度|而后|后于|改[为称]|曾经|不|未|据|與其|[這这]一",
        sent,
    ):
        return False
    if not (TITLE.fullmatch(name) or NOMINAL.fullmatch(name)):
        return False
    if not any(
        _relation_in_question(m, q)
        and _bind(s, q) is not None
        and _bind(s, q).text == sent
        for q in qs
    ):
        return False
    # No delayed qualifier or implicit subject may survive behind a new seam.
    tail = s[e.end :]
    units = sentence_spans(tail)
    if "".join(tail[a:b] for a, b in units) != tail or any(
        not _closed(tail[a:b]) for a, b in units
    ):
        return False
    if e.end < len(s):
        # Never orphan an anaphor, a zero subject or a delayed restriction.
        nxt = next((row for row in _heads(s) if row[0] == e.end), None)
        if not nxt or not (NOMINAL.fullmatch(nxt[-1]) or TITLE.fullmatch(nxt[-1])):
            return False
        if nxt[-1] == name or _closed(s[nxt[0] : nxt[1]]) != nxt[-1]:
            return False
    return True


def checks(v, proof, body):
    """Recompute provenance, including denial paths not supplied by a caller."""
    e = proof.edit
    if certify(v, e, body) != proof:
        raise ValueError("witness drift")
    s = v.source
    qs = v.questions
    name = s[e.owner_start : e.owner_end]
    errors = []

    def reject(cond, reason):
        if cond:
            errors.append(reason)

    reject(
        MARKUP.search(s) or BAD_CHARS.search(s) or PROTECTED.search(s) or len(s) < 100,
        "FORMAT_OR_PROTECTED",
    )
    normalized = compact(s)
    reject(
        any(
            r.search(t)
            for t in (s, normalized)
            for r in (DISPUTE, AMBIGUOUS, RETRACTION, UNCERTAIN, INVALID, UNSAFE)
        ),
        "DISPUTE_OR_AMBIGUITY",
    )
    reject(not _unambiguous(name, s), "REPEATED_ENTITY")
    reject(
        not s.endswith("。")
        or any(
            s.count(a) != s.count(b)
            for a, b in (("《", "》"), ("（", "）"), ("“", "”"), ("「", "」"))
        ),
        "OPEN_SCOPE",
    )
    reject(
        proof.cost > proof.budget or proof.paragraphs > 6 or proof.cost <= 0,
        "EDIT_BUDGET",
    )
    reject(sequence_review(s, body), "ORDER")
    # Reuse the visible 96-character lead window of the original ranker.
    # A complete conclusion / literal name already there has no target gap.
    lead_window = re.sub(r"\s", "", s)[:96]
    if e.parent == LEAD:
        reject(re.sub(r"\s", "", s[e.start : e.end]) in lead_window, "ALREADY_EARLY")
        reject(not _self_contained(s, e, qs), "NO_INDEPENDENT_CLAIM")
        reject(
            RESTRICT.search(normalized)
            or QUALIFIER.search(normalized)
            or attribution_risk(s, {"substantive": True, "ranges": [(e.start, e.end)]}),
            "DEPENDENT_SCOPE",
        )
        reject(
            any(
                s[: e.start].count(a) != s[: e.start].count(b)
                for a, b in (("《", "》"), ("（", "）"), ("“", "”"), ("「", "」"))
            ),
            "QUOTED_OR_NESTED",
        )
        canonical = s[e.start : e.end] + "\n\n" + s[: e.start] + s[e.end :]
        # The MOVE proof contract forbids embedded QA. Both the canonical
        # and actual whole-document gates below receive both visible questions.
        op = verify_edit(s, canonical, mode="move", spans=[(e.start, e.end)])
        reject(
            op["state"] == "HARD_BLOCK"
            or not op["restored"]
            or not op["operation_proved"]
            or op["gate"] == "BLOCK"
            or op["wp13"] == "BLOCKED",
            "MOVEMENT_PROOF",
        )
        reject(not _reviewable(v, canonical), "STANDARD_MOVE_VETO")
    else:
        reject(name in lead_window, "ALREADY_EARLY")
        reject(
            not (TITLE.fullmatch(name) or NOMINAL.fullmatch(name)),
            "NAME_BOUNDARY",
        )
        reject(
            len(name) > 20
            or name in (s.partition("。")[0] + "。")
            or compact(body).count(compact(name)) != 2
            or not _name(name)
            or SUBORDINATE.search(name),
            "INDEX_SCOPE",
        )
    reject(not _reviewable(v, body), "WHOLE_VETO")
    return errors


def _bm25(query, body, rivals):
    docs = {"T": body, "C0": rivals[0], "C1": rivals[1]}
    return next(
        (a["score"] for a in rank(query, docs, None)["bm25"] if a["key"] == "T"), 0.0
    )


def compare_visible(v, proof, body, rivals):
    from scripts.bt5_env import pack_ge02_context

    if len(rivals) != 2 or any(
        len(pair) != 2
        or len(set(pair)) != 2
        or v.source in pair
        or body in pair
        or any(not p.strip() for p in pair)
        for pair in rivals
    ):
        raise ValueError("two fixed rival originals per visible question")
    if certify(v, proof.edit, body) != proof:
        raise ValueError("detached features")
    e = proof.edit
    name = v.source[e.owner_start : e.owner_end]
    record = []
    for j, (q, pair) in enumerate(zip(v.questions, rivals, strict=True), 1):
        before, after = (pack_ge02_context(text, q, pair) for text in (v.source, body))
        binding = _bind(v.source, q)

        def parts(ctx):
            return [x for k, x in ctx["parts"].items() if k.startswith("T")]

        def hit(ctx, phrase):
            return int(any(phrase in x for x in parts(ctx)))

        def joint(ctx, binding=binding):
            return hit(ctx, binding.text) if binding else "UNKNOWN"

        prev, post = joint(before), joint(after)

        def anchored(ctx, binding=binding):
            return hit(ctx, binding.anchor) if binding else "UNKNOWN"

        # Query and generation configuration are unchanged. The ordered sequence
        # of passage texts is the only varying field in the serialized prompt.
        changed = int(list(before["parts"].values()) != list(after["parts"].values()))
        core = bool(_align(name, q))
        bm_delta = _bm25(q, body, pair) - _bm25(q, v.source, pair) if core else None
        record.append(
            {
                "question": j,
                "bound": int(binding is not None),
                "pre": prev,
                "post": post,
                "anchor_pre": anchored(before),
                "anchor_post": anchored(after),
                "changed": changed,
                "core": int(core),
                "gain": post - prev if binding else "UNKNOWN",
                "index_bm25_drop": int(bm_delta < -1e-10) if core else "UNKNOWN",
                "pre_tokens": before["used"],
                "post_tokens": after["used"],
            }
        )
    return record


def visible_reasons(parent, record):
    reasons = []
    if any(
        x["bound"] and (x["gain"] < 0 or x["anchor_pre"] > x["anchor_post"])
        for x in record
    ):
        reasons.append("VISIBLE_EVIDENCE_LOSS")
    if parent == INDEX and any(x["index_bm25_drop"] == 1 for x in record):
        reasons.append("INDEX_RETRIEVAL_LOSS")
    return reasons
