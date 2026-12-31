"""R1 article-only renderers. No question or outcome input."""

import re

SUBJECT = re.compile(
    r"^(《[^《》\n。！？]{1,18}》|[\u3400-\u9fffA-Za-z0-9·]{2,18}?)(?=（|\(|，|是|为|為|位于|位於|成立于|创立于|建于|属于|又称|亦称|原名|简称|俗称|坐落于|隶属于)"
)
BAD = re.compile(
    r"^(?:其|他们|他是|她是|此|该|在|当|由于|根据|据|目前|曾经|截至|因此|其中|然而|但是|虽然|如果|只有|除了|自|从|被|\d+年)|并非|不是|不再|原为|曾为|可能|据称|而非|仅限|之所以|的$"
)
BIND = re.compile(
    r"^(?:是|为|為|位于|位於|成立于|创立于|建于|属于|又称|亦称|原名|简称|俗称|坐落于|隶属于|[（(][^()（）\n。]{1,90}[）)]|，(?:原名|又名|简称|是|为|位于|生于|亦称))"
)


def generate(article):
    m = SUBJECT.match(article)
    if not m or BAD.search(m[1]) or not re.search(r"[\u3400-\u9fffA-Za-z]", m[1]):
        return {}
    name = m[1]
    first = article.split("。", 1)[0]
    if "。" not in article or len(first) <= len(name) + 2:
        return {}
    drafts = {"H": "【" + name + "】\n" + article}
    if BIND.match(first[len(name) :]):
        drafts["E"] = "**" + name + "**" + article[len(name) :]
    return drafts
