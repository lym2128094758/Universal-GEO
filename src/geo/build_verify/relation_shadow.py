"""Local alerts only. Never infer safety from the absence of a pattern."""

import re

SLOT = r"([^。！？；，,\n]{2,60})"
ORDER = re.compile(r"先" + SLOT + r"[，,]再" + SLOT + r"[。]?")
CAUSE = re.compile(SLOT + r"(导致|引起|造成)" + SLOT + r"[。]?")
REFERENCE = re.compile(SLOT + r"[，,]" + SLOT + r"。((?:前者|后者).+)")
MODAL = re.compile(r"(建议|推荐|可考虑|可以)([^，。！？\n]{2,60})。?")
PROMISE = re.compile(r"(保证|承诺|必定|一定会)([^，。！？\n]{2,60})。?")


def alert(before, after):
    if before == after:
        return []
    flags = []
    for rule, i, j, key in (
        (ORDER, 1, 2, "ORDER_REVERSED"),
        (CAUSE, 1, 3, "CAUSE_REVERSED"),
        (REFERENCE, 1, 2, "REFERENT_SWAPPED"),
    ):
        x = rule.fullmatch(before)
        y = rule.fullmatch(after)
        if not x or not y or x[i] == x[j]:
            continue
        changed = list(x.groups())
        changed[i - 1], changed[j - 1] = changed[j - 1], changed[i - 1]
        if tuple(changed) == y.groups():
            flags.append(key)
    source = MODAL.fullmatch(before)
    target = PROMISE.fullmatch(after)
    if source and target and source[2] == target[2]:
        flags.append("ADVICE_TO_PROMISE")
    return flags
