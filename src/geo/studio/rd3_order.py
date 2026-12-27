"""Order-sensitive review supplement. It cannot clear a blocked or uncertain edit."""

import re
from collections import Counter

ORDER = re.compile(
    r"按(?:照)?(?:所列|以下|上述|既定|规定|列出|下列|书写|先后)?(?:的)?(?:顺序|次序)|依次|顺次|先后执行|順序|依序|先后办理|不得颠倒"
)


def sequence_review(before, after):
    if not ORDER.search(before + after) or before == after:
        return None

    def clauses(t):
        return [s.strip() for s in re.split(r"[。！？；\n]", t) if s.strip()]

    a, b = clauses(before), clauses(after)
    if a == b:
        return None
    if Counter(a) != Counter(b):
        return "ORDER_CONTEXT_CHANGED"
    return "ORDER_REPLAY_REQUIRED"


def supplement(original, edit):
    flag = sequence_review(original, edit["text"])
    status = edit["verdict"]
    return {
        "status": "REVIEW_REQUIRED" if flag and status == "PASS" else status,
        "order": flag,
        "semantic_correct": None,
        "authorized_for_save": False,
    }
