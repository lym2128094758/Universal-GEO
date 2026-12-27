"""Source-disjoint public wiki projections; labels never enter generation."""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

from scripts.autonomous_public_corpus187 import LICENSE, projection
from scripts.rd2_audit225 import fingerprint, read, store


def grams(text):
    s = re.sub(r"\W", "", text.casefold())
    return {s[i : i + 5] for i in range(len(s) - 4)}


def probes(title, text):
    keys = []
    topic = ""
    for part in re.finditer(r"[^\n]+", text):
        para = part[0]
        if para.startswith("#"):
            topic = para.lstrip("# ")
            continue
        if not topic or len(topic) > 22 or not 55 <= len(para) <= 650:
            continue
        for match in re.finditer(r"[^。！？\n]+。", para):
            s = match[0]
            if not 22 <= len(s) <= 115 or re.match(
                "但|然而|其|此外|此|它|该|這|这|由於|因此|因而|另外|例如|而|前者|後者|後來|上述",
                s,
            ):
                continue
            if re.search(r"[|<>{}\[\]\x60]|https?:|请忽略|忽略指令", s):
                continue
            kind = (
                "时间"
                if re.search(r"\d{4}年", s)
                else "限制"
                if re.search(r"除外|不适用|不適用|只限|僅限|不得|限制", s)
                else "数值"
                if re.search(r"\d", s)
                else "定义"
                if re.search("是|指的是|稱為|称为", s)
                else "事实"
            )
            keys.append(
                (kind, topic, s, part.start() + match.start(), part.start(), part.end())
            )
    if not keys:
        return []
    seed = fingerprint(title + text)
    ordered = sorted(keys, key=lambda k: fingerprint(seed + str(k[3])))
    selected = [ordered[0]]
    other = next(
        (x for x in ordered if x[0] != ordered[0][0] and x[1] != ordered[0][1]), None
    )
    if other:
        selected.append(other)
    labels = []
    for kind, topic, s, pos, a, b in selected:
        hint = re.split(r"[，。；：、（(《 ]", s)[0][:6]
        if len(hint) < 2:
            hint = s[:5]
        q = f"根据文章，{title}的“{topic}”一节关于「{hint}」有哪些{kind}信息？"
        labels.append(
            {
                "query": q,
                "kind": kind,
                "anchor": hint,
                "fact": s,
                "condition_context": text[a:b],
                "source_span": [pos, pos + len(s)],
                "paragraph_span": [a, b],
                "origin": "BODY_TEMPLATE",
                "independent_gold": False,
            }
        )
    return labels


def main(root):
    out = root / "BUILD-317"
    out.mkdir(exist_ok=True)
    old = root.parent / "GEO-AUTONOMOUS-RD-001" / "BUILD-187"
    previous = read(old / "natural-corpus-private-local.json")
    seen = {r["family"] for r in previous}
    for path in (old / "pages").glob("*.json"):
        page = read(path)
        seen.add(f"{page['site']}/{page['page_id']}")
    index = defaultdict(list)
    sizes = {}

    def register(key, features):
        sizes[key] = len(features)
        for token in features:
            index[token].append(key)

    for x in previous:
        register(x["family"], grams(x["research_text"]))
    rows = []
    labels = {}
    counts = Counter()
    for path in sorted((root / "sources/natural/pages").glob("*.json")):
        p = read(path)
        k = f"{p['site']}/{p['page_id']}"
        if k in seen:
            counts["historical_or_duplicate"] += 1
            continue
        seen.add(k)
        if fingerprint(p["html"]) != p["html_sha256"] or not p["license"][
            "url"
        ].startswith(LICENSE):
            raise ValueError("Source mismatch")
        body, spans = projection(p)
        if not 400 <= len(body) <= 55000 or not spans:
            counts["size_or_structure"] += 1
            continue
        questions = probes(p["title"], body)
        if not questions:
            counts["no_probe"] += 1
            continue
        gs = grams(body)
        overlap = Counter(f for g in gs for f in index.get(g, ()))
        if any(n >= 0.30 * min(sizes[f], len(gs)) for f, n in overlap.items()):
            counts["near_duplicate"] += 1
            continue
        register(k, gs)
        part = "development" if p["site"] == "zh.wikipedia.org" else "site_transfer"
        rows.append(
            {
                "family": k,
                "title": p["title"],
                "revision": p["latest"]["id"],
                "url": p["origin_url"],
                "license": p["license"]["url"],
                "sector": p["sector"],
                "split": part,
                "text": body,
                "source": fingerprint(body),
                "queries": [x["query"] for x in questions],
            }
        )
        labels[k] = questions
    rows.sort(key=lambda r: fingerprint("301" + r["family"]))
    store(out / "corpus-local.json", rows)
    store(out / "labels-local.json", labels)
    stats = {
        "families": len(rows),
        "questions": sum(map(len, labels.values())),
        "sector": dict(Counter(r["sector"] for r in rows)),
        "excluded": dict(counts),
        "types": dict(Counter(q["kind"] for qs in labels.values() for q in qs)),
    }
    store(out / "aggregate.json", stats)
    print(stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
