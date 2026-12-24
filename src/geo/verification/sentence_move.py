"""Review-only proof of a single in-place move of an independent conclusion."""

import re
from collections import Counter

from geo.generation.patch_engine import sha

_SENTENCE = re.compile(r"[^。！？\r\n]+[。！？]")
_CROSS_REFERENCE = re.compile(
    r"上述|此前|上文|下文|如下|据此|因此|由此|综上|随后|除此|以上|该|其|这|它|"
    r"依据|据介绍|表示|称|引述|来源|但|然而|否则|与此同时|前述"
)


def prove(original: bytes, candidate: bytes, patch: dict, shadow: dict) -> bool:
    # A missing or changed proposition never qualifies for the narrow structure exception.
    if (
        shadow.get("status") != "REVIEW_REQUIRED"
        or {item["code"] for item in shadow.get("findings", [])}
        != {"STRUCTURE_CHANGE_REQUIRES_REVIEW"}
        or patch["operation_id"] != "ISO_SEMANTIC_0001"
        or patch["action"] != "replace"
        or patch["cited_fact_ids"]
    ):
        return False
    before, after = patch["before"], patch["after"]
    start, end = patch["original_byte_start"], patch["original_byte_end"]
    if (
        original[start:end] != before.encode()
        or original[:start] + after.encode() + original[end:] != candidate
        or sha(candidate) != shadow["candidate_sha256"]
        or _CROSS_REFERENCE.search(before)
    ):
        return False
    source = _SENTENCE.findall(before)
    edited = _SENTENCE.findall(after)
    if (
        len(source) < 2
        or before != "".join(source)
        or after != "".join(edited)
        or Counter(source) != Counter(edited)
        or not edited[0].startswith("结论：")
        or source[0] == edited[0]
    ):
        return False
    conclusion = edited[0]
    if sum(sentence.startswith("结论：") for sentence in source) != 1:
        return False
    return [sentence for sentence in source if sentence != conclusion] == edited[1:]
