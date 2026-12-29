"""Source-preserving edit proposals and clause checks for supervised review only."""

import re
import unicodedata
from collections import Counter

from .bt5_gateway import fingerprint
from .core002_patch import patch, replay

# A protected expression is not interchangeable with another expression in
# the same category. Keep the local clause as well, so swapping owners fails.
PROTECTED = {
    "ELIGIBILITY_DRIFT": (
        "报名或资格条件变化",
        r"(?:参加过?|参与过?|通过了?|完成了?|报名|未通过|合格|達標|达标|无需|无须|無須|须经|须先|未获|已获|许可|允許|无权|免于|須|必须|僅限|仅限|限于|只限|不适用|不適用|除外|另付|不含|不包括|不得|不允许|禁止|免费|免費|不保证|暂停|取消|失效|撤销)",
    ),
    "VALUE_DRIFT": (
        "数值、次数或适用时间变化",
        r"(?:[0-9]+(?:\.[0-9]+)?(?:年|月|日|元|次|%|人|岁|天|份|个|小时|分钟|公里|米|公斤|克)|[零一二三四五六七八九十百千万两]+(?:次|元|年|天|小时|个月)|截至|起至|有效期|仅在|每期|至多|至少|最多|最低|最高)",
    ),
}
MARKUP = re.compile(r"[<>|#\x60\[\]{}\x00-\x08\r]|(?:^|\n)\s*(?:[-+*>]|\d+[.、])")
DEPEND = re.compile(
    r"^(?:其|此|该|这|那|他|她|它|两者|上述|前者|后者|但|然而|不过|而|另|并|随后|因此|其中|同年|当年|当时|此外|也|又|再|若|仅|除|據|据|相比|由此|例如|直到|至于|為此|故|从此|於是|至今|后来|之后|当|该|該|這|後|還|亦|同時|在此|故此|对此|二者|该项|前述)|另付|附注|作废|更正|例外|除外|不适用|不適用|勘误|不再|失效|先后|依次|撤回|撤销|否认|未经|传言|谣言|如下|如上|前文|下文|同上"
)
QUOTES = re.compile(r'[“”‘’「」『』"（）()《》]')


def _locks(text, pattern):
    s = unicodedata.normalize("NFKC", text)
    s = re.sub(r"[\s\u200b-\u200f\ufeff]+", "", s)
    return Counter(
        part for part in re.split(r"[。!？?;！]", s) if re.search(pattern, part)
    )


def warnings(source, candidate):
    if source == candidate:
        return []
    out = []
    for code, (message, pat) in PROTECTED.items():
        left, right = _locks(source, pat), _locks(candidate, pat)
        if left != right:
            out.append(
                {
                    "code": code,
                    "message": message,
                    "before": next(iter(left - right), "")[:180],
                    "after": next(iter(right - left), "")[:180],
                }
            )
    return out


def _terms(t):
    s = re.sub(r"\W+", "", t.casefold())
    return {s[i : i + 2] for i in range(len(s) - 1)} - {
        "什么",
        "如何",
        "可以",
        "哪些",
        "多少",
        "怎么",
        "为何",
        "是否",
        "一个",
        "哪个",
        "的是",
        "为什么",
        "时候",
        "哪里",
    }


def _units(source):
    """Partition without stripping or normalizing any source character."""
    return [
        (m.start(), m.end(), m[0])
        for m in re.finditer(r"[^。！？\n]+[。！？]+|[^。！？\n]+|[。！？]+", source)
    ]


def _ready(s):
    return bool(
        s
        and s[-1] in "。！？"
        and not DEPEND.search(s.strip())
        and not QUOTES.search(s)
    )


