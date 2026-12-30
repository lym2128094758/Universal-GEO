"""Offline, read-only binding of GEO006 winners and diagnostic pairs. Never infer."""

import argparse
from collections import defaultdict
from pathlib import Path

from geo.application.unified_competition import replay
from geo.studio.bt5_gateway import fingerprint
from scripts import geo006_paired as p
from scripts.geo001_recount import read, require, rows
from scripts.geo006_audit import R2, material
from scripts.geo006_recheck import recompute
from scripts.geo007_history_check import VERSION, build, check, index, strings
from scripts.review001_verify import IDS


def require_binding(actual, expected):
    """Text or receipt equality alone does not identify the represented source."""
    for name in (
        "family",
        "ordinal",
        "body",
        "prompt",
        "spec",
        "parts",
        "labels",
        "key",
        "response",
    ):
        require(actual[name] == expected[name], "mismatched " + name)
    require(
        list(actual["parts"]) == list(expected["parts"])
        and list(actual["labels"]) == list(expected["labels"])
        and actual["spec"]["input"] == fingerprint(actual["prompt"])
        and actual["key"] == fingerprint(actual["spec"]),
        "unbound prompt or ordered mapping",
    )


def inputs(panel, cache, round1, round2):
    folder = round2 / "paired"
    run = read(folder / "run.json")
    lock = p.locked(round2 / "selection-lock.json", run["lock"])
    require(
        [strings(x) for x in lock["selections"]] == rows(R2 / "decisions.csv"),
        "changed lock",
    )
    receipts = round1 / "private-receipts.json"
    documents, cases = material(panel, receipts)
    offers = rows(R2 / "offers.csv")
    require(
        [strings(x) for x in recompute(offers, panel, receipts)]
        == rows(R2 / "guard.csv"),
        "wrong guard",
    )
    bodies = {}
    source = index(offers, "family", "ordinal")
    for k, (c, items) in cases.items():
        ids = {}
        for ordinal, candidate in enumerate(items):
            text = replay(c.source, candidate)
            actual = (
                "B" + str(ids.setdefault(text, len(ids)))
                if candidate.generation_status == "SUCCESS"
                else "UNKNOWN"
            )
            r = source[k, str(ordinal)]
            require(
                actual == r["body_id"] and r["method"] == candidate.method,
                "body ordinal drift",
            )
            if r["method"] == "ORIGINAL" or r["prior"] == "1":
                require(
                    (text == c.source) == (r["method"] == "ORIGINAL"),
                    "arm substitution",
                )
                bodies[k, ordinal] = (k, ordinal, candidate.method, text)
    require(len(bodies) == 172, "winner coverage")
    _, batch = p.cohort(panel, receipts, lock)
    require(all(bodies[k, i] == (k, i, m, t) for k, i, m, t in batch), "paired body")
    jobs = p.bind(panel, cache, documents, list(bodies.values()))
    by = index(jobs, "family", "ordinal")
    paired = [by[k, i] for k, i, _, _ in batch] + [
        j for j in jobs if j["method"] == "PICK"
    ]
    require(
        run["jobs"]
        == [[j[k] for k in ("family", "ordinal", "body", "key")] for j in paired],
        "run drift",
    )
    reserved = read(folder / "requests.json")
    require(
        reserved == list(dict.fromkeys(j["key"] for j in paired if not j["cached"]))
        and len(reserved) == len(list(folder.glob("*.attempt"))) == 9,
        "reservation set",
    )
    require(
        read(folder / "frozen-historical.json")
        == {j["key"]: j["cached"]["digest"] if j["cached"] else None for j in paired},
        "cache drift",
    )
    for j in jobs:
        key = j["key"]
        rec = j["cached"]
        if not rec:
            require(
                key in reserved
                and (folder / (str(reserved.index(key)) + ".attempt")).read_text(
                    encoding="ascii"
                )
                == key,
                "unreserved",
            )
            rec = read(folder / (key + ".json"))
        j.update(
            local_record=rec if not j["cached"] else None,
            response=p.validate_cached(rec, j["spec"]),
            origin="HISTORICAL" if j["cached"] else "LOCAL",
        )
    masked, links = p.blinded(paired, run["lock"])
    require(
        masked == read(folder / "masked.json")
        and links == read(folder / "mapping.json"),
        "source or observation drift",
    )
    require(
        [strings(p.diagnosis(j)) for j in paired if j["method"] != "PICK"]
        == rows(R2 / "paired.csv"),
        "paired endpoints",
    )
    require(
        [strings(r) for r in p.request_classes(paired)]
        == rows(R2 / "paired_requests.csv"),
        "request classes",
    )
    original = index(read(round1 / "private-index.json"), "family", "arm", "view")
    require(len(original) == 2880, "private index coverage")
    for k in IDS:
        l = original[k, "ORIGINAL", "preview"]
        (j,) = [j for j in jobs if j["family"] == k and j["method"] == "ORIGINAL"]
        parsed = j["response"].get("parsed") or {}
        src = parsed.get("source", "").strip()
        q = parsed.get("quote", "").strip()
        text = j["parts"].get(src, "")
        start = text.encode().find(q.encode()) if q else -1
        require(
            l
            == {
                "family": k,
                "arm": "ORIGINAL",
                "view": "preview",
                "receipt": j["key"],
                "question": fingerprint(j["q"]),
                "references": fingerprint(j["refs"]),
                "answer": fingerprint(parsed.get("answer")),
                "article": j["body"],
                "section": j["labels"].get(src),
                "passage": fingerprint(text),
                "quote": fingerprint(q),
                "start": start if start >= 0 else None,
                "end": start + len(q.encode()) if start >= 0 else None,
                "model": j["spec"]["version"],
                "response": fingerprint(j["response"]),
            },
            "original evidence drift",
        )
    return documents, bodies, by


