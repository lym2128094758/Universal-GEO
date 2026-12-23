"""Bounded independent proof for a single approved numeric attachment."""

import re


def exact_authorized_numeric(before, after, patch, quote, independent):
    """Require exact whole-document replacement and localize every unresolved finding."""
    start = patch["original_byte_start"]
    old, new = patch["before"].encode(), patch["after"].encode()
    if (
        before[start : start + len(old)] != old
        or before[:start] + new + before[start + len(old) :] != after
    ):
        return False
    if not quote or not patch["before"].endswith("。"):
        return False
    bare = patch["before"][:-1]
    if patch["operation_id"] == "OP_06A":
        suffix = quote.removeprefix(bare)
        if (
            patch["after"] != quote
            or not re.search(r"[0-9]$", bare)
            or suffix
            not in {
                u + "。"
                for u in (
                    "毫米",
                    "厘米",
                    "米",
                    "克",
                    "千克",
                    "公斤",
                    "秒",
                    "分钟",
                    "小时",
                    "天",
                    "兆帕",
                    "摄氏度",
                    "℃",
                )
            }
        ):
            return False
    elif patch["operation_id"] == "OP_06B":
        parts = re.fullmatch(
            r"(.+)（((?:测试工况为|试验条件为|实验条件为|统计样本为)[^（）\r\n]+)）。",
            patch["after"],
        )
        if (
            not parts
            or parts[1] != bare
            or quote not in {f"{bare}，{parts[2]}。", f"{bare}；{parts[2]}。"}
        ):
            return False
    else:
        return False
    for item in independent["findings"]:
        if item["code"] == "ORIGINAL_CLAIM_OMITTED":
            if not item["source_spans"] or any(
                source != "RETAINED_DOCUMENT"
                or not start <= lo < hi <= start + len(old)
                for source, lo, hi in item["source_spans"]
            ):
                return False
        elif item["code"] == "UNSUPPORTED_CLAIM":
            span = item["candidate_span"]
            if not span or not start <= span[0] < span[1] <= start + len(new):
                return False
        else:
            return False
    return bool(independent["findings"])
