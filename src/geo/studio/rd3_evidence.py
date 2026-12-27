"""Read-only WP08 article evidence and query opportunity projection."""

import re
from collections import Counter, defaultdict

from geo.build_strategy import fingerprint
from geo.studio.article import parse_snapshot
from geo.studio.candidate_review import ranges
from geo.studio.docgraph3 import build_graph
from geo.studio.fact_relations import project
from geo.studio.section_scope import resolve_section

DEPENDENT = re.compile(
    r"^(他|她|它|该|該|这|這|这些|其|此|以上|上述|前者|后者|後者|因此|另外|并且|而|同时|但|其中|例如|然而|反之|若非|除此)"
)
QUALIFIER = re.compile(
    r"必须|必須|不得|禁止|避免|仅限|只限|僅限|适用|適用|除外|例外|如果|除非|限制|前提|条件|條件|在.{1,18}下|前提|約|可能|建议|建議|通常|不含|至少|最高|最低|截至"
)
ALIAS = re.compile(
    r"([\u4e00-\u9fff]{2,15})（(?:英语：|英語：)?([A-Z][A-Z0-9-]{1,9})）"
)
CONCLUSION = re.compile(
    r"^(结论|結論|综上所述|綜上所述|总的来说|總的來說|总而言之|總而言之|由此可知)[，：, :]"
)
RISK = re.compile(
    r"上述|前者|后者|後者|依次|次序|随后|隨後|之后|之後|按顺序|下列|以下|分别|分別|先后|首先|其次|因此|所以|但是|但若|因而|前提是"
)
CODES = {
    "OP_01A": "结论位置过深",
    "OP_02B": "长文回答分散",
    "OP_03B": "可提供原文问答",
    "OP_04A": "多主体参数待对照",
    "OP_06B": "数值与工况待并读",
    "OP_10A": "指代需要显式主体",
    "OP_14A": "适用边界位置过深",
    "OP_15B": "简称缺少就近全称",
}


def pairs(s):
    return {s[i : i + 2] for i in range(len(s) - 1) if not s[i : i + 2].isspace()}


