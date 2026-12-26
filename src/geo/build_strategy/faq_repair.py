"""Canonical source pairs for a scoped repair of promotional FAQ placeholders."""

import re

_PLACEHOLDER = r"答：(?:想立即体验吗|想了解精彩体验吗|想马上了解吗)[？?]"
PLACEHOLDER = re.compile(_PLACEHOLDER)
FAQ_ITEM = re.compile(rf"(?m)^问：[^\r\n]+[？?]\n{_PLACEHOLDER}$")
SUBJECT = re.compile(r"[一-鿿A-Za-z0-9-]{2,32}")
ANSWER = re.compile(r"[^\s。！？<>|\[\]{}]{5,120}。")


def source_pair(fact):
    """Require a complete source quote with its explicit question and subject."""
    prefix, sep, value = fact["quote"].partition("\n答：")
    question = prefix.removeprefix("问：")
    owner = fact["subject"]
    if (
        sep
        and prefix.startswith("问：")
        and re.fullmatch(r"[^\s<>|\[\]{}]+[？?]", question)
        and SUBJECT.fullmatch(owner)
        and question.startswith(owner)
        and ANSWER.fullmatch(value)
        and value.startswith(owner)
        and value == fact["value"]
        and not fact.get("fragment")
    ):
        return question
    return None