def rebuild(documents, bodies, jobs, panel):
    """Independently rebuild ordered label -> chunk and prompt, without using reference answers to rank."""
    from scripts.autonomous_models192 import SECOND_PIN
    from scripts.bt5_drafts import grams, norm
    from scripts.bt5_env import pack_ge02_context, tokenizer_units
    from scripts.bt5_hidden import score

    u = tokenizer_units()
    held = index(read(panel / "held.json"), "id")
    obs, stages, trace = [], [], []
    codes = defaultdict(dict)

    def token(space, value):
        m = codes[space]
        return space + str(m.setdefault(value, len(m)))

    documents_by_id = {d["id"]: d["text"] for d in documents}
    source = index(rows(R2 / "offers.csv"), "family", "ordinal")
    pairs = {k for k, _ in bodies}
    require(pairs == set(IDS), "unsupported cohort")
    for k, i in sorted(
        bodies, key=lambda key: (key[0], bodies[key][2] != "ORIGINAL", key[1])
    ):
        _, _, method, t = bodies[k, i]
        j = jobs[k, i]
        q = held[k,]["q"]
        refs = held[k,]["refs"]
        query = grams(norm(q), 2)
        competitors = sorted(
            (a for a in documents_by_id if a != k),
            key=lambda a, query=query: (
                -len(query & grams(norm(documents_by_id[a]), 2)),
                a,
            ),
        )[:2]
        rivals = [documents_by_id[a] for a in competitors]
        packed = pack_ge02_context(t, q, rivals)
        parts = {f"S{n}": v for n, v in enumerate(packed["parts"].values(), 1)}
        labels = dict(zip(parts, packed["parts"], strict=True))
        prompt, spec = p.prompt_spec(q, parts, SECOND_PIN)
        rec = j["cached"] or j["local_record"]
        expected = {
            "family": k,
            "ordinal": i,
            "body": fingerprint(t),
            "prompt": prompt,
            "spec": spec,
            "parts": parts,
            "labels": labels,
            "key": fingerprint(spec),
            "response": p.validate_cached(rec, spec),
        }
        require_binding(j, expected)
        require(
            j["used"] == packed["used"]
            and j["ranking"] == packed["ranking"]
            and j["refs"] == refs,
            "packing or reference drift",
        )
        values = score(j["response"], parts, labels, refs)
        parsed = j["response"].get("parsed") or {}
        answer = parsed.get("answer")
        observation = (j["key"], fingerprint(j["response"]))
        config = {x: y for x, y in spec.items() if x != "input"}
        r = {
            "family": k,
            "ordinal": i,
            "method": method,
            "body_id": source[k, str(i)]["body_id"],
            "config": VERSION,
            "source_map": "|".join(f"{a}={b}" for a, b in labels.items()),
            "used": packed["used"],
            "request": token("Q", j["key"]),
            "observation": token("O", observation),
            "answer": token("A" + k + "_", answer) if values["observed"] else "UNKNOWN",
            "reply": j["response"]["status"],
            "answer_match": values["correct"] if values["observed"] else "UNKNOWN",
            "citation_located": values["cited"] if values["observed"] else "UNKNOWN",
            "strict": values["strict"] if values["observed"] else "UNKNOWN",
        }
        obs.append(strings(r))
        if k != "R125":
            continue
        original = documents_by_id[k]
        start = end = inserted = 0
        if t != original:
            lead, gap, rest = t.partition("\n\n")
            start = original.index(lead)
            end = start + len(lead)
            inserted = len(lead + gap)
            require(
                original.count(lead) == 1
                and gap
                and start > 0
                and original[:start] + original[end:] == rest,
                "not a move",
            )
        chunks = u.chunks(t, 256, "paragraph")
        blocks = {f"T{n}": v for n, v in enumerate(chunks) if v.strip()}
        blocks.update({f"C{n}": u.prefix(s, 256) for n, s in enumerate(rivals)})
        for rank, chunk in enumerate(packed["ranking"], 1):
            text = blocks[chunk]
            tgt = chunk.startswith("T")
            offset = sum(map(len, chunks[: int(chunk[1:])])) if tgt else 0
            visible = packed["parts"].get(chunk, "")
            trace.append(
                strings(
                    {
                        "family": k,
                        "ordinal": i,
                        "rank": rank,
                        "chunk": chunk,
                        "draft_start": offset if tgt else "NA",
                        "draft_end": offset + len(text) if tgt else "NA",
                        "chars": len(text),
                        "tokens": u.count(text),
                        "text_class": token("X", text),
                        "packed_chars": len(visible),
                        "packed_tokens": u.count(visible),
                        "packed_class": token("X", visible) if visible else "NA",
                    }
                )
            )
        first = blocks[packed["ranking"][0]]
        stages.append(
            strings(
                {
                    "family": k,
                    "ordinal": i,
                    "draft_chars": len(t),
                    "removed_start": start,
                    "removed_end": end,
                    "insert_start": 0,
                    "insert_end": inserted,
                    "moved_chars": end - start,
                    "charged": end - start + inserted,
                    "chunks": len(blocks) - 2,
                    "top": packed["ranking"][0],
                    "top_class": token("X", first),
                    "ranked_texts": token(
                        "L", tuple(blocks[x] for x in packed["ranking"])
                    ),
                    "packed": token("P", tuple(parts.items())),
                    "source_map": r["source_map"],
                    "prompt": token("M", prompt),
                    "decoding": token("D", fingerprint(config)),
                    "request": r["request"],
                    "observation": r["observation"],
                }
            )
        )
    require(
        len(
            {
                fingerprint({k: v for k, v in j["spec"].items() if k != "input"})
                for j in jobs.values()
            }
        )
        == 1,
        "model or decoding drift",
    )
    return obs, stages, trace


def run(panel, cache, round1, round2):
    documents, bodies, by = inputs(panel, cache, round1, round2)
    obs, stages, trace = rebuild(documents, bodies, by, panel)
    result = build(obs, stages, trace)
    from scripts.geo007_verify import verify_reconstruction

    verify_reconstruction("history", result)
    check()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("panel", "cache", "round1", "round2"):
        parser.add_argument(arg, type=Path)
    run(**vars(parser.parse_args()))
