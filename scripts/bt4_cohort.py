"""Freeze a local-only CMRC title panel. No answer is exposed to feature extraction."""

import hashlib
import re
import sys
from pathlib import Path

from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_sources431 import FORBID


def normalize(s):
    return re.sub(r"\W+", "", s).casefold()


def grams(s):
    t = normalize(s)
    return {t[i : i + 5] for i in range(len(t) - 4)}


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def choose(data, known, n):
    by = {}
    for d in data:
        title = normalize(d["title"])
        if title:
            by.setdefault(title, []).extend(d["paragraphs"])
    previous = [grams(s) for s in known]
    seen = set()
    for title in sorted(by, key=lambda t: digest("BT004-4169|" + t)):
        blocks = {}
        qs = []
        for p in by[title]:
            text = p["context"].strip()
            if text:
                blocks[text] = True
            qs.extend(x["question"].strip() for x in p["qas"])
        source = "\n\n".join(blocks)
        questions = list(dict.fromkeys(q for q in qs if 4 <= len(q) <= 100))
        if (
            len(questions) < 2
            or not 200 <= len(source) <= 3200
            or FORBID.search(source)
            or any(normalize(q) in seen for q in questions[:2])
        ):
            continue
        g = grams(source)
        if not g or any(
            len(g & h) >= 0.30 * min(len(g), len(h)) for h in previous if h
        ):
            continue
        previous.append(g)
        seen.update(map(normalize, questions[:2]))
        yield {"title": title, "text": source, "questions": questions[:2]}
        n -= 1
        if not n:
            return
    raise ValueError("insufficient unique titles")


def main(o):
    old = o.parent / "GEO-CORE-BREAKTHROUGH-003"
    history = [
        d
        for k in ("dev48", "review152")
        for d in read(next(old.glob("10_*/" + k + ".json")))
    ]
    p = o.parent / "GEO-REAL-001/raw/cmrc/squad-style-data/cmrc2018_train.json"
    f = next(o.glob("31_*"))
    records = list(choose(read(p)["data"], [d["text"] for d in history], 100))
    docs = [
        {
            "id": f"N{i:03}",
            "sector": "CMRC",
            "text": d["text"],
            "questions": d["questions"],
        }
        for i, d in enumerate(records, 1)
    ]
    manifest = {
        "source": "CMRC 2018 training split (local research projection)",
        "url": "https://github.com/ymcui/cmrc2018",
        "license": "CC BY-SA 4.0 per local LICENCE; local only",
        "license_hash": file_hash(p.parents[1] / "LICENCE"),
        "file_hash": file_hash(p),
        "sampling": "All blocks per normalized title. SHA256 BT004-4169 ordering. Length 200..3200, first two distinct 4..100 char questions. Reject 5-gram containment >=.30 against visible historical 200 and accepted titles. No answer-based filtering.",
        "scope": "New to BT004 rule development, not guaranteed new to earlier project or pretrained models. No comparison against sealed material.",
        "titles": [
            {
                "id": d["id"],
                "title_hash": digest(r["title"]),
                "source_hash": digest(d["text"]),
            }
            for d, r in zip(docs, records, strict=True)
        ],
    }
    freeze(
        f, {"manifest.json": manifest, "history.json": history, "external.json": docs}
    )
    freeze(
        next(o.glob("10_*")),
        {
            "protocol.json": {
                "seed": 4169,
                "source": file_hash(f / "external.json"),
                "version": "BT004-1",
                "arms": [f"G{i:02d}" for i in range(10)],
                "primary": "paired complete original query proof count per family",
                "secondary": [
                    "strict citation only if observed",
                    "eligibility",
                    "review",
                    "no change",
                    "worst query",
                ],
                "rules": "No hidden labels for decision. Original fallback when unavailable, status explicit. All 100 titles, model arms first 12 in fixed hash order. Two-sided exact sign, family bootstrap and Holm across comparisons. Missing endpoints not scored. No production.",
                "model": "Qwen2.5-1.5B Q4_K_M, 4096 context",
                "budgets": [120, 256, 512, 1024, 2048],
                "cutters": ["fixed", "window", "paragraph", "heading", "semantic"],
            }
        },
    )
    print(len(history), len(docs), sum(len(d["text"]) for d in docs))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
