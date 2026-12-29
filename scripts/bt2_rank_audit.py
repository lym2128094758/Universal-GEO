"""Audit frozen B9 and paired controls from sealed FIX-001 runs."""

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from itertools import combinations
from math import comb, isclose
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from geo.studio import bt2_rank, v4_reward
from scripts.bt_infer import peers, search
from scripts.rd3_runner import file_hash
from scripts.rd4_score471 import score

RESEEDS = (74021, 17041, 33107, 68019, 95203, 103331, 71117, 30139)
ROOTS = {"natural": "17_", "opportunity": "18_"}
ARTIFACT = "geo-v4-hurdle-1"
HIST_DIGEST = "650778026f10768d5c626eab0cd238001a7e022b4c0a59cb2eed8450fcf24e7d"  # pragma: allowlist secret - frozen model digest


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def save(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load(root):
    cfg = read(root / "protocol-v2-r1.json")
    for name, digest in cfg["inputs"].items():
        if file_hash(root / "sealed" / name) != digest:
            raise ValueError("sealed data digest mismatch")
    manifest = read(root / "preregistration.json")
    if cfg["inputs"] != manifest["inputs"] or manifest["reward"] != HIST_DIGEST:
        raise ValueError("registered study differs")
    docs = read(root / "sealed/design.json")
    refs = read(root / "sealed/hidden-local.json")
    hashes = read(root / "selection-lock.json")
    if len(docs) != len(hashes) or set(refs) != set(hashes):
        raise ValueError("incomplete family set")
    return docs, refs, hashes, manifest["model"]["qwen25_15b"]


def equal_prediction(archive, replay):
    if archive["state"] != replay["state"]:
        return False
    if archive["state"] == "ABSTAIN":
        return archive["reason"] == replay["reason"]
    return all(
        isclose(archive[key], replay[key], rel_tol=1e-12, abs_tol=1e-12)
        for key in ("rank", "expected_gain")
    )


def cross_family_shuffle(prepared):
    """Shuffle only edit scores within operation; retain baseline ranks and support."""
    rng = random.Random(bt2_rank.SEED)
    groups = defaultdict(list)
    allocated = {}
    for family, _, _, diag in prepared:
        for k in diag["supported_fixed"]:
            p = diag["predictions"][k]
            if k == "noop":
                allocated[family, k] = p["rank"]
            else:
                groups[p["operation"]].append((family, k, p["rank"]))
    for edits in groups.values():
        shuffled = [x[2] for x in edits]
        rng.shuffle(shuffled)
        allocated.update(
            ((f, k), rank) for (f, k, _), rank in zip(edits, shuffled, strict=True)
        )
    return allocated


def outcome(root, d, labels, docs, versions, rows, lookup, model, seen_requests):
    """Re-score original receipts for all eligible bodies and hidden questions."""
    found = {}
    memo = {}
    comp = peers(d, docs)
    for role, ref in enumerate(labels):
        for candidate, arm in lookup.items():
            old = rows[role, arm]
            if versions[arm] != old["body"]:
                raise ValueError("wrong candidate lineage")
            r = old["record"]
            t = versions[arm]
            key = role, t
            if key not in memo:
                snap = search(t, comp, ref)
                receipt = read(root / "cache" / (r["request"] + ".json"))
                pr = prompt(ref["query"], snap)
                identity = fingerprint(
                    json.dumps([model, "answer", pr, 165, 137, 0], ensure_ascii=False)
                )
                if (
                    identity != r["request"]
                    or receipt["key"] != identity
                    or receipt["prompt"] != pr
                    or receipt["model_version"] != model
                    or receipt["prompt_hash"] != fingerprint(pr)
                    or (
                        receipt["kind"],
                        receipt["limit"],
                        receipt["seed"],
                        receipt["temperature"],
                    )
                    != ("answer", 165, 137, 0)
                ):
                    raise ValueError("unbound source receipt")
                val = score(receipt["raw"], receipt["finish"], snap, ref)
                memo[key] = {k: int(val[k]) for k in ("adopted", "correct", "parsed")}
                seen_requests.add(identity)
            metrics = memo[key]
            if any(metrics[k] != r[k] for k in metrics):
                raise ValueError("outcome mismatch")
            found[role, candidate] = metrics
    return found


def build(root, cohort, weight, digest):
    docs, refs, hashes, version = load(root)
    prepared = []
    docs_by_id = {d["id"]: d for d in docs}
    support = []
    selection = []
    metrics = []
    seen_requests = set()
    for d in docs:
        family = d["id"]
        path = root / "chosen" / (family + ".json")
        if file_hash(path) != hashes[family]:
            raise ValueError("selection lock mismatch")
        frozen = read(path)
        preview = frozen["preview"]
        if (d["text"], d["questions"]) != (preview["original"], preview["questions"]):
            raise ValueError("wrong preview source")
        choices, diag = bt2_rank.select(
            preview, family_id=family, path=weight, digest=digest, ablations=True
        )
        if (choices["B8_ORIGINAL"], choices["B9_ORIGINAL"]) != (
            frozen["decisions"]["B8"],
            frozen["decisions"]["B9"],
        ):
            raise ValueError("historical policy mismatch")
        by_id = {r["id"]: r for r in preview["candidates"]}
        for ident in diag["eligible"]:
            r = by_id[ident]
            p = diag["predictions"][ident]
            if not equal_prediction(r["prediction"], p):
                raise ValueError("historical score mismatch")
            support.append(
                {
                    "cohort": cohort,
                    "family": family,
                    "candidate_id": ident,
                    "operation": r["operation"],
                    "strategy": r["strategy"],
                    "changed": int(ident != "noop"),
                    "substantive": int(r["substantive"]),
                    "state": p["state"],
                    "reason": p.get("reason", ""),
                    "rank": p["rank"],
                    "expected_gain": p["expected_gain"],
                    "cost": r["cost"],
                }
            )
        prepared.append((family, choices, frozen, diag))
    allocated = cross_family_shuffle(prepared)
    for family, choices, frozen, diag in prepared:
        d = docs_by_id[family]
        preview = frozen["preview"]
        by_id = {r["id"]: r for r in preview["candidates"]}
        variants = frozen["versions"]
        choices["B9_SHUFFLED_ACROSS_FAMILIES"] = max(
            diag["supported_fixed"],
            key=lambda k: (allocated[family, k], -by_id[k]["cost"]),
            default="noop",
        )
        ids = diag["eligible"]
        prior = read(root / "qwen25_15b" / (family + ".json"))
        if any(x["family"] != family for x in prior):
            raise ValueError("outcome family drift")
        raw = {
            (x["role"], x["arm"]): {"record": x, "body": variants[x["arm"]]}
            for x in prior
        }
        arms = {k: "candidate:" + k if k != "noop" else "B0" for k in ids}
        if any(variants[v] != by_id[k]["text"] for k, v in arms.items()):
            raise ValueError("candidate body drift")
        labels = refs[family]["hidden"][:2]
        if len(raw) != len(prior) or set(raw) != {
            (role, arm) for role in range(len(labels)) for arm in variants
        }:
            raise ValueError("incomplete answer rows")
        values = outcome(
            root, d, labels, docs, variants, raw, arms, version, seen_requests
        )
        rules = [(bt2_rank.SEED, k, v) for k, v in choices.items()]
        for seed in RESEEDS[1:]:
            other, _ = bt2_rank.select(
                preview, family_id=family, path=weight, digest=digest, seed=seed
            )
            rules += [
                (seed, k, other[k])
                for k in ("E06_RANDOM", "RANDOM_ELIGIBLE", "B9_SHUFFLED")
            ]
        for seed, method, ident in rules:
            candidate = by_id[ident]
            row = {
                "cohort": cohort,
                "family": family,
                "method": method,
                "seed": seed,
                "candidate_id": ident,
                "operation": candidate["operation"],
                "changed": int(ident != "noop"),
                "substantive": int(candidate["substantive"]),
                "eligible_count": len(ids),
                "short_count": len(diag["short"]),
                "supported_count": len(diag["supported_fixed"]),
            }
            selection.append(row)
            for role in range(len(labels)):
                metrics.append(row | {"role": role} | values[role, ident])
        for role in range(len(labels)):
            better = {k: values[role, k]["adopted"] for k in ids}
            upper = bt2_rank.oracle(ids, better)
            observed = {k: v for k, v in better.items() if values[role, k]["parsed"]}
            upper_parsed = bt2_rank.oracle(ids, observed)
            metrics.append(
                {
                    "cohort": cohort,
                    "family": family,
                    "method": "ORACLE",
                    "seed": bt2_rank.SEED,
                    "candidate_id": "",
                    "operation": "",
                    "changed": "",
                    "substantive": "",
                    "eligible_count": len(ids),
                    "short_count": len(diag["short"]),
                    "supported_count": len(diag["supported_fixed"]),
                    "role": role,
                    "adopted": upper["best"],
                    "correct": max(values[role, k]["correct"] for k in ids),
                    "parsed": int(bool(upper_parsed["measured"])),
                }
            )
    return selection, metrics, support, len(seen_requests)


def exact(wins, losses):
    n = wins + losses
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / (2**n))


