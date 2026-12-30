"""007 collection. Sealed cohort only. No new question is opened for an empty draw."""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic

from geo.studio.bt5_gateway import fingerprint, request
from scripts import geo006_paired as legacy
from scripts import geo007_pairs as calc
from scripts import geo007_select as select
from scripts.geo001_recount import HUB, ROOT, digest, norm, read, require, rows
from scripts.geo007_selection_check import check as independent_selection

OUT = select.OUT
PARSER = "geo006_paired+geo001_recount-v1"
CAP = 60
PUBLIC = (
    "protocol.json",
    "protocol_pins.json",
    "rules.json",
    "offers.csv",
    "visible.csv",
    "families.csv",
    "selection.json",
    "selection_pin.json",
)
IMPLEMENTATION = (
    "scripts/geo006_paired.py",
    "scripts/geo001_recount.py",
    "src/geo/studio/bt5_gateway.py",
    "scripts/autonomous_models192.py",
    "src/geo/studio/models8.py",
)
# LF-normalized public snapshot and 006 parser + model implementation. These
# are not hashes of articles, prompts or respondents.
# fmt: off
COMMITMENT=bytes([118,223,133,255,225,105,7,35,6,122,195,126,194,26,162,221,1,133,7,56,184,81,192,252,211,67,255,81,237,63,168,16])
CODE=bytes([184,122,49,157,46,111,92,138,255,192,173,132,11,184,45,95,237,57,59,191,244,180,96,87,111,10,18,201,134,159,214,16])
# fmt: on


def unique_read(path):
    def unique(pairs):
        require(len(pairs) == len(dict(pairs)), "duplicate record field")
        return dict(pairs)

    require(path.is_file() and not path.is_symlink(), "missing or linked private file")
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def attest():
    def joined(root, names):
        return hashlib.sha256(
            b"".join(bytes(select.lf(root / n)) for n in names)
        ).digest()

    require(
        joined(OUT, PUBLIC) == COMMITMENT and joined(ROOT, IMPLEMENTATION) == CODE,
        "selection or evaluation drift",
    )
    require(read(select.PROTOCOL)["parser"] == PARSER, "parser version")
    return independent_selection()


def private_selection(panel, receipts, folder):
    lock = folder / "selection.json"
    require(
        not folder.resolve().is_relative_to(ROOT)
        and not folder.is_symlink()
        and folder.resolve() == receipts.resolve().parent.parent / "geo007"
        and lock.is_file()
        and not lock.is_symlink(),
        "private batch root",
    )
    audit = attest()
    require(
        read(OUT / "selection_pin.json") == {"sealed_bytes": select.lf(lock)},
        "private selection seal",
    )
    frozen = unique_read(lock)
    require(
        frozen["plan"] == select.PLAN
        and frozen["limit"] == CAP
        and frozen["panel"] == list(bytes.fromhex(digest(panel / "input.json")))
        and frozen["receipts"] == list(bytes.fromhex(digest(receipts)))
        and frozen["files"]
        == {
            n: select.lf(OUT / n)
            for n in PUBLIC
            if n not in ("selection_pin.json", "protocol_pins.json")
        },
        "panel, receipts or selection drift",
    )
    # Recompile and compare every exposed row, not just the sampled winners.
    documents, table, visible, proofs, scope = select.rebuild(panel, receipts)
    families, stats = select.projection(table, visible, scope)
    require(
        stats == select.validate() and stats["sample"] == audit["sample"],
        "public/private reconstruction",
    )
    cohort = []
    batch = []
    for r in families:
        if not r["sampled"]:
            continue
        k = r["family"]
        bodies, links = proofs[k]
        require(
            r["opportunity"] and len({bodies[r[a]] for a in calc.ARMS}) == 3,
            "invalid exposure",
        )
        for slot in calc.ARMS:
            i = r[slot]
            cohort.append({"family": k, "ordinal": i, "slot": slot, **links[i]})
            batch.append((k, i, slot, bodies[i]))
    require(
        cohort == frozen["cohort"] and len(batch) == stats["slots"] <= CAP,
        "roster changed",
    )
    return documents, batch


