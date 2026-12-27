"""Development-only comparison. Future reference labels never enter planning."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_learning.methods import attribution
from geo.build_planning import plan
from geo.build_strategy import fingerprint
from geo.studio.candidate_review import review
from scripts.geo_research_runner import store
from scripts.rd2_evaluate271 import paired_interval, pieces, rank, read, shown

POLICIES = (
    "NO_OP",
    "GREEDY",
    "STATIC_CP_SAT",
    "ROLLING_H2",
    "ROLLING_H3",
    "BEAM_SEARCH",
    "A_STAR",
    "MEMOIZED_DP",
)


def clean(text):
    return "".join(text.split())


def pack(text, query):
    chunks = {
        f"T{i:05}": x for i, x in enumerate(pieces(text, "paragraph")) if x.strip()
    }
    ranking = rank(query, chunks, None)["bm25"]
    observed, used = shown(chunks, [x["key"] for x in ranking], 256)
    return chunks, dict(observed), used


def coverage(chunks, observed, reference):
    # In document order, mark the exact non-whitespace glyphs that arrived.
    # A later retrieved chunk must not silently fill a hole between two offsets.
    full = []
    mask = []
    for key, part in chunks.items():
        prefix = observed.get(key, "")
        if not part.startswith(prefix):
            raise ValueError("Retrieval span is not an exact prefix")
        n = len(clean(prefix))
        token = clean(part)
        full.append(token)
        mask.extend([True] * n + [False] * (len(token) - n))
    needle = clean(reference)
    if not needle:
        raise ValueError("Empty evidence")
    body = "".join(full)
    start = body.find(needle)
    if start < 0 or body.find(needle, start + 1) >= 0:
        return None
    return int(all(mask[start : start + len(needle)]))


def proxy(packed, query):
    q = clean(query)
    grams = {q[i : i + 2] for i in range(len(q) - 1)}
    if not grams:
        return None
    return sum(any(g in text for text in packed.values()) for g in grams)


def forecast(text, query, values):
    src = fingerprint(text)
    actions = []
    for key in ("H", "S"):
        if key in values and values[key] is not None and values["O"] is not None:
            actions.append(
                {
                    "id": key,
                    "cost": 1,
                    "gain": 100 * (values[key] - values["O"]) - 1,
                    "evidence": [src],
                    "queries": [fingerprint(query)],
                }
            )
    problem = {
        "actions": actions,
        "steps": 2,
        "budget": 2,
        "article": src,
        "authorized": [src],
        "queries": [fingerprint(query)],
    }
    traces = {}
    for name in POLICIES:
        result = plan(problem, name, node_limit=256, time_ms=500)
        traces[name] = {
            k: result[k]
            for k in ("operations", "nodes", "status", "gain", "cost", "elapsed_ms")
        }
    return traces


def replay(row):
    v = row["versions"]
    q = row["question"]
    texts = {"O": v["A0"], "M": v["A6"]}
    if v["A3"] != v["A0"]:
        texts["H"] = v["A3"]
    start = review(v["A0"], "markdown", [q], []) if "H" in texts else row["inspection"]
    split = next(
        (
            c
            for c in start["candidates"]
            if c["action"] == "RESEARCH_LAYOUT_SPLIT" and c["verdict"] == "PASS"
        ),
        None,
    )
    if split:
        texts["S"] = split["text"]
    packs = {k: pack(t, q) for k, t in texts.items()}
    estimates = {k: proxy(packs[k][1], q) for k in ("O", "H", "S") if k in packs}
    plans = forecast(texts["O"], q, estimates)
    # Only now permit comparison with the post-transition text and its label.
    if "H" in texts and split and texts["M"] != texts["H"]:
        p = split["patch"]
        at = p["start"]
        offset = at + len(texts["H"]) - len(texts["O"])
        if (
            texts["H"][:offset] + p["after"] + texts["H"][offset:] == texts["M"]
            and texts["H"][offset:] == texts["O"][at:]
        ):
            texts["HS"] = texts["M"]
            packs["HS"] = packs["M"]
    a, b = row["reference"]
    ref = texts["O"][a:b]
    obs = {}
    for k, (chunks, packed, used) in packs.items():
        if clean("".join(chunks.values())) != clean(texts[k]):
            raise ValueError("Chunk alignment failed")
        obs[k] = {
            "union": coverage(chunks, packed, ref),
            "single": int(any(clean(ref) in clean(body) for body in packed.values())),
            "used": used,
            "version": fingerprint(texts[k]),
        }
    for k, arm in (("O", "A0"), ("M", "A6")):
        if obs[k]["single"] != row["observations"][arm]["paragraph/256"]["visible"]:
            raise ValueError("Prior endpoint drift")
    for result in plans.values():
        path = "".join(result["operations"]) or "O"
        result["retained"] = path if path in obs else "O"
        result["unverified_path"] = path not in obs
    attr = None
    if "HS" in obs and all(x["union"] is not None for x in obs.values()):
        attr = attribution(
            {
                frozenset() if key == "O" else frozenset(key): obs[key]["union"]
                for key in ("O", "H", "S", "HS")
            }
        )
    return {
        "family": row["family"],
        "sector": row["sector"],
        "proxy": estimates,
        "observations": obs,
        "plans": plans,
        "attribution": attr,
        "source_split": split,
    }


def summarize(rows):
    pairs = [(r["observations"]["O"], r["observations"]["M"]) for r in rows]
    valid = [(x, y) for x, y in pairs if None not in (x["union"], y["union"])]
    diffs = [y["union"] - x["union"] for x, y in valid]
    summary = {
        "assigned": len(rows),
        "alignment_missing": len(rows) - len(valid),
        "union_before": sum(x["union"] for x, y in valid),
        "union_after": sum(y["union"] for x, y in valid),
        "union_delta_ci": paired_interval(diffs),
        "union_losses": diffs.count(-1),
        "union_wins": diffs.count(1),
        "restored_single_losses": sum(
            x["single"] > y["single"] and y["union"] == 1 for x, y in valid
        ),
        "policies": {},
    }
    for policy in POLICIES:
        selected = Counter(r["plans"][policy]["retained"] for r in rows)
        effects = []
        for r in rows:
            obs = r["observations"]
            x, y = obs["O"]["union"], obs[r["plans"][policy]["retained"]]["union"]
            if None not in (x, y):
                effects.append(y - x)
        summary["policies"][policy] = {
            "selected": dict(selected),
            "measured": len(effects),
            "wins": effects.count(1),
            "losses": effects.count(-1),
            "attempted_steps": sum(r["plans"][policy]["cost"] for r in rows),
            "unverified": sum(r["plans"][policy]["unverified_path"] for r in rows),
        }
    groups = [r["attribution"] for r in rows if r["attribution"]]
    summary["factorial_n"] = len(groups)
    if groups:
        summary["factorial_mean"] = {
            k: {a: sum(g[k][a] for g in groups) / len(groups) for a in groups[0][k]}
            for k in groups[0]
        }
    return summary


def main(root):
    out = root / "BUILD-279"
    out.mkdir(exist_ok=True)
    data = read(root / "BUILD-271/ledger.json")["jobs"]
    rows = [replay(x["result"]) for x in data.values()]
    if len(rows) != 123:
        raise ValueError("Incomplete assignment")
    store(out / "replay-private-local.json", rows)
    stats = summarize(rows)
    store(out / "aggregate.json", stats)
    print(stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