def analysis(rows, support, invocations):
    grouped = defaultdict(dict)
    for r in rows:
        g = r["cohort"], r["role"], r["method"], r["seed"]
        assert r["family"] not in grouped[g]
        grouped[g][r["family"]] = r
    result = []
    for (cohort, role, rule, seed), g in sorted(grouped.items()):
        ref = grouped[cohort, role, "NO_OP", bt2_rank.SEED]
        short = grouped[cohort, role, "E06_ALWAYS", bt2_rank.SEED]
        if set(g) != set(ref):
            raise ValueError("unpaired")
        for comparator, base in (("NO_OP", ref), ("E06_ALWAYS", short)):
            ds = Counter(r["adopted"] - base[k]["adopted"] for k, r in g.items())
            both = [k for k in g if g[k]["parsed"] and base[k]["parsed"]]
            result.append(
                {
                    "cohort": cohort,
                    "role": role,
                    "method": rule,
                    "seed": seed,
                    "comparison": comparator,
                    "n": len(g),
                    "strict": sum(r["adopted"] for r in g.values()),
                    "target_correct": sum(r["correct"] for r in g.values()),
                    "changed": (
                        sum(r["changed"] for r in g.values())
                        if rule != "ORACLE"
                        else None
                    ),
                    "substantive": (
                        sum(r["substantive"] for r in g.values())
                        if rule != "ORACLE"
                        else None
                    ),
                    "win": ds[1],
                    "loss": ds[-1],
                    "tie": ds[0],
                    "p_exact": exact(ds[1], ds[-1]) if rule != "ORACLE" else None,
                    "both_parsed": len(both),
                    "strict_parsed": sum(g[k]["adopted"] for k in both),
                    "reference_strict_parsed": sum(base[k]["adopted"] for k in both),
                }
            )
    domains = []
    for name in ROOTS:
        sub = [r for r in support if r["cohort"] == name]
        values = grouped[name, 0, "B9_ORIGINAL", bt2_rank.SEED]
        controls = grouped[name, 0, "E06_ALWAYS", bt2_rank.SEED]
        ident = grouped[name, 0, "NO_OP", bt2_rank.SEED]
        changed = [k for k, r in values.items() if r["operation"] == "E06"]
        counts = Counter(r["family"] for r in sub if r["operation"] == "E06")
        unique_ops = sorted({r["operation"] for r in sub})
        different = [
            k
            for k in values
            if values[k]["candidate_id"] != controls[k]["candidate_id"]
        ]
        domains.append(
            {
                "cohort": name,
                "families": len(values),
                "eligible_rows": len(sub),
                "eligible_edits": sum(r["changed"] for r in sub),
                "supported_edits": sum(
                    r["changed"] for r in sub if r["state"] == "SHADOW"
                ),
                "e06_edits": sum(counts.values()),
                "e06_families": len(counts),
                "families_competing_short": sum(v > 1 for v in counts.values()),
                "e06_b9_selected": len(changed),
                "e06_b9_original_strict": sum(ident[k]["adopted"] for k in changed),
                "e06_b9_edited_strict": sum(values[k]["adopted"] for k in changed),
                "b9_diff_always": len(different),
                "b9_diff_always_in_short_families": sum(k in counts for k in different),
                "short_alone_original_strict": sum(ident[k]["adopted"] for k in counts),
                "short_alone_edited_strict": sum(
                    controls[k]["adopted"] for k in counts
                ),
                "answer_receipts_replayed": invocations[name],
                "operation_domains": {
                    op: dict(Counter(r["state"] for r in sub if r["operation"] == op))
                    for op in unique_ops
                },
            }
        )
    return result, domains


