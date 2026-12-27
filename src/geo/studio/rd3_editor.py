"""Version-bound article experiments. None of these results can authorize persistence."""

import re
from collections import Counter

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.studio.rd3_evidence import ALIAS, QUALIFIER, analyze


def by_id(report, plan):
    units = {u["id"]: u for u in report["units"]}
    return [units[k] for k in plan["evidence"]]


def packet(text, report):
    if report["version"] != fingerprint(text):
        raise ValueError("Stale source")
    plans = [p for p in report["opportunities"] if p["eligible"]]
    if not plans:
        return None
    plan = min(plans, key=lambda p: (p["operation"] != "OP_03B", p["cost_chars"]))
    u = by_id(report, plan)[0]
    a, b = u["block_span"]
    if not 25 <= b - a <= 650:
        return None
    nodes = [v for v in report["units"] if v["block"] == u["block"]]
    if len(nodes) > 6:
        return None
    return {
        "edit_id": fingerprint(report["version"] + report["query"])[:14],
        "target_block_id": u["block"],
        "source_spans": [[len(text[:a].encode()), len(text[:b].encode())]],
        "source_fact_ids": [v["id"] for v in nodes],
        "required_qualifiers": list(dict.fromkeys(QUALIFIER.findall(text[a:b]))),
        "source": text[a:b],
        "question": report["query"],
        "operation": plan["operation"],
        "purpose": plan["problem"],
        "citations": u["citations"],
        "quantities": [q["text"] for q in u["quantities"]],
    }


def patch_for(text, report, plan):
    selected = by_id(report, plan)
    u = selected[0]
    a, b = u["span"]
    op = plan["operation"]
    if op == "OP_02B":
        # A short, two-source reading guide. Preserve source and all protected bytes.
        a = b = min(v["block_span"][0] for v in report["units"])
        after = (
            "要点摘录\n\n" + "\n\n".join("• " + v["text"] for v in selected) + "\n\n"
        )
    elif op == "OP_03B":
        if report["query"] in text:
            return None
        after = (
            "\n\n问："
            + report["query"].removeprefix("根据文章，")
            + "\n答："
            + u["text"]
            + "\n\n"
        )
    elif op == "OP_04A":
        facts = {x["id"]: x for x in report["fact_projection"]["facts"]}
        linked = [facts[v["bindings"][0]] for v in selected]
        if (
            len({x["subject"] for x in linked}) < 2
            or len({x["attribute"] for x in linked}) > 1
        ):
            return None
        a = b = min(v["block_span"][0] for v in selected)
        after = (
            "| 对象 | 参数与原文限定 |\n|---|---|\n"
            + "".join(
                f"| {x['subject']} | {v['text']} |\n"
                for x, v in zip(linked, selected, strict=True)
            )
            + "\n"
        )
    elif op in ("OP_14A", "OP_06B"):
        after = (
            "\n\n"
            + ("适用限制摘录" if op == "OP_14A" else "数值与条件摘录")
            + "："
            + u["text"]
            + "\n\n"
        )
    elif op == "OP_01A":
        a = u["block_span"][0]
        pos = u["span"][0]
        if pos == a:
            return None
        after = u["text"] + "\n\n" + text[a:pos]
    elif op == "OP_15B":
        for token, values in report["aliases"].items():
            if len(values) == 1 and token in u["text"] and not ALIAS.search(u["text"]):
                after = re.sub(
                    r"(?<![A-Za-z0-9])" + re.escape(token) + r"(?![A-Za-z0-9])",
                    lambda _, values=values, token=token: (
                        values[0] + "（" + token + "）"
                    ),
                    u["text"],
                    count=1,
                )
                break
        else:
            return None
    elif op == "OP_10A":
        links = [
            f for f in report["fact_projection"]["facts"] if f["id"] in u["bindings"]
        ]
        if len(links) != 1 or links[0]["subject"] in ("其", "它", "该", "該"):
            return None
        after = links[0]["subject"] + u["text"][1:]
    else:
        return None
    if after == text[a:b]:
        return None
    return {"start": a, "end": b, "before": text[a:b], "after": after}


def generate(text, report, frozen=()):
    if report["version"] != fingerprint(text):
        raise ValueError("Stale article")
    output = []
    for plan in report["opportunities"]:
        if not plan["eligible"]:
            continue
        patch = patch_for(text, report, plan)
        if not patch:
            continue
        a, b = patch["start"], patch["end"]
        if any((a < z and x < b) or (a == b and x <= a < z) for x, z in frozen):
            continue
        draft = text[:a] + patch["after"] + text[b:]
        sources = by_id(report, plan)
        if any(
            text.encode()[u["bytes"][0] : u["bytes"][1]].decode() != u["text"]
            for u in sources
        ):
            raise ValueError("Broken evidence")
        audit = verify(
            text,
            draft,
            source_sha256=report["version"],
            frozen=frozen,
            queries=[report["query"]],
            patches=[patch],
        )
        proof = all(u["text"] in draft for u in sources)
        output.append(
            {
                "operation": plan["operation"],
                "strategy": plan["strategy"],
                "text": draft,
                "patch": patch,
                "bytes": [len(text[:a].encode()), len(text[:b].encode())],
                "evidence": plan["evidence"],
                "source": report["version"],
                "verdict": audit["status"],
                "codes": dict(Counter(x["code"] for x in audit["findings"])),
                "literal_support": proof,
                "edited_characters": b - a + len(patch["after"]),
                "authorized_for_save": False,
            }
        )
    return output


def choose(candidates):
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda c: (
            c["operation"] != "OP_03B",
            not c["literal_support"],
            c["edited_characters"],
        ),
    )


def trial(text, query, fmt="markdown", frozen=()):
    first = analyze(text, query, frozen, fmt)
    options = generate(text, first, frozen)
    selected = choose(options)
    second = None
    if selected and selected["verdict"] == "PASS" and not frozen:
        state = analyze(selected["text"], query, (), fmt)
        second = choose(
            [
                c
                for c in generate(selected["text"], state)
                if c["operation"] != selected["operation"] and c["text"] != text
            ]
        )
    return {
        "report": first,
        "options": options,
        "selected": selected["operation"] if selected else None,
        "second": second,
        "retained": text,
        "authorized_for_save": False,
        "publication": False,
    }
