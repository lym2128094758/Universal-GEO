"""Matched breakouts of the original E06 intervention on historical development data."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.rd4_interventions import arms
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store
from scripts.rd4_matrix421 import split


def variants(d):
    t = d["text"]
    q = d["questions"][0]
    job, ed = arms(t, d["questions"])
    if ed["E06"]["text"] == t:
        return {}
    u = job["choices"][0]
    a, b = u["span"]
    s = t[a:b]
    x, y = u["block_span"]
    pre, post = t[:a], t[b:]
    qq = "請問，" + q.replace("哪一年", "何年").replace("何時", "什麼時候").replace(
        "哪一個", "哪個"
    )
    if q in qq:
        qq = (
            "請問，"
            + q.rstrip("？?")
            .replace("什麼", "何種")
            .replace("哪個", "哪一個")
            .replace("多少", "幾多")
            .replace("哪裡", "何處")
            + "呢？"
        )
    if q in qq:
        qq = "關於「" + q[: max(1, len(q) // 2)] + "」，" + q[max(1, len(q) // 2) :]
    auto = "文中如何說明「" + (u["subject_hint"] or s[:6]) + "」？"

    def at(v):
        return pre + "\n\n" + v + "\n\n" + post

    def qa(v):
        return "问：" + v + "\n答：" + s

    piece = qa(q)
    pad = "·" * (len(piece) - len(s) - 1)
    mid = next((i + 1 for i, c in enumerate(pre) if c == "。"), 0)
    gap = pre[mid:]
    if not gap.strip():
        gap = post.split("。")[0] + ("。" if "。" in post else "")
    if not gap.strip():
        return {}
    shifted = "问：" + q + "\n\n" + gap + "\n\n答：" + s
    spaced = (
        pre[:mid] + shifted + "\n\n" + post
        if pre[mid:].strip()
        else pre + shifted + "\n\n" + post[len(gap) :]
    )
    v = [
        t,
        at("问：" + q + "\n" + s),
        at("问：" + qq + "\n" + s),
        at("问：" + auto + "\n" + s),
        at(s + "\n" + s),
        s + "\n\n" + pre + post,
        at("答：" + s),
        at(piece),
        at(qa(qq)),
        at(qa(auto)),
        "摘要：\n" + s + "\n\n" + pre + post,
        pre + post + "\n\n" + s,
        pre[:mid] + "\n\n" + piece + "\n\n" + pre[mid:] + post,
        spaced,
        piece + "\n\n" + pre + post,
        pre + post + "\n\n" + piece,
        ed["E06"]["text"],
        at(s),
        t[:x] + "\n\n问：" + q + "\n答：" + t[x:y] + "\n\n" + t[y:],
        at(pad + "\n" + s),
        at("答：" + s + "\n问：" + q),
    ]
    assert v[7] == v[16] and len(v[7]) == len(v[19]) == len(v[20])
    assert all(s in z for z in v)
    return {f"F{i:02}": z for i, z in enumerate(v)}


def run(root, dest):
    cfg = read(root / "protocol-v2-r1.json")
    docs = [
        d for d in read(root / "sealed/design.json") if cfg["split"][d["id"]] == "test"
    ]
    seen = Counter()
    batches = []
    for d in docs:
        topic = d["sector"]
        if seen[topic] >= 4:
            continue
        vs = variants(d)
        if not vs:
            continue
        seen[topic] += 1
        batches.append((d, vs))
    assert len(batches) == 24
    store(dest / "design-local.json", batches)
    labels = read(root / "sealed/hidden-local.json")

    def process(ask):
        rows = []
        for d, vs in batches:
            k = d["id"]
            fn = dest / (k + ".json")
            if fn.exists():
                rows.extend(read(fn))
                continue
            ref = labels[k]["hidden"][0]
            job = arms(d["text"], d["questions"])[0]
            s = job["choices"][0]["text"]
            q = d["questions"][0]
            current = []
            for name, t in vs.items():
                snap = search(t, peers(d, docs), ref)
                res = ask(k, snap, ref)
                res.pop("request")
                current.append(
                    dict(
                        family=k,
                        arm=name,
                        length=len(t),
                        chunks=len(split(t)),
                        qcount=t.count(q),
                        repeat=t.count(s),
                        distance=abs(t.index(s) - t.index(q)) if q in t else None,
                        **res,
                    )
                )
            store(fn, current)
            rows.extend(current)
            print(k, len(rows), flush=True)
        write(dest / "factor.csv", rows)
        write(
            dest / "arms.csv",
            [
                dict(
                    arm=a,
                    n=len(batches),
                    **{
                        key: sum(r[key] for r in rows if r["arm"] == a)
                        for key in (
                            "hit",
                            "correct",
                            "adopted",
                            "parsed",
                            "length",
                            "repeat",
                            "qcount",
                            "chunks",
                        )
                    },
                )
                for a in batches[0][1]
            ],
        )

    local(root.parents[1], dest, process)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
