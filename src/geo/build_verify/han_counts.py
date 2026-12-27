"""Identify possible compound nouns separately from explicit numeral changes."""

import re

HAN_COUNT = re.compile(
    r"[零〇一二两兩三四五六七八九十百千万萬亿億]+(?:个月|個月|个|個|台|臺|件|辆|輛|座|条|條|名|箱|套|张|張|人次|公斤|千克|小时|小時|分钟|分鐘|天|年|次)"
)
COMPOUNDS = ("零件", "一名词", "一名詞", "一次能源", "二次能源", "一次性")
COUNT_PREFIX = re.compile(
    r"(?:数量|數量|库存|庫存|余量|餘量|计数|計數|总计|總計|合计|合計|共计|共計|总数|總數)[为為是共：:约約\s]*$"
)


def mentions(text):
    """Yield text offsets, literal count, and any competing lexical reading."""
    for match in HAN_COUNT.finditer(text):
        start, end = match.span()
        literal = match.group()
        reading = next(
            (
                word
                for word in COMPOUNDS
                if word.startswith(literal) and text.startswith(word, start)
            ),
            None,
        )
        if reading and COUNT_PREFIX.search(text[max(0, start - 12) : start]):
            reading = None
        yield start, end, literal, reading


# Only compare explicit, unique labels in parallel clauses with the same predicate.
LABEL = re.compile(
    r"(?:^|[，,。；;\n])\s*([\u3400-\u9fffA-Za-z0-9_-]{1,16}?)\s*"
    r"(共有|持有|配有|有|为|為|[:：])\s*$"
)


def bindings(text, spans):
    result = {}
    for start, _, value, ambiguous in spans:
        if ambiguous:
            continue
        match = LABEL.search(text, max(0, start - 32), start)
        if not match:
            continue
        subject, predicate = match.groups()
        key = subject, predicate
        if key in result:
            return {}
        result[key] = value
    return result


def rebound(before, after, source, candidate):
    left = bindings(before, source)
    right = bindings(after, candidate)
    return (
        len(left) >= 2
        and left.keys() == right.keys()
        and len({subject for subject, _ in left}) >= 2
        and sorted(left.values()) == sorted(right.values())
        and left != right
    )


def compare(before, after):
    source, candidate = [list(mentions(text)) for text in (before, after)]
    return {
        "explicit_binding_change": rebound(before, after, source, candidate),
        "count_change": [value for _, _, value, word in source if not word]
        != [value for _, _, value, word in candidate if not word],
        "ambiguous_change": [word for _, _, _, word in source if word]
        != [word for _, _, _, word in candidate if word],
    }
