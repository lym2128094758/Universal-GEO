"""Historical 006 only. Reconstruct inputs, never invoke or select a model."""

import argparse
import itertools
from collections import defaultdict
from pathlib import Path

from geo.application.unified_competition import Context
from geo.experiments.geo006_scoring import score_pair, visible_rivals
from geo.studio.bt5_gateway import fingerprint
from scripts import geo007_history as history
from scripts import geo007_history_check as h
from scripts.geo001_recount import norm
from scripts.geo006_paired import prompt_spec
from scripts.geo007_history_check import OUT, R2, index, require, rows, strings
from scripts.geo007_transfer_check import build, check


def moved(source, draft, method):
    if method == "ORIGINAL":
        require(draft == source, "original identity")
        return 0, 0
    require(method in ("conclusion_lead", "structured_summary"), "unsupported action")
    lead, gap, rest = draft.partition("\n\n")
    start = source.find(lead)
    end = start + len(lead)
    require(
        gap
        and start > 0
        and source.count(lead) == 1
        and source[:start] + source[end:] == rest,
        "not an intact move",
    )
    return start, end


def historical_rivals(docs, k, q):
    def terms(text):
        value = norm(text)
        return set(itertools.pairwise(value))

    query = terms(q)
    return tuple(
        d["text"]
        for d in sorted(
            (d for d in docs if d["id"] != k),
            key=lambda x: (-len(query & terms(x["text"])), x["id"]),
        )[:2]
    )


def generate(panel, cache, round1, round2):
    from scripts.autonomous_models192 import SECOND_PIN
    from scripts.bt5_env import pack_ge02_context, tokenizer_units

    docs, bodies, jobs = history.inputs(panel, cache, round1, round2)
    # Revalidate against the anonymous A inputs. No new or provisional panel is opened.
    h.build(*history.rebuild(docs, bodies, jobs, panel))
    h.check()
    docs_by_id = {d["id"]: d for d in docs}
    visible = index(h.read(R2 / "visible.json"), "family", "ordinal", "index")
    offers = index(rows(R2 / "offers.csv"), "family", "ordinal")
    obs = index(rows(OUT / "history_observations.csv"), "family", "ordinal")
    u = tokenizer_units()
    stages = []
    details = []
    groups = defaultdict(dict)

    def code(k, q, kind, value):
        names = groups[k, q, kind]
        return kind + str(names.setdefault(value, len(names)))

    for r in rows(R2 / "paired.csv"):
        k, n = r["family"], r["ordinal"]
        _, i, method, t = bodies[k, int(n)]
        j = jobs[k, i]
        d = docs_by_id[k]
        c = Context(d["text"], tuple(d["questions"]))
        start, end = moved(c.source, t, method)
        rivals = visible_rivals(c, docs)
        if start:
            measured = score_pair(c, t, int(offers[k, n]["cost"]), competitors=rivals)
            for q in measured["questions"]:
                require(
                    {"family": k, "ordinal": i, **q} == visible[k, i, q["index"]],
                    "visible receipt drift",
                )
        chunks = u.chunks(t, 256, "paragraph")
        original_blocks = {f"T{z}": v for z, v in enumerate(chunks) if v.strip()}
        for q, query in enumerate((*c.questions, j["q"]), 1):
            comp = rivals[q - 1] if q <= 2 else historical_rivals(docs, k, query)
            pack = pack_ge02_context(t, query, comp)
            blocks = original_blocks | {
                f"C{a}": u.prefix(v, 256) for a, v in enumerate(comp)
            }
            mapping = {f"S{b}": x for b, x in enumerate(pack["parts"], 1)}
            passages = {a: pack["parts"][v] for a, v in mapping.items()}
            prompt, spec = prompt_spec(query, passages, SECOND_PIN)
            quote = raw = resolved = "UNKNOWN"
            if q == 3:
                parsed = j["response"]["parsed"]
                quote = code(k, q, "U", parsed["quote"])
                raw = code(k, q, "W", j["response"]["raw"])
                resolved = mapping.get(parsed["source"].strip(), "UNRESOLVED")
                rec = j["cached"] or j["local_record"]
                history.require_binding(
                    j,
                    {
                        "family": k,
                        "ordinal": i,
                        "body": fingerprint(t),
                        "prompt": prompt,
                        "spec": spec,
                        "parts": passages,
                        "labels": mapping,
                        "key": fingerprint(spec),
                        "response": history.p.validate_cached(rec, spec),
                    },
                )
            common = {"family": k, "ordinal": n, "question": q}
            stages.append(
                strings(
                    {
                        **common,
                        "method": method,
                        "body": obs[k, n]["body_id"],
                        "chars": len(t),
                        "move_start": start,
                        "move_end": end,
                        "charged": offers[k, n]["cost"],
                        "scope": "OBSERVED_006" if q == 3 else "RECONSTRUCTED_ONLY",
                        "used": pack["used"],
                        "source_map": "|".join(f"{a}={b}" for a, b in mapping.items()),
                        "packed": code(k, q, "P", tuple(passages.items())),
                        "prompt": code(k, q, "M", prompt),
                        "spec": code(k, q, "D", fingerprint(spec)),
                        "quote": quote,
                        "raw_response": raw,
                        "resolved_chunk": resolved,
                        **{
                            name: obs[k, n][name] if q == 3 else "UNKNOWN"
                            for name in ("request", "observation", "answer", *h.METRICS)
                        },
                    }
                )
            )
            for rank, chunk in enumerate(pack["ranking"], 1):
                v = blocks[chunk]
                s = pack["parts"].get(chunk, "")
                pos = (
                    sum(map(len, chunks[: int(chunk[1:])]))
                    if chunk.startswith("T")
                    else "NA"
                )
                require(v.startswith(s), "non-prefix packing")
                details.append(
                    strings(
                        {
                            **common,
                            "rank": rank,
                            "chunk": chunk,
                            "start": pos,
                            "chars": len(v),
                            "tokens": u.count(v),
                            "content": code(k, q, "X", v),
                            "kept_chars": len(s),
                            "kept_tokens": u.count(s),
                            "kept": code(k, q, "X", s) if s else "NA",
                        }
                    )
                )
    return stages, details


def run(*paths):
    tables = build(*generate(*paths))
    from scripts.geo007_verify import verify_reconstruction

    verify_reconstruction("transfer", tables)
    check()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("panel", "cache", "round1", "round2"):
        parser.add_argument(arg, type=Path)
    run(*vars(parser.parse_args()).values())
