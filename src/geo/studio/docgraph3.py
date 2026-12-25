"""Read-only, source-addressed hypotheses over the studio's original WP08 IR.

All offsets are Unicode character offsets, half open. An edge to a citation
records an attribution, never that the referenced source verifies a statement.
"""

import itertools
import re
from collections import defaultdict
from hashlib import sha256
from uuid import NAMESPACE_URL, UUID, uuid5

from geo.document_processing.ir import PASTE_PARSER_VERSION, parse_document
from geo.document_processing.source_understanding import TIME
from geo.verification.numeric_normalizer import normalize

VERSION = "docgraph-3.1"
SENTENCE = re.compile(r"[^。！？；;\r\n]+[。！？；;]*")
DATE_RANGE = re.compile(
    r"(?:19|20)\d\d(?:年(?:\d{1,2}月(?:\d{1,2}日)?)?|[-/]\d{1,2}[-/]\d{1,2})?"
    r"\s*(?:至|到|—|~|～|-)\s*(?:19|20)\d\d(?:年(?:\d{1,2}月(?:\d{1,2}日)?)?|[-/]\d{1,2}[-/]\d{1,2})?"
)
TIME_SPAN = re.compile(DATE_RANGE.pattern + "|" + TIME.pattern)
MEASURE = re.compile(
    r"(?<![A-Za-z0-9.])(?<!\d[,，])(?P<value>[+−-]?(?:\d{1,3}(?:[,，]\d{3}){1,9}|\d{1,32})(?:\.\d{1,16})?)[ \t]{0,4}"
    r"(?P<unit>个百分点|千克|公斤|万元|千瓦|课时|小时|分钟|摄氏度|人次|万人|万册|万道|"
    r"公里|毫升|阶段|kW|kg|MB|GB|℃|%|％|克|瓦|W|元|人|册|名|套|次|台|个|岁|天|轮|本|道|米|位)"
)
COMPARISON = re.compile(
    r"(不得超过|不超过|不少于|不低于|不高于|至少|至多|不足|超过|高于|低于|约|[<>≥≤]=?)\s*$"
)
SCOPE = {
    "conditions": re.compile(
        r"(?:如果|假如|若|仅限|仅统计|仅适用|(?<!不)适用于|必须|前提为|限于|当(?=[^，。]{1,24}时))[^，,；;。！？\n）)]*"
    ),
    "exceptions": re.compile(
        r"除非[^，,。；;！？]*|除[^，,。；;！？]{1,60}?外|[^，,；;。！？]{1,32}除外"
    ),
    "negations": re.compile(
        r"(?:并非|禁止|不(?:得(?!超过)|适用|支持|含|提供|允许|可|能|计入|包括)|未(?:提供|开放|达到)|无权)[^，,；;。！？]*"
    ),
}
CITATION = re.compile(
    r"https?://[^\s)）\]，。；！？]+|\[\^?[\w.-]{1,50}\](?!\()|"
    r"(?:资料来源|来源|出处)[：:]\s*[^，。；！？\n]+|"
    r"据《[^》\n]{1,100}》|根据[^，。；！？\n]{1,40}(?:数据|报告|统计)|"
    r"[\u3400-\u9fffA-Za-z0-9]{2,20}(?:表示|指出|介绍|发布的数据)"
)
MODEL = re.compile(
    r"(?<![A-Za-z0-9_-])[A-Za-z]{1,10}[-_]?\d{1,7}[A-Za-z0-9_-]{0,12}(?![A-Za-z0-9_-])"
)
ORG = re.compile(
    r"[\u3400-\u9fffA-Za-z]{1,12}?(?:有限公司|研究院|协会|大学|集团|公司|学院|中心)"
)
PRONOUN = re.compile(
    r"^(?:上述(?:品牌|公司|产品|机构)|该(?:品牌|公司|产品|机构|型号|校)|它|其(?!中|实|他|余))"
)
ASSERTION = re.compile(
    r"是|属于|提供|达到|支持|适用|禁止|不得|涵盖|可用于|包括|为|位于|宣布|显示|表明"
)
REF = re.compile(r"^\s*(\[\^?[\w.-]{1,50}\]):")
SEPARATORS = re.compile(r"(?:[^，,。；;！？]|(?<=\d)[,，](?=\d))+")
SENTENCE_LINKS = (
    ("CAUSE", r"因此|所以|故而"),
    ("CONTRAST", r"但|然而|不过"),
    ("ADDITION", r"此外|而且|同时"),
    ("CONSEQUENCE", r"则|那么"),
)


