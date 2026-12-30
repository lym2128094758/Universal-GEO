"""Follow the moved sentence and the two selected fictional parents. Public data only."""

import csv
import json
import sys
from collections import Counter, defaultdict
from io import StringIO
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import geo007_controls, geo007_transfer_check
from scripts.geo007_history_check import OUT
from scripts.geo007_history_check import require as insist


def keyed(rows, columns):
    collected = {tuple(row[k] for k in columns): row for row in rows}
    insist(len(collected) == len(rows), "non-unique input")
    return collected


def historical(pairs, blocks):
    """Distinguish rank from the token budget remaining at T0."""
    idx = keyed(pairs, ("family", "ordinal", "question"))
    groups = defaultdict(list)
    for block in blocks:
        groups[block["family"], block["ordinal"], block["question"]].append(block)
    edits = {(k, i) for k, i, _ in idx}
    insist(
        len(edits) == 12
        and len({k for k, _ in edits}) == 9
        and set(idx) == {(k, i, q) for k, i in edits for q in "123"},
        "incomplete historical panel",
    )
    output = []
    for key, pair in idx.items():
        k, i, q = key
        order = groups[key]
        names = [x["chunk"] for x in order]
        rank = int(pair["after_rank"])
        insist(
            [int(x["rank"]) for x in order] == list(range(1, len(order) + 1))
            and 1 <= rank <= len(order)
            and len(names) == len(set(names))
            and names[rank - 1] == "T0",
            "unranked or misbound lead",
        )
        lead = order[rank - 1]
        before = order[: rank - 1]
        paid = [x for x in before if int(x["kept_tokens"])]
        budget = sum(int(x["kept_tokens"]) for x in before)
        insist(
            lead["start"] == "0"
            and int(lead["chars"]) >= int(pair["moved_chars"]) > 0
            and all(0 <= int(x["kept_tokens"]) <= int(x["tokens"]) for x in order)
            and sum(int(x["kept_tokens"]) for x in order) <= 256,
            "invalid exposure cost",
        )
        if pair["after"] == "FULL":
            insist(
                0 <= budget < 256
                and int(lead["kept_tokens"]) > 0
                and int(lead["kept_chars"]) >= int(pair["moved_chars"])
                and pair["after_chars"] == pair["moved_chars"],
                "unfunded visible sentence",
            )
            end = "VISIBLE"
        else:
            insist(
                pair["after"] == "OUT"
                and budget == 256
                and lead["kept_tokens"]
                == lead["kept_chars"]
                == pair["after_chars"]
                == "0",
                "loss not explained by budget",
            )
            end = (
                "FIRST_TARGET"
                if before[0]["kept_tokens"] == "256"
                and before[0]["chunk"].startswith("T")
                else "COMPETITOR_FINISH"
                if len(paid) >= 2 and paid[-1]["chunk"].startswith("C")
                else "OTHER"
            )
        output.append(
            {
                "family": k,
                "ordinal": i,
                "question": q,
                "scope": "HISTORICAL" if q == "3" else "REBUILT",
                "before": pair["before"],
                "after": pair["after"],
                "lead_rank": str(rank),
                "lead_tokens": lead["tokens"],
                "top": order[0]["chunk"],
                "top_kept": order[0]["kept_tokens"],
                "prior_chunks": "|".join(x["chunk"] for x in paid) or "NONE",
                "prior_kept": "|".join(x["kept_tokens"] for x in paid) or "NONE",
                "remaining_at_lead": str(256 - budget),
                "path": end,
                "prompt_same": pair["prompt_same"],
            }
        )
    return output


