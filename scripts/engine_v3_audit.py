"""Rebuild the historical funnel without altering any historical candidate or label."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check
from geo.studio.engine_v3_guard import certify, graph, render, spans
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash


def trace(t, v, arm, qs):
    if arm.startswith(("lead", "summary")):
        k = "lead" if arm.startswith("lead") else "summary"
        for r in spans(t):
            if render(t, k, [r]) == v:
                return k, [r], ""
        if k == "summary":
            s = v[len("要点：\n") :].split("\n\n")[0]
            i = t.find(s)
            if i >= 0 and render(t, k, [(i, i + len(s))]) == v:
                return k, [(i, i + len(s))], ""
        return k, [], ""
    for q in qs:
        tag = "\n\n问：" + q + "\n答："
        i = v.find(tag)
        if i < 0:
            continue
        end = v.find("\n\n", i + len(tag))
        if end < 0:
            continue
        r = (i, i + end - i - len(tag))
        if render(t, "qa", [r], q) == v:
            return ("long_qa" if arm.startswith("paragraph") else "qa"), [r], q
    return "qa", [], ""


def audit(root, folder):
    cfg = read(root / "protocol-v2-r1.json")
    locks = read(root / "pools-lock.json")
    records = []
    stats = Counter()
    local = []
    for doc in read(root / "sealed/design.json"):
        k = doc["id"]
        if cfg["split"][k] != "test":
            continue
        path = root / "pool1" / (k + ".json")
        if file_hash(path) != locks[k]:
            raise ValueError("stale pool")
        z = read(path)
        t = doc["text"]
        qs = doc["questions"]
        seen = {t}
        for arm, o in z["options"].items():
            if arm == "A0":
                continue
            v = o["text"]
            if v in seen or fingerprint(v) != o["sha"]:
                raise ValueError("identity")
            seen.add(v)
            g, r, w = check(t, v, qs)
            if (g, r, w) != (o["gate"], o["why"], o["wp"]):
                raise ValueError("gate drift")
            errors = []
            if w != "PASS":
                errors.append("WP13_" + w)
            if g != "PASS" and r not in ("SAME_ORDER", "IDENTITY"):
                errors.append(r)
            if not all(z["diagnosis"]["query_spans"]):
                errors.append("ANCHOR")
            if t.split() == v.split():
                errors.append("NO_CHANGE")
            if bool(errors) == o["ranked"]:
                raise ValueError("rank mismatch")
            op, rs, q = trace(t, v, arm, qs)
            proof = certify(
                t, v, op, rs, q, version=fingerprint(t), authorized=True, queries=qs
            )
            if arm == "A6":
                stripped = v
                for question in qs:
                    stripped = stripped.replace("问：" + question + "\n答：", "", 1)
                if stripped == t and all(question not in t for question in qs):
                    proof.update(
                        shadow="REVIEW",
                        eligible=False,
                        reasons=["TWO_PARAGRAPHS_REQUIRE_QUERY_REVIEW"],
                    )
                    proof["metrics"].update(
                        retained=1.0,
                        local=None,
                        global_consistency=None,
                        new_support=None,
                        limits=None,
                    )
            stats[o["operation"], w, r, proof["shadow"]] += 1
            rec = dict(
                family=k,
                arm=arm,
                legacy_op=o["operation"],
                wp13=w,
                findings="|".join(proof["findings"]),
                legacy_reason=r,
                first=next(iter(errors), "RANKED"),
                all_reasons="|".join(errors),
                ranked=int(o["ranked"]),
                operation=op,
                matched=int(bool(rs)),
                start=rs[0][0] if rs else None,
                stop=rs[0][1] if rs else None,
                target=0 if op in ("lead", "summary") else None,
                proof=proof["shadow"],
                combined=int(proof["eligible"]),
                issues="|".join(proof["reasons"]),
                **proof["metrics"],
            )
            records.append(rec)
            if op in ("lead", "summary"):
                local.append(
                    dict(
                        **rec,
                        before=t,
                        after=v,
                        original_graph=graph(t),
                        edited_graph=graph(v),
                        manual=proof["reasons"] or proof["findings"],
                        repair="NO_AUTOMATIC_REPAIR",
                        human_label=None,
                    )
                )
    if len(records) != 826:
        raise ValueError("denominator")
    write(folder / "audit.csv", records)
    for op in ("lead", "summary"):
        (folder / (op + "-local.json")).write_text(
            json.dumps([z for z in local if z["operation"] == op], ensure_ascii=False),
            encoding="utf8",
        )
    print(stats)


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