def build_job(k, i, slot, body, question, refs, comp):
    from scripts.autonomous_models192 import SECOND_PIN
    from scripts.bt5_env import pack_ge02_context
    from scripts.bt5_hidden import contexts

    require(
        len(comp) == len(set(comp)) == 2
        and body not in comp
        and refs
        and all(isinstance(x, str) and x.strip() for x in refs),
        "invalid input",
    )
    pack = pack_ge02_context(body, question, comp)
    parts = {f"S{n}": v for n, v in enumerate(pack["parts"].values(), 1)}
    labels = dict(zip(parts, pack["parts"], strict=True))
    p, l, meta = contexts(body, question, comp, refs)
    require(
        list(parts.items()) == list(p.items())
        and list(labels.items()) == list(l.items())
        and meta["used"] == pack["used"] <= 256
        and pack["engine"] == "GE-02",
        "packing or source drift",
    )
    prompt, spec = legacy.prompt_spec(question, parts, SECOND_PIN)
    j = {
        "family": k,
        "ordinal": i,
        "slot": slot,
        "body": fingerprint(body),
        "q": question,
        "refs": refs,
        "parts": parts,
        "labels": labels,
        "used": pack["used"],
        "ranking": pack["ranking"],
        "packed": list(pack["parts"]),
        "prompt": prompt,
        "spec": spec,
        "key": fingerprint(spec),
        "parser": PARSER,
    }
    j["binding"] = binding(j)
    return j


def jobs_for(panel, documents, batch):
    if not batch:
        return []
    from scripts.autonomous_models192 import SECOND_PIN

    require(
        len(batch) <= CAP
        and len(batch) % 3 == 0
        and len({k for k, _, _, _ in batch}) * 3 == len(batch),
        "invalid slots",
    )
    require(
        [(k, a) for k, _, a, _ in batch]
        == [(k, a) for k in read(OUT / "selection.json")["sample"] for a in calc.ARMS],
        "outside selected panel",
    )
    cfg = unique_read(panel / "decision-config.json")
    control = unique_read(panel / "control.json")
    require(
        cfg["model"] == control["version"] == SECOND_PIN
        and all(
            digest(ROOT / n) == (cfg["files"] | control["sources"])[n]
            for n in (
                "scripts/bt5_hidden.py",
                "scripts/bt5_env.py",
                "scripts/review001_trial.py",
                "src/geo/studio/bt5_gateway.py",
            )
        ),
        "006 model or retrieval change",
    )
    path = panel / "held.json"
    require(
        list(bytes.fromhex(digest(path)))
        == read(HUB / "protocol.json")["inputs"]["held.json"],
        "held panel drift",
    )
    held = unique_read(path)
    require([x["id"] for x in held] == list(select.IDS), "question keys")
    by = {x["id"]: x for x in held}

    def grams(s):
        c = norm(s)
        return {c[j : j + 2] for j in range(len(c) - 1)}

    jobs = []
    for k, i, slot, body in batch:
        q = by[k]["q"]
        terms = grams(q)
        rivals = sorted(
            (x for x in documents if x["id"] != k),
            key=lambda x, terms=terms: (-len(terms & grams(x["text"])), x["id"]),
        )[:2]
        jobs.append(
            build_job(k, i, slot, body, q, by[k]["refs"], [x["text"] for x in rivals])
        )
    return jobs


def binding(j):
    return fingerprint(
        [
            j[n]
            for n in (
                "family",
                "ordinal",
                "slot",
                "body",
                "q",
                "refs",
                "used",
                "ranking",
                "packed",
                "parser",
                "key",
            )
        ]
        + [list(j["parts"].items()), list(j["labels"].items())]
    )


