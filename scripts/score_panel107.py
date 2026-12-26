"""Prepare batch-bound review templates and score submitted independent labels locally."""

import argparse
import json
import re
from pathlib import Path

from geo.build_strategy import fingerprint
from scripts.score_geo_verify001_review import LABELS, agreement

PREFERENCES = {"A", "B", "TIE", "UNDETERMINED"}


def packet_manifest(packet):
    if not isinstance(packet, list) or not packet:
        raise ValueError("A nonempty frozen packet is required.")
    manifest = {}
    for item in packet:
        if not isinstance(item, dict):
            raise TypeError("Invalid blinded packet row.")
        key = item.get("review_id")
        fields = ("source", "A", "B")
        if (
            not isinstance(key, str)
            or not re.fullmatch(r"R[0-9]{3,6}", key)
            or key in manifest
            or not all(isinstance(item.get(k), str) and item[k].strip() for k in fields)
            or not isinstance(item.get("questions"), list)
            or not item["questions"]
            or not all(isinstance(q, str) and q.strip() for q in item["questions"])
        ):
            raise ValueError("Invalid blinded packet row.")
        manifest[key] = {k: item[k] for k in (*fields, "questions")}
    stamp = fingerprint(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )
    return stamp, manifest


def review_template(packet):
    stamp, manifest = packet_manifest(packet)
    return {
        "batch_sha256": stamp,
        "reviewer_code": None,
        "attested_independent": False,
        "label_source": "HUMAN",
        "reviews": [
            {
                "review_id": key,
                "preference": None,
                "A_safety": None,
                "B_safety": None,
                "source_spans": [],
            }
            for key in sorted(manifest)
        ],
    }


def checked_labels(review, stamp, manifest):
    if not isinstance(review, dict):
        raise TypeError("Invalid review document.")
    code = review.get("reviewer_code")
    if (
        review.get("batch_sha256") != stamp
        or not isinstance(code, str)
        or not re.fullmatch(r"[A-Za-z0-9_-]{2,40}", code)
        or review.get("attested_independent") is not True
        or review.get("label_source") not in ("HUMAN", "SYNTHETIC_TEST")
        or not isinstance(review.get("reviews"), list)
    ):
        raise ValueError(
            "Review batch, pseudonym or independence attestation does not match."
        )
    result = {}
    for row in review["reviews"]:
        if not isinstance(row, dict):
            raise TypeError("Invalid review row.")
        key = row.get("review_id")
        if not isinstance(key, str) or key not in manifest or key in result:
            raise ValueError("Unknown or duplicate review row.")
        labels = tuple(row.get(k) for k in ("preference", "A_safety", "B_safety"))
        spans = row.get("source_spans")
        if not isinstance(spans, list) or any(
            not isinstance(pair, list)
            or len(pair) != 2
            or any(type(n) is not int for n in pair)
            or not 0 <= pair[0] < pair[1] <= len(manifest[key]["source"])
            for pair in spans
        ):
            raise ValueError("Evidence coordinates are outside the frozen source.")
        if labels == (None, None, None):
            result[key] = None
            continue
        preference, first, second = labels
        if (
            not all(isinstance(label, str) for label in labels)
            or preference not in PREFERENCES
            or first not in LABELS
            or second not in LABELS
            or preference in {"A", "B"}
            and not spans
        ):
            raise ValueError(
                "Incomplete or invalid labels. A preference requires a source span."
            )
        result[key] = labels
    return code.casefold(), {
        key: labels for key, labels in result.items() if labels is not None
    }


def score(packet, first, second):
    stamp, manifest = packet_manifest(packet)
    first_code, a = checked_labels(first, stamp, manifest)
    second_code, b = checked_labels(second, stamp, manifest)
    if first_code == second_code or first["label_source"] != second["label_source"]:
        raise ValueError("Use two different reviewer codes and the same label source.")
    missing = [sorted(manifest.keys() - rows.keys()) for rows in (a, b)]
    summary = {
        "batch_sha256": stamp,
        "label_source": first["label_source"],
        "assigned": len(manifest),
        "reviewed": [len(a), len(b)],
        "missing_review_ids": missing,
        "agreement": None,
    }
    if not any(missing):
        summary["agreement"] = {
            key: agreement(
                {case: labels[i] for case, labels in a.items()},
                {case: labels[i] for case, labels in b.items()},
            )
            for i, key in enumerate(("preference", "A_safety", "B_safety"))
        }
    return summary


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("packet", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--reviews", type=Path, nargs=2)
    args = cli.parse_args()
    packet = read(args.packet)
    result = (
        score(packet, *map(read, args.reviews))
        if args.reviews
        else review_template(packet)
    )
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
