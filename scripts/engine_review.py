"""Local-only anonymous case builder and explicit import into an isolated Studio test store."""

import argparse
import json
import random
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.review2 import ARCHIVE, POOLS
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze


def make(mvp, prior, out):
    raw = next(mvp.glob("27_*.html")).read_text(encoding="utf8")
    allrows = json.loads(
        raw.split("<script type=application/json id=data>")[1].split("</script>")[0]
    )
    rows = allrows[21:]
    refs = read(prior / "BUILD-431/labels-local.json")
    historic = read(mvp / "audit/cards-local.json")
    rng = random.Random(31033)
    seen = set()
    cards = []
    log = []

    def add(x, a, b, reason):
        body = x["body"]
        a = a or body
        b = b or body
        k = fingerprint(json.dumps([body, *sorted([a, b])]))
        if a == b or k in seen:
            return
        seen.add(k)
        a_first = bool(rng.getrandbits(1))
        key = fingerprint("engine-blind-v1" + k)[:16]
        evidence = [
            r["fact"]
            for r in refs.get(x["id"], [])[:2]
            if r.get("fact") and r["fact"] in body
        ]
        if not evidence:
            evidence = [body[: min(160, len(body))]]
        cards.append(
            {
                "id": key,
                "source": body,
                "A": a if a_first else b,
                "B": b if a_first else a,
                "questions": x["questions"][:2],
                "evidence": evidence,
            }
        )
        log.append({"id": key, "reason": reason, "first": a_first, "family": x["id"]})

    for x in rows:
        for v in x["v"]:
            if v["name"].startswith("A5") and v["status"].startswith("SHADOW_REVIEW"):
                add(x, v.get("body"), None, "self")
            if v["name"].startswith("追加") and v["status"] == "REVIEW_REQUIRED":
                add(x, v.get("body"), None, "extra")
    z = historic[1]
    add(
        {"body": z["source"], "id": z["family"], "questions": z["queries"]},
        z["draft"]["text"],
        None,
        "H02",
    )
    for reason in ("short_win", "short_loss", "geo_win", "system_win", "drift"):
        n = 0
        for x in rows:
            if n >= 6 or len(cards) >= 40:
                break
            by = {v["name"].split(" ")[0]: v for v in x["v"]}
            u, v, w = [by[a] for a in ("A3", "A2", "A5")]
            rule = {
                "short_win": u["rank"] > 0,
                "short_loss": u["rank"] < 0,
                "geo_win": v["rank"] > w["rank"],
                "system_win": v["rank"] < w["rank"],
                "drift": v["status"] == "BLOCKED",
            }
            if not rule[reason]:
                continue
            start = len(cards)
            if reason.startswith("short"):
                add(x, u.get("body"), None, reason)
            else:
                add(x, v.get("body"), w.get("body"), reason)
            n += int(len(cards) > start)
    rng.shuffle(cards)
    freeze(out, {"cards-local.json": cards, "assignment-local.json": log})
    return len(cards)


def import_cards(store, rows):
    # Called by the explicit local rehearsal only; no production bootstrap.
    if not store.engine.url.database.startswith("geo_test_"):
        raise PermissionError()
    n = 0
    with store.engine.begin() as conn:
        scoped = store.bind(conn)
        for x in rows:
            if (
                set(x) != {"id", "source", "A", "B", "questions", "evidence"}
                or x["A"] == x["B"]
            ):
                raise ValueError("invalid card")
            key = x["id"]
            facts = []
            for s in x["evidence"]:
                i = x["source"].index(s)
                facts.append({"quote": s, "start": i, "end": i + len(s)})
            a = {
                "source": x["source"],
                "candidate": "候选 A\n" + x["A"] + "\n\n候选 B\n" + x["B"],
                "question": "\n".join(x["questions"])
                + "\n请在理由中分别记录 A 与 B 的完整性、可读性、修改必要性和偏好。",
                "facts": facts,
            }
            old = scoped.read(ARCHIVE, "rv_item", key)
            if old:
                if old[0]["body"] != a:
                    raise ValueError("card drift")
                continue
            scoped.save(
                ARCHIVE,
                "rv_index",
                key,
                {"pool": POOLS[0], "ref": key, "prediction": None},
            )
            scoped.save(ARCHIVE, "rv_item", key, a)
            n += 1
    return n


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("mvp", "prior", "out"):
        p.add_argument(k, type=Path)
    print(make(**vars(p.parse_args())))
