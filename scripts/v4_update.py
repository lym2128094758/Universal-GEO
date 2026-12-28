"""Local-only versioned shadow retraining and lifecycle fault rehearsal."""

import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import mean
from uuid import UUID

from geo.studio.engine_v3_lab import measure
from geo.studio.engine_v4 import optimize, render_checked
from geo.studio.engine_v4_review import digest, review_pair
from geo.studio.v4_lifecycle import (
    Scope,
    State,
    StrategyPolicy,
    TransitionEvidence,
    decide,
    discover,
    monitor,
    review_event,
    transition,
)
from geo.studio.v4_reward import estimate, read_model
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.v4_active import evaluate
from scripts.v4_hurdle import fit_hurdle, group, split_families

AT = datetime(2026, 1, 22, tzinfo=UTC)
DAY = timedelta(days=1)


def simulate():
    base = Scope("E06", "s1", "p1", "m1", "simulation", "a1", "industry-A", "short")
    other = replace(base, industry="industry-B")
    policy = StrategyPolicy(
        1,
        AT - 20 * DAY,
        AT + 10 * DAY,
        "simulated",
        AT - 2 * DAY,
        AT + 2 * DAY,
        14 * 86400,
        ("m1",),
    )

    def events(scope, gains):
        return [
            {
                "id": scope.industry + str(i),
                "at": (AT - (len(gains) - i) * DAY).isoformat(),
                "expires": (AT + 3 * DAY).isoformat(),
                "gain": x,
                "scope": scope.key,
                "kind": "paired_outcome",
            }
            for i, x in enumerate(gains)
        ]

    positive = events(base, [0.2] * 5)
    failed = events(base, [0.2] * 5 + [-0.3] * 6)
    different = positive + events(other, [-0.2] * 6)
    results = []

    def case(name, rows, *, scope=base, requested=None, p=policy, **kw):
        value = monitor(scope, requested or scope, p, AT, rows, **kw)
        results.append(
            {
                "scenario": name,
                "fixture": True,
                "industry": scope.industry,
                "state": value["status"],
                "flags": "|".join(value["reasons"]),
                "kept": value["events"],
                "ewma": value["ewma"],
                "cusum": value["cusum"],
                "negative_run": value["negative_run"],
                "production": False,
            }
        )
        return value

    case("cold", [])
    case("initial", positive)
    case("negative_shift", failed)
    case("platform_change", positive, requested=replace(base, algorithm="a2"))
    case("model_change", positive, requested=replace(base, model_version="m2"))
    case("cross_a", different)
    case("cross_b", different, scope=other)
    case(
        "evidence_expired", positive, p=replace(policy, last_verified_at=AT - 15 * DAY)
    )
    case("review_due", positive, p=replace(policy, next_review_at=AT))
    case("consent_lost", positive, revoked={base.key})
    case("expired_sample", [r | {"expires": AT.isoformat()} for r in positive])
    case("revoked_sample", positive, revoked={r["id"] for r in positive[:3]})
    case("paused", positive, paused=True)
    case("new_scope", positive, requested=replace(base, article_type="long"))
    case("parameter_change", positive, requested=replace(base, parameter_version="p2"))
    case("revalidated_research", positive, p=replace(policy, last_verified_at=AT))
    proof = TransitionEvidence(UUID(int=1))
    states = [State.S0_LATENT_PATTERN]
    for target in (State.S1_HYPOTHESIS, State.S2_CANDIDATE_DSL, State.S3_NOVELTY_AUDIT):
        states.append(transition(states[-1], target, proof))
    try:
        transition(states[-1], State.S4_OFFLINE_L1, proof)
    except ValueError:
        pass
    else:
        raise ValueError("unverified transition")
    warning = transition(State.S9_MONITORING, State.S10_DECAY_ALERT, proof)
    review = transition(warning, State.S11_REVERIFY_OR_REVISE, proof)
    archived = transition(review, State.S13_DORMANT_ARCHIVE, proof)
    return results, {
        "discovery_trace": states,
        "missing_approval": "DENIED",
        "decay_trace": [State.S9_MONITORING, warning, review, archived],
        "production_updates": 0,
    }


