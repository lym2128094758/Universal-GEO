"""Shadow-only closed grammar and a fresh counterexample challenge."""

import argparse
import re
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import code_hash, execute, file_hash
from scripts.rd3_safety351 import pairs

PREFIX = r"在(?P<temp>\d{1,2})℃且(?P<mode>静音|低功耗|节能)模式下"
BODY = r"(?P<entity>样机[A-Z]{2})的实测续航为(?P<hours>\d{1,2})小时"


def relation(s):
    for pattern in (PREFIX + "，" + BODY + "。", BODY + "（" + PREFIX + "）。"):
        match = re.fullmatch(pattern, s, flags=re.ASCII)
        if match:
            return match.groupdict()
    return None


def prove(source, version, candidate):
    if fingerprint(source) != version or not relation(source):
        return False
    return relation(candidate) == relation(source)


def challenge(i):
    entity = "样机" + chr(65 + i // 26) + chr(65 + i % 26)
    prefix = f"在{11 + i % 20}℃且" + ("静音", "低功耗", "节能")[i % 3] + "模式下"
    body = f"{entity}的实测续航为{6 + i % 11}小时"
    s = prefix + "，" + body + "。"
    return {
        "original": s,
        "equivalent": body + "（" + prefix + "）。",
        "scope": body + "。",
        "entity": s.replace(entity, "样机ZZ"),
        "number": s.replace(f"{6 + i % 11}小时", "28小时"),
        "relation": s.replace("实测续航", "充电耗时"),
        "extra": s + "保证所有环境均适用。",
        "partial": s.replace("且" + ("静音", "低功耗", "节能")[i % 3] + "模式", ""),
    }


def run(root, old, nli):
    out = root / "BUILD-453"
    legacy = old / "BUILD-351"
    previous = read(legacy / "pairs.json")
    assert previous == list(pairs()) and len(previous) == 520
    history = read(legacy / "results.json")
    assert len(history) == 1040 and all(
        r["mutual"] == (set(r["nli"]["full"].values()) == {"ENTAILMENT"})
        for r in history
    )
    assert [(r["topic"], r["error"], r["label"]) for r in history] == [
        (p["topic"], p["error"], a) for p in previous for a in ("safe", "danger")
    ]
    errors = [r for r in history if r["label"] == "danger" and r["mutual"]]
    out.mkdir(exist_ok=True)
    store(out / "false-entailments.json", errors)
    files = read(root / "protocols/RD4-P1/model_manifest.json")
    for key, f in (
        ("nli", "model.onnx"),
        ("nli_tokens", "tokenizer.json"),
        ("nli_config", "config.json"),
    ):
        if file_hash(nli / f) != files[key]:
            raise ValueError("Verifier mismatch")
    judge = OfflineNLI(nli, batch_size=8)

    def check(i):
        versions = challenge(i)
        s = versions["original"]
        inputs = [pair for t in versions.values() for pair in [(s, t), (t, s)]]
        preds = judge.infer_many(inputs)
        results = []
        for j, (kind, t) in enumerate(versions.items()):
            v = fresh_prose(s, t, t, 0, len(s))
            proof = prove(s, fingerprint(s), t)
            f, r = [x.label.value for x in preds[j * 2 : j * 2 + 2]]
            status = v["wp13"]["status"]
            results.append(
                {
                    "case": i,
                    "source": s,
                    "text": t,
                    "type": kind,
                    "automatic_safe": kind in ("original", "equivalent"),
                    "wp13": status,
                    "fresh": v["status"],
                    "claim": all(x in t for x in re.findall(r"样机[A-Z]+|\d+小时", s)),
                    "forward": f,
                    "reverse": r,
                    "mutual": f == r == "ENTAILMENT",
                    "relation": proof,
                    "shadow": proof
                    and status == "PASS"
                    and "CONTRADICTION" not in (f, r),
                    "authorized_for_save": False,
                    "human": None,
                }
            )
        return results

    outrows = execute(
        out / "challenge",
        list(range(36)),
        {
            "code": code_hash(
                [Path(__file__), *sorted(Path("src/geo/build_verify").glob("*.py"))]
            ),
            "model": judge.inference_contract,
        },
        check,
    )
    rows = [r for group in outrows for r in group]
    summary = {
        "legacy_false": dict(Counter(r["error"] for r in errors)),
        "legacy_wp13": dict(Counter(r["wp13"] for r in errors)),
        "legacy_n": len(previous),
    }
    for k in challenge(0):
        selected = [r for r in rows if r["type"] == k]
        summary[k] = {
            "n": len(selected),
            "wp13_pass": sum(r["wp13"] == "PASS" for r in selected),
            **{
                f: sum(r[f] for r in selected)
                for f in ("claim", "mutual", "relation", "shadow")
            },
        }
    store(out / "challenge-local.json", rows)
    store(out / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("root", "old", "nli"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    run(a.root, a.old, a.nli)