def training(fit):
    rows = read(fit / "outcomes-local.json")
    summary = read(fit / "training-local.json")
    splits = read(fit / "reward-split.json")
    model = v4_reward.read_model(fit / "reward-model.json", HIST_DIGEST)
    assert summary["model_sha256"] == HIST_DIGEST
    seen = set()
    groups = Counter()
    known = Counter()
    comparisons = defaultdict(list)
    for r in rows:
        key = r["family"], r["arm"]
        if r["split"] != splits[key[0]] or key in seen:
            raise ValueError("training identity mismatch")
        seen.add(key)
        groups[r["split"], r["operation"]] += 1
        if r["y"] is not None:
            known[r["split"], r["operation"]] += 1
            comparisons[r["family"]].append(r)
        v4_reward.estimate(model, r["x"])
    per = [
        {
            "split": a,
            "operation": b,
            "rows": n,
            "observed": known[a, b],
            "families": len(
                {r["family"] for r in rows if (r["split"], r["operation"]) == (a, b)}
            ),
        }
        for (a, b), n in sorted(groups.items())
    ]
    pair_count = Counter()
    for group in comparisons.values():
        for a, b in combinations(group, 2):
            if a["y"] != b["y"]:
                pair_count[a["split"]] += 1
    assert len(rows) == summary["records"] == 591
    assert dict(Counter(splits.values())) == summary["split"]
    return per, {
        "artifact": ARTIFACT,
        "digest_prefix": HIST_DIGEST[:12],
        "family_splits": summary["split"],
        "training_rows": summary["train_rows"],
        "calibration_rows": summary["cal_rows"],
        "test_rows": summary["test_rows"],
        "unobserved_edits": summary["missing_edits"],
        "unique_prompts": summary["unique_prompts"],
        "unequal_pairs": dict(pair_count),
        "training_operations": sorted(
            {
                r["operation"]
                for r in rows
                if r["split"] == "train" and r["y"] is not None
            }
        ),
        "features": list(v4_reward.COLUMNS),
        "feature_ablations": bt2_rank.ABLATIONS,
        "reseed": list(RESEEDS),
        "promoted": False,
    }


