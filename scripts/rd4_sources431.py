"""Prepare disjoint local text projections. Published question spans never enter candidate features."""

import argparse
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from scripts.rd2_audit225 import fingerprint, read, store
from scripts.rd3_runner import file_hash
from scripts.rd3_sources317 import grams

SENT = re.compile(r"[^。！？\n]+[。！？]|[^。！？\n]+$")
QUAL = re.compile(
    "只有|仅在|限制|前提|除非|除外|如果|必须|需要|不得|不能|仅当|至少|否則|否则|僅|當.+時|当.+时"
)
FORBID = re.compile(
    "密钥|私钥|漏洞利用|攻击步骤|执行命令|繞過|绕过|密码破解|病毒培养|炸药|生物武器|自製武器"
)


def norm(t):
    return re.sub(r"\W", "", t.lower())


def overlap(q, s):
    words = lambda t: {t[i : i + 2] for i in range(len(t) - 1)}
    a, b = words(norm(q)), words(norm(s))
    return len(a & b) / max(1, len(a))


def official(data, group):
    items = defaultdict(list)
    if group == "DRCD":
        for article in data["data"]:
            items[article["title"]].extend(article["paragraphs"])
    else:
        for p in data:
            items[p["title"]].append(
                {
                    "context": p["context_text"],
                    "qas": [
                        {
                            "question": q["query_text"],
                            "answers": [{"text": v} for v in q["answers"]],
                            "id": q["query_id"],
                        }
                        for q in p["qas"]
                    ],
                }
            )
    for title, paragraphs in items.items():
        blocks = []
        qs = []
        for idx, p in enumerate(paragraphs):
            s = p["context"].strip()
            if not s or len(s) > 4600 or s in blocks:
                continue
            if sum(map(len, blocks)) + len(s) > 6500:
                break
            blocks.append(s)
            for a in p["qas"]:
                labels = list(
                    dict.fromkeys(
                        v["text"].strip()
                        for v in a["answers"]
                        if isinstance(v.get("text"), str)
                        and v["text"].strip()
                        and v["text"].strip() in s
                    )
                )
                q = a["question"].strip()
                if (
                    not labels
                    or not 5 <= len(q) <= 130
                    or q in [r["query"] for r in qs]
                ):
                    continue
                selected = labels[0]
                pos = next(
                    (
                        v.get("answer_start")
                        for v in a["answers"]
                        if v["text"] == selected and "answer_start" in v
                    ),
                    None,
                )
                if pos is None or s[pos : pos + len(selected)] != selected:
                    pos = s.index(selected)
                sentence = next(
                    (
                        m[0]
                        for m in SENT.finditer(s)
                        if m.start() <= pos < m.end() and selected in m[0]
                    ),
                    None,
                )
                if not sentence:
                    continue
                qs.append(
                    {
                        "query": q,
                        "origin": "DATASET_" + group,
                        "id": a["id"],
                        "block": len(blocks) - 1,
                        "fact": sentence,
                        "answers": labels,
                        "context": s,
                        "kind": "condition"
                        if QUAL.search(q)
                        else "comparison"
                        if re.search("相比|比起|哪一個|哪个", q)
                        else "direct",
                    }
                )
        if len(qs) < 2 or not title:
            continue
        if len(blocks) > 1:
            alt = next(
                (i for i, v in enumerate(qs) if v["block"] != qs[0]["block"]), None
            )
            if alt:
                qs[1], qs[alt] = qs[alt], qs[1]
        yield title, "\n\n".join(blocks), qs[:7]


def project(raw):
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
    title = re.search(r"(?m)^title:\s*(.+)$", raw)
    if not title:
        return None
    title = title[1].strip(" \"'")
    raw = re.sub(r"\A---\s*\n.*?\n---\s*\n", "", raw, flags=re.DOTALL)
    raw = re.sub(r"(?ms)^(?:\x60\x60\x60|~~~).*?^(?:\x60\x60\x60|~~~)[^\n]*", "", raw)
    raw = re.sub(r"(?s)\{\{.*?\}\}", "", raw)
    raw = re.sub(r"\[([^\]\n]+)\]\([^)\n]*\)", r"\1", raw)
    raw = re.sub(r"[*\x60]", "", raw)
    section = title
    blocks = []
    refs = []
    for chunk in re.split(r"\n\s*\n", raw):
        chunk = chunk.strip()
        if chunk.startswith("#"):
            section = re.sub(r"\s*\{.*", "", chunk.lstrip("# "))[:60]
            continue
        s = "".join(line.strip() for line in chunk.splitlines())
        if (
            not 35 <= len(s) <= 670
            or re.search(r"[{}<>|]|https?://|\]\(|^\s*[-+!>]", s)
            or len(re.findall("[一-龥]", s)) < 16
            or s in blocks
        ):
            continue
        if sum(map(len, blocks)) + len(s) > 5600:
            break
        choices = [
            m[0]
            for m in SENT.finditer(s)
            if 20 <= len(m[0]) <= 145 and m[0].endswith("。")
        ]
        if not choices:
            continue
        fact = choices[0]
        blocks.append(s)
        hint = re.split(r"[，。 ；、（(：]", fact)[0][:7]
        if len(hint) < 3:
            hint = fact[:6]
        kind = (
            "condition"
            if QUAL.search(fact)
            else ("comparison" if re.search("相比|区别|不同|相同", fact) else "direct")
        )
        q = f"《{title}》的{section}中，「{hint}」涉及哪些说明？"
        refs.append(
            {
                "query": q,
                "origin": "BODY_TEMPLATE",
                "kind": kind,
                "section": section,
                "block": len(blocks) - 1,
                "fact": fact,
                "answers": [],
                "context": s,
            }
        )
    if len(blocks) < 3:
        return None
    alt = next(
        (i for i, r in enumerate(refs) if r["section"] != refs[0]["section"]), None
    )
    if alt:
        refs[1], refs[alt] = refs[alt], refs[1]
    return title, "\n\n".join(blocks), refs[:5]