def controlled(offers, links):
    """Keep comparisons inside one synthetic case and question. Never compare IDs globally."""
    inventory = keyed(offers, ("case", "ordinal"))
    inputs = keyed(links, ("case", "ordinal", "q"))
    cases = sorted({c for c, _ in inventory})
    insist(
        len(cases) == 16
        and all(c.startswith("SYN_") for c in cases)
        and set(inventory) == {(c, n) for c in cases for n in "0123"}
        and set(inputs) == {(c, n, q) for c, n in inventory for q in "12"},
        "control scope",
    )
    output = []
    for case in cases:
        original = inventory[case, "0"]
        chosen = [
            inventory[case, n] for n in "123" if inventory[case, n]["selection"] != "0"
        ]
        insist(
            original["parent"] == "CONTROL" and original["selection"] == "0",
            "control drift",
        )
        if not chosen:
            insist(
                all(inventory[case, n]["eligible"] == "0" for n in "123"),
                "missing picks",
            )
            continue
        by = {item["parent"]: item for item in chosen}
        insist(
            len(chosen) == 2
            and set(by) == {"STR_CORE_0001", "STR_CORE_0009"}
            and {x["selection"] for x in chosen} == {"1", "2"}
            and all(x["eligible"] == "1" for x in chosen)
            and len({x["body"] for x in [original, *chosen]}) == 3,
            "not two eligible parents with distinct text",
        )
        triple = [original, by["STR_CORE_0001"], by["STR_CORE_0009"]]
        for q in "12":
            rows = [inputs[case, item["ordinal"], q] for item in triple]
            insist(
                all(x["picker_input"] == "1" for x in rows[1:]), "not a picker input"
            )
            prompts = [x["prompt"] for x in rows]
            insist(
                all(
                    (l["parts"] == r["parts"]) == (l["prompt"] == r["prompt"])
                    for l in rows
                    for r in rows
                )
                and all(
                    x["changed"] == str(int(x["prompt"] != prompts[0])) for x in rows
                ),
                "prompt detached from packed text",
            )
            a, l, t = prompts
            pattern = (
                "IDENTICAL"
                if a == l == t
                else "SHARED_EDITS"
                if t == l
                else "LEAD_ONLY"
                if a == t
                else "INDEX_ONLY"
                if a == l
                else "DISTINCT"
            )
            output.append(
                {
                    "case": case,
                    "q": q,
                    "lead_method": triple[1]["method"],
                    "ordinals": "|".join(x["ordinal"] for x in triple),
                    "prompts": "|".join(prompts),
                    "pattern": pattern,
                    "parent_inputs_differ": str(int(l != t)),
                    "index_rebind_only": str(
                        int(t == a and rows[0]["map"] != rows[2]["map"])
                    ),
                    "anchors": "|".join(x["anchor"] for x in rows),
                    "no_target_anywhere": str(
                        int(
                            all(
                                all(n.startswith("C") for n in x["map"].split("|"))
                                for x in rows
                            )
                        )
                    ),
                }
            )
    return output


def build():
    from scripts.geo007_verify import table

    h = historical(table("transfer_pairs.csv"), table("transfer_blocks.csv"))
    s = controlled(table("controls_offers.csv"), table("controls_inputs.csv"))
    summary = {"history": {}, "fiction": {}}
    for q in "123":
        actual = [r for r in h if r["question"] == q]
        summary["history"][q] = {
            "n": len(actual),
            "paths": dict(Counter(r["path"] for r in actual)),
            "previously_out": sum(r["before"] == "OUT" for r in actual),
            "lost": sum(r["before"] == "FULL" and r["after"] == "OUT" for r in actual),
        }
    for q in "12":
        toys = [r for r in s if r["q"] == q]
        summary["fiction"][q] = {
            "n": len(toys),
            "patterns": dict(Counter(r["pattern"] for r in toys)),
            **{
                k: sum(int(r[k]) for r in toys)
                for k in (
                    "parent_inputs_differ",
                    "index_rebind_only",
                    "no_target_anywhere",
                )
            },
            "anchors": dict(Counter(r["anchors"] for r in toys)),
        }
    return {"history.csv": h, "controls.csv": s, "summary.json": summary}


def check(*, export=False):
    from scripts.geo007_verify import verify_reconstruction

    geo007_transfer_check.check()
    geo007_controls.check()
    results = build()
    if export:
        for filename, rows in results.items():
            target = OUT / ("exposure_" + filename)
            if target.exists():
                continue
            if filename.endswith(".csv"):
                stream = StringIO()
                writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
                content = stream.getvalue()
            else:
                content = json.dumps(rows, indent=2) + "\n"
            with target.open("x", encoding="utf8", newline="\n") as file:
                file.write(content)
    verify_reconstruction("exposure", results)
    return results["summary.json"]


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--export"]):
        raise SystemExit("expected --export or no arguments")
    print(json.dumps(check(export=bool(sys.argv[1:]))))
