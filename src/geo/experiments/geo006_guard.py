"""Post-audit restriction of the frozen sentence split. Never creates eligibility."""

import re
import unicodedata

from geo.experiments.geo006_eligibility import SNAPSHOT, SPLIT, eligibility

RULE = "explicit-independent-seams-v2"
# A deliberately narrow closed grammar. A visible question may include a
# predicate; the predicate and its object cannot disambiguate a repeated name.
CLAUSE = re.compile(
    r"(?P<subject>[\u3400-\u9fffA-Za-z]{3,24}?)"
    r"(?P<relation>位于|坐落于|坐落在|地处|创立于|成立于|始建于|建于|创办于|"
    r"设立于|建成于|诞生于|出生于|隶属于|隶属|属于|开设|设有|是)"
    r"(?P<object>[\u3400-\u9fffA-Za-z0-9]{2,48})。"
)
# No assertion that an arbitrary string before a verb is a named entity.
# Require a recognizable noun boundary; unresolved references remain blocked.
NAMED = re.compile(
    r".+(?:公园|学院|大学|学校|医院|中学|小学|集團|集团|公司|博物馆|研究所|"
    r"研究院|图书馆|车站|铁路|机场|水库|水电站|大桥|大道|大厦|剧院|美术馆|"
    r"体育馆|出版社|电视台|广播电台|银行|协会|委员会|基金会|实验室|国家队)"
)
REFERENCE = re.compile(
    r"^(?:该|这|那|其|本|他|她|它|另|旧|前者|后者|上述|当地|附近|同一|"
    r"原有|目前|当年|当时|现有|为此|前述|此|其他|某|两|所有|各|若|如|当|在|来自)"
)
# Restrictions/corrections may follow a noun or appear before the split.
QUALIFIER = re.compile(
    r"有误|错误|有错|更正|纠正|误传|勘误|原文|前文|后文|前两|上文|下文|"
    r"前述|上述|指代|曾经|已改|撤销|失效|废止|谣言|争议|更改|另见|此前|"
    r"只|仅|限|除|须|需|持证|针对|适用|取决|凭|优先|预约|条件|禁止|不|未|"
    r"无权|否认|撤回|作废|更正|过期|资格|例外|有效|另行|范围|开放对象|"
    r"如遇|如果|假如|若|除非|否则|方可|才能|期间|之后|之前|截至|"
    r"同时|但是|然而|不过|此外|以及|相反|而非|即使|尽管|只要|除外"
)


def compact(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())


def independent_subject(clause):
    if QUALIFIER.search(clause):
        return None
    match = CLAUSE.fullmatch(clause)
    if not match:
        return None
    subject = match["subject"]
    if REFERENCE.match(subject) or not NAMED.fullmatch(subject):
        return None
    return subject


def guarded(context, candidate, *, as_of=SNAPSHOT):
    """Preserve all non-split decisions; prove both sides of each new seam."""
    v1 = eligibility(context, candidate, as_of=as_of)
    if not v1["eligible"] or v1["operation"] != SPLIT:
        return v1

    def deny(reason):
        return {"eligible": False, "operation": SPLIT, "reason": reason, "proof": {}}

    proof = v1["proof"]
    source = context.source
    raw = source.encode()
    start, end = proof["start_byte"], proof["end_byte"]
    before, run, after = (
        raw[:start].decode(),
        raw[start:end].decode(),
        raw[end:].decode(),
    )
    subject = independent_subject(run)
    if not subject or not any(subject in q for q in context.questions):
        return deny("SUBJECT_BOUNDARY_UNPROVEN")
    canonical = compact(source)
    # Include overlapping occurrences, formatting and compatibility variants.
    # The shortest three-character anchor is an additional conservative veto.
    anchor = compact(subject)
    if any(canonical.find(key) != canonical.rfind(key) for key in (anchor, anchor[:3])):
        return deny("REPEATED_SUBJECT")
    left = before.rsplit("\n", 1)[-1]
    right = after.split("\n", 1)[0]
    # Even a delayed qualifier within the split paragraph can depend on the
    # selected evidence. No open prose inference or third-party authorization.
    if QUALIFIER.search(left + run + right):
        return deny("QUALIFICATION_IN_PARAGRAPH")
    neighbors = []
    if left:
        neighbors.append(left[:-1].rsplit("。", 1)[-1] + left[-1])
    if right:
        first, mark, _ = right.partition("。")
        neighbors.append(first + mark)
    if not neighbors or any(not independent_subject(x) for x in neighbors):
        return deny("ADJACENT_SCOPE_UNPROVEN")
    # A delayed correction can invalidate earlier otherwise standalone
    # sentences. Check even across pre-existing line breaks. Reject fragments,
    # repeated owners and all prose outside the bounded affirmative grammar.
    names = set()
    for paragraph in source.split("\n"):
        if not paragraph:
            continue
        if not paragraph.endswith("。"):
            return deny("DOCUMENT_SCOPE_UNPROVEN")
        for segment in paragraph[:-1].split("。"):
            owner = independent_subject(segment + "。")
            if not owner or compact(owner) in names:
                return deny("DOCUMENT_SCOPE_UNPROVEN")
            names.add(compact(owner))
    return v1 | {
        "reason": "SHADOW_INDEPENDENT_SPLIT",
        "proof": proof | {"seam_rule": RULE, "independent_neighbors": len(neighbors)},
    }
