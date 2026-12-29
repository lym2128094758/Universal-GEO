"""Repeatable side-by-side query audit. Reference material is joined after generation."""

import csv
import sys
from collections import Counter
from pathlib import Path

from geo.studio import bt4_semantics as base
from geo.studio.bt5_gateway import atomic, fingerprint, parse_fields, schema
from geo.studio.bt5_language import FIELDS, analyze, bind, dictionary, prompt_for
from scripts.bt4_understanding import write_csv
from scripts.rd2_audit225 import read


def readtab(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def rule_row(graph, q, j):
    x = graph["bindings"][j]
    r = x["query"]
    return {
        "subject": r["subjects"],
        "target_relation": next((z for z in r["requested_attributes"] if z), ""),
        "direction": "|".join(y["direction"] for y in r["required_facts"]),
        "answer_type": r["primary_intent"],
        "time_scope": r["time_requirement"],
        "subquestions": r["subquestions"],
        "presuppositions": r["premises"],
        "missing": [x["reason"]] if not x["complete_proof"] else [],
        "grade": "QE3" if x["complete_proof"] else "QE1" if x["spans"] else "QE0",
        "answer": "",
        "evidence": [],
    }


def model_row(f, name, k, j, s, q):
    p = f / name / (k + "-" + str(j + 1) + ".json")
    if not p.exists():
        return {}, {"status": "NOT_RUN"}
    x = read(p)
    manifest = read(
        f.parents[2] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    params = {
        "seed": 5271,
        "temperature": 0.0,
        "max_tokens": 248,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_object", "schema": schema(FIELDS)},
    }
    expected = {
        "model": name,
        "version": manifest[name],
        "task": "QUERY_UNDERSTANDING",
        "revision": "open-1",
        "input": fingerprint(prompt_for(s, q)),
        "params": params,
        "context": 4096,
        "gateway": "bt5.1",
    }
    r = x["response"]
    if (
        x["spec"] != expected
        or x["key"] != fingerprint(expected)
        or x["digest"] != fingerprint(r)
    ):
        raise ValueError("query receipt integrity")
    if r["status"] != "complete":
        if r["parsed"] is not None:
            raise ValueError("noncomplete response with parsed data")
        return {}, r
    m = parse_fields(r["raw"], FIELDS)
    if r["finish"] != "stop" or m != r["parsed"]:
        raise ValueError("response drift")
    return (m | {"_model": x["spec"]["version"]} if m else {}), r


def inspect(root, group):
    folder = next(root.glob("05_*")) / group
    old = root.parent / "GEO-CORE-BREAKTHROUGH-004"
    orig = next(old.glob("31_*"))
    dest = next(root.glob("07_*")) / group
    docs = (
        read(orig / "history.json")[:48]
        if group == "dev"
        else read(orig / "history.json")[48:] + read(orig / "external.json")
        if group == "history"
        else read(next(root.glob("22_*/T-input.json")))
    )
    rows = []
    detail = []
    models = ("qwen25_15b", "qwen3_8b")
    for d in docs:
        s = d["text"]
        k = d["id"]
        questions = d["questions"]
        oldgraph = base.analyze(s, questions)
        expanded = base.analyze(s, [dictionary(q) for q in questions])
        first = []
        other = []
        for j, q in enumerate(questions):
            (c, rc), (b, rb) = [model_row(folder, name, k, j, s, q) for name in models]
            if group == "dev":
                assert "NOT_RUN" not in (rc["status"], rb["status"])
            if group == "T":
                assert rb["status"] != "NOT_RUN"
            if group == "history":
                assert rc["status"] != "NOT_RUN"
            first.append(b or c)
            other.append(c if b else {})
            rule = oldgraph["bindings"][j]
            choices = {"A": rule_row(oldgraph, q, j), "B": rule_row(expanded, q, j)}
            for label, m, receipt in [("C", c, rc), ("D", b, rb)]:
                if receipt["status"] == "NOT_RUN":
                    continue
                x = bind(s, q, m, rule=rule)
                x.update(
                    subject=[m["subject"]] if m.get("subject") else [],
                    target_relation=m.get("relation", ""),
                )
                choices[label] = x
            combined = bind(s, q, first[-1], second=other[-1], rule=rule)
            if rule["complete_proof"] and combined["grade"] not in ("QE3", "QE4"):
                combined = choices["A"] | {"rule_proof": True}
            choices["E"] = combined
            for label, x in choices.items():
                req = rc if label == "C" else rb if label == "D" else None
                structured = bool(
                    x["subject"]
                    and x["target_relation"]
                    and x["target_relation"] != "unknown"
                )
                v = {
                    "id": k,
                    "q": j + 1,
                    "arm": label,
                    "source_status": req["status"] if req else "computed",
                    "structured": structured,
                    "subject": bool(x["subject"]),
                    "relation": bool(x["target_relation"]),
                    "direction": x["direction"]
                    in ("正向", "反向", "forward", "reverse"),
                    "time": bool(x["time_scope"]),
                    "multi": len(x["subquestions"]) > 1,
                    "premise": bool(x["presuppositions"]),
                    "grade": x["grade"],
                    "candidate": bool(
                        x["answer"]
                        and x["evidence"]
                        and all(
                            y not in x["missing"]
                            for y in [
                                "NO_LITERAL_ANSWER",
                                "NOT_UNIQUELY_LOCATED_DEPENDENCY",
                                "NOT_UNIQUELY_LOCATED_QUOTE",
                            ]
                        )
                    ),
                    "complete": x["grade"] in ("QE3", "QE4"),
                    "seconds": round(req["seconds"], 4) if req else "",
                    "tokens": req["usage"]["total_tokens"]
                    if req and req["usage"]
                    else "",
                    "old_reason": rule["reason"],
                    "problem": "|".join(x["missing"]),
                }
                rows.append(v)
                detail.append(
                    {
                        "key": k,
                        "q": j + 1,
                        "arm": label,
                        "question": q,
                        "content": x,
                        "source_ref": k,
                        "check": "src/geo/studio/bt5_language.py:_risks",
                    }
                )
        graph = analyze(s, questions, proposals=first, seconds=other, article_id=k)
        atomic(dest / (k + ".json"), graph)
    atomic(folder / "detail.json", detail)
    # Never return reference-bearing rows to the generation or selection code.
    weak = (
        {
            (r["id"], int(r["q"])): r
            for r in readtab(next(old.glob("09_*/machine-witness.csv")))
        }
        if group == "dev"
        else {}
    )
    refs = (
        {x["id"]: x for x in read(next(root.glob("22_*/T-evaluator.json")))}
        if group == "T"
        else {}
    )
    for row, z in zip(rows, detail, strict=True):
        key = row["id"], row["q"]
        x = z["content"]
        value = x["answer"]
        answers = []
        if key in weak:
            answers = [weak[key]["answer_anchor"]]
        if row["id"] in refs:
            answers = refs[row["id"]]["answers"][row["q"] - 1]
        row["anchor_match"] = (
            any(a and a in value for a in answers)
            if answers and row["arm"] in "CDE" and value
            else None
        )
        row["weak_miss"] = (
            weak[key]["potential_undercoverage"] == "True" if key in weak else None
        )
        row["old69"] = row["weak_miss"] and row["old_reason"] == "UNPARSED_RELATION"
        row["verified_anchor"] = (
            bool(row["complete"] and row["anchor_match"]) if answers else None
        )
        if row["complete"] and value and row["anchor_match"] is False:
            z["flag"] = "REVIEW_DISAGREEMENT"
    summary = {}
    for arm in "ABCDE":
        a = [x for x in rows if x["arm"] == arm]
        if not a:
            continue
        summary[arm] = {
            "n": len(a),
            "structured": sum(x["structured"] for x in a),
            "old69": sum(x["old69"] is True and x["structured"] for x in a),
            "candidate": sum(x["candidate"] for x in a),
            "complete": sum(x["complete"] for x in a),
            "anchor": sum(x["anchor_match"] is True for x in a)
            if (weak or refs) and arm in "CDE"
            else None,
            "verified_anchor": sum(x["verified_anchor"] is True for x in a)
            if (weak or refs) and arm in "CDE"
            else None,
            "grades": Counter(x["grade"] for x in a),
            "status": Counter(x["source_status"] for x in a),
            "seconds": round(sum(x["seconds"] or 0 for x in a), 3),
        }
    write_csv(folder / "results.csv", rows)
    atomic(folder / "results.json", summary)
    atomic(folder / "review.json", detail)
    hub = Path("research/review/core-breakthrough005")
    write_csv(hub / f"language-{group}.csv", rows)
    atomic(hub / f"language-{group}.json", summary)
    if group == "dev":
        cases = [x for x in rows if x["arm"] == "E" and x["old69"]]
        assert len(cases) == 69
        write_csv(next(root.glob("06_*")) / "before-after.csv", cases)
    print(summary)


if __name__ == "__main__":
    inspect(Path(sys.argv[1]), sys.argv[2])