def _span(match, origin=0):
    return {
        "text": match[0],
        "start": origin + match.start(),
        "end": origin + match.end(),
    }


def _dictionary(glossary):
    by_alias = defaultdict(set)
    if not isinstance(glossary, dict) or len(glossary) > 512:
        raise ValueError("expected at most 512 canonical names")
    for name, aliases in glossary.items():
        if not isinstance(aliases, list) or len(aliases) > 32:
            raise ValueError("aliases must be a list of at most 32 strings")
        for value in [name, *aliases]:
            if not isinstance(value, str) or not value.strip() or len(value) > 100:
                raise ValueError("invalid entity or alias")
            by_alias[value.strip().casefold()].add(name.strip())
    if len(by_alias) > 2048:
        raise ValueError("too many aliases")

    def literal(key):
        left = r"(?<![a-z0-9])" if re.match("[a-z0-9]", key) else ""
        right = r"(?![a-z0-9])" if re.search("[a-z0-9]$", key) else ""
        return left + re.escape(key) + right

    keys = sorted(by_alias, key=lambda k: (-len(k), k))
    return by_alias, re.compile(
        "|".join(map(literal, keys)), re.IGNORECASE | re.ASCII
    ) if keys else None


def _visible(value):
    """Mask link destinations without shifting offsets or hiding link labels."""
    return re.sub(
        r"https?://[^\s)）\]，。；！？]+|\]\([^）)\n]*\)",
        lambda m: " " * len(m[0]),
        value,
    )


def _mentions(sentence, dictionary):
    aliases, pattern = dictionary
    value, origin = _visible(sentence["text"]), sentence["start"]
    occupied = bytearray(len(value))
    matches = []
    explicit = set()
    # Dictionary entries take precedence over shape-based candidates.
    for kind, regex in (("GLOSSARY", pattern), ("MODEL", MODEL), ("ORGANIZATION", ORG)):
        if regex is None:
            continue
        for m in regex.finditer(value):
            if kind == "ORGANIZATION" and PRONOUN.match(m[0]):
                continue
            if any(occupied[m.start() : m.end()]):
                continue
            occupied[m.start() : m.end()] = b"\x01" * len(m[0])
            choices = sorted(aliases[m[0].casefold()]) if kind == "GLOSSARY" else [m[0]]
            if len(choices) == 1:
                explicit.add(choices[0])
            matches.append({**_span(m, origin), "kind": kind, "candidates": choices})
    for item in sorted(matches, key=lambda v: v["start"]):
        choices = item["candidates"]
        local = explicit.intersection(choices)
        item["canonical"] = next(iter(local)) if len(local) == 1 else None
        item["status"] = "AMBIGUOUS" if not item["canonical"] else "CANDIDATE"
        yield item


def _quantities(sentence, mentions):
    origin, value = sentence["start"], _visible(sentence["text"])
    clause_mentions = iter(mentions)
    current = next(clause_mentions, None)
    inherited = (
        sentence["subjects"] if not mentions and len(sentence["subjects"]) == 1 else []
    )
    for clause in SEPARATORS.finditer(value):
        start = clause.start() + origin
        end = clause.end() + origin
        local = set()
        ambiguous = False
        while current and current["start"] < end:
            if current["start"] >= start:
                if current["canonical"]:
                    local.add(current["canonical"])
                else:
                    ambiguous = True
            current = next(clause_mentions, None)
        if local or ambiguous:
            inherited = sorted(local) if not ambiguous else []
        subjects = inherited
        fragment = clause[0]
        negative = SCOPE["negations"].search(fragment)
        for m in MEASURE.finditer(fragment):
            op = COMPARISON.search(fragment[max(0, m.start() - 8) : m.start()])
            yield {
                **_span(m, start),
                "value": m["value"],
                "unit": m["unit"],
                "normalized": normalize(m[0].replace(",", "").replace("，", "")),
                "comparator": op[1] if op else None,
                "subject": subjects[0] if len(subjects) == 1 else None,
                "negated": bool(negative and negative.start() < m.start()),
                "clause_start": start,
                "clause_end": end,
            }