def verify_job(j):
    from scripts.autonomous_models192 import SECOND_PIN

    prompt, spec = legacy.prompt_spec(j["q"], j["parts"], SECOND_PIN)
    require(
        j["parser"] == PARSER
        and j["prompt"] == prompt
        and j["spec"] == spec
        and j["key"] == fingerprint(spec)
        and j["binding"] == binding(j)
        and list(j["parts"])
        == list(j["labels"])
        == [f"S{i + 1}" for i in range(len(j["parts"]))]
        and list(j["labels"].values()) == j["packed"]
        and len(set(j["ranking"])) == len(j["ranking"])
        and all(re.fullmatch(r"(?:T(?:0|[1-9][0-9]*)|C[01])", n) for n in j["ranking"])
        and j["packed"] == [n for n in j["ranking"] if n in j["packed"]]
        and all(isinstance(x, str) and x.strip() for x in j["parts"].values())
        and 0 < j["used"] <= 256,
        "detached request or mapping",
    )


def checked_response(record, j, version):
    verify_job(j)
    require(
        type(record) is dict
        and type(record.get("response")) is dict
        and version == PARSER
        and record.get("parser", PARSER) == PARSER,
        "parser mismatch",
    )
    r = legacy.validate_cached(record, j["spec"])
    require(
        fingerprint(record["spec"]) == j["key"]
        and type(r.get("seconds")) in (float, int)
        and math.isfinite(r["seconds"])
        and r["seconds"] >= 0,
        "receipt metadata",
    )
    usage = r.get("usage")
    require(
        usage is None
        or (
            type(usage) is dict
            and all(
                type(usage[x]) is int and usage[x] >= 0
                for x in ("total_tokens", "completion_tokens", "prompt_tokens")
                if x in usage
            )
        ),
        "invalid token usage",
    )
    if r["status"] != "complete":
        require(r.get("parsed") is None, "invalid partial parse")
    return r


def old_cache(j, roots, anchors):
    """Only pinned legacy records have a version witness outside their envelope."""
    values = []
    try:
        for root in roots:
            p = root / (j["key"] + ".json")
            if not p.exists() and not p.is_symlink():
                continue
            record = unique_read(p)
            r = checked_response(record, j, anchors[j["key"]]["parser"])
            require(
                record["digest"] == anchors[j["key"]]["response"],
                "historical response drift",
            )
            values.append(r)
        require(
            len({fingerprint(r) for r in values}) <= 1
            and (j["key"] not in anchors or values),
            "cache conflict or disappearance",
        )
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return "QUARANTINED", None
    return ("HISTORICAL", values[0]) if values else ("NEW", None)


def anchors_for(old_index, previous):
    """An absent raw draft has a ledger key but cannot have a model receipt."""
    from scripts.autonomous_models192 import SECOND_PIN
    from scripts.review001_verify import checked

    table = checked(rows(HUB / "ledger.csv"))
    trusted = {}

    def insert(item):
        key = item["receipt"]
        require(
            all(
                type(n) is str and re.fullmatch("[0-9a-f]{64}", n)
                for n in (key, item["response"])
            ),
            "invalid cache witness",
        )
        witness = {"response": item["response"], "parser": PARSER}
        require(
            trusted.setdefault(key, witness) == witness,
            "contradictory response evidence",
        )

    for item in old_index:
        cell = (item["family"], item["arm"], item["view"])
        require(cell in table, "unknown or duplicate historical cell")
        old = table.pop(cell)
        if old["reply"] == "missing":
            require(
                set(item) == {"family", "arm", "view"} and old["observed"] == "0",
                "absent draft has a receipt",
            )
            continue
        require(item.get("model") == SECOND_PIN, "unknown or incomplete legacy model")
        insert(item)
    require(not table and len(trusted) == 527, "incomplete old receipts")
    expected = {
        (x["family"], int(x["ordinal"])) for x in rows(legacy.DEST / "paired.csv")
    }
    expected.update((x["family"], -1) for x in rows(legacy.OUT / "pick_failures.csv"))
    require(
        len(previous) == len(expected) == 33
        and {(r["family"], r["ordinal"]) for r in previous} == expected
        and len({r["receipt"] for r in previous}) == 30,
        "wrong 006 request cohort",
    )
    for item in previous:
        insert(item)
    return trusted


