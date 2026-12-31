"""Restricted R1 scoring. Only answer keys for the two exact visible queries are decoded."""

import csv
import itertools
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

from geo.application import unified_competition as old
from scripts.geo001_recount import norm, verify_inputs
from scripts.geo009_run import (
    OUT,
    design,
    digest,
    fingerprint,
    lock,
    read,
    require,
    spec_for,
    validate_cached,
)
from scripts.reproduce_cngeo_metric125 import load_metrics

NA = "UNKNOWN"
CITE = re.compile(r"【来源\s*([1-5])】")
SENT = re.compile(r"[^。！？；!?;\n]+[。！？；!?;]?")


def answer_key(raw, text, question):
    # Select by full, escaped question before decoding its own answers.
    exact = json.dumps(question, ensure_ascii=False)
    pattern = (
        r'"question"\s*:\s*'
        + re.escape(exact)
        + r'\s*,\s*"id"\s*:\s*"[^"]*"\s*,\s*"answers"\s*:\s*'
    )
    matches = []
    for m in re.finditer(pattern, raw):
        left = raw.rfind('"context"', 0, m.start())
        if left < 0:
            continue
        context = json.JSONDecoder().raw_decode(
            raw[raw.index(":", left) + 1 :].lstrip()
        )[0]
        if context.strip() not in text:
            continue
        answers = json.JSONDecoder().raw_decode(raw, m.end())[0]
        matches.append(
            sorted({x["text"] for x in answers if x["text"] and x["text"] in context})
        )
    return matches[0] if len(matches) == 1 else []


def metrics(text):
    """Exactly the clean-character 07 denominator, including uncited sentences."""
    ss = [
        x[0].strip()
        for x in SENT.finditer(text.replace("\r\n", "\n").replace("\r", "\n").strip())
        if x[0].strip()
    ]
    sizes = [len(re.sub(r"\s+", "", CITE.sub("", s))) for s in ss]
    weights = [math.exp(-i / len(ss)) for i in range(len(ss))]
    total = sum(sizes)
    weighted = sum(n * w for n, w in zip(sizes, weights, strict=True))
    markers = Counter(CITE.findall(text))
    out = {}
    for i in "12345":
        attribution = position = 0.0
        for s, n, w in zip(ss, sizes, weights, strict=True):
            sources = set(CITE.findall(s))
            if i in sources:
                attribution += n / len(sources)
                position += w * n / len(sources)
        out[int(i)] = {
            "citation_count": float(markers[i]),
            "citation_share": markers[i] / max(1, sum(markers.values())),
            "word_share": attribution / total if total else 0.0,
            "position_word_share": position / weighted if weighted else 0.0,
        }
    return out, total


def score(j, response, refs, upstream):
    fields = [
        "match",
        "located",
        "strict",
        "target_cited",
        "share",
        "chars",
        "word",
        "position",
        "citations",
        "clean_chars",
    ]
    if response["status"] != "complete":
        return dict.fromkeys(fields, NA)
    a, s, q = (response["parsed"][n].strip() for n in ("answer", "source", "quote"))
    # Serialize the structured source next to the answer, before final punctuation.
    answer = CITE.sub("", a)
    marker = "".join(x[0] for x in CITE.finditer(s))
    content = re.sub(r"([。！？；!?;]*)\Z", lambda m: marker + m[1], answer, count=1)
    values, n = metrics(content)
    official = upstream(content, "clean")
    require(
        all(
            math.isclose(v, official[i][k], abs_tol=1e-12)
            for i, r in values.items()
            for k, v in r.items()
        ),
        "upstream discrepancy",
    )
    cited = set(CITE.findall(s))
    valid = bool(
        cited
        and cited <= j["parts"].keys()
        and not CITE.sub("", s).strip(" \t,，、;；")
    )
    located = {x for x in cited if valid and a and q and q in j["parts"][x]}
    target = set(j["target"])
    exact = any(norm(a) and norm(a) == norm(v) for v in refs)
    link = any(norm(a) == norm(v) and v in q for v in refs)

    def agg(k):
        return sum(values[int(i)][k] for i in target)

    return {
        "match": int(exact) if refs else NA,
        "located": int(bool(located)),
        "strict": int(bool(exact and link and located & target)) if refs else NA,
        "target_cited": int(bool(cited & target)),
        "share": agg("citation_share"),
        "chars": agg("word_share") * n,
        "word": agg("word_share"),
        "position": agg("position_word_share"),
        "citations": sum(int(r["citation_count"]) for r in values.values()),
        "clean_chars": n,
    }


