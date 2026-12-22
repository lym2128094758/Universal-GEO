"""Deterministic quality diagnostics. Exact matches never authorize semantic deletion."""

import re
from collections import Counter
from itertools import pairwise

SENTENCE = re.compile(r"[^。！？!?\r\n]+[。！？!?]?")
LEAD = re.compile(r"^(?:原文结论摘录|原文摘录|原文适用边界|结论|摘要|要点)[：:]\s*")


def sentences(text: str) -> list[str]:
    return [match[0].strip() for match in SENTENCE.finditer(text) if match[0].strip()]


def _without_leads(sentence: str) -> str:
    return LEAD.sub("", LEAD.sub("", sentence, count=1), count=1)


def diagnose(before: str, after: str) -> dict:
    left = sentences(before)
    right = sentences(after)
    left_normal = [_without_leads(item) for item in left]
    right_normal = [_without_leads(item) for item in right]
    a, b = Counter(left_normal), Counter(right_normal)
    leads = Counter(match[0].strip() for match in filter(None, map(LEAD.match, right)))
    return {
        "original_repeated": {s: n for s, n in a.items() if n > 1},
        "candidate_exact_repeated": {s: n for s, n in Counter(right).items() if n > 1},
        "candidate_paragraph_repeated": [
            {
                s: n
                for s, n in Counter(_without_leads(v) for v in sentences(p)).items()
                if n > 1
            }
            for p in re.split(r"\r?\n[ \t]*\r?\n", after)
        ],
        "new_repeated": {s: n - max(a[s], 1) for s, n in b.items() if n > max(a[s], 1)},
        "candidate_adjacent_repeated": [s for s, t in pairwise(right_normal) if s == t],
        "repeated_template_leads": {s: n for s, n in leads.items() if n > 1},
        "added_sentences": sum((b - a).values()),
        "removed_sentences": sum((a - b).values()),
        "length_delta": len(after) - len(before),
        "sentence_evidence": [
            {
                "candidate_sentence_index": j,
                "source_sentence_indexes": [
                    i for i, source in enumerate(left_normal) if source == sentence
                ],
            }
            for j, sentence in enumerate(right_normal)
        ],
    }
