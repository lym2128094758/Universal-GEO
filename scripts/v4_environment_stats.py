"""Recount anonymous V4 environment cells, correcting within each endpoint and protocol."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from scripts.engine_v2_width import write
from scripts.engine_v3_stats import holm, paired
from scripts.v4_dense_panel import GENERATE, MODELS, MODES


def table(file):
    with file.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def compare(rows, modes, size, endpoint, parsed=False):
    g = defaultdict(dict)
    for r in rows:
        group = g[r["mode"]]
        key = r["family"], r["arm"]
        if key in group:
            raise ValueError("duplicate")
        group[key] = r
    if set(g) != set(modes):
        raise ValueError("environment set")
    results = []
    families = None
    for name in modes:
        block = g[name]
        keys = sorted({k for k, _ in block})
        if families is None:
            families = keys
        if (
            families != keys
            or len(keys) != size
            or set(block) != {(k, a) for k in keys for a in ("A0", "V4", "A3")}
        ):
            raise ValueError("cohort")
        valid = [
            k
            for k in keys
            if not parsed or all(block[k, a]["parsed"] == "1" for a in ("V4", "A3"))
        ]
        v = [int(block[k, "V4"][endpoint]) for k in valid]
        b = [int(block[k, "A3"][endpoint]) for k in valid]
        diff = [a - c for a, c in zip(v, b, strict=True)]
        stat = (
            paired(diff)
            if diff
            else dict.fromkeys(
                ("n", "win", "loss", "tie", "delta", "low", "high", "p", "mde80")
            )
        )
        results.append(
            {
                "mode": name,
                "endpoint": endpoint,
                "parsed_only": int(parsed),
                "excluded": size - len(valid),
                "V4": sum(v),
                "A3": sum(b),
                "relative": sum(diff) / sum(b) if sum(b) else None,
                **stat,
                "holm": None,
            }
        )
    holm([r for r in results if r["p"] is not None])
    return results


def run(out):
    data = table(out / "v4-environments.csv")
    write(out / "v4-environment-pairs.csv", compare(data, MODES, 36, "hit"))
    for model in MODELS:
        f = out / f"v4-grid-{model}.csv"
        if not f.exists():
            continue
        rows = table(f)
        modes = GENERATE if model == MODELS[0] else ("GE-03", "GE-04")
        stats = []
        for endpoint in ("correct", "adopted"):
            for parsed in (False, True):
                stats.extend(compare(rows, modes, 6, endpoint, parsed))
        write(out / f"v4-grid-{model}-pairs.csv", stats)
        unique = [r for r in rows if r["first"] == "1"]
        if len(unique) != len({r["request"] for r in rows}):
            raise ValueError("request count")
        ledger = []
        for src in ("0", "1"):
            own = [r for r in unique if r["from_primary"] == src]
            ledger.append(
                {
                    "primary": src,
                    "requests": len(own),
                    "tokens": sum(int(r["tokens"]) for r in own),
                    "seconds": sum(float(r["seconds"]) for r in own),
                }
            )
        write(out / f"v4-grid-{model}-cost.csv", ledger)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
