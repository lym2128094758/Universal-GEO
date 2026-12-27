"""Source-addressed article facts over the existing WP08 document graph."""

import re
from collections import defaultdict
from hashlib import sha256

from geo.studio.docgraph3 import MEASURE
from geo.studio.parallel_facts import annotate, parallel_facts
from geo.verification.numeric_normalizer import normalize

VERSION = "article-facts-2"
_NAME = r"[一-鿿A-Za-z0-9-]{2,32}?"
_PERIOD = r"(?:19|20)[0-9]{2}年(?:至(?:19|20)[0-9]{2}年)?"
_ATTRIBUTE = re.compile(
    rf"(?P<owner>{_NAME})的(?P<attribute>[一-鿿]{{2,22}}?)"
    r"(?P<operator>更正为|修订为|调整为|已撤销|为)(?P<object>.*)"
)
_SERVICE = re.compile(
    rf"(?P<owner>{_NAME})(?:向(?P<audience>[^，。；]+?))?"
    r"(?P<operator>不提供|停止提供|提供)(?P<object>[^，。；]+)"
)
_LOCATION = re.compile(rf"(?P<owner>{_NAME})位于(?P<object>[^，。；]{{2,40}})")
_AUDIENCE = re.compile(
    rf"(?P<owner>{_NAME})(?P<operator>不适用于|适用于)(?P<object>[^，。；]{{2,40}})"
)
_CONDITIONED = re.compile(
    rf"(?P<owner>{_NAME})在(?P<condition>[一-鿿A-Za-z0-9 -]{{2,48}}?)下"
    r"(?P<attribute>[一-鿿]{2,22}?)为(?P<object>[^，。；]+)"
)
_HEADER = re.compile(
    r"(?P<attribute>[一-鿿]{2,22})(?:（(?P<condition>[^（）]{2,48})）)?"
)
_EVENTS = {"更正为", "修订为", "调整为", "已撤销", "停止提供"}


def _span(node):
    return [node["start"], node["end"]]


def _period(value):
    if not value:
        return None
    years = list(map(int, re.findall(r"(?:19|20)[0-9]{2}", value)))
    if not years or years[0] > years[-1]:
        return None
    return [years[0], years[-1] + 1]


def _from_sentence(node):
    raw = node["text"].strip()
    if raw.endswith(("？", "?")):
        return None
    chunks = raw.rstrip("。！").split("，")
    period = None
    if re.fullmatch(_PERIOD, chunks[0]):
        period = _period(chunks.pop(0))
    if not chunks:
        return None
    head, *suffix = chunks
    if node["subject_method"] == "COREFERENCE_CANDIDATE" or len(node["subjects"]) > 1:
        return None
    if any(
        not re.match(r"仅限|适用于|除|不含|来源[：:]|出处[：:]", item)
        for item in suffix
    ):
        return None
    qualifiers = tuple(item for item in suffix if not re.match(r"来源|出处", item))
    for kind, grammar in (
        ("ATTRIBUTE", _ATTRIBUTE),
        ("ATTRIBUTE", _CONDITIONED),
        ("SERVICE", _SERVICE),
        ("LOCATION", _LOCATION),
        ("AUDIENCE", _AUDIENCE),
    ):
        match = grammar.fullmatch(head)
        if match is None:
            continue
        found = match.groupdict()
        owner, obj = found["owner"], found["object"]
        operator = found.get("operator", kind)
        if (
            (not obj and operator != "已撤销")
            or (obj and operator == "已撤销")
            or (node["subjects"] and owner not in node["subjects"])
        ):
            return None
        audience = found.get("audience")
        conditions = [found["condition"]] if found.get("condition") else []
        conditions += [
            val.removeprefix("仅限").removeprefix("适用于")
            for val in qualifiers
            if val.startswith(("仅限", "适用于"))
        ]
        quantity = MEASURE.fullmatch(obj)
        return {
            "subject": owner,
            "attribute": found.get("attribute", kind),
            "relation": operator,
            "kind": kind,
            "value": obj,
            "quantity": quantity.groupdict() if quantity else None,
            "conditions": conditions,
            "audience": audience.split("、")
            if audience
            else (obj.split("、") if kind == "AUDIENCE" else []),
            "location": obj if kind == "LOCATION" else None,
            "exceptions": list(
                dict.fromkeys(
                    (
                        *node["exceptions"],
                        *(val for val in qualifiers if val.startswith(("除", "不含"))),
                    )
                )
            ),
            "negations": node["negations"],
            "valid_years": period,
            "as_written": raw,
            "citations": node["citations"],
            "locations": {"sentence": _span(node)},
            "graph_node": node["id"],
        }
    return None


