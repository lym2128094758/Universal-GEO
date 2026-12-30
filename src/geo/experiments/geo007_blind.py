"""Local-only claim ballots. Never calls a provider or verifies a person's identity."""

import hashlib
import json
import re
import secrets
from collections import Counter
from copy import deepcopy
from fractions import Fraction

VERSION = "geo007-claims-v1"
UNKNOWN = "UNKNOWN"
CHOICES = ("YES", "NO", UNKNOWN)
FIELDS = (
    "answers_question",
    "answer_correct",
    "answer_complete",
    "source_correct",
    "quote_located",
    "supports_claim",
    "condition_omitted",
    "reference_conflict",
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def loads(text):
    def unique(pairs):
        require(len(pairs) == len(dict(pairs)), "duplicate key")
        return dict(pairs)

    return json.loads(text, object_pairs_hook=unique)


def digest(value, *, legacy=False):
    data = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=legacy,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(data.encode()).hexdigest()


def parse(case):
    if case["observation"] != "complete":
        return dict.fromkeys(("answer", "source", "quote"), "")
    result = loads(case["response"])
    require(
        type(result) is dict
        and set(result) == {"answer", "source", "quote"}
        and all(type(x) is str for x in result.values()),
        "invalid response",
    )
    return result


def claims(answer, cuts=None):
    """Only propose boundaries. The coordinator can refine them before assignment."""
    if not answer.strip():
        require(cuts in (None, []), "empty answer")
        return [{"start": 0, "end": len(answer), "text": answer, "empty": True}]
    if cuts is None:
        cuts = []
        for match in re.finditer(r"[。！？；;\n]+", answer):
            pos = match.end()
            if answer[cuts[-1] if cuts else 0 : pos].strip() and answer[pos:].strip():
                cuts.append(pos)
    require(
        type(cuts) is list
        and all(type(x) is int and 0 < x < len(answer) for x in cuts)
        and sorted(set(cuts)) == cuts,
        "invalid claim boundaries",
    )
    spans = [
        {"start": s, "end": e, "text": answer[s:e], "empty": False}
        for s, e in zip([0, *cuts], [*cuts, len(answer)], strict=True)
    ]
    require(all(x["text"].strip() for x in spans), "blank claim")
    return spans


def material(case, cuts=None):
    """Explicit projection. No family, previous scores, method, model or old identifiers."""
    passages, targets = case["passages"], case["targets"]
    require(
        type(passages) is dict
        and passages
        and all(
            type(k) is str and type(v) is str and k.strip() and v.strip()
            for k, v in passages.items()
        )
        and type(targets) is list
        and len(set(targets)) == len(targets)
        and set(targets) <= passages.keys(),
        "source scope",
    )
    require(
        type(case["question"]) is str
        and case["question"].strip()
        and type(case["references"]) is list
        and all(type(x) is str for x in case["references"]),
        "invalid context",
    )
    response = parse(case)
    return {
        "question": case["question"],
        "references": case["references"],
        "passages": list(map(list, passages.items())),
        "targets": targets,
        "response": response,
        "observed": case["observation"] == "complete",
        "claims": claims(response["answer"], cuts),
    }


def issue(batch, seat, disputes=None):
    """Return coordinator key only. Reconstruct the packet from the key at verification."""
    require(
        (seat in ("A", "B") and disputes is None) or (seat == "C" and disputes),
        "seat scope",
    )
    ids = (
        list(batch["materials"])
        if seat != "C"
        else list(dict.fromkeys(i for i, _ in disputes))
    )
    secrets.SystemRandom().shuffle(ids)
    nonce = secrets.token_hex(16)
    return {
        "seat": seat,
        "batch_digest": digest(batch),
        "nonce": nonce,
        "order": ids,
        "scope": digest([] if disputes is None else list(disputes.items())),
    }


def packet(batch, key, disputes=None):
    seat = key["seat"]
    require(
        (seat in ("A", "B") and disputes is None) or (seat == "C" and disputes),
        "seat scope",
    )
    ids = key["order"]
    scope = set(batch["materials"]) if seat != "C" else {i for i, _ in disputes}
    require(
        len(ids) == len(scope)
        and set(ids) == scope
        and digest(batch) == key["batch_digest"]
        and key["scope"] == digest([] if disputes is None else list(disputes.items())),
        "assignment drift",
    )
    rows = []
    for i in ids:
        item = batch["materials"][i]
        prompts = []
        for n, claim in enumerate(item["claims"]):
            fields = FIELDS if seat != "C" else disputes.get((i, n), ())
            if fields:
                prompts.append(
                    {
                        "claim": claim,
                        "judgments": {f: {"value": "", "basis": ""} for f in fields},
                    }
                )
        rows.append(
            {
                "code": digest([key["nonce"], seat, i])[:20],
                "context": {
                    k: item[k]
                    for k in (
                        "question",
                        "references",
                        "passages",
                        "targets",
                        "response",
                        "observed",
                    )
                },
                "items": prompts,
            }
        )
    return {
        "version": VERSION,
        "mode": batch["mode"],
        "seat": seat,
        "reviewer": "",
        "rows": deepcopy(rows),
    }


def check_value(context, claim, field, value):
    require(value in CHOICES, "judgment required")
    if not context["observed"]:
        require(value == UNKNOWN, "unobserved")
    if value != "YES":
        return
    if claim["empty"]:
        require(
            field
            not in (
                "answers_question",
                "answer_correct",
                "answer_complete",
                "supports_claim",
            ),
            "empty answer",
        )
    r = context["response"]
    source = dict(context["passages"]).get(r["source"].strip())
    if field in ("source_correct", "quote_located", "supports_claim"):
        require(source, "unresolved source")
    if field == "quote_located":
        require(
            r["quote"].strip() and r["quote"].strip() in source, "wrong quote or source"
        )
    if field == "supports_claim":
        require(r["quote"].strip(), "missing quote")


def verify(batch, key, ballot, disputes=None):
    expected = packet(batch, key, disputes)
    require(
        type(ballot) is dict
        and set(ballot) == set(expected)
        and all(ballot[f] == expected[f] for f in ("mode", "seat", "version")),
        "ballot header",
    )
    require(
        type(ballot["reviewer"]) is str
        and re.fullmatch(r"[A-Za-z0-9_-]{3,32}", ballot["reviewer"]),
        "reviewer code",
    )
    require(
        type(ballot["rows"]) is list and len(ballot["rows"]) == len(expected["rows"]),
        "missing rows",
    )
    result = {}
    for i, row, template in zip(
        key["order"], ballot["rows"], expected["rows"], strict=True
    ):
        require(
            set(row) == set(template)
            and row["code"] == template["code"]
            and digest(row["context"]) == digest(template["context"])
            and type(row["items"]) is list
            and len(row["items"]) == len(template["items"]),
            "material drift",
        )
        for x, y in zip(row["items"], template["items"], strict=True):
            require(
                set(x) == set(y)
                and digest(x["claim"]) == digest(y["claim"])
                and set(x["judgments"]) == set(y["judgments"]),
                "claim or field drift",
            )
            n = batch["materials"][i]["claims"].index(y["claim"])
            # The next seat sees only the canonical field order, never the
            # order chosen by a reviewer or by their JSON editor.
            for field in y["judgments"]:
                choice = x["judgments"][field]
                require(
                    type(choice) is dict
                    and set(choice) == {"value", "basis"}
                    and type(choice["basis"]) is str
                    and choice["basis"].strip(),
                    "missing basis",
                )
                check_value(template["context"], y["claim"], field, choice["value"])
                result[i, n, field] = choice["value"]
    return result


def compare(batch, keys, ballots):
    require([k["seat"] for k in keys] == ["A", "B"] and len(ballots) == 2, "two seats")
    left, right = [verify(batch, k, b) for k, b in zip(keys, ballots, strict=True)]
    require(
        ballots[0]["reviewer"].casefold() != ballots[1]["reviewer"].casefold(),
        "same reviewer",
    )
    disputes = {}
    for (i, n, f), v in left.items():
        if v != right[i, n, f]:
            disputes.setdefault((i, n), []).append(f)
    return left, right, disputes


def agreement(pairs, final):
    """A/B raw and complete-case agreement. Cohen's kappa uses binary complete pairs."""
    matrix = Counter(pairs)
    known = [(a, b) for a, b in pairs if UNKNOWN not in (a, b)]
    n = len(known)
    same = sum(a == b for a, b in known)
    yes_a = sum(a == "YES" for a, b in known)
    yes_b = sum(b == "YES" for a, b in known)
    chance = yes_a * yes_b + (n - yes_a) * (n - yes_b)
    denominator = n * n - chance
    final_counts = Counter(final)
    return {
        "paired_claims": len(pairs),
        "raw_equal": sum(a == b for a, b in pairs),
        "raw_agreement": sum(a == b for a, b in pairs) / len(pairs)
        if pairs
        else UNKNOWN,
        "disputes": sum(a != b for a, b in pairs),
        "matrix_ab": {a: {b: matrix[a, b] for b in CHOICES} for a in CHOICES},
        "binary_n": n,
        "binary_equal": same,
        "binary_agreement": same / n if n else UNKNOWN,
        "kappa": str(Fraction(n * same - chance, denominator))
        if denominator
        else UNKNOWN,
        "final_n": len(final) - final_counts[UNKNOWN],
        "final": {x: final_counts[x] for x in CHOICES},
    }


def summarize(batch, keys=None, ballots=None, adjudication=None):
    left, right, disputes = (
        compare(batch, keys, ballots) if ballots is not None else ({}, {}, {})
    )
    third = {}
    if adjudication is not None:
        key, c = adjudication
        require(
            key["seat"] == "C" and disputes and key.get("parents") == digest(ballots),
            "stale arbitration",
        )
        third = verify(batch, key, c, disputes)
        require(
            c["reviewer"].casefold() not in {b["reviewer"].casefold() for b in ballots},
            "same adjudicator",
        )
    result = {
        "mode": batch["mode"],
        "version": VERSION,
        "identity_verified": False,
        "human_status": UNKNOWN,
        "causal_adoption": UNKNOWN,
        "primary_ballots": 2 if ballots is not None else 0,
        "arbitration_ballots": int(bool(third)),
        "pending_fields": sum(map(len, disputes.values())) if not third else 0,
        "groups": {},
    }
    for group, info in batch["groups"].items():
        indexes = [
            (i, n)
            for i in info["ids"]
            for n in range(len(batch["materials"][i]["claims"]))
        ]
        fields = {}
        for f in FIELDS:
            entries = [(i, n, f) for i, n in indexes]
            pairs = [(left[e], right[e]) for e in entries] if left else []
            final = [
                left[e] if left and left[e] == right[e] else third.get(e, UNKNOWN)
                for e in entries
            ]
            fields[f] = agreement(pairs, final)
        result["groups"][group] = {
            "slots": info["slots"],
            "materials": len(info["ids"]),
            "claims": len(indexes),
            "fields": fields,
        }
    return result