def sensitivity(j, response, refs, upstream):
    """Post hoc only. Never change the frozen marker endpoint or infer a source."""
    if response["status"] != "complete":
        return dict.fromkeys(
            [
                "format",
                "explicit_id",
                "id_target",
                "id_located",
                "id_strict",
                "id_share",
                "id_chars",
                "id_word",
                "id_position",
                "quote_any",
                "quote_target",
                "quote_emphasis_only",
                "ref_link",
            ],
            NA,
        )
    raw = response["parsed"]
    s = raw["source"].strip()
    m = re.fullmatch(r"(资料)?([1-5])", s)
    fmt = (
        ("LABEL" if m[1] else "DIGIT")
        if m
        else "MARKER"
        if CITE.fullmatch(s)
        else "OTHER"
        if s
        else "EMPTY"
    )
    label = m[2] if m else CITE.fullmatch(s)[1] if fmt == "MARKER" else None
    converted = raw | {"source": "【来源" + label + "】" if label else s}
    rating = score(j, response | {"parsed": converted}, refs, upstream)
    q = raw["quote"].strip()
    a = raw["answer"].strip()
    pieces = [j["parts"][i] for i in j["target"]]
    quote_target = bool(q and any(q in t for t in pieces))
    return {
        "format": fmt,
        "explicit_id": label if label in j["parts"] else NA,
        "id_target": rating["target_cited"],
        "id_located": rating["located"],
        "id_strict": rating["strict"],
        "id_share": rating["share"],
        "id_chars": rating["chars"],
        "id_word": rating["word"],
        "id_position": rating["position"],
        "quote_any": int(bool(q and any(q in t for t in j["parts"].values()))),
        "quote_target": int(quote_target),
        "quote_emphasis_only": int(
            bool(
                q and not quote_target and any(q in t.replace("**", "") for t in pieces)
            )
        ),
        "ref_link": int(any(norm(a) == norm(v) and v in q for v in refs))
        if refs
        else NA,
    }


