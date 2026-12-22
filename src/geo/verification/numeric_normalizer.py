"""Conservative, unit-aware equivalents for explicit Chinese facts."""

import re
from datetime import date
from decimal import Decimal, localcontext

DATE = re.compile(
    r"(?<!\d)(\d{4})(?:年(\d{1,2})月(\d{1,2})日|[-/](\d{1,2})[-/](\d{1,2}))(?!\d)"
)
MEASURE = re.compile(
    r"(?<![\dA-Za-z.])(?P<value>零下[0-9]+(?:\.[0-9]+)?|[+\-−]?(?:[0-9]{1,3}(?:[,，][0-9]{3})+|[0-9]+)"
    r"(?:\.[0-9]+)?|[零〇一二两三四五六七八九十]+)\s*"
    r"(?P<unit>摄氏度|个百分点|千克|公斤|万元|千瓦|课时|小时|分钟|kW|kg|℃|%|％|克|瓦|W|元|年|月|日)"
)
DIGITS = dict(
    zip("零〇一二两三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9), strict=True)
)
UNITS = {
    "千克": ("克", 1000),
    "公斤": ("克", 1000),
    "kg": ("克", 1000),
    "kW": ("W", 1000),
    "千瓦": ("W", 1000),
    "瓦": ("W", 1),
    "摄氏度": ("℃", 1),
    "％": ("%", 1),
    "万元": ("元", 10000),
}
WIDTH = str.maketrans("０１２３４５６７８９．−﹣", "0123456789.--")


def _chinese(raw: str) -> int | None:
    if len(raw) == 1:
        return 10 if raw == "十" else DIGITS.get(raw)
    if raw.count("十") == 1:
        left, right = raw.split("十")
        if len(left) < 2 and len(right) < 2:
            return DIGITS.get(left, 1) * 10 + DIGITS.get(right, 0)
    return None


def _date(match: re.Match) -> str:
    y, m1, d1, m2, d2 = match.groups()
    try:
        day = date(int(y), int(m1 or m2), int(d1 or d2))
    except ValueError:
        return match[0]
    return day.isoformat()


def _measure(match: re.Match) -> str:
    raw, unit = match["value"], match["unit"]
    # Numeric equivalence never translates billing periods or percentage points.
    canonical, factor = UNITS.get(unit, (unit, 1))
    if re.search(r"\d", raw):
        sign = raw.startswith("零下")
        if sign and canonical != "℃":
            return match[0]
        raw = raw.removeprefix("零下").replace(",", "").replace("，", "")
        number = Decimal(raw)
        if sign:
            number = number.copy_negate()
    elif (literal := _chinese(raw)) is not None:
        number = Decimal(literal)
    else:
        return match[0]
    with localcontext() as context:
        context.prec = max(28, len(number.as_tuple().digits) + 5)
        return f"{format((number * factor).normalize(), 'f')}{canonical}"


def normalize(text: str) -> str:
    text = text.translate(WIDTH)
    text = DATE.sub(_date, text)
    text = MEASURE.sub(_measure, text)
    text = re.sub(r"(?<![\w])保修期为([0-9]+年)", r"保修期\1", text)
    text = re.sub(r"(?<![\w])([0-9]+年)保修", r"保修期\1", text)
    # Canonicalize standalone purchase-price labels, not fees, refunds or discounts.
    text = re.sub(r"(?<![\u3400-\u9fff])(?:售价|价格)为(?=[+\-\d])", "价格为", text)
    return text