def _from_cell(node, blocks):
    label = blocks.get(node.get("row_label_id"))
    header = blocks.get(node.get("header_id"))
    if (
        label is None
        or header is None
        or not re.fullmatch(_NAME, label["text"].strip())
    ):
        return None
    heading = _HEADER.fullmatch(header["text"].strip())
    raw = node["text"].strip()
    quantity = MEASURE.fullmatch(raw)
    if heading is None or quantity is None:
        return None
    condition = heading["condition"]
    return {
        "subject": label["text"].strip(),
        "attribute": heading["attribute"],
        "relation": "TABLE_CELL",
        "kind": "ATTRIBUTE",
        "value": raw,
        "quantity": quantity.groupdict(),
        "conditions": [condition] if condition else [],
        "audience": [],
        "location": None,
        "exceptions": [],
        "negations": [],
        "valid_years": None,
        "as_written": raw,
        "citations": [],
        "locations": {
            "cell": _span(node),
            "row_label": _span(label),
            "header": _span(header),
        },
        "graph_node": node["id"],
    }


def _key(fact):
    value = fact["value"] if fact["kind"] in ("SERVICE", "AUDIENCE") else ""
    return (
        fact["subject"],
        fact["kind"],
        fact["attribute"],
        value,
        tuple(fact["conditions"]),
        tuple(fact["audience"]),
        tuple(fact["exceptions"]),
    )


def _bind(fact, slots):
    if "sentence" not in fact["locations"]:
        return []
    compatible = {fact["attribute"]}
    if fact["quantity"]:
        compatible.add("numeric_spec")
    return [
        {
            "source": evidence["source"],
            "source_version": evidence["version"],
            "span": evidence["span"],
            "grade": evidence["grade"],
            "active_from": slot["start"],
            "active_until": slot["end"],
        }
        for slot in slots
        if slot["key"][0] == fact["subject"] and slot["key"][1] in compatible
        for evidence in slot["evidence"]
        if evidence["grade"] in ("A", "B") and evidence["quote"] == fact["as_written"]
    ]


def _relations(facts):
    groups = defaultdict(list)
    edges = []
    limited = False
    for fact in facts:
        group = groups[_key(fact)]
        if len(group) > 24:
            limited = True
        for earlier in group[-24:]:
            first, second = earlier["valid_years"], fact["valid_years"]
            if fact["relation"] in _EVENTS:
                if (
                    fact["relation"] in ("已撤销", "停止提供")
                    and earlier["relation"] not in ("已撤销", "停止提供")
                ) or normalize(earlier["value"]) != normalize(fact["value"]):
                    edges.append(
                        {
                            "from": earlier["id"],
                            "to": fact["id"],
                            "relation": "CANCELLATION_CANDIDATE"
                            if fact["relation"] in ("已撤销", "停止提供")
                            else "CORRECTION_CANDIDATE",
                        }
                    )
                continue
            if earlier["relation"] in _EVENTS:
                continue
            different = normalize(earlier["value"]) != normalize(fact["value"])
            negative = ("不提供", "不适用于")
            polarity = (earlier["relation"] in negative) != (
                fact["relation"] in negative
            )
            if not (different or polarity):
                continue
            precise = not (first is None or second is None)
            if precise and (first[1] <= second[0] or second[1] <= first[0]):
                kind = "DISTINCT_PERIODS"
            elif precise:
                kind = "CONFLICT"
            else:
                kind = "POSSIBLE_CONFLICT"
            edges.append({"from": earlier["id"], "to": fact["id"], "relation": kind})
        group.append(fact)
    return edges, limited


def project(text, graph, slots=(), *, access_checked=False):
    """Keep candidate relationships distinct from active source authorizations."""
    if sha256(text.encode()).hexdigest() != graph["sha256"]:
        raise ValueError("WP08 source digest mismatch")
    blocks = {item["id"]: item for item in graph["paragraphs"]}
    facts = []
    for sentence in graph["sentences"]:
        if blocks[sentence["paragraph_id"]]["kind"] == "TABLE_CELL":
            continue
        if fact := _from_sentence(sentence):
            facts.append(fact)
        elif blocks[sentence["paragraph_id"]]["kind"] == "PARAGRAPH":
            facts.extend(parallel_facts(sentence))
    for block in graph["paragraphs"]:
        if (
            block["kind"] == "TABLE_CELL"
            and not block["header"]
            and (fact := _from_cell(block, blocks))
        ):
            facts.append(fact)
    facts.sort(key=lambda fact: min(a for a, _ in fact["locations"].values()))
    offsets = [0]
    for character in text:
        offsets.append(offsets[-1] + len(character.encode()))
    for i, fact in enumerate(facts, 1):
        fact["id"] = f"f{i}"
        fact["evidence"] = _bind(fact, slots)
        fact["authorization"] = (
            "EXACT_ACTIVE"
            if fact["evidence"]
            else "NO_EXACT_ACTIVE_EVIDENCE"
            if access_checked
            else "NOT_CHECKED"
        )
        fact["utf8_locations"] = {
            kind: [offsets[a], offsets[b]] for kind, (a, b) in fact["locations"].items()
        }
    edges, limited = _relations(facts)
    return {
        "version": VERSION,
        "article_version_id": graph["article_version_id"],
        "source_sha256": graph["sha256"],
        "facts": facts,
        "relationships": edges,
        "evidence_dependencies": annotate(text, graph, facts),
        "pair_window_limited": limited,
        "publication": False,
    }
