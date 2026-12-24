"""Reproduce the retained duplication before evaluating the isolated move recipe."""

import argparse
import json
from pathlib import Path

from .engine import CONCLUSION, catalog, fingerprint, preview, require


def replay(folder):
    record = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    t = record["arms"]["A"]["retained"]
    original = t.encode()
    historical = record["arms"]["D"]["retained"]
    receipt = json.loads(
        next(folder.glob("execution-*.json")).read_text(encoding="utf-8")
    )["receipt"]
    require(
        not receipt["is_mock"] and fingerprint(t) == receipt["source_sha256"],
        "SOURCE_MISMATCH",
    )
    (patch,) = receipt["patches"]
    require(
        patch["operation_id"] == "OP_01A" and patch["action"] == "replace",
        "WRONG_PATCH",
    )
    a, b = patch["original_byte_start"], patch["original_byte_end"]
    require(original[a:b].decode() == patch["before"], "PATCH_MISMATCH")
    replayed = (original[:a] + patch["after"].encode() + original[b:]).decode()
    phrase = CONCLUSION.search(t)[0]
    require(
        replayed == historical
        and fingerprint(replayed) == receipt["generated_sha256"]
        and replayed.count(phrase) == 2,
        "DUPLICATION_NOT_REPRODUCED",
    )
    plan = record["offer"]["plan"]
    locks = [r for r in plan["blocks"] if r["access"] == "FROZEN"]
    require(
        len(locks) == receipt["freeze"]["range_count"]
        and all(
            fingerprint(t[r["codepoint_start"] : r["codepoint_end"]]) == r["sha256"]
            for r in locks
        ),
        "FREEZE_MISMATCH",
    )
    frozen = [[r["codepoint_start"], r["codepoint_end"]] for r in locks]
    check = preview(t, record["query"], frozen)
    move = preview(t, "", frozen)
    require(
        check["reason"] == "QUERY_MISMATCH"
        and not check["changed"]
        and move["changed"]
        and move["text"].count(phrase) == 1,
        "REPLAY_REGRESSION",
    )
    return {
        "case": folder.parent.name + "/" + folder.name,
        "baseline_count": 2,
        "history_sha256": fingerprint(historical),
        "query_replay": check["reason"],
        "original_unchanged": check["text"] == t,
        "structural_only_count": move["text"].count(phrase),
        "structural_sha256": fingerprint(move["text"]),
        "frozen_ranges_verified": len(frozen),
        "publish": move["publish"],
        "new_provider_calls": 0,
    }


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--history", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)

    def save(name, data):
        (args.out / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )

    save("catalog.json", catalog())
    if args.history:
        save(
            "replay.json",
            [replay(args.history / name / "q2") for name in ("r1-edu-01", "r1-sw-01")],
        )


if __name__ == "__main__":
    main()