def analyze(text, query, frozen=(), fmt="markdown"):
    if not query.strip():
        raise ValueError("Missing query")
    ir = parse_snapshot(text, fmt)
    blocks, hold = ranges(text, ir, frozen)
    scope = resolve_section(ir.blocks, [query], len(text))
    permitted = {k: (a, b) for a, b, k in blocks if scope.allows(a, b)}
    graph = build_graph(text, fmt=fmt, _ir=ir)
    projection = project(text, graph)
    version = fingerprint(text)
    if graph["sha256"] != version or ir.content_sha256 != version:
        raise ValueError("Article version mismatch")
    aliases = defaultdict(set)
    for m in ALIAS.finditer(text):
        if any(a <= m.start() < m.end() <= b for a, b in permitted.values()):
            aliases[m[2]].add(m[1])
    headings = {s["id"]: s["title"] for s in graph["sections"]}
    units = []
    anchor = re.search(r"「([^」]+)」", query)
    terms = pairs(query)
    byte_index = [0]
    for ch in text:
        byte_index.append(byte_index[-1] + len(ch.encode()))
    binds = defaultdict(list)
    for fact in projection["facts"]:
        binds[fact["graph_node"]].append(fact["id"])
    by_block = defaultdict(list)
    for s in graph["sentences"]:
        by_block[str(s["paragraph_id"])].append(s)
    for block, (a, b) in permitted.items():
        for i, s in enumerate(by_block[block]):
            lo, hi = s["start"], s["end"]
            raw = text[lo:hi]
            if not a <= lo < hi <= b or raw != s["text"]:
                raise ValueError("Unbound WP08 span")
            if not 12 <= len(raw) <= 200 or not raw.endswith(("。", "！")):
                continue
            degree = len(terms & pairs(raw))
            direct = bool(anchor and anchor[1] in raw)
            relevant = direct if anchor else degree >= 2
            cues = QUALIFIER.findall(raw)
            precedent = by_block[block][i - 1] if i else None
            following = by_block[block][i + 1] if i + 1 < len(by_block[block]) else None
            unresolved = bool(
                DEPENDENT.search(raw)
                or RISK.search(raw)
                or (precedent and QUALIFIER.search(precedent["text"]))
                or (
                    following
                    and re.match(
                        r"但|除|仅|僅|上述|不适用|不適用|例外|然而", following["text"]
                    )
                )
            )
            units.append(
                {
                    "id": fingerprint(f"{version}/{lo}/{hi}")[:20],
                    "node": s["id"],
                    "block": block,
                    "section": headings.get(s["section_id"]),
                    "span": [lo, hi],
                    "block_span": [a, b],
                    "bytes": [byte_index[lo], byte_index[hi]],
                    "text": raw,
                    "relevant": relevant,
                    "lexical": degree,
                    "quantities": s["quantities"],
                    "bindings": binds[s["id"]],
                    "qualifiers": cues,
                    "negation": s["negations"],
                    "times": s["times"],
                    "citations": s["citations"],
                    "unresolved": unresolved,
                    "support": "ARTICLE_STATEMENT_ONLY",
                    "external_confirmation": None,
                }
            )
    ranked = sorted(
        (u for u in units if u["relevant"]),
        key=lambda u: (u["unresolved"], -u["lexical"], u["span"][0]),
    )
    picked = ranked[0] if ranked else None
    clean = [u for u in units if not u["unresolved"]]
    independent = [u for u in ranked if not u["unresolved"]]
    focus = independent[0] if independent else None
    summary = []
    if focus and len(text) >= 800:
        for u in [focus, *sorted(clean, key=lambda v: (-v["lexical"], v["span"][0]))]:
            if u["span"][0] == 0 or any(
                v["block"] == u["block"] or v["text"] == u["text"] for v in summary
            ):
                continue
            if len(u["text"]) + sum(len(v["text"]) for v in summary) > min(
                275, len(text) // 5
            ):
                continue
            summary.append(u)
            if len(summary) == 2:
                break
    keyed = defaultdict(list)
    for f in projection["facts"]:
        if f.get("quantity"):
            keyed[f["attribute"]].append(f)
    table = []
    for facts in keyed.values():
        available = [u for u in clean if any(f["id"] in u["bindings"] for f in facts)]
        if (
            len({f["subject"] for f in facts}) >= 2
            and any(u["relevant"] for u in available)
            and len(available) >= 2
        ):
            table = available[:4]
            break
    suffix = [u for u in clean if u["relevant"] and u["qualifiers"]]
    plans = {
        "OP_01A": [
            u for u in ranked if CONCLUSION.search(u["text"]) and u["span"][0] > 80
        ][:1],
        "OP_02B": summary if len(summary) == 2 and focus in summary else [],
        "OP_03B": [focus]
        if focus
        and query.endswith(("?", "？"))
        and len(query) <= 110
        and not re.search(r"[\n\r<>|\[\]\x60]", query)
        else [],
        "OP_04A": table,
        "OP_06B": [u for u in suffix if u["quantities"]][:1],
        "OP_10A": [
            u for u in ranked if re.match("^(该|該|它|其)", u["text"]) and u["bindings"]
        ][:1],
        "OP_14A": [u for u in suffix if u["span"][0] > 80][:1],
        "OP_15B": [
            u
            for u in independent
            if any(
                len(vals) == 1 and token in u["text"] and not ALIAS.search(u["text"])
                for token, vals in aliases.items()
            )
        ][:1],
    }
    opportunities = []
    for op, items in plans.items():
        reason = hold or (
            "NO_QUERY_SCOPE"
            if scope.status not in {"RESOLVED", "UNSCOPED"}
            else "INSUFFICIENT_BOUND_EVIDENCE"
        )
        opportunities.append(
            {
                "strategy": f"STR_CORE_00{op[3:5]}",
                "operation": op,
                "problem": CODES[op],
                "eligible": bool(items),
                "evidence": [u["id"] for u in items],
                "reason": "SOURCE_ONLY_REVIEW" if items else reason,
                "risk": "SCOPE_UNRESOLVED"
                if any(u["unresolved"] for u in items)
                else "REVIEW_REQUIRED",
                "cost_chars": sum(len(u["text"]) for u in items) if items else None,
                "predicted_gain": None,
            }
        )
    return {
        "version": version,
        "article_version_id": graph["article_version_id"],
        "scope": scope.status,
        "hold": hold,
        "units": units,
        "query": query,
        "opportunities": opportunities,
        "chosen_block": picked["block"] if picked else None,
        "aliases": {k: sorted(v) for k, v in aliases.items()},
        "graph_counts": graph["counts"],
        "fact_projection": projection,
        "structure": list(headings.values()),
        "signals": dict(Counter(x["problem"] for x in opportunities if x["eligible"])),
        "authorized_for_save": False,
    }
