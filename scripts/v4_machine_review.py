"""One local job at a time. All generated data stays in the private run directory."""

import json
import os
import random
import sys
import time
from pathlib import Path

from geo.build_verify.nli import OfflineNLI
from geo.studio.engine_v4_review import REASONS, VERSION, digest, review_pair
from scripts.rd4_models441 import serial


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def put(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    value = json.dumps(v, ensure_ascii=False, indent=2)
    if p.exists():
        if read(p) != v:
            raise ValueError("frozen record drift")
        return
    tmp = p.with_suffix(".tmp")
    tmp.write_text(value, encoding="utf8")
    tmp.replace(p)


def schedule(base, out):
    source = next(base.glob("GEO-BREAKTHROUGH-001/13_*/review.html"))
    panel = json.JSONDecoder().raw_decode(
        source.read_text(encoding="utf8").split("const data=", 1)[1]
    )[0]
    assert len(panel) == 109
    rng = random.Random(42108)
    jobs = []
    for i, x in enumerate(panel):
        assert (x["a"] == x["source"]) + (x["b"] == x["source"]) == 1
        jobs.append({"i": i, "flip": bool(rng.randrange(2)), "reverse": False})
    rev = rng.sample(range(109), 12)
    jobs += [{"i": j, "flip": not jobs[j]["flip"], "reverse": True} for j in rev]
    for j, x in enumerate(jobs):
        x["job"] = "J" + str(j + 1).zfill(3)
    freeze = {"seed": 42108, "panel": digest(panel), "jobs": jobs, "version": VERSION}
    put(out / "schedule-local.json", freeze)
    return panel, jobs


def invoke_local(c, role, prompt):
    schema = {
        "type": "object",
        "properties": {
            "pick": {"type": "string", "enum": ["左", "右", "相当", "不明"]},
            "reason": {"type": "string", "enum": REASONS[role]},
        },
        "required": ["pick", "reason"],
        "additionalProperties": False,
    }
    body = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "seed": 137,
        "max_tokens": 80,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_object", "schema": schema},
    }
    start = time.monotonic()
    response = c.post("/v1/chat/completions", json=body, timeout=100)
    response.raise_for_status()
    obj = response.json()
    choice = obj["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("incomplete review")
    result = json.loads(choice["message"]["content"])
    if (
        result.get("pick") not in ["左", "右", "相当", "不明"]
        or result.get("reason") not in REASONS[role]
    ):
        raise ValueError("schema")
    return {
        "answer": result,
        "elapsed": time.monotonic() - start,
        "usage": obj["usage"],
        "raw": choice["message"]["content"],
    }


def main(base, out, limit):
    old = base / "GEO-AUTONOMOUS-RD-004"
    panel, jobs = schedule(base, out)
    pins = read(old / "protocols/RD4-P1/model_manifest.json")
    folder = Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb"
    nli = OfflineNLI(folder, batch_size=8)
    assert nli.version.split(":")[1:] == [
        pins[x] for x in ("nli", "nli_tokens", "nli_config")
    ]
    model = "qwen25_15b"
    if limit > 5:
        assert read(out / "pilot-proof.json")["valid"] == 5

    def run(name, client):
        if name != model:
            return
        for job in jobs[:limit]:
            key = job["job"]
            if (out / "STOP").exists():
                return
            x = panel[job["i"]]
            t = x["source"]
            v = x["b"] if x["a"] == t else x["a"]
            path = out / "machine" / (key + ".json")
            binding = digest([t, v, x["questions"]])
            if path.exists():
                prior = read(path)
                if (
                    prior["binding"] != binding
                    or prior["version"] != VERSION
                    or prior["job"] != job
                ):
                    raise ValueError("job mismatch")
                continue
            evidence = []

            def call(role, prompt, key=key, evidence=evidence):
                identity = [VERSION, pins[model], role, prompt, 137, 0, 80]
                uid = digest(identity)
                file = out / "cache" / (uid + ".json")
                if not file.exists():
                    c, b = client()
                    result = invoke_local(c, role, prompt)
                    put(
                        file,
                        {
                            "key": uid,
                            "prompt": prompt,
                            "backend": b,
                            "role": role,
                            **result,
                        },
                    )
                data = read(file)
                assert (
                    data["key"] == uid
                    and data["prompt"] == prompt
                    and data["backend"]["version"] == pins[model]
                )
                evidence.append(uid)
                return data["answer"]

            call.family = "Qwen"
            before = dict(nli.stats)
            result = review_pair(
                t,
                v,
                x["questions"],
                invoke=call,
                entail=nli.infer_many,
                flip=job["flip"],
            )
            assert len(result["dimensions"]) == 18 and len(evidence) == 2
            put(
                path,
                result
                | {
                    "job": job,
                    "model": model,
                    "requests": evidence,
                    "semantic": nli.inference_contract,
                    "nli_cost": {
                        a: v - before.get(a, 0)
                        for a, v in nli.stats.items()
                        if a in ("tokens", "seconds", "pairs", "batches")
                    },
                },
            )
            print(key, result["status"], flush=True)

    serial(old, Path(os.environ["GEO_MVP_SMALL_MODEL"]), run)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
