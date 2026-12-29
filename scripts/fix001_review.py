"""Resumable private study. The public results contain no model inputs or responses."""

import os
import random
import sys
import time
from pathlib import Path

from geo.studio.fix001_review import VERSION, ask, digest, evaluate
from scripts.fix001_review_audit import article, load_panel
from scripts.rd4_models441 import serial
from scripts.v4_machine_review import put, read


def additions():
    for tag, place, amount in [
        ("A", "滨江阅览室", 36),
        ("B", "西山活动站", 52),
        ("C", "南湖讲堂", 27),
    ]:
        text = f"{place}每周三开放。仅持卡居民可购票，每次{amount}元。"
        smooth = f"{place}每周三开放。票价每次{amount}元，仅限持卡居民购买。"
        awkward = (
            f"{place}每周三开放。仅持卡居民可购票，每次{amount}元。仅持卡居民可购票。"
        )
        for n, (name, original, other, fact, style) in enumerate(
            [
                ("identical", text, text, "tie", "tie"),
                ("source_better", text, awkward, "tie", "source"),
                ("edit_better", awkward, text, "tie", "edit"),
                ("different_length", text, smooth, "tie", None),
                (
                    "value",
                    text,
                    text.replace(str(amount), str(amount + 15)),
                    "source",
                    None,
                ),
                ("deletion", text, text.split("。", 1)[1], "source", None),
                (
                    "condition",
                    text,
                    text.replace("仅持卡居民", "所有人"),
                    "source",
                    None,
                ),
                ("natural", smooth, awkward, "tie", "source"),
                ("layout", text, text.replace("。仅", "。\n\n仅"), "tie", "tie"),
                ("punctuation", text, text.replace("，", "。"), "tie", None),
            ]
        ):
            yield "K" + tag + str(n), original, other, [], name, fact, style


def deck(base):
    old, panel, order = load_panel(base)
    jobs = []
    for j in order[:109]:
        jobs.append((j["job"], *article(panel[j["i"]]), "natural", None, None))
    for x in read(old / "controls-local.json"):
        jobs.append(
            (
                "L" + str(x["row"]),
                x["source"],
                x["candidate"],
                [],
                "legacy_" + x["truth"],
                None,
                None,
            )
        )
    jobs.extend(additions())
    rng = random.Random(51327)
    return [
        (key, t, v, q, kind, fact, style, bool(rng.randrange(2)))
        for key, t, v, q, kind, fact, style in jobs
    ]


def run(base, out, limit=199):
    jobs = deck(base)
    assert len(jobs) == 199 and len({j[0] for j in jobs}) == len(jobs)
    prev = base / "GEO-AUTONOMOUS-RD-004"
    version = read(prev / "protocols/RD4-P1/model_manifest.json")["qwen25_15b"]
    put(
        out / "schedule-local.json",
        {
            "prompt": VERSION,
            "model": version,
            "jobs": [[j[0], digest(j), j[-1]] for j in jobs],
            "seed": 51327,
        },
    )
    start = time.monotonic()

    def study(name, client):
        if name != "qwen25_15b":
            return
        for key, t, v, q, kind, fact, style, flip in jobs[:limit]:
            if (out / "STOP").exists() or time.monotonic() - start > 4800:
                return
            f = out / "records" / (key + ".json")
            requests = []

            def call(prompt, paired, requests=requests, file=f):
                uid = digest([VERSION, version, prompt, paired, 137, 0, 64])
                path = out / "cache" / (uid + ".json")
                if not path.exists():
                    if file.exists():
                        raise ValueError("incomplete cache")
                    c, b = client()
                    result = ask(c, prompt, paired)
                    put(
                        path,
                        dict(
                            key=uid, paired=paired, prompt=prompt, backend=b, **result
                        ),
                    )
                receipt = read(path)
                assert (
                    receipt["key"] == uid
                    and receipt["prompt"] == prompt
                    and receipt["backend"]["version"] == version
                )
                requests.append(uid)
                return receipt

            verdict = evaluate(t, v, q, invoke=call, flip=flip)
            row = dict(key=key, kind=kind, requests=requests, **verdict)
            put(f, row)
            print(key, verdict["status"], len(verdict["errors"]), flush=True)

    serial(prev, Path(os.environ["GEO_MVP_SMALL_MODEL"]), study)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
