"""Read-only reconstruction of V4-R1 from frozen choices and local raw receipts.

Do not distribute inputs or raw prompt hashes. The exported request labels are scoped
to one queue and have no text content or reversible relation to a cache filename.
"""

import argparse
import csv
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.studio.core002_patch import check
from geo.studio.rd4_workbench import RISK, SCOPE, draft_prompt, eligible
from scripts.rd4_matrix421 import split

SMALL = "qwen25_15b"
LARGE = "qwen3_8b"
ARMS = {
    "A0",
    "A3",
    "NO_OP",
    "V1",
    "V2",
    "V3",
    "V4",
    "combo",
    "common-A3",
    "common-V1",
    "common-V2",
    "common-V3",
    "common-V4",
    "common-rawE06",
    "common-rawGEO",
    "common-rawPlain",
    "learned",
    "rawE06",
    "rawGEO",
    "rawPlain",
    "rule-constrained",
    "rule-cvar",
    "rule-dro",
    "rule-lcb",
    "rule-lexicographic",
    "rule-mean",
    "rule-pareto",
    "rule-worst",
    "simple",
}


def require(valid, msg):
    if not valid:
        raise ValueError(msg)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate JSON field")
    return dict(pairs)


def read(file):
    return json.loads(file.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def save(file, data):
    require(data, "empty output")
    with file.open("w", encoding="utf8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def hash_file(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def canonical(value):
    return (
        unicodedata.normalize("NFC", value).strip().rstrip("。！？").strip().casefold()
    )


def parsed_text(raw, finish, keys):
    if finish != "stop":
        return None
    try:
        msg = json.loads(raw, object_pairs_hook=unique)
    except (TypeError, RecursionError, ValueError):
        return None
    return (
        msg
        if isinstance(msg, dict)
        and set(msg) == set(keys)
        and all(isinstance(v, str) for v in msg.values())
        else None
    )


def recalculate(raw, finish, snap, ref):
    """Do not call the trial's score() or grade(). Treat parsing failure as zero."""
    fields = parsed_text(raw, finish, ("answer", "quote", "source"))
    a, q, s = [(fields or {}).get(k, "").strip() for k in ("answer", "quote", "source")]
    fact = ref["fact"]
    require(
        fact and ref["answers"] and snap["condition"] == "ranked",
        "non-natural endpoint",
    )
    clean = lambda x: "".join(x.split())
    pool = [
        clean(v) for i, v in snap["parts"].items() if snap["roles"][i].startswith("T")
    ]
    hit = any(clean(fact) in j for j in pool)
    required = set(SCOPE.findall(fact))
    has_scope = any(clean(fact) in j and all(t in j for t in required) for j in pool)
    full = hit and (
        not ref.get("second_fact") or any(clean(ref["second_fact"]) in j for j in pool)
    )
    exact = bool(q and s in snap["parts"] and q in snap["parts"][s])
    target = exact and snap["roles"][s].startswith("T")
    correct = bool(
        canonical(a)
        and canonical(a) in {canonical(x) for x in ref["answers"]}
        and (not RISK.search(a) or RISK.search(fact))
    )
    supported = bool(correct and exact and canonical(a) in canonical(q))
    found = exact and fact in q and all(r in q for r in required)
    adopted = target and supported and found
    return {
        "parsed": int(fields is not None),
        "correct": int(correct),
        "named": int(bool(s)),
        "exact": int(exact),
        "target": int(target),
        "supported": int(supported),
        "fact": int(found),
        "adopted": int(adopted),
        "quote_without_use": int(exact and not supported),
        "attribution_error": int(bool(s) and not exact),
        "abstain": int(fields is not None and not any([s, q, a])),
        "hit": int(hit),
        "complete": int(full),
        "conditional": int(has_scope) if required else None,
        "used": snap["used"],
    }


def validate_cache(z, version, kind, text, limit, key):
    expected = digest(
        json.dumps([version, kind, text, limit, 137, 0], ensure_ascii=False)
    )
    require(
        expected == key == z["key"]
        and z["prompt"] == text
        and z["prompt_hash"] == digest(text),
        "request or prompt mismatch",
    )
    require(
        z["kind"] == kind
        and z["model_version"] == version
        and z["limit"] == limit
        and z["seed"] == 137
        and z["temperature"] == 0
        and z["constrained"] is True,
        "request settings changed",
    )
    usage = z["usage"]
    require(
        usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"]
        and min(usage["prompt_tokens"], usage["completion_tokens"]) >= 0,
        "usage mismatch",
    )
    require(math.isfinite(z["elapsed"]) and z["elapsed"] >= 0, "time mismatch")


class Receipts:
    def __init__(self, root, software):
        self.root = root
        self.versions = software["models"]
        self.rows = {}
        self.hashes = {}

    def get(self, key, model, kind, text, limit, family):
        require(re.fullmatch("[a-f0-9]{64}", key), "invalid receipt identifier")
        file = self.root / "cache" / (key + ".json")
        z = read(file)
        validate_cache(z, self.versions[model], kind, text, limit, key)
        require(z["assignment"] == family, "cross-family request reuse")
        self.hashes[key] = hash_file(file)
        if key not in self.rows:
            self.rows[key] = {
                "family": family,
                "model": model,
                "kind": kind,
                "rid": len(self.rows) + 1,
                "tokens": z["usage"]["total_tokens"],
                "elapsed": z["elapsed"],
                "stopped": int(z["finish"] == "stop"),
            }
        return z, self.rows[key]["rid"]


# Independent audit snapshots of the existing study manifests (not additional preregistration).
def frozen(root, n):
    require(
        tuple(
            hash_file(root / name) for name in ("software.json", "selection-lock.json")
        )
        == tuple(
            read(root.parent / "24_统计分析与独立复算/audit-pins-local.json")[str(n)]
        ),
        "study manifest drift",
    )
    software = read(root / "software.json")
    for base, pins in [
        (Path.cwd(), software["code"]),
        (root, software["study"]),
        (root / "sealed", read(root / "protocol-v2-r1.json")["inputs"]),
    ]:
        for name, value in pins.items():
            require(hash_file(base / name) == value, f"frozen file drift: {name}")
    prior = (
        root.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    require(software["models"] == read(prior), "model manifest mismatch")
    require(
        hash_file(next(root.parent.glob("18_*/fit/reward-model.json")))
        == software["reward"],
        "reward artifact mismatch",
    )
    docs = read(root / "sealed/design.json")
    labels = read(root / "sealed/hidden-local.json")
    keys = read(root / "sealed/keys-local.json")
    ids = {d["id"] for d in docs}
    expected_prefix = "N" if n == 260 else "X"
    require(
        ids == {f"{expected_prefix}{i:03}" for i in range(1, n + 1)} and len(docs) == n,
        "cohort cardinality",
    )
    require(
        set(keys) == set(labels) == ids
        and read(root / "protocol-v2-r1.json")["split"] == dict.fromkeys(ids, "test"),
        "cohort split",
    )
    for name, pins in [
        ("chosen", "selection-lock.json"),
        ("reference", "reference-lock.json"),
    ]:
        files = read(root / pins)
        require(set(files) == ids, "selection identity")
        for k, h in files.items():
            require(hash_file(root / name / (k + ".json")) == h, "selection file drift")
    for d in docs:
        refs = labels[d["id"]]
        require(
            [x["query"] for x in refs["design"]] == d["questions"]
            and len(d["questions"]) == 2
            and 1 <= len(refs["hidden"]) <= 2,
            "role mismatch",
        )
        require(
            all(
                x["origin"] == "DATASET_DRCD" and x["fact"] in d["text"]
                for x in refs["hidden"]
            ),
            "gold source mismatch",
        )
    return docs, labels, keys, software


def cohort(docs, model):
    counts = Counter()
    selected = []
    for d in docs:
        counts[d["sector"]] += 1
        if model == SMALL or counts[d["sector"]] <= 6:
            selected.append(d)
    return selected


def snapshot(d, docs, body, query):
    group = [z for z in docs if z["sector"] == d["sector"]]
    i = group.index(d)
    comps = {f"C{j}": group[(i + 1 + j) % len(group)]["text"] for j in range(2)}
    return retrieve(
        profile("GE-02", budget=256, competitor_count=2),
        query,
        split(body, "paragraph") | comps,
    )


def edits(a, b):
    if a == b:
        return 0
    return sum(
        max(y - x, v - u)
        for op, x, y, u, v in SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        if op != "equal"
    )


def ordinary(root, d, chosen, store):
    family = d["id"]
    t = d["text"]
    opts = eligible(t, d["questions"])
    pairs = read(root / "ordinary" / (family + ".json"))
    for k, kind, arm in [("A1", "plain", "rawPlain"), ("A2", "geo", "rawGEO")]:
        row = pairs[k]
        v = t
        if opts["choices"]:
            message = draft_prompt(opts, {"index": 0}, kind)
            raw, _ = store.get(row["request"], SMALL, kind, message, 256, family)
            value = parsed_text(raw["raw"], raw["finish"], ("text",))
            if value is not None:
                a, b = opts["choices"][0]["span"]
                v = t[:a] + value["text"] + t[b:]
        else:
            require(
                row["state"] == "NO_SLOT" and "request" not in row,
                "unexpected generation",
            )
        require(
            v == row["text"] == chosen["versions"][arm]
            and chosen["ordinary"][k] == row["state"],
            "ordinary reconstruction mismatch",
        )


def article(d, chosen, ref, store, root):
    k = d["id"]
    t = d["text"]
    variants = chosen["versions"]
    require(
        set(variants) == ARMS and variants["A0"] == variants["NO_OP"] == t,
        "missing or changed arm",
    )
    old = read(root / "reference" / (k + ".json"))
    require(all(variants[arm] == v for arm, v in old.items()), "reference mismatch")
    preview = chosen["preview"]
    require(
        preview["original"] == t and preview["questions"] == d["questions"],
        "selected version mismatch",
    )
    winner = next(r for r in preview["candidates"] if r["id"] == preview["selected_id"])
    require(
        winner["text"] == variants["V4"]
        and winner["eligible"]
        and not preview["authorized_for_save"],
        "recommendation mismatch",
    )
    eligible_texts = {r["text"] for r in preview["candidates"] if r["eligible"]}
    ordinary(root, d, chosen, store)
    rows = []
    memo = {}
    gates = {}
    for arm, v in variants.items():
        if arm.startswith("common-"):
            direct = variants[arm[7:]]
            require(
                v == (direct if direct in eligible_texts else t),
                "common eligibility mismatch",
            )
        if v not in memo:
            gate = list(check(t, v, d["questions"]))
            facts = ref["design"] + ref["hidden"]
            kept = sum(x["fact"] in v for x in facts)
            memo[v] = {
                "changed": int(t != v),
                "gate": gate[0],
                "wp13": gate[2],
                "fact_count": len(facts),
                "kept": kept,
                "all_kept": int(kept == len(facts)),
                "edit_chars": edits(t, v),
                "length": len(v),
                "readability": len(v) / max(1, len(re.findall(r"[。！？]", v))),
            }
            gates[v] = gate
        if arm in chosen["audits"]:
            require(chosen["audits"][arm] == gates[v], "frozen gate mismatch")
        rows.append({"family": k, "arm": arm, "source_length": len(t), **memo[v]})
    return rows


def answers(d, docs, labels, variants, store, model):
    k = d["id"]
    rows = read(store.root / model / (k + ".json"))
    refs = labels[k]["hidden"][: 2 if model == SMALL else 1]
    expected = {(j, a) for j in range(len(refs)) for a in variants}
    require(
        len(rows) == len(expected)
        and {(z["role"], z["arm"]) for z in rows} == expected,
        "duplicate, omitted or extra outcome",
    )
    memo = {}
    result = []
    for row in rows:
        role, arm = row["role"], row["arm"]
        t = variants[arm]
        if (role, t) not in memo:
            ref = refs[role]
            snap = snapshot(d, docs, t, ref["query"])
            msg = prompt(ref["query"], snap)
            z, rid = store.get(row["request"], model, "answer", msg, 165, k)
            scores = recalculate(z["raw"], z["finish"], snap, ref)
            memo[role, t] = (scores, row["request"], rid)
        scores, key, rid = memo[role, t]
        base = {"family": k, "arm": arm, "role": role, "changed": int(d["text"] != t)}
        require(
            row == base | scores | {"request": key},
            f"raw recount mismatch: {k} {role} {arm}",
        )
        fact = refs[role]["fact"]
        result.append(
            base
            | scores
            | {
                "rid": rid,
                "retained": int(fact in t),
                "full_support": int(scores["fact"] and scores["supported"]),
            }
        )
    return result


def run(source, out, mode, limit):
    require(
        mode in ("strict", "partial")
        and (limit is None or limit > 0 and mode == "partial"),
        "strict mode forbids a limit",
    )
    roots = [next(source.glob(k + "_*")) for k in ("22", "23")]
    require(
        not any(out.resolve().is_relative_to(p.resolve()) for p in roots),
        "frozen output path",
    )
    panels = [frozen(p, n) for p, n in zip(roots, [260, 40], strict=True)]
    for values, count in [
        ([d["text"] for docs, _, _, _ in panels for d in docs], 300),
        ([v["title"] for _, _, keys, _ in panels for v in keys.values()], 300),
        (
            [
                r["query"]
                for _, labels, _, _ in panels
                for g in labels.values()
                for r in g["design"] + g["hidden"]
            ],
            1087,
        ),
    ]:
        require(len(values) == len(set(values)) == count, "cross-cohort overlap")
    all_rows = []
    all_articles = []
    all_calls = []
    progress = []
    for i, (p, (docs, labels, _, software)) in enumerate(
        zip(roots, panels, strict=True)
    ):
        queue = "main" if i == 0 else "supplement"
        store = Receipts(p, software)
        jobs = {}
        for model in [SMALL, LARGE] if i == 0 else [SMALL]:
            members = cohort(docs, model)
            require(len(members) == (36 if model == LARGE else len(docs)), "strata")
            valid = {d["id"] for d in members}
            found = {f.stem for f in (p / model).glob("*.json")}
            require(found <= valid, "unexpected family")
            require(
                mode != "strict" or found == valid,
                f"incomplete {queue} {model}: {len(found)}/{len(valid)}",
            )
            jobs[model] = [z["id"] for z in members if z["id"] in found][
                : limit or None
            ]
            progress.append(
                {
                    "queue": queue,
                    "model": model,
                    "done": len(jobs[model]),
                    "expected": len(valid),
                }
            )
        for j, d in enumerate(docs):
            k = d["id"]
            if limit and j >= limit and not any(k in keys for keys in jobs.values()):
                continue
            chosen = read(p / "chosen" / (k + ".json"))
            for row in article(d, chosen, labels[k], store, p):
                all_articles.append({"queue": queue, **row})
            for model, keys in jobs.items():
                if k in keys:
                    for row in answers(
                        d, docs, labels, chosen["versions"], store, model
                    ):
                        all_rows.append({"queue": queue, "model": model, **row})
            if j % 25 == 0:
                print(queue, j + 1, len(store.rows), flush=True)
        for key, value in store.hashes.items():
            require(
                hash_file(p / "cache" / (key + ".json")) == value,
                "receipt drift during recount",
            )
        if mode == "strict":
            require(
                {f.stem for f in (p / "cache").glob("*.json")} == set(store.rows),
                "unlinked cache file",
            )
        all_calls.extend({"queue": queue, **row} for row in store.rows.values())
    require(all_rows, "no completed families")
    out.mkdir(parents=True, exist_ok=True)
    for name, data in [
        ("scores", all_rows),
        ("articles", all_articles),
        ("requests", all_calls),
        ("progress", progress),
    ]:
        save(out / f"trial-{name}.csv", data)
    print(mode, progress, "observations", len(all_rows), "requests", len(all_calls))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--mode", choices=["partial", "strict"], default="strict")
    parser.add_argument("--limit", type=int)
    run(**vars(parser.parse_args()))