def attribution(preview):
    joint = next((r for r in preview["candidates"] if r["id"] == "joint"), None)
    if not joint:
        return None
    source = preview["original"]
    qs = preview["questions"]
    anchors = [d["evidence"] for d in preview["diagnosis"]]

    def score(t):
        return mean(z["value"] for z in measure(t, qs, anchors))

    zero = score(source)
    both = score(joint["text"]) - zero
    single = []
    for r, q in zip(joint["ranges"], joint["targets"], strict=True):
        candidate, _ = render_checked(source, qs, "qa", [r], [q], None)
        single.append(score(candidate) - zero)
    a, b = single
    return {
        "a": a,
        "b": b,
        "joint": both,
        "phi_a": (a + both - b) / 2,
        "phi_b": (b + both - a) / 2,
        "joint_eligible": joint["eligible"],
        "training": False,
    }


def collect(base, train, additions):
    docs = {
        d["id"]: d
        for d in read(next(base.glob("GEO-ENGINE-V2/10_*/sealed/design.json")))
    }
    dev = next(base.glob("GEO-ENGINE-V3/14_*/dev"))
    index = group(train)
    retained = []
    trace = []
    credit = []
    for k in sorted(additions):
        source = docs[k]["text"]
        qs = docs[k]["questions"][:2]
        result = optimize(source, qs)
        selected = next(
            r for r in result["candidates"] if r["id"] == result["selected_id"]
        )
        event = review_event(result, review_pair(source, selected["text"], qs), at=AT)
        scope = Scope(
            selected["id"],
            "v4",
            "default",
            "qwen25_15b",
            "offline",
            "ge02",
            index[k][0]["topic"],
            "natural",
        )
        policy = StrategyPolicy(1, AT - DAY, AT + DAY, "offline", AT)
        fallback = decide(result, scope, monitor(scope, scope, policy, AT, []))
        attributed = attribution(result)
        if attributed is not None:
            credit.append({"family": k, **attributed})
        # Only an exact replay of a prior research arm may carry its archived outcome.
        original = next(r for r in index[k] if r["arm"] == "A0")
        old = next((r for r in index[k] if r["arm"] == "A3"), None)
        row = next((r for r in result["candidates"] if r["id"] == "E06"), None)
        same = bool(
            old
            and row
            and read(dev / (k + ".json"))["items"]["A3"]["text"] == row["text"]
        )
        admitted = bool(same and old["y"] is not None and original["y"] is not None)
        if admitted:
            retained.extend([original, old])
        trace.append(
            {
                "family": k,
                "diagnoses": len(result["diagnosis"]),
                "candidates": len(result["candidates"]),
                "selected": selected["id"],
                "review": event["status"],
                "cold_start": fallback["id"],
                "proxy": event["proxy"],
                "E06_matches_prior_A3": same,
                "observed_prior_delta": old["y"] if admitted else None,
                "research_pair": admitted,
                "machine_training": False,
                "production": False,
            }
        )
    return retained, trace, credit