def reserve(folder, keys, key):
    """The sole permitted ledger has one create-exclusive permanent file per key."""
    require(
        len(keys) == len(set(keys)) <= CAP
        and key in keys
        and all(
            isinstance(k, str)
            and len(k) == 64
            and all(c in "0123456789abcdef" for c in k)
            for k in keys
        ),
        "budget or unknown key",
    )
    legacy.checkpoint(folder / "requests.json", keys)
    target = folder / (str(keys.index(key)) + ".attempt")
    require(not target.is_symlink(), "linked attempt")
    try:
        with target.open("x", encoding="ascii") as dst:
            dst.write(key)
            dst.flush()
            os.fsync(dst.fileno())
    except FileExistsError:
        require(target.read_text(encoding="ascii") == key, "reservation drift")
        return False
    return True


def resolve(jobs, batch_root, receipt_path, cache, prior, weights=None):
    require(len(jobs) == attest()["slots"], "wrong locked job count")
    home = batch_root / "paired"
    require(
        not home.is_symlink() and home.resolve().parent == batch_root.resolve(),
        "run directory",
    )
    home.mkdir(exist_ok=True)
    schedule = {}
    for j in jobs:
        verify_job(j)
        schedule.setdefault(j["key"], j)
    require(len(jobs) <= CAP, "slot budget")
    legacy.checkpoint(
        home / "run.json",
        {
            "version": calc.VERSION,
            "parser": PARSER,
            "roster": select.lf(batch_root / "selection.json"),
            "jobs": [j["binding"] for j in jobs],
        },
    )
    # Do not open any answer cache, question, or model for the empty roster.
    old = {}
    if jobs:
        require(
            prior is not None and cache is not None, "both historical caches required"
        )
        anchors = anchors_for(
            unique_read(receipt_path.parent / "private-index.json"),
            unique_read(prior / "mapping.json"),
        )
        for key, j in schedule.items():
            old[key] = old_cache(j, [cache / "answers", prior], anchors)
    legacy.checkpoint(
        home / "origins.json",
        {k: [origin, fingerprint(v)] for k, (origin, v) in old.items()},
    )
    keys = [k for k, (origin, _) in old.items() if origin == "NEW"]
    legacy.checkpoint(home / "requests.json", keys)
    require(
        {p.name for p in home.glob("*.attempt")}
        <= {f"{i}.attempt" for i in range(len(keys))},
        "orphan attempt",
    )
    require(
        {p.name for p in home.glob("answer-*.json")}
        <= {f"answer-{key}.json" for key in keys},
        "orphan response",
    )
    values = dict(old)
    with ExitStack() as stack:
        session = None
        for n, key in enumerate(keys):
            j = schedule[key]
            attempt = home / f"{n}.attempt"
            dest = home / f"answer-{key}.json"
            require(
                not attempt.is_symlink() and not dest.is_symlink(), "linked checkpoint"
            )
            if attempt.exists():
                require(attempt.read_text(encoding="ascii") == key, "reservation drift")
            elif dest.exists():
                raise ValueError("unreserved response")
            elif weights is not None:
                from geo.studio.models8 import LocalChatArtifact, _local_chat_session
                from scripts.autonomous_models192 import SECOND_MODEL, SECOND_PIN

                require(
                    weights.is_file()
                    and all(
                        shutil.disk_usage(p).free > 5 * 2**30 for p in (ROOT, home)
                    ),
                    "space or artifact",
                )
                if session is None:
                    session = stack.enter_context(
                        _local_chat_session(
                            monotonic() + 1800,
                            Event(),
                            context_size=4096,
                            artifact=LocalChatArtifact(
                                weights, SECOND_PIN, SECOND_MODEL
                            ),
                        )
                    )
                    require(
                        session[1]["version"] == SECOND_PIN
                        and session[1]["device_requested"] == "CUDA",
                        "environment quarantine",
                    )
                require(
                    attest()["slots"] == len(jobs)
                    and select.lf(batch_root / "selection.json")
                    == read(OUT / "selection_pin.json")["sealed_bytes"],
                    "selection drift",
                )
                verify_job(j)
                if reserve(home, keys, key):
                    r = request(
                        lambda session=session: session,
                        "qwen25_15b",
                        SECOND_PIN,
                        "ANSWER_GENERATION",
                        j["prompt"],
                        revision="answer-1",
                        limit=320,
                        fields=legacy.FIELDS,
                    )
                    checked_response(r, j, PARSER)
                    legacy.checkpoint(dest, {"parser": PARSER, "record": r})
            if dest.exists():
                rec = unique_read(dest)
                require(
                    attempt.read_text(encoding="ascii") == key, "unreserved response"
                )
                values[key] = "LOCAL", checked_response(rec["record"], j, rec["parser"])
            else:
                values[key] = ("RESERVED" if attempt.exists() else "NOT_RUN"), None
    require(
        sum(x in ("LOCAL", "RESERVED") for x, _ in values.values())
        == len(list(home.glob("*.attempt")))
        <= CAP,
        "attempt census",
    )
    return project(jobs, values)


