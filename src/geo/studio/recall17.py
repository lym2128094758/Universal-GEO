"""Conservative Studio bindings for percentage, entity and terminology edits.

Typed quotes carry the relation, not just two words that happen to co-occur.
No completion claims, baseline fields or entity bindings come from the article.
"""

import re

FOLLOW = ("09C", "09D", "15A", "15B", "15C", "15E")
_LABEL = re.compile(r"[一-鿿]{2,24}")
_PERCENT = re.compile(r"由([0-9]{1,3})%变为([0-9]{1,3})%，相差([0-9]{1,3})个百分点")
_CHANGE = re.compile(
    r"(增加|提高|上升|增长|上涨|提升|减少|降低|下降|下跌|下滑)([0-9]{1,3})%[。]?"
)
_RESERVED = re.compile(r"核心属性|口语词|领域缩写|非商标异名|的上位概念为|的下位概念为")


def reserved(fact):
    """Prevent a scoped attribute/gloss from falling through to a generic alias."""
    return bool(_RESERVED.search(fact.get("quote", "")))


def percentage(fact, target):
    subject, value = fact["subject"], fact["value"]
    match = _PERCENT.fullmatch(value)
    if not (
        match
        and _LABEL.fullmatch(subject)
        and subject.endswith(("率", "占比", "比例", "份额"))
        and fact["quote"] in (subject + value, subject + value + "。")
        and target.startswith(subject)
    ):
        return None
    delta = _CHANGE.fullmatch(target[len(subject) :])
    base, post, points = map(int, match.groups())
    if not (
        delta
        and points == abs(post - base) > 0
        and max(base, post) <= 100
        and delta[2] == str(points)
        and (post > base)
        == (delta[1] in ("增加", "提高", "上升", "增长", "上涨", "提升"))
    ):
        return None
    return dict(fact, baseline=base, post=post)


def bound_headings(state, facts):
    """Bind verified OP_09A replacements by their shifted, protected edit index."""
    if "OP_09A" not in state["done"]:
        return {}
    by_id = {f["fact_id"]: f for f in facts if f["kind"] == "entity"}
    result = {}
    for index, fact_id in state.get("bindings", {}).items():
        f = by_id.get(fact_id)
        if not f or f.get("fragment"):
            continue
        start, end = state["edited"][index]
        name = f["value"]
        alias = f["subject"]
        if (
            _LABEL.fullmatch(alias)
            and _LABEL.fullmatch(name)
            and f["quote"] == f"{alias}的标准全称为{name}。"
            and state["text"][start:end] in ("# " + name, "## " + name)
        ):
            result[start] = (name, fact_id)
    return result


def attribute_title(code, target, owner):
    prefix = "## " if code == "09C" else ""
    return target in (prefix + owner, prefix + owner + "服务", prefix + owner + "指南")


def equivalent_term_sources(facts, target, owner):
    """Accept independent, identical proofs of the same scoped term relation."""
    if len(facts) <= 1:
        return facts
    if any(fact.get("fragment") for fact in facts):
        return []
    candidates = [fact for fact in facts if scoped("15E", fact, target, owner, "", "")]
    if (
        len(candidates) != len(facts)
        or len({(f["subject"], f["value"], f["quote"]) for f in candidates}) != 1
    ):
        return []
    if len({f["source_id"] for f in candidates}) != len(candidates):
        return []
    return sorted(candidates, key=lambda f: (f["tier"], f["source_id"], f["fact_id"]))


def scoped(code, fact, target, owner, preceding, following):
    """Match narrow relation types only within a verified heading's own section."""
    subject, value, quote = fact["subject"], fact["value"], fact["quote"]
    if not _LABEL.fullmatch(value) or target.count(subject) != 1:
        return False
    if code in ("09C", "09D"):
        if subject != owner or quote != f"{owner}的核心属性为{value}。":
            return False
        title = target.removeprefix("## ") if code == "09C" else target
        return attribute_title(code, target, owner) and (
            f"{title} · {value}" in following.splitlines()
            if code == "09C"
            else any(
                re.fullmatch(
                    rf"{owner}的{value}(?:见|详见|公布在)[一-鿿]{{2,16}}。", line
                )
                for line in following.splitlines()
            )
        )
    if not (
        re.fullmatch(r"[一-鿿A-Za-z，。 ]+", target)
        and target.startswith(owner)
        and subject not in owner
        and value not in target
    ):
        return False
    if code == "15B":
        domain = re.fullmatch(
            rf"{owner}：([一-鿿]{{2,12}})领域缩写{re.escape(subject)}的全称为{value}。",
            quote,
        )
        return bool(
            re.fullmatch("[A-Z]{2,10}", subject)
            and domain
            and target
            in (
                f"{owner}{domain[1]}使用{subject}。",
                f"{owner}的{domain[1]}使用{subject}。",
            )
        )
    if not _LABEL.fullmatch(subject):
        return False
    if code == "15A":
        return quote == f"{owner}：口语词{subject}的标准术语为{value}。" and target in (
            f"{owner}提供{subject}。",
            f"{owner}设有{subject}。",
        )
    if code == "15E":
        return quote in (
            f"{owner}：术语{subject}的上位概念为{value}。",
            f"{owner}：术语{subject}的下位概念为{value}。",
        ) and target in (f"{owner}提供{subject}。", f"{owner}设有{subject}。")
    return (
        code == "15C"
        and quote == f"{owner}：非商标异名{subject}统一为{value}。"
        and f"{subject}（{value}）" in preceding
        and target in (f"{owner}提供{subject}。", f"{owner}设有{subject}。")
    )