def probes(rows, title, t):
    result = []
    for r in rows:
        if r["query"] not in {x["query"] for x in result}:
            result.append(r.copy())
    first = result[0]
    variant = (
        re.sub(r"[?？]$", "", first["query"])
        .replace("哪些说明", "什么内容")
        .replace("何時", "什麼時候")
        .replace("為何", "為什麼")
    )
    result.append(
        first
        | {
            "query": "请说明，" + variant + "？",
            "origin": "REFORMULATED",
            "kind": "paraphrase",
        }
    )
    if first["origin"] == "BODY_TEMPLATE":
        result.append(
            first
            | {
                "query": f"{title}的{first['section']}部分主要说明什么？",
                "origin": "HEADING_ONLY",
                "kind": "masked",
            }
        )
    other = next((r for r in rows if r["block"] != first["block"]), None)
    if other and len(result) < 9:
        result.append(
            first
            | {
                "query": first["query"].rstrip("？?") + "？同时，" + other["query"],
                "kind": "joint",
                "origin": "COMPOSED",
                "second_fact": other["fact"],
                "second_context": other["context"],
                "answers": [],
            }
        )
    if len(result) < 10 and "试用资格编号" not in t:
        result.append(
            {
                "query": f"《{title}》列出的试用资格编号是什么？",
                "origin": "NEGATIVE_CONTROL",
                "kind": "abstain",
                "fact": None,
                "context": None,
                "answers": [],
            }
        )
    for r in result:
        r["overlap"] = overlap(r["query"], t)
        r["gold_human_review"] = None
        r["condition_proxy"] = bool(QUAL.search(r["fact"] or ""))
    return result


def build(root, prior):
    base = root / "sources"
    target = root / "BUILD-431"
    target.mkdir(exist_ok=True)
    old = read(prior / "BUILD-317/corpus-local.json") + read(
        prior / "BUILD-401/source-local.json"
    )
    prior1 = read(
        prior.parent
        / "GEO-AUTONOMOUS-RD-001/BUILD-187/natural-corpus-private-local.json"
    )
    seen = {norm(r["title"]) for r in old + prior1}
    legacy = {
        r["family"].lower() for r in read(prior / "BUILD-301/by-family-local.json")
    }
    sizes = []
    index = defaultdict(list)

    def register(g):
        for x in g:
            index[x].append(len(sizes))
        sizes.append(len(g))

    for x in old + prior1:
        register(grams(x.get("text") or x["research_text"]))
    buckets = defaultdict(list)
    excluded = Counter()
    for item in read(base / "downloaded.json"):
        if "error" in item:
            continue
        g = item["group"]
        p = base / g / "pages" / item["path"]
        if file_hash(p) != item["sha256"]:
            raise ValueError("Snapshot changed")
        if g in ("DRCD", "CMRC"):
            docs = official(read(p), g)
        else:
            raw = p.read_text(encoding="utf-8-sig")
            slug = re.search(r"(?m)^slug:\s*(.+)$", raw)
            if slug and slug[1].strip().lower() in legacy:
                excluded["legacy_slug"] += 1
                continue
            x = project(raw)
            docs = [x] if x else []
        for title, t, qs in docs:
            if len(t) < 190 or FORBID.search(t) or not norm(title):
                excluded["filtered"] += 1
                continue
            buckets[g].append((title, t, qs, item["url"]))
    docs = []
    labels = {}
    for g, n in [("DRCD", 112), ("K8S", 70), ("MDN", 70), ("CMRC", 24)]:
        pool = buckets[g]
        random.Random(3407).shuffle(pool)
        count = 0
        for title, t, qs, url in pool:
            if count == n:
                break
            if norm(title) in seen:
                excluded["title"] += 1
                continue
            gs = grams(t)
            if not gs or any(
                num >= min(len(gs), sizes[key]) * 0.30
                for key, num in Counter(
                    k for word in gs for k in index.get(word, ())
                ).items()
            ):
                excluded["near"] += 1
                continue
            seen.add(norm(title))
            register(gs)
            key = g + "-" + fingerprint(title + t)[:16]
            entries = probes(qs, title, t)
            labels[key] = entries
            docs.append(
                {
                    "family": key,
                    "title": title,
                    "text": t,
                    "source": fingerprint(t),
                    "group": g,
                    "url": url,
                    "queries": [x["query"] for x in entries],
                    "partition": "legacy_dev"
                    if g == "CMRC"
                    else "source_transfer"
                    if g == "MDN"
                    else "family_test"
                    if count % 5 == 4
                    else "development",
                }
            )
            count += 1
    store(target / "articles-local.json", docs)
    store(target / "labels-local.json", labels)
    summary = {
        "groups": dict(Counter(d["group"] for d in docs)),
        "partitions": dict(Counter(d["partition"] for d in docs)),
        "queries": dict(Counter(x["origin"] for v in labels.values() for x in v)),
        "counts": dict(Counter(len(v) for v in labels.values())),
        "excluded": dict(excluded),
    }
    store(target / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("prior", type=Path)
    a = p.parse_args()
    build(a.root, a.prior)
