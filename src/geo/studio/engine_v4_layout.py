"""Location metrics use Studio retrieval tokens, not inference billing tokens."""

import itertools
import re

from geo.application.hybrid_retrieval import tokenize
from geo.build_lab.mvp_engine import profile, retrieve
from geo.studio.engine_v3_lab import slices


def qed(text, query, fact, snap=None):
    if not fact or fact not in text:
        raise ValueError("missing evidence")
    i = text.index(fact)
    parts = slices(text)
    if snap is None:
        snap = retrieve(profile("GE-02"), query, parts)

    def dist(a, b):
        return len(tokenize(text[min(a, b) : max(a, b)]))

    def closest(rx1, rx2):
        left = [m.span() for m in re.finditer(rx1, fact)]
        right = [m.span() for m in re.finditer(rx2, fact)]
        return min(
            (
                len(tokenize(fact[min(a[1], b[1]) : max(a[0], b[0])]))
                for a in left
                for b in right
            ),
            default=None,
        )

    exact = [m.span() for m in re.finditer(re.escape(query), text)] if query else []
    positions = [(a, b) for a, b in exact if b <= i or a >= i + len(fact)]
    qa = min(
        (dist(b, i) if b <= i else dist(i + len(fact), a) for a, b in positions),
        default=None,
    )
    word = set(itertools.pairwise(query))
    match = min(
        (
            dist(j, i) if j < i else dist(j, i + len(fact)) if j >= i + len(fact) else 0
            for j, g in enumerate(itertools.pairwise(text))
            if g in word
        ),
        default=None,
    )
    vals = [
        (int(j), s)
        for j, s in snap["parts"].items()
        if snap["roles"][j].startswith("T")
    ]
    hits = [j for j, s in vals if fact in s]
    index = [j for j, s in enumerate(parts.values()) if fact in s]
    qidx = [j for j, s in enumerate(parts.values()) if query and query in s]
    lengths = [len(tokenize(s)) for _, s in vals if fact in s]
    return {
        "hit": int(bool(hits)),
        "rank": min(hits, default=None),
        "qa_distance": qa,
        "related_distance": match,
        "relative": i / len(text),
        "block_gap": min((abs(a - b) for a in index for b in qidx), default=None),
        "subject_value": closest(
            r"^[^，。；：]{1,8}?(?=是|在|为|有|支持|提供|的)", r"\d+"
        ),
        "value_condition": closest(r"\d+", r"若|仅|除非|当|条件|模式|工况|適用|在"),
        "span": len(tokenize(fact)),
        "top3": int(any(j <= 3 for j in hits)),
        "occupancy": sum(lengths) / max(1, snap["used"]),
        "stable": sum(
            any(fact in s for s in group)
            for group in [
                list(parts.values()),
                re.split(r"(?<=[。！？])", text),
                [text[j : j + 256] for j in range(0, len(text), 256)],
            ]
        )
        / 3,
    }