def _edge(g, source, target, kind, **attrs):
    if source and target:
        g["edges"].append({"source": source, "target": target, "kind": kind, **attrs})


def _structure(ir, g):
    section = previous = image = table = row = label = None
    headers = {}
    for b in ir.blocks:
        kind = b.block_type
        if kind == "TABLE":
            table = str(b.block_id)
            headers.clear()
            previous = image = None
            continue
        if kind == "TABLE_ROW":
            row = b.attributes["row"]
            label = None
            continue
        if kind in ("CODE", "UI_RESIDUE", "METADATA"):
            previous = image = None
            continue
        if kind == "LIST" or b.source_start is None:
            continue
        p = {
            "id": str(b.block_id),
            "text": b.original_text,
            "start": b.source_start,
            "end": b.source_end,
            "kind": kind,
        }
        if b.heading_level:
            section = p["id"]
            parent = str(b.parent_block_id) if b.parent_block_id else None
            p.update(level=b.heading_level, parent_id=parent, title=b.normalized_text)
            _edge(g, parent, section, "SUBSECTION")
            g["sections"].append(p)
            previous = image = None
            continue
        p["section_id"] = section
        _edge(g, section, p["id"], "CONTAINS")
        _edge(g, previous, p["id"], "NEXT_PARAGRAPH")
        p["previous_id"] = previous
        previous = p["id"]
        if kind == "TABLE_CELL":
            col = b.attributes["column"]
            p.update(table_id=table, row=row, column=col, header=b.attributes["header"])
            if row == 0:
                headers[col] = p["id"]
            else:
                p["header_id"] = headers.get(col)
                _edge(g, p["id"], headers.get(col), "COLUMN_HEADER")
                if col == 0:
                    label = p["id"]
                else:
                    p["row_label_id"] = label
                    _edge(g, p["id"], label, "ROW_LABEL")
        if b.attributes.get("src") and kind in ("IMAGE_LINK", "IMAGE_CAPTION"):
            image = p["id"]
            p["kind"] = "IMAGE"
            p["alt"] = b.normalized_text
        else:
            if image and (
                kind == "IMAGE_CAPTION"
                or re.match(r"^\s*图\s*[0-9一二三四五六七八九十]+", p["text"])
            ):
                _edge(g, image, p["id"], "CAPTION_CANDIDATE")
                p["kind"] = "CAPTION"
            image = None
        g["paragraphs"].append(p)


def _evidence(g, span, kind, sentence=None, paragraph=None):
    e = {
        **span,
        "id": f"e{len(g['evidence'])}",
        "kind": kind,
        "verification": "UNKNOWN",
        "sentence_id": sentence,
        "paragraph_id": paragraph,
    }
    g["evidence"].append(e)
    _edge(g, sentence or paragraph, e["id"], "ATTRIBUTION")
    return e


def _references(g):
    refs = defaultdict(list)
    for p in g["paragraphs"]:
        if p["kind"] == "REFERENCE" and (m := REF.match(p["text"])):
            e = _evidence(
                g,
                {k: p[k] for k in ("text", "start", "end")},
                "DEFINITION",
                paragraph=p["id"],
            )
            refs[m[1]].append(e)
    return refs


