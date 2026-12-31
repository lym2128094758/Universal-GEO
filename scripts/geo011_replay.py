"""Rebuild all B prompts, then isolate each edit in B and in the fixed A control."""

import argparse

from scripts import geo011_ops as ops
from scripts.geo010_collect import marked, old
from scripts.geo010_screen import fold
from scripts.geo010b_run import blocks
from scripts.geo011_candidates import screen
from scripts.geo011_train import ROOT, features, project, read, require


def natural(q, k, pool, units):
    order = [x["key"] for x in old.rank(q, pool, None)["bm25"]]
    pairs = old.packed(units, pool, order, 256)[0][:5]
    return {
        "parts": {str(i): v for i, (_, v) in enumerate(pairs, 1)},
        "target": [
            str(i) for i, (doc, _) in enumerate(pairs, 1) if doc.startswith(k + ".")
        ],
        "rank": next((i for i, n in enumerate(order, 1) if n.startswith(k + ".")), 0),
        "used": sum(units.count(v) for _, v in pairs),
    }


def quality(s, t, f, op, v):
    if fold(t) == fold(s):
        return "LAYOUT_ONLY"
    if op == "I" and v not in ("v4", "v5"):
        return "UNVERIFIED_TERM"
    if op == "P" and v == "v1":
        adjacent = ops.bind(s[f.end :])
        if not adjacent or adjacent[0].start or adjacent[0].subject != f.subject:
            return "IMPLICIT_SECOND_SUBJECT"
    if op == "D" and f.start and f.subject not in s[: f.start]:
        return "UNCONFIRMED_SUBJECT"
    if op == "T" and v == "v1":
        return "PARTIAL_TIME_EMPHASIS"
    return "PASS"


def direct(s, t, f, op, v, visible):
    """A unique new label or a complete emphasis span within one target passage."""
    if fold(s) == fold(t):
        return "UNKNOWN"
    if op == "I":
        marker = t.splitlines()[-1] if v in ("v2", "v5") else t.splitlines()[0]
    elif op == "D" and v == "v1":
        marker = "**" + f.sentence + "**"
    elif op == "P" and v == "v5":
        marker = "【" + f.subject + "】"
    elif op == "A" and v == "v5":
        marker = "摘录：" + f.sentence
    else:
        marker = {
            ("v1", "P"): "- " + f.sentence,
            ("v2", "A"): "要点：",
            ("v2", "D"): "定义：",
            ("v3", "D"): "定义：",
            ("v4", "P"): "相关事实：",
            ("v4", "A"): "摘要：",
            ("v4", "D"): "释义：",
            ("v5", "D"): "▎" + f.sentence,
        }.get((v, op))
    if not marker or marker in s or t.count(marker) != 1:
        return "UNKNOWN"
    return str(int(any(marker in p for p in visible)))


def replay(write=False):
    docs, rows, good = screen(ops.VERSIONS)
    for v in ops.VERSIONS:
        project("offers_" + v + ".csv", [r for r in rows if r["version"] == v], write)
    text = {k: d["text"] for k, d in docs.items()}
    require(len(set(text.values())) == len(text) == 160, "articles")
    units = old.tokenizer_units()
    pool = blocks(text, units)
    keys = {
        (r["family"], int(r["q"])): r["request"]
        for r in read(ROOT / "core-research010b/scores.csv")
        if r["arm"] == "B"
    }
    aliases = {}

    def code(prefix, obj):
        return aliases.setdefault((prefix, obj), prefix + str(len(aliases) + 1))

    def observe(q, z, arm):
        require(z and 0 < z["used"] <= (256 if arm == "B" else 1280), "pack")
        parts = z["parts"]
        prompt, spec = marked(q, parts)
        key = old.fingerprint(spec)
        visible = tuple(parts[i] for i in z["target"])
        return (
            {
                "input_id": code("X", (prompt, key)),
                "target_id": code("T", visible),
                "present": int(bool(visible)),
                "rank": z["rank"],
                "used": z["used"],
                "sources": len(parts),
                "cover": features(q, list(parts.values()), z["used"])["all_cover"],
            },
            visible,
            key,
        )

    base = []
    matrix = []
    for z in old.design():
        k = z["family"]
        edits = [(v, op, t, f) for (v, fam, op), (t, f) in good.items() if fam == k]
        for i, q in enumerate(docs[k]["questions"], 1):
            for arm in ("B", "A") if edits else ("B",):
                before = (
                    natural(q, k, pool, units)
                    if arm == "B"
                    else old.make_parts(q, text, k, text[k], z["position"], arm, units)
                )
                pre, original, key = observe(q, before, arm)
                if arm == "B":
                    if z["order"] <= 120:
                        require(keys[k, i] == key, "B request mismatch")
                    base.append(
                        {"family": k, "q": i, "matched": int(z["order"] <= 120)} | pre
                    )
                for v, op, t, f in edits:
                    after = old.make_parts(q, text, k, t, z["position"], arm, units)
                    if arm == "A":
                        require(
                            before["owners"] == after["owners"]
                            and all(
                                after["parts"][n] == part
                                for n, part in before["parts"].items()
                                if n not in before["target"]
                            ),
                            "competitors",
                        )
                    post, visible, _ = observe(q, after, arm)
                    changed = int(pre["input_id"] != post["input_id"])
                    delta = int(original != visible)
                    status = quality(text[k], t, f, op, v)
                    matrix.append(
                        {
                            "version": v,
                            "family": k,
                            "q": i,
                            "arm": arm,
                            "op": op,
                            "parent": ops.PARENTS[op],
                            "body_id": code("E", (k, t)),
                            "quality": status,
                            "start": f.start,
                            "end": f.end,
                            "article_len": len(text[k]),
                            "sentence_len": len(f.sentence),
                            "limits": len(f.limits),
                            "times": len(f.times),
                            "cost": len(t) - len(text[k]),
                            "before_sentence": int(
                                any(f.sentence in p for p in original)
                            ),
                            "after_sentence": int(
                                any(f.sentence in p for p in visible)
                            ),
                            "direct": direct(text[k], t, f, op, v, visible),
                            "input_changed": changed,
                            "target_changed": delta,
                            "effective": int(bool(changed and delta and visible)),
                            "proxy_presence": post["present"] - pre["present"],
                            "proxy_cover": post["cover"] - pre["cover"],
                            "citation_gain": "UNKNOWN",
                            "semantic_support": "UNKNOWN",
                        }
                        | {"base_" + a: b for a, b in pre.items()}
                        | post
                    )
        if z["order"] % 40 == 0:
            print("replayed", z["order"], flush=True)
    project("baseline.csv", base, write)
    project("matrix.csv", matrix, write)
    from scripts.geo011_verify import replay as summarize

    project(
        "replay.json", summarize({z["family"]: z["order"] for z in old.design()}), write
    )
    print(len(base), len(matrix))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    replay(p.parse_args().export)
