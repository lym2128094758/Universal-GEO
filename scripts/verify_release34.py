"""Verify local review archives without extracting or running their contents.

Use python -I -S scripts/verify_release34.py BUNDLE.zip --sha256 TRUSTED_DIGEST
The optional outer digest must come from a separately trusted record.
"""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def members(z):
    names = set()
    for info in z.infolist():
        name = info.filename
        key = name.rstrip("/").casefold()
        check(
            key
            and key not in names
            and "\\" not in name
            and ":" not in name
            and not name.startswith("/")
            and ".." not in PurePosixPath(name).parts,
            "ambiguous member",
        )
        names.add(key)
    check(z.testzip() is None, "ZIP CRC mismatch")
    return {x.filename for x in z.infolist() if not x.is_dir()}


def manifest(z):
    names = members(z)
    content = z.read("SHA256SUMS.txt").decode("utf-8-sig")
    names.remove("SHA256SUMS.txt")
    for line in content.splitlines():
        sha, _, name = line.partition("  ")
        check(name in names, "duplicate or unknown entry")
        names.remove(name)
        check(digest(z.read(name)) == sha, "manifest digest mismatch")
    check(not names, "missing digest")


def csv_rows(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))


def check_history(raw):
    replay = json.loads(raw)
    records = replay["records"]
    check(
        len(records)
        == len({x["trace"] for x in records})
        == replay["candidates"]
        == 112,
        "duplicate or missing trace",
    )
    check(
        replay["ledger_rows"] == 460
        and sum(x["requests"] for x in records) == replay["requests"] == 141,
        "history totals",
    )
    check(
        Counter(x["kind"] for x in records)
        == replay["method"]
        == {"DIRECT": 63, "PATCHES": 49},
        "method counts",
    )
    check(
        all(
            x["byte_match"] is True
            and x["publication"] is False
            and x["reuse_for_new_article"] is False
            and "responses" not in x
            for x in records
        ),
        "history scope",
    )
    return len(records)


def check_drift(z):
    prefix = "复核证据/024/留出复核/"
    summary = json.loads(z.read(prefix + "summary.json"))
    for name in ("traces.csv", "groups.csv"):
        check(
            digest(z.read(prefix + name)) == summary["sha256"][name],
            "drift source changed",
        )
    rows = csv_rows(z.read(prefix + "traces.csv"))
    groups = csv_rows(z.read(prefix + "groups.csv"))
    check(
        len(rows) == summary["method_rows"] == 7280
        and len(groups) == summary["groups"] == 182,
        "drift denominators",
    )
    by_group = Counter(
        (r["method"], r["noise"], r["pattern"], r["effect"]) for r in rows
    )
    for group in groups:
        key = tuple(group[k] for k in ("method", "noise", "pattern", "effect"))
        check(
            by_group.pop(key, None) == int(group["trials"]) == 40,
            "drift group mismatch",
        )
    check(not by_group, "unreported group")
    check(
        len({(x["seed"], x["method"], x["pattern"], x["effect"]) for x in rows})
        == len(rows),
        "duplicate drift trace",
    )
    hits = [r for r in rows if r["outcome"] == "hit"]
    pooled = summary["pooled_method_counts"]
    check(
        len(hits) == pooled["detected"]
        and sum(r["outcome"] == "miss" for r in rows) == pooled["misses"],
        "drift counts",
    )
    for metric, key in [("first", "first_quiet"), ("terminal", "terminal_quiet")]:
        check(sum(bool(r[key]) for r in hits) == pooled[metric], "recovery counts")
    check(pooled["terminal"] + pooled["right_censored"] == len(hits), "censoring")
    return len(rows)


def verify(path, expected=None):
    data = path.read_bytes()
    if expected is not None:
        check(
            digest(data) == expected.lower(), "outer file differs from trusted record"
        )
    with ZipFile(io.BytesIO(data)) as z:
        manifest(z)
        rev = z.read("SOURCE_COMMIT.txt").decode("ascii").strip()
        check(re.fullmatch("[0-9a-f]{40}", rev), "source identity")
        for name in z.namelist():
            if not name.endswith((".zip", ".xlsx")):
                continue
            with ZipFile(io.BytesIO(z.read(name))) as nested:
                names = members(nested)
                if name.endswith("universal-geo.zip"):
                    check(
                        nested.comment.decode("ascii") == rev
                        and "src/geo/studio/api.py" in names,
                        "source revision mismatch",
                    )
                if name.endswith("独立复现.zip"):
                    package = json.loads(nested.read("files.json"))
                    check(
                        set(package) == names - {"files.json"}
                        and all(
                            digest(nested.read(k)) == v for k, v in package.items()
                        ),
                        "study contents",
                    )
                    lock = json.loads(nested.read("reproduction/lock.json"))
                    frozen = lock["code"]["source_sha256"]
                    check(
                        len(frozen) == 56
                        and all(
                            package["runtime/" + k] == v for k, v in frozen.items()
                        ),
                        "study runtime",
                    )
        check(
            {"16_完整脱敏源码/universal-geo.zip", "复核证据/019/独立复现.zip"}
            <= set(z.namelist()),
            "required package missing",
        )
        return {
            "commit": rev,
            "sha256": digest(data),
            "outer_digest_checked": expected is not None,
            "files": len(z.namelist()),
            "history": check_history(z.read("复核证据/018/逐稿回放.json")),
            "drift_rows": check_drift(z),
        }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("--sha256")
    args = cli.parse_args()
    print(json.dumps(verify(args.bundle, args.sha256), indent=2))
