"""Generate only numeric visible features, then join outcome and gate columns by exact body."""

import sys
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
from pathlib import Path

from geo.application.unified_competition import replay
from geo.experiments.geo006_scoring import score_pair, visible_rivals
from scripts.geo001_recount import HUB, digest, read, require, rows, write
from scripts.geo006_audit import EXT, R2, material
from scripts.geo006_decide import UNKNOWN
from scripts.review001_verify import IDS, checked

FOLDS = 5


def split(k):
    return (
        int.from_bytes(sha256(("geo006-fold-1/" + k).encode()).digest()[:4], "big")
        % FOLDS
    )


def generated(panel, cache, receipts):
    data, groups = material(panel, receipts)
    selected = read(panel / "decisions.json")
    evidence = {}
    paired = rows(R2 / "paired.csv")
    for x in paired:
        if x["method"] != "ORIGINAL":
            evidence[x["family"], int(x["ordinal"])] = x
    previous = checked(rows(HUB / "ledger.csv"))
    output = []
    owners = {}
    duplicates = Counter()
    cross = 0
    comparison = Counter()
    owner = {d["text"]: d["id"] for d in data}
    for k in IDS:
        c, candidates = groups[k]
        p = cache / "selected" / (k + ".json")
        require(digest(p) == selected[k], "body seal")
        arms = read(p)["rows"]
        all_rivals = visible_rivals(c, data)
        cross += sum(split(owner[s]) != split(k) for pair in all_rivals for s in pair)
        rivals = visible_rivals(c, [d for d in data if split(d["id"]) == split(k)])
        require(
            all(split(owner[s]) == split(k) for pair in rivals for s in pair),
            "cross-fold distractor",
        )

        def register(t, k=k):
            h = sha256(t.encode()).digest()
            require(owners.setdefault(h, k) == k, "shared text across families")

        register(c.source)
        actions = {}
        for arm in ("FOCUS", "MID", "GEO"):
            value = arms[arm]
            t = value["text"]
            if not t or t == c.source:
                continue
            r = previous[k, arm, "raw"]
            require(r["changed"] == "1", "not executed")
            register(t)
            measured = (r["correct"] or UNKNOWN, r["strict"] or UNKNOWN)
            if t in actions:
                require(actions[t][1] == measured, "outcome collision")
                duplicates[arm] += 1
                continue
            actions[t] = (arm, measured, int(r["state"] == "HARD_BLOCK"), arm)
        for i, x in enumerate(candidates):
            if (k, i) not in evidence:
                continue
            y = evidence[k, i]
            t = replay(c.source, x)
            register(t)
            require(
                t != c.source and x.method == y["method"] and x.score is not None,
                "fallback cannot train",
            )
            measured = (y["answer_match"], y["strict"])
            if t in actions:
                require(actions[t][1] == measured, "paired collision")
                duplicates["paired"] += 1
                continue
            actions[t] = (x.method, measured, UNKNOWN, "P" + str(i))
        for j, (t, (arm, measured, blocked, ref)) in enumerate(actions.items()):
            cost = sum(
                b - a + d - z
                for tag, a, b, z, d in SequenceMatcher(
                    None, c.source, t, autojunk=False
                ).get_opcodes()
                if tag != "equal"
            )
            s = score_pair(c, t, cost, competitors=rivals)
            before = score_pair(c, t, cost, competitors=all_rivals)
            for field in ("S1", "S2", "S3", "S4", "score"):
                comparison[field] += int(s[field] != before[field])
            base = previous[k, "ORIGINAL", "raw"]

            def delta(u, v):
                return UNKNOWN if not v or u == UNKNOWN else int(u) - int(v)

            features = {
                m: UNKNOWN if s[m] is None else s[m]
                for m in ("S0", "S1", "S2", "S3", "S4", "S5")
            }
            output.append(
                {
                    "family": k,
                    "fold": split(k),
                    "body": j,
                    "action": arm,
                    "ref": ref,
                    "platform": "GE-02",
                    "question": 3,
                    "length": len(c.source),
                    "paragraphs": c.source.count("\n") + 1,
                    "q_chars": sum(map(len, c.questions)),
                    "edit": cost,
                    "length_change": len(t) - len(c.source),
                    "paragraph_change": t.count("\n") - c.source.count("\n"),
                    **features,
                    "visible_questions": sum(
                        o["status"] == "BOUND" for o in s["questions"]
                    ),
                    "blocked": blocked,
                    "delta_match": delta(measured[0], base["correct"]),
                    "delta_strict": delta(measured[1], base["strict"]),
                }
            )
    from scripts.run_geo001_round1 import save

    save(
        EXT / "fold_audit.json",
        {
            "cross_before": cross,
            "cross_after": 0,
            "rival_slots": 4 * len(data),
            "changed_fields": comparison,
            "duplicate_raw": duplicates,
            "unique_texts": len(owners),
            "families": len(groups),
        },
    )
    print(
        "distinct actions",
        len(output),
        "families",
        len(groups),
        "duplicate alternatives",
        duplicates,
    )
    return output


if __name__ == "__main__":
    write(EXT / "learning.csv", generated(*map(Path, sys.argv[1:])))