def write(name, entries):
    with (OUT / name).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(entries[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(entries)


def source(panel):
    path = (
        panel.parents[1] / "GEO-REAL-001/raw/cmrc/squad-style-data/cmrc2018_train.json"
    )
    require(
        digest(panel / "source.json")
        == read(panel / "protocol.json")["files"]["source.json"]
        and digest(path) == read(panel / "source.json")["source_hash"],
        "source pin",
    )
    return path.read_text(encoding="utf-8-sig")


def features(s, q):
    terms = set(itertools.pairwise(q))
    return [
        len(s),
        len(s.split("\n\n")),
        len(re.findall("[。！？]", s)),
        sum(x.isdigit() for x in s) / len(s),
        len(q),
        len(terms & set(itertools.pairwise(s))) / max(1, len(terms)),
    ]


def proxy(j, body, original, refs, q, op):
    units = [
        s.strip()
        for s in re.findall(r"[^。！？\n]+[。！？]?", original)
        if any(v in s for v in refs)
    ]
    parts = [j["parts"][i] for i in j["target"]]

    def plain(t):
        return t.replace("**", "")

    needle = units[0] if len(units) == 1 else ""
    full = int(any(needle in plain(s) for s in parts)) if needle else NA
    prior = plain(body).find(needle) if needle else -1
    terms = set(itertools.pairwise(q))
    visible = "".join(parts)
    spans = body.split("\n")
    from scripts.bt5_env import tokenizer_units

    chunks = tokenizer_units().chunks(body, 256, "paragraph")
    boundary = (
        int(not any(needle in plain(t) for t in chunks))
        if needle and prior >= 0
        else NA
    )
    mark = (
        spans[0]
        if op == "H"
        else body[: body.find("**", 2) + 2]
        if op == "E"
        else "问：" + q
        if op == "F"
        else ""
    )
    return {
        "target_in": int(bool(parts)),
        "edit_seen": int(any(mark in t for t in parts)) if mark else NA,
        "anchor": full,
        "split": boundary,
        "offset": prior if prior >= 0 else NA,
        "lexical": len(terms & set(itertools.pairwise(visible))),
        "ref_seen": int(any(v in plain(t) for t in parts for v in refs))
        if refs
        else NA,
    }


def export():
    work = Path(os.environ["GEO009_WORK"])
    panel = Path(os.environ["GEO009_PANEL"])
    require(
        read(OUT / "lock.json") == lock() == read(work / "frozen.json"), "version drift"
    )
    docs = {r["id"]: r for r in verify_inputs(panel)}
    phases = ("pilot", "main", "screen")
    plans = [r for phase in phases for r in read(work / (phase + "-plan.json"))]
    require(
        [{k: v for k, v in r.items() if k != "offers"} for r in plans] == design(),
        "cohort drift",
    )
    offers = []
    for r in plans:
        k = r["family"]
        for op, row in r["offers"].items():
            reasons = row["reasons"]
            require(
                bool(row["eligible"]) == (not reasons)
                and (not row["eligible"] or row["proof"] and row["generated"]),
                "unverified draft",
            )
            offers.append(
                {
                    "family": k,
                    "order": r["order"],
                    "phase": r["phase"],
                    "op": op,
                    "parent": {"H": "0011", "E": "0009", "F": "0003"}[op],
                    "generated": row["generated"],
                    "eligible": row["eligible"],
                    "reversible": row["proof"],
                    "cost": row["cost"],
                    "first": reasons[0] if reasons else "PASS",
                    "all": "|".join(reasons) or "PASS",
                }
            )
    raw = source(panel)
    upstream = load_metrics(
        panel.parents[1] / "GEO-REAL-001/BUILD-125/07_compute_visibility_metrics.py"
    )["parse_answer_metrics"]
    for text in [
        "甲【来源1】。乙【来源1】【来源2】。",
        "甲【来源1】【来源1】【来源2】。",
        "无来源。",
        "【来源3】",
        "",
        "甲【来源2】；乙无引。",
    ]:
        a, _ = metrics(text)
        require(
            all(
                math.isclose(a[i][z], upstream(text, "clean")[i][z], abs_tol=1e-12)
                for i in a
                for z in a[i]
            ),
            "07 fixture",
        )
    by = {z["family"]: z for z in plans}
    jobs = [j for phase in phases for j in read(work / (phase + "-jobs.json"))]
    home = work / "answers"
    require(
        {p.stem for p in home.glob("*.attempt")} == {r["key"] for r in jobs}
        and len(jobs) <= 1920,
        "unmatched attempts",
    )
    ledger = []
    markers = []
    features_table = []
    ids = {}
    answer_ids = {}
    original = {}
    raw_fields = {}
    seen_features = set()
    for j in jobs:
        k, n, op, arm, key = (j[x] for x in ("family", "q", "op", "arm", "key"))
        doc = docs[k]
        s = doc["text"]
        require(n in (1, 2) and by[k]["order"] <= 120, "out of scope")
        q = doc["questions"][n - 1]
        refs = answer_key(raw, s, q)
        prompt, spec = spec_for(q, j["parts"])
        require(
            prompt == j["prompt"]
            and spec == j["spec"]
            and key == fingerprint(spec)
            and (home / (key + ".attempt")).read_text(encoding="ascii") == key,
            "wrong request",
        )
        target = [str(i + 1) for i, d in enumerate(j["owners"]) if d == k]
        require(target == j["target"], "target drift")
        if op == "O":
            original[k, n, arm] = j
        base = original[k, n, arm]
        if arm == "A":
            require(
                len(set(j["owners"])) == 5
                and j["owners"] == base["owners"]
                and target == [str(by[k]["position"])]
                and all(
                    base["parts"][i] == v
                    for i, v in j["parts"].items()
                    if i not in target
                ),
                "fixed pack drift",
            )
        else:
            require(j["used"] <= 256, "natural budget")
        body = s if op == "O" else by[k]["offers"][op]["body"]
        require(op == "O" or by[k]["offers"][op]["eligible"], "unadmitted")
        cache = home / (key + ".json")
        response = (
            validate_cached(read(cache), spec)
            if cache.is_file()
            else {"status": "RESERVED"}
        )
        first = key not in ids
        rid = ids.setdefault(key, len(ids))
        if response["status"] == "complete":
            a = response["parsed"]["answer"]
            aid = answer_ids.setdefault((k, n, a), len(answer_ids))
        else:
            aid = NA
        if (k, n) not in seen_features:
            seen_features.add((k, n))
            features_table.append(
                {
                    "family": k,
                    "q": n,
                    **dict(
                        zip(
                            (
                                "chars",
                                "paragraphs",
                                "sentences",
                                "digit_fraction",
                                "question_chars",
                                "overlap",
                            ),
                            features(s, q),
                            strict=True,
                        )
                    ),
                }
            )
        trace = proxy(j, body, s, refs, q, op)
        rating = score(j, response, refs, upstream)
        label = old.score_candidates(
            old.Context(s, tuple(doc["questions"])), body, len(body) - len(s)
        )
        entry = {
            "family": k,
            "q": n,
            "arm": arm,
            "op": op,
            "order": by[k]["order"],
            "rank": j["rank"] or NA,
            "sources": len(j["parts"]),
            "target": "|".join(target) or "OUT",
            "used": j["used"],
            "request": rid,
            "prompt_changed": int(j["key"] != base["key"]),
            "answer": aid,
            "status": response["status"],
            "attempt": int(first),
            "tokens": (response.get("usage") or {}).get("total_tokens", NA)
            if first
            else 0,
            "seconds": round(response["seconds"], 5)
            if first and "seconds" in response
            else NA
            if first
            else 0,
            "rule_score": label,
            "reference_bound": int(bool(refs)),
            **trace,
            **rating,
            "correct": NA,
            "complete": NA,
            "semantic_support": NA,
            "causal": NA,
        }
        markers.append(
            {col: entry[col] for col in ("family", "q", "arm", "op", "request")}
            | sensitivity(j, response, refs, upstream)
        )
        ledger.append(entry)
        raw_fields[k, n, arm, op] = entry
    require(len(raw_fields) == len(jobs), "duplicate slot")
    write("offers.csv", offers)
    write("ledger.csv", ledger)
    write("features.csv", features_table)
    write("marker_audit.csv", markers)
    print("paired slots", len(ledger), Counter((r["arm"], r["status"]) for r in ledger))
    for r in ledger:
        print(
            *(
                r[f]
                for f in (
                    "family",
                    "q",
                    "arm",
                    "op",
                    "rank",
                    "target",
                    "edit_seen",
                    "match",
                    "located",
                    "strict",
                    "citations",
                    "share",
                    "anchor",
                )
            )
        )


if __name__ == "__main__":
    export()