def _offer(source, qs, method, span, text, points):
    a, b = span
    kind = "MOVE_EXACT_SPAN" if method == "MOVE" else "SPLIT_PARAGRAPH"
    try:
        op = patch(source, 0, len(source), text, kind, "review001 " + method)
        if replay(source, op) != text or replay(text, op, undo=True) != source:
            raise ValueError("replay")
    except ValueError:
        return None
    return {
        "method": method,
        "text": text,
        "range": [a, b],
        "quote": source[a:b],
        "positions": points,
        "operation": op,
        "binding": fingerprint([source, qs, method, a, b, text]),
        "publish": False,
        "approved": False,
    }


def alternatives(source, questions):
    """Propose sentence-boundary partitions and a whole evidence run, never inferred prose."""
    qs = list(questions)
    if (
        not source.strip()
        or len(source) > 12000
        or not 1 <= len(qs) <= 12
        or MARKUP.search(source)
    ):
        return {}
    rows = _units(source)
    if len(rows) < 2 or len(rows) > 300:
        return {}
    qsets = [_terms(q) for q in qs]
    ranked = []
    for i, (a, b, t) in enumerate(rows):
        terms = _terms(t)
        scores = [len(terms & q) for q in qsets]
        if max(scores, default=0) >= 2 and _ready(t):
            ranked.append(
                (
                    sum(1 for z in scores if z >= 2),
                    sum(min(z, 8) for z in scores),
                    -i,
                    i,
                    scores,
                )
            )
    out = {}

    def insert(name, i, j, scores):
        a, b = rows[i][0], rows[j][1]
        before = source[:a]
        after = source[b:]
        if (before and not before.endswith(("\n", "。", "！", "？"))) or (
            after and not after.startswith("\n") and not _ready(rows[j + 1][2])
        ):
            return
        left = "\n\n" if before and not before.endswith("\n") else ""
        right = "\n\n" if after and not after.startswith("\n") else ""
        if not (left or right):
            return
        text = before + left + source[a:b] + right + after
        x = _offer(source, qs, name, (a, b), text, scores)
        if x:
            out[name] = x

    seams = [
        (abs(len(source) / 2 - r[1]), i)
        for i, r in enumerate(rows[:-1])
        if r[2].endswith(("。", "！", "？")) and source[r[1]] != "\n"
    ]
    if seams:
        idx = min(seams)[1]
        b = rows[idx][1]
        x = _offer(source, qs, "MID", (0, b), source[:b] + "\n\n" + source[b:], [])
        if x:
            out["MID"] = x
    for _, _, _, i, scores in sorted(ranked, reverse=True):
        j = i
        # Keep attached qualifications and anaphora beside the original claim.
        while (
            j + 1 < len(rows)
            and not _ready(rows[j + 1][2])
            and "\n" not in source[rows[j][1] : rows[j + 1][0]]
        ):
            j += 1
        if j - i > 3 or rows[j][1] - rows[i][0] > 440:
            continue
        if "FOCUS" not in out:
            insert("FOCUS", i, j, scores)
        if "MOVE" in out or not i or i != j or any(not _ready(r[2]) for r in rows):
            continue
        a, b, t = rows[i]
        if (
            "\n" in source[:b]
            or (source[b:].startswith("\n") and source[b:].strip())
            or len(t) > 240
        ):
            continue
        if any(re.search(p, source) for _, p in PROTECTED.values()):
            continue
        # Require a literal topic shared by the question and the sentence start.
        if not any(t[:2] in q and len(_terms(t) & _terms(q)) >= 2 for q in qs):
            continue
        if source.count(t) != 1:
            continue
        candidate = t + "\n\n" + source[:a] + source[b:]
        if candidate == source:
            continue
        x = _offer(source, qs, "MOVE", (a, b), candidate, scores)
        if x:
            out["MOVE"] = x
    return out


def verify(source, questions, offer):
    if not isinstance(offer, dict) or not isinstance(offer.get("method"), str):
        return False
    expected = alternatives(source, questions).get(offer["method"])
    return bool(expected and expected == offer)


def recommend(options):
    return next(
        (
            k
            for k in ("MOVE", "FOCUS")
            if k in options and options[k]["state"] == "REVIEW_REQUIRED"
        ),
        "ORIGINAL",
    )
