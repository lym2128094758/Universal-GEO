"""Conservative veto for unresolved surrounding scope, including legacy proposals."""

import re

from geo.studio.bt3_registry import INVALID

RETRACTION = re.compile(
    r"证伪|證偽|错误命题|错误名称|错误示范|错误示例|錯誤|不属实|不屬實|不正确|误传|误报|误植|推翻|已否认|辟谣|闢謠|撤回|作废|作廢|"
    r"历史旧址|旧址|舊址|迁往|迁回|迁至|遷至|搬迁|迁出|改址|停用|已改版|过期|已失效|废止|已下架|已调整"
)
UNCERTAIN = re.compile(
    r"个人推测|推测|猜测|猜想|疑似|据信|据传|據傳|传闻|傳聞|流传|听说|未经证实|未获证实|尚待|有待查证|待核实|待考|有争议|"
    r"尚无定论|假设|假說|假说|虚构|举例|示例中|仅供|僅供|仅限于本|仅在.*期间|施工期|回顾|另加|另计|附加费|不再适用|以.*为准|"
    r"上句|前句|上文所述|上述说法|该说法|此说法|前述说法|下列说法|据称|據稱|未经核实|受访者认为|仅代表"
)


# Scope-sensitive follow-up in the immediate context. Conservative review only.
_SCOPE = re.compile(
    r"捏造|失实|失實|澄清|相反|小说情节|小說情節|虚拟情境|虛擬情境|错误选项|錯誤選項|"
    r"否认|否認|与事实不符|與事實不符|假消息|废弃|廢棄|撤销|撤銷|"
    r"尚未.{0,6}(?:证实|證實|确认|確認|核实|核實)|"
    r"(?:上述|以上|前述|这段|這段|这句|這句|这项|這項|该|該|此|其).{0,18}"
    r"(?:只适用|只適用|仅适用|僅適用|不符|考题|考題|真假|有误|有誤|为假|為假|为错|為錯|不可信|不成立)"
)


# A later correction can refer to an earlier section across a paragraph boundary.
_DOCUMENT_NOTE = re.compile(r"勘误|勘誤|更正声明|更正聲明|撤稿|修正声明|修正聲明")
_DISCOURSE = re.compile(
    r"(?:不|未|无|無|非|并非|並非)(?:成立|存在|属实|屬實|符合|适用|適用|生效|确定|確定|可靠|有效|正确|正確|结论|結論)"
    r"|^(?:但|然而|不过|不過|可是|惟|唯|仅|僅|除非|倘若|尽管|儘管|反之|事实上|事實上)"
    r"|(?:附注|附註|注释|註釋|按语|按語|补注|補註|编者按|編者按|声明|聲明|免责声明|说明|說明)[：:]"
    r"|^(?:这|這|此|其|该|該|上述|以上|前述|上文|上段|前文|前段|原文|前一)"
    r"|(?:无法|無法|不能|难以|難以|未能|尚未).{0,8}(?:确定|確認|确认|證實|证实|核实|核實|判定|认定|認定)"
)


def attribution_risk(source, row):
    if not row.get("substantive"):
        return False
    if _DOCUMENT_NOTE.search(source):
        return True
    for a, b in row.get("ranges") or ():
        if _SCOPE.search(source[a:b]):
            return True
        following = re.split(r"[。！？!?]", source[b:].lstrip(), maxsplit=2)[:2]
        if any(
            _SCOPE.search(x) or _DISCOURSE.search(x.strip()) for x in following
        ) or re.match(
            r"^(?:前述|上述|以上|上段|上文|这句话|這句話|此言|此项描述|此項描述|此一說法|这一陈述|這一陳述)",
            following[0].strip(),
        ):
            return True
    return False


def veto(source, rows):
    danger = RETRACTION.search(source)
    global_veto = danger or UNCERTAIN.search(source) or INVALID.search(source)
    state, reason = (
        ("HARD_BLOCK", "RETRACTED_OR_SUPERSEDED")
        if danger
        else ("REVIEW_REQUIRED", "SCOPE_OR_ATTRIBUTION")
    )
    for row in rows:
        if row["id"] == "noop" or not row["eligible"]:
            continue
        if not global_veto and not attribution_risk(source, row):
            continue
        qual = row["qualification"]
        level = 1 if danger else 2
        failures = qual["failures"].copy()
        for step in range(level + 1, 4):
            failures[f"L{step}"] = [*failures[f"L{step}"], reason]
        row["qualification"] = qual | {
            "level": level,
            "failures": failures,
            "actions": qual["actions"][: level + 1],
            "roles": qual["roles"][: level + 1],
            "state": "RESEARCH_ELIGIBLE" if danger else "REVIEW_ELIGIBLE",
            "recommend": False,
            "draft": False,
            "experiment": "isolated_negative",
        }
        flags = list(dict.fromkeys([*row["proof"]["reasons"], reason]))
        row.update(
            eligible=False,
            risk=state,
            proof=row["proof"]
            | {"state": state, "proof_status": state, "reasons": flags},
        )
        row["candidate"].update(
            qualification_level=level, proof_status=state, risk_flags=tuple(flags)
        )
