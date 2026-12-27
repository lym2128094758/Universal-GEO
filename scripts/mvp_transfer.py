"""Exploratory loss screen. Selection never inspects the references or outcome scores."""

import argparse
import re
from pathlib import Path

from geo.studio.rd3_evidence import pairs
from scripts.rd2_audit225 import read, store


def evidence_gap(q, source, candidate):
    chunks = [
        s.strip()
        for s in re.split(r"[。\n！？]", source)
        if len(s.strip()) >= 4 and pairs(s) & pairs(q)
    ]
    return len(chunks), sum(s not in candidate for s in chunks)


def target(row):
    w = row["snapshot"]
    return "\n".join(s for k, s in w["parts"].items() if w["roles"][k].startswith("T"))


def run(d):
    idx = {}
    for p in (d / "engine/full/retrieval").glob("0????.json"):
        for r in read(p)["result"]:
            if r["config"]["engine_id"] == "GE-02":
                idx[r["family"], r["qid"], r["arm"]] = r

    def decision(family, arm):
        original = idx[family, 1, "A0"]
        changed = idx[family, 1, arm]
        n, lost = evidence_gap(original["question"], target(original), target(changed))
        return {
            "family": family,
            "arm": arm,
            "changed": changed["changed"],
            "dependencies": n,
            "missing": lost,
            "retain": bool(lost),
            "route": "A0" if lost else arm,
        }

    rows = [decision(f, a) for f, j, a in idx if j == 1 and a in ("A3", "A5", "A6")]
    store(d / "engine/guard-local.json", rows)
    scores = {
        (r["family"], r["qid"], r["arm"]): r
        for r in read(d / "engine/full/scored-local.json")
        if r["engine_id"] == "GE-02"
    }

    out = []
    for k in ["A3", "A5", "A6"]:
        for mode in ["unfiltered", "screened"]:
            for group in ["official", "sentence_proxy"]:
                rs = [
                    x
                    for x in rows
                    if x["arm"] == k and scores[x["family"], 1, k]["endpoint"] == group
                ]
                counts = {}
                for field in ("hit", "correct", "adopted"):
                    for j in (0, 1):
                        ds = [
                            int(
                                scores[
                                    r["family"],
                                    j,
                                    k if mode == "unfiltered" else r["route"],
                                ][field]
                            )
                            - int(scores[r["family"], j, "A0"][field])
                            for r in rs
                        ]
                        counts[field + str(j)] = [
                            ds.count(1),
                            ds.count(-1),
                            ds.count(0),
                        ]
                out.append(
                    dict(
                        arm=k,
                        policy=mode,
                        group=group,
                        n=len(rs),
                        changed=sum(
                            x["changed"] and (mode == "unfiltered" or not x["retain"])
                            for x in rs
                        ),
                        **counts,
                    )
                )
    store(d / "engine/guard-summary.json", out)


def address_review(before, after):
    patch = {"before": before, "after": after}
    m = re.fullmatch(
        r"车站机关地址：(.+?)([0-9]+)号，邮编([0-9]{6})。", patch["before"]
    )
    if not m:
        return "NOT_ADDRESS"
    v = re.fullmatch(
        r"(.+?站)机关地址位于(.+?)([0-9]+)号，邮编([0-9]{6})。", patch["after"]
    )
    if not v:
        return "ADDRESS_EDIT_UNPROVEN"
    if tuple(v.groups()[1:]) != m.groups():
        return "ADDRESS_CHANGED"
    return "ADDRESS_FIELDS_PRESERVED_OWNER_NEEDS_REVIEW"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    run(parser.parse_args().root)
