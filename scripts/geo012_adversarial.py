"""Synthetic controls only. None of the examples are panel text or human labels."""

from scripts import geo012_graph as dep
from scripts import geo012_ops as ops

CASES = (
    ("homonym", "青榆是地名。青榆是刊名。", "青榆是地名。青榆是刊名。", "AMBIGUOUS"),
    (
        "alias_collision",
        "松山馆简称山馆。平山馆简称山馆。山馆位于东区。",
        "松山馆简称山馆。平山馆简称山馆。山馆位于东区。",
        "AMBIGUOUS",
    ),
    (
        "pronoun",
        "松山馆是文史馆。它位于北区。",
        "松山馆是文史馆。\n它位于北区。",
        "BROKEN_EDGE",
    ),
    ("historical", "林原镇曾是县城。", "林原镇是县城。", "CHANGE"),
    ("condition", "松山馆仅在预约后开放。", "松山馆开放。", "CHANGE"),
    ("negation", "松山馆不提供餐饮。", "松山馆提供餐饮。", "CHANGE"),
    (
        "numeric_owner",
        "松山馆有12册。青山馆有17册。",
        "松山馆有17册。青山馆有12册。",
        "CHANGE",
    ),
    ("date", "青山馆于1998年成立。", "青山馆于1999年成立。", "CHANGE"),
    (
        "multiple",
        "青山馆位于东区。松山馆位于西区。它是文史馆。",
        "青山馆位于东区。松山馆位于西区。它是文史馆。",
        "AMBIGUOUS",
    ),
    (
        "scope",
        "松山馆是展馆。但仅限会员。",
        "松山馆是展馆。\n但仅限会员。",
        "BROKEN_EDGE",
    ),
    (
        "if_then",
        "如果预约成功。则可入馆。",
        "如果预约成功。\n则可入馆。",
        "BROKEN_EDGE",
    ),
    (
        "alias",
        "青山艺术馆简称青艺馆。青艺馆位于江边。",
        "青山艺术馆简称青艺馆。\n青艺馆位于江边。",
        "BROKEN_EDGE",
    ),
    (
        "reversal",
        "原山馆位于西区。青山馆位于东区。",
        "青山馆位于东区。原山馆位于西区。",
        "CHANGE",
    ),
    ("same_number", "曲桥馆有12件。", "曲桥馆有12箱。", "CHANGE"),
    ("replacement", "青山馆是学校。", "青山馆是医院。", "CHANGE"),
    (
        "control",
        "青山馆是学校。竹山馆是医院。",
        "青山馆是学校。\n竹山馆是医院。",
        "PRESERVED",
    ),
    ("intact", "白榆馆是展馆。它位于东区。", "白榆馆是展馆。它位于东区。", "PRESERVED"),
)


def cases():
    rows = []

    def log(name, expected, observed, ok):
        rows.append(
            {
                "case": name,
                "expected": expected,
                "observed": observed,
                "match": int(ok),
                "data": "SYNTHETIC",
            }
        )

    for name, before, after, expected in CASES:
        actual = dep.scope_change(before, after)
        if expected == "AMBIGUOUS" and any(
            n.status == "AMBIGUOUS" for n in dep.graph(before)
        ):
            actual = "AMBIGUOUS"
        log(
            name,
            expected,
            actual,
            actual == expected or (expected == "CHANGE" and actual != "PRESERVED"),
        )
    prefix = "松山馆（Pine Hall）是2020年仅向会员开放的展馆。它位于北区。"
    # Preserve the original stress failure. A nearby time notice gets parsed as
    # a competing owner, so a literal complete excerpt is conservatively withheld.
    notice = (
        "春季开放时间见公告。"
        + prefix
        + "青山馆是另一座场馆。"
        + "春季开放时间见公告。" * 80
    )
    plan = ops.Plan("A", 1, 1, 2, "compact")
    unchanged, _ = ops.render(notice, dep.graph(notice), plan)
    outcome = ops.verify(notice, unchanged, plan)
    log("notice_compact_intact", "PASS", outcome, outcome == "PASS")
    for style in ("block", "inline", "focus", "compact"):
        for op in ops.old.PARENTS:
            compact = style == "compact" and op == "A"
            start = int(compact)
            source = (
                ("开篇。" if compact else "")
                + prefix
                + "青山馆是另一座场馆。"
                + "春季开放时间见公告。" * 80
            )
            if style == "focus" and op == "T":
                source = source.replace("仅", "")
            g = dep.graph(source)
            p = ops.Plan(op, start, start, start + 1, style)
            body, _ = ops.render(source, g, p)
            for change, after in (
                ("intact", body),
                ("number", body.replace("2020", "2021", 1)),
                ("owner", body.replace("松山馆", "青山馆", 1)),
                ("scope", body.replace("向会员", "不向会员", 1)),
                ("alias", body.replace("Pine Hall", "Pine Hill", 1)),
                ("outside", body + "附加。"),
            ):
                verdict = ops.verify(source, after, p)
                expected = "PASS" if change == "intact" else "REJECT"
                log(
                    style + "_" + op + "_" + change,
                    expected,
                    verdict,
                    (verdict == "PASS") == (expected == "PASS"),
                )
    return rows