def _attach(g, sentence, refs):
    ids = []
    for m in CITATION.finditer(sentence["text"]):
        inline = _evidence(
            g,
            _span(m, sentence["start"]),
            "INLINE",
            sentence["id"],
            sentence["paragraph_id"],
        )
        if m[0].startswith("["):
            definitions = refs.get(m[0], [])
            if len(definitions) != 1:
                inline["resolution"] = "AMBIGUOUS" if definitions else "MISSING"
                g["warnings"].append(
                    "AMBIGUOUS_REFERENCE" if definitions else "UNRESOLVED_REFERENCE"
                )
                continue
            inline["resolution"] = "BOUND"
            _edge(g, inline["id"], definitions[0]["id"], "REFERS_TO")
            ids.append(definitions[0]["id"])
        else:
            ids.append(inline["id"])
    return list(dict.fromkeys(ids))


def _subjects(g, s, dictionary, prior, table_subjects):
    mentions = list(_mentions(s, dictionary))
    for m in mentions:
        m.update(id=f"n{len(g['entities'])}", sentence_id=s["id"])
        g["entities"].append(m)
        _edge(g, s["id"], m["id"], "MENTIONS")
    subjects = list(dict.fromkeys(m["canonical"] for m in mentions if m["canonical"]))
    if any(m["canonical"] is None for m in mentions):
        g["warnings"].append("AMBIGUOUS_ALIAS")
    if not mentions and table_subjects and len(set(table_subjects)) == 1:
        subjects = table_subjects[:1]
        s["subject_method"] = "ROW_LABEL_CANDIDATE"
    elif not mentions and PRONOUN.match(s["text"]):
        if (
            prior
            and len(prior["subjects"]) == 1
            and prior.get("subject_method") == "EXPLICIT"
        ):
            subjects = prior["subjects"]
            s["subject_method"] = "COREFERENCE_CANDIDATE"
            _edge(g, s["id"], prior["id"], "COREFERENCE_CANDIDATE")
        else:
            g["warnings"].append("UNRESOLVED_COREFERENCE")
            s["subject_method"] = "UNKNOWN"
    else:
        s["subject_method"] = (
            "EXPLICIT"
            if subjects and all(m["canonical"] for m in mentions)
            else "UNKNOWN"
        )
    s["subjects"] = subjects
    s["quantities"] = list(_quantities(s, mentions))
    if len(subjects) > 1:
        for a, b in itertools.pairwise(mentions):
            if a["canonical"] and b["canonical"] and a["canonical"] != b["canonical"]:
                bridge = s["text"][a["end"] - s["start"] : b["start"] - s["start"]]
                kind = (
                    "COMPARISON"
                    if re.search(r"相比|优于|低于|高于|超过|对比|比", bridge)
                    else "CO_MENTION"
                )
                _edge(g, a["id"], b["id"], kind, sentence_id=s["id"])


def _claims(g, s, ids):
    visible = _visible(s["text"])
    if visible.rstrip().endswith(("？", "?")) or not (
        s["quantities"] or ASSERTION.search(visible)
    ):
        return
    claim = {
        k: s[k]
        for k in (
            "text",
            "start",
            "end",
            "subjects",
            "quantities",
            "conditions",
            "exceptions",
            "negations",
            "times",
        )
    }
    claim.update(
        id=f"c{len(g['claims'])}",
        sentence_id=s["id"],
        evidence_ids=ids,
        authorization="UNKNOWN",
        verification="NOT_RUN",
    )
    g["claims"].append(claim)
    _edge(g, claim["id"], s["id"], "EXTRACTED_FROM")
    for eid in ids:
        e = g["evidence"][int(eid[1:])]
        distance = max(0, e["start"] - s["end"], s["start"] - e["end"])
        _edge(g, claim["id"], eid, "CITES", distance_chars=distance)
    for field, kind in (
        ("conditions", "CONDITION"),
        ("exceptions", "EXCEPTION"),
        ("negations", "NEGATION"),
    ):
        for m in SCOPE[field].finditer(visible):
            scope = {
                **_span(m, s["start"]),
                "id": f"k{len(g['scopes'])}",
                "kind": kind,
                "sentence_id": s["id"],
            }
            g["scopes"].append(scope)
            _edge(g, claim["id"], scope["id"], "QUALIFIED_BY")


