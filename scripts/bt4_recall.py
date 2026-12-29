"""Independent local candidate retrieval. No labels or decisions."""

import re
import sys
from pathlib import Path
from time import monotonic

import numpy as np

from geo.build_strategy import fingerprint
from scripts.bt2_environment import model_provider
from scripts.rd2_audit225 import read, store


def run(o):
    import jieba

    f = next(o.glob("06_*")) / "retrieval"
    f.mkdir(exist_ok=True)
    provider, meta = model_provider(next((o.parent / "GEO-ENGINE-V4").glob("22_*")))
    for doc in read(next(o.glob("31_*/history.json")))[:48]:
        s = doc["text"]
        qs = doc["questions"]
        p = f / (doc["id"] + ".json")
        key = fingerprint(str((meta, jieba.__version__, qs, s, "sentence-1")))
        if p.exists() and read(p)["key"] == key:
            continue
        start = monotonic()
        spans = [
            m.span() for m in re.finditer(r"[^。！？\n]+[。！？]?", s) if m[0].strip()
        ]
        texts = qs + [s[a:b] for a, b in spans]
        v = np.asarray(provider.embed_texts(texts))
        w = [{z for z in jieba.lcut(t) if len(z) > 1} for t in texts]
        rows = []
        for j in range(2):
            sim = v[2:] @ v[j]
            overlap = [len(w[j] & x) / max(1, len(w[j] | x)) for x in w[2:]]
            rows.append(
                {
                    name: [
                        spans[i]
                        for i in np.argsort(-np.array(arr), kind="stable")[:3]
                        if arr[i] > 0
                    ]
                    for name, arr in (("jieba", overlap), ("bge", sim))
                }
            )
        store(
            p,
            {
                "key": key,
                "model": meta,
                "jieba": jieba.__version__,
                "rows": rows,
                "elapsed": monotonic() - start,
            },
        )
        print(doc["id"], flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
