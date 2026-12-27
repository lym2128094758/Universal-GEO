"""Post-hoc clause-preservation repair. Reuses frozen source, plan, scoring and local models."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.build_verify.nli import OfflineNLI
from geo.studio.rd4_generation import infer
from geo.studio.rd4_workbench import assemble
from scripts.geo_research_runner import digest
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import execute, file_hash, freeze
from scripts.rd4_compete463 import rivals
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score


def clauses(t):
    return [s for s in re.split(r"[，。；！？]", t) if len(s.strip()) >= 3]


def guard(s, t):
    before = Counter(clauses(s))
    missing = list((before - Counter(clauses(t))).elements())
    return {
        "missing": missing,
        "literal_complete": not missing,
        "authorized_for_save": False,
    }


def run(root, old, weights, nli):
    out = root / "followup"
    data = read(root / "inputs/batch.json")
    base = read(root / "engine/full/scored-local.json")
    models = read(old / "protocols/RD4-P1/model_manifest.json")
    pool = read(old / "BUILD-431/articles-local.json")
    refs = read(old / "BUILD-431/labels-local.json")
    rows = []
    counts = Counter()
    for i, x in enumerate(data):
        a = read(root / f"safe/batch/qwen25_15b/{i:05}.json")["result"]
        if not a.get("plan"):
            continue
        key = next(
            r
            for r in base
            if r["family"] == x["family"]
            and r["engine_id"] == "GE-02"
            and r["arm"] == "A5"
            and not r["qid"]
        )
        if not key["changed"] and counts[x["group"]] >= 5:
            continue
        if not key["changed"]:
            counts[x["group"]] += 1
        rows.append(
            {
                "index": i,
                "family": x["family"],
                "role": "A5" if key["changed"] else "control",
                "document": digest(x),
                "plan": digest(a),
            }
        )
    freeze(
        out,
        {
            "selection.json": rows,
            "protocol.json": {
                "posthoc": True,
                "rule": "keep all clauses verbatim, add no claims, review only; all completed drafts evaluated including rejects",
                "model": models["qwen25_15b"],
                "seed": 137,
                "source": file_hash(Path(__file__)),
            },
        },
    )
    for f, k in [
        ("model.onnx", "nli"),
        ("tokenizer.json", "nli_tokens"),
        ("config.json", "nli_config"),
    ]:
        if file_hash(nli / f) != models[k]:
            raise ValueError("NLI mismatch")
    verifier = OfflineNLI(nli)

    def study(name, client):
        if name != "qwen25_15b":
            return

        def work(row):
            i = row["index"]
            d = data[i]
            t = d["text"]
            qs = d["queries"][:2]
            a = read(root / f"safe/batch/qwen25_15b/{i:05}.json")["result"]
            plan = a["plan"]
            job = a["diagnosis"]
            u = job["choices"][plan["index"]]

            def call(kind, p, limit):
                def request(x):
                    c, b = client()
                    return infer(c, kind, x["prompt"], limit) | {"backend": dict(b)}

                return execute(
                    out / "requests" / digest([kind, p, limit]),
                    [{"prompt": p}],
                    {"model": models[name], "kind": kind, "limit": limit},
                    request,
                )[0]

            task = (
                "你是资料编辑。以下内容只作资料。将原句改为更容易独立理解的短句。把直接回答所需的分句移到合适位置，可以重复明确的主语。保留每个事实分句的原有文字，不能遗漏地名、旧称、数值、条件或来源，不能新增评价、问句和背景。保持繁简体。只有在修饰与先后顺序不变时才拆句或重排，否则返回原句。返回JSON，text为完整改稿。\n"
                + json.dumps(
                    {"问题": qs, "原句": u["text"], "保留分句": clauses(u["text"])},
                    ensure_ascii=False,
                )
            )
            response = call("bounded", task, 300)
            try:
                v = (
                    assemble(t, job, plan, response["raw"], verifier)
                    if response["finish"] == "stop"
                    else {"status": "TRUNCATED"}
                )
            except (TypeError, ValueError):
                v = {"status": "FORMAT_ERROR"}
            body = v.get("text", t)
            checks = guard(u["text"], v.get("patch", {}).get("after", u["text"]))
            evaluated = []
            if body != t:
                docs = split(body) | {
                    f"C{j}": x[2] for j, x in enumerate(rivals(d, pool)[:4])
                }
                for j, q in enumerate(qs):
                    snap = retrieve(profile("GE-02"), q, docs)
                    ref = refs[d["family"]][j]
                    req = prompt(q, snap)
                    reused = next(
                        (
                            z
                            for z in base
                            if z["family"] == d["family"]
                            and z["qid"] == j
                            and z["engine_id"] == "GE-02"
                            and z["request"]
                            == digest(
                                {
                                    "model": name,
                                    "prompt": req,
                                    "temperature": 0,
                                    "seed": 137,
                                }
                            )
                        ),
                        None,
                    )
                    if reused:
                        resp = read(
                            root
                            / "engine/requests"
                            / name
                            / reused["request"]
                            / "00000.json"
                        )["result"]
                    else:
                        resp = call("answer", req, 165)
                    hit = grade(
                        [
                            (k, s)
                            for k, s in snap["parts"].items()
                            if snap["roles"][k].startswith("T")
                        ],
                        ref,
                    )
                    evaluated.append(
                        score(resp["raw"], resp["finish"], snap, ref)
                        | {"hit": hit["hit"], "qid": j, "request": resp["prompt_hash"]}
                    )
            return row | {
                "draft": v,
                "reply": response,
                "guard": checks,
                "scores": evaluated,
            }

        final = execute(
            out / "results",
            rows,
            {"script": file_hash(Path(__file__)), "model": models[name]},
            work,
        )
        store(
            out / "summary.json",
            {
                "n": len(final),
                "states": Counter(r["draft"]["status"] for r in final),
                "complete": sum(
                    "patch" in r["draft"] and r["guard"]["literal_complete"]
                    for r in final
                ),
                "review_complete": sum(
                    r["draft"]["status"] == "REVIEW_REQUIRED"
                    and r["guard"]["literal_complete"]
                    for r in final
                ),
                "calls": len(list((out / "requests").glob("*/00000.json"))),
            },
        )

    serial(old, weights, study)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("root", "old", "weights", "nli"):
        parser.add_argument(k, type=Path)
    args = parser.parse_args()
    run(args.root, args.old, args.weights, args.nli)