def run(fix, fit, out, public):
    out.mkdir(parents=True, exist_ok=True)
    public.mkdir(parents=True, exist_ok=True)
    train, model = training(fit)
    selection, outcomes, support, invocations = [], [], [], {}
    for cohort, prefix in ROOTS.items():
        root = next(fix.glob(prefix + "*"))
        selected, scored, domain, count = build(
            root, cohort, fit / "reward-model.json", HIST_DIGEST
        )
        selection.extend(selected)
        outcomes.extend(scored)
        support.extend(domain)
        invocations[cohort] = count
        print(cohort, len(domain), len(scored), count, flush=True)
    comparisons, domains = analysis(outcomes, support, invocations)
    for name, rows in (
        ("bt02-selection.csv", selection),
        ("bt02-outcomes.csv", outcomes),
        ("bt02-support.csv", support),
        ("bt02-performance.csv", comparisons),
        ("bt02-training.csv", train),
    ):
        write(out / name, rows)
        if name != "bt02-selection.csv":
            write(public / name, rows)
    summary = {
        "model": model,
        "domains": domains,
        "generated": 0,
        "production_enabled": False,
        "formal_new_holdout": "PENDING_BT12",
    }
    save(out / "bt02-audit.json", summary)
    save(public / "bt02-audit.json", summary)
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("fix", "fit", "out", "public"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