def build_graph(
    text: str, glossary: dict | None = None, *, fmt="markdown", _ir=None
) -> dict:
    """Construct a deterministic local projection, without resolving external links."""
    if not isinstance(text, str) or not text.strip() or len(text) > 500000:
        raise ValueError("invalid article")
    dictionary = _dictionary({} if glossary is None else glossary)
    if fmt not in ("markdown", "text"):
        raise ValueError("invalid format")
    version = uuid5(NAMESPACE_URL, fmt + ":" + text)
    ir = (
        _ir
        if _ir is not None
        else parse_document(
            text.encode(),
            fmt,
            version_id=version,
            tenant_id=UUID(int=0),
            source_uri="studio://article/" + str(version),
            parser_version=PASTE_PARSER_VERSION,
        )
    )
    if ir.article_version_id != version or ir.input_format != fmt:
        raise ValueError("article snapshot mismatch")
    collections = (
        "sections",
        "paragraphs",
        "sentences",
        "entities",
        "claims",
        "evidence",
        "scopes",
        "edges",
    )
    g = {name: [] for name in collections}
    g.update(
        version=VERSION,
        sha256=ir.content_sha256,
        parser=ir.parser_version,
        article_version_id=str(version),
        warnings=list(ir.warnings),
        authorization="UNKNOWN",
        glossary_sha256=sha256(
            repr(
                sorted((key, sorted(values)) for key, values in dictionary[0].items())
            ).encode()
        ).hexdigest(),
    )
    _structure(ir, g)
    refs = _references(g)
    prior = None
    row_subjects = {}
    for p in g["paragraphs"]:
        if p["kind"] in ("REFERENCE", "IMAGE") or p.get("header"):
            prior = None
            continue
        is_cell = p["kind"] == "TABLE_CELL"
        if is_cell or p["previous_id"] is None:
            prior = None
        for part in SENTENCE.finditer(p["text"]):
            value = part[0].strip()
            if not value:
                continue
            start = p["start"] + part.start() + len(part[0]) - len(part[0].lstrip())
            visible = _visible(value)
            s = {
                "id": f"s{len(g['sentences'])}",
                "paragraph_id": p["id"],
                "section_id": p["section_id"],
                "start": start,
                "end": start + len(value),
                "text": value,
                "times": [m[0] for m in TIME_SPAN.finditer(visible)],
                "citations": [m[0] for m in CITATION.finditer(value)],
                **{
                    k: [m[0] for m in regex.finditer(visible)]
                    for k, regex in SCOPE.items()
                },
            }
            g["sentences"].append(s)
            _edge(g, p["id"], s["id"], "CONTAINS")
            if prior:
                _edge(g, prior["id"], s["id"], "NEXT_SENTENCE")
                for kind, pattern in SENTENCE_LINKS:
                    if re.match(pattern, value):
                        _edge(g, prior["id"], s["id"], kind)
                        break
            _subjects(g, s, dictionary, prior, row_subjects.get(p.get("row_label_id")))
            if is_cell and p["column"] == 0:
                row_subjects.setdefault(p["id"], []).extend(s["subjects"])
            ids = _attach(g, s, refs)
            if (
                ids
                and prior
                and g["claims"]
                and g["claims"][-1]["sentence_id"] == prior["id"]
                and re.match(r"^(?:资料来源|来源|出处)[：:]", value)
            ):
                for eid in ids:
                    _edge(
                        g,
                        g["claims"][-1]["id"],
                        eid,
                        "ADJACENT_SOURCE_CANDIDATE",
                        distance_chars=s["start"] - prior["end"],
                    )
            _claims(g, s, ids)
            prior = s
        if is_cell:
            prior = None
    g["counts"] = {name: len(g[name]) for name in collections}
    g["warnings"] = sorted(set(g["warnings"]))
    return g
