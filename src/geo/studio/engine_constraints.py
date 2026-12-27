"""Post-trial Studio-only guards. Historical research code remains replayable."""

import re
from difflib import SequenceMatcher

from geo.studio.core002_patch import guard_model


def boundaries(text):
    """Conserve complete restrictive clauses, including colloquial cutoff events."""
    return [
        part.strip()
        for part in re.split(r"[，。；！？\n]", text)
        if re.search(
            r"出发后|出發後|开始前|结束后|成功后|之前|之后|[日时点周月年]前|[日时点周月年]后|周末|工作日|检修|闭园|关闭|临时|暂停|以.+为准|例外|限于|禁止|未|不|仅|必须|只[向能有]|当.+时|遇到|截至|有效期|过期|撤销|更正|[0-9]+(?:℃|小时|千瓦|分钟|公里|日|月|年)",
            part,
        )
    ]


def validated_edit(text, unit, raw):
    p = guard_model(text, unit, raw)
    before, after = p["before"], p["after"]
    if before.endswith("。") and not after.endswith("。"):
        raise ValueError("句末标点缺失，无法安全拼接")
    if boundaries(before) != boundaries(after):
        raise ValueError("限定分句已改变，请逐字保留生效时间、关闭条件、例外和工况")
    parts = lambda v: [z.strip() for z in re.split("[，。；！？]", v) if z.strip()]
    dest = parts(after)
    for clause in sorted(parts(before), key=len, reverse=True):
        if not dest:
            raise ValueError("原句有独立分句缺失")
        best = max(dest, key=lambda z, c=clause: SequenceMatcher(None, c, z).ratio())
        if SequenceMatcher(None, clause, best).ratio() < 0.48:
            raise ValueError("原句分句缺少对应依据")
        dest.remove(best)
    if dest:
        raise ValueError("不得新增未绑定的分句")
    return p