def update(out, early, extra, validation):
    if (
        not extra
        or set(group(early)) & set(group(extra))
        or set(group(early + extra)) & set(group(validation))
        or any(r["split"] != "calibrate" for r in validation)
    ):
        raise ValueError("invalid data partition")
    proposal = early + extra
    withdrawn = extra[0]["family"]
    clean = [r for r in proposal if r["family"] != withdrawn]
    if withdrawn in group(clean):
        raise ValueError("revocation")
    versions = {}
    for tag, records in (
        ("initial", early),
        ("expanded", proposal),
        ("withdrawn", clean),
    ):
        model = fit_hurdle(records)
        path = out / (tag + ".json")
        freeze(out, {path.name: model})
        versions[tag] = (path, file_hash(path))
    # Inject a synthetic adverse model for a separate rollback drill, never a training label.
    old = read_model(*versions["initial"])
    adverse = {
        **old,
        "change": [0.0] * (len(old["change"]) - 1) + [12.0],
        "positive": [0.0] * (len(old["positive"]) - 1) + [12.0],
        "large_up": [0.0] * (len(old["large_up"]) - 1) + [12.0],
    }
    freeze(out, {"fault.json": adverse})
    versions["fault"] = (out / "fault.json", file_hash(out / "fault.json"))
    results = []

    def switch(tag):
        model = read_model(*versions[tag])
        pred = [estimate(model, r["x"]) for r in validation]
        state = {
            "tag": tag,
            "digest": versions[tag][1],
            "outputs": digest(pred),
            "production": False,
        }
        temp = out / "pointer.tmp"
        temp.write_text(tag, encoding="utf8")
        temp.replace(out / "shadow-pointer.txt")
        actual = (out / "shadow-pointer.txt").read_text(encoding="utf8")
        if (
            digest(
                [estimate(read_model(*versions[actual]), r["x"]) for r in validation]
            )
            != state["outputs"]
        ):
            raise ValueError("switch")
        results.append(state | evaluate(model, validation))
        return pred

    first = switch("initial")
    switch("expanded")
    degraded = (
        results[-1]["mae"] > results[0]["mae"]
        or results[-1]["accuracy"] < results[0]["accuracy"]
    )
    if degraded and switch("initial") != first:
        raise ValueError("failed rollback after real drift")
    switch("withdrawn")
    switch("fault")
    if results[-1]["mae"] <= results[0]["mae"] or switch("initial") != first:
        raise ValueError("rollback")
    return results, {
        "increment_degraded": degraded,
        "old_pairs": sum(r["arm"] != "A0" for r in early),
        "additional_pairs": len(extra) // 2,
        "withdrawn_families": 1,
        "retrained_pairs_after_withdrawal": sum(r["arm"] != "A0" for r in clean),
        "validation_families": len(group(validation)),
        "active": "initial",
        "rollback_predictions_equal": True,
        "production_updates": 0,
    }


def run(base, fit, out):
    rows = read(fit / "outcomes-local.json")
    split = split_families(r["family"] for r in rows)
    if any(r["split"] != split[r["family"]] for r in rows):
        raise ValueError("split")
    train = [r for r in rows if r["split"] == "train"]
    validation = [r for r in rows if r["split"] == "calibrate"]
    early = set(sorted(group(train))[:48])
    initial = [r for r in train if r["family"] in early and r["y"] is not None]
    freeze(
        out,
        {
            "scope-local.json": {
                "initial": sorted(early),
                "source": file_hash(fit / "outcomes-local.json"),
                "archive": "V3-dev",
                "runtime": "shadow",
            }
        },
    )
    extra, trace, credit = collect(base, train, set(group(train)) - early)
    proposals = discover(train)
    audit = discover(train, [p["key"] for p in proposals])
    if not all(x["status"] == "DUPLICATE" for x in audit):
        raise ValueError("duplicate")
    cases, states = simulate()
    versions, summary = update(out / "shadow", initial, extra, validation)
    for k, data in (
        ("lifecycle", cases),
        ("versions", versions),
        ("proposals", proposals),
        ("feedback", trace),
        ("credit", credit),
    ):
        write(out / f"v4-{k}.csv", data)
    facts = (
        summary
        | states
        | {
            "matched": sum(x["E06_matches_prior_A3"] for x in trace),
            "credits": len(credit),
            "duplicates_detected": len(audit),
            "real_human_reviews": 0,
            "model_reviews_invoked": 0,
        }
    )
    freeze(out, {"v4-update.json": facts})
    print(facts)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