def project(jobs, values):
    seen = {}
    answers = defaultdict(dict)
    result = []
    for j in jobs:
        verify_job(j)
        key = j["key"]
        origin, response = values[key]
        if key in seen:
            origin = "REUSED"
        token = seen.setdefault(key, "Q" + str(len(seen)))
        if response is None:
            response = {"status": values[key][0]}
        d = legacy.diagnosis(
            dict(j, method=j["slot"], origin=origin, response=response)
        )
        a = calc.NA
        if response["status"] == "complete":
            labels = answers[j["family"]]
            a = labels.setdefault(response["parsed"]["answer"], "A" + str(len(labels)))
        result.append(
            {
                "family": j["family"],
                "slot": j["slot"],
                "ordinal": j["ordinal"],
                "request": token,
                "mapping": "|".join(f"{s}={k}" for s, k in j["labels"].items()),
                "used": j["used"],
                "reply": response["status"],
                "origin": origin,
                "answer": a,
                "answer_match": d["answer_match"],
                "citation_located": d["citation_located"],
                "source_target": d["source_target"],
                "quote_matches_answer": d["quote_contains_reference"],
                "strict": d["strict"],
                "attempts": d["attempts"],
                "tokens": d["new_tokens"],
                "seconds": d["new_seconds"],
            }
        )
    return result


def run(panel, receipts, folder, cache=None, prior=None, weights=None):
    documents, batch = private_selection(panel, receipts, folder)
    jobs = jobs_for(panel, documents, batch)
    slots = resolve(jobs, folder, receipts, cache, prior, weights)
    require(not any(x["reply"] == "NOT_RUN" for x in slots), "unfinished slots")
    for name, content in calc.files(rows(OUT / "families.csv"), slots).items():
        select.freeze_bytes(OUT / name, content.encode())
    return calc.check()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "mode", choices=("check", "replay", "infer"), nargs="?", default="check"
    )
    for name in ("panel", "receipts", "folder", "cache", "prior", "weights"):
        p.add_argument("--" + name, type=Path)
    args = p.parse_args()
    if args.mode == "check":
        attest()
        stats = calc.check()
    else:
        require(
            all((args.panel, args.receipts, args.folder))
            and (args.mode == "replay" or args.weights),
            "missing paths",
        )
        stats = run(
            args.panel,
            args.receipts,
            args.folder,
            args.cache,
            args.prior,
            args.weights if args.mode == "infer" else None,
        )
    print({k: v for k, v in stats.items() if k not in ("absolute", "contrasts")})


if __name__ == "__main__":
    main()
