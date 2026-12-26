"""Point-in-time, scope-specific, append-only research snapshots."""

import json
import os
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

TYPES = {"PREDICTED", "OBSERVED", "CAUSAL", "SYNTHETIC", "LOCAL_PROXY", "LIVE_PLATFORM"}
TRACE_FIELDS = [
    "source_article_id",
    "article_version_id",
    "root_family_id",
    "target_query_id_and_text",
    "user_constraints_and_frozen_mask",
    "article_features_pit_snapshot",
    "candidate_strategies_all_18",
    "selected_strategies_ordered",
    "unselected_strategies_with_reasons",
    "optimization_plan_snapshot",
    "operation_parameters_ssot_snapshot",
    "prompt_template_ver_and_hash",
    "model_snapshot_id_and_provider",
    "atomic_operation_traces",
    "before_after_patch_diff",
    "fact_and_quality_verification_result",
    "human_edit_diff_and_verdict",
    "accept_or_reject_reason_codes",
    "published_version_id_and_24h_hash",
    "live_platform_feedback_t7_t14_t30",
    "failure_cases_and_error_codes",
    "label_tier_and_propensity",
]


def stamp(value):
    t = datetime.fromisoformat(value)
    if t.utcoffset() is None:
        raise ValueError("Timezone required")
    return t.astimezone(UTC)


def encoded(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def checksum(data):
    return sha256(encoded(data).encode()).hexdigest()


def _check(ok, code):
    if not ok:
        raise ValueError(code)


def _sample(row, space, dates, revoked):
    train_until, dev_until, as_of = dates
    _check(row["space"] == space, "CROSS_PROJECT")
    _check(
        row["consent_allow_training"] is True
        and row["self_origin_flag"] is False
        and not row.get("revoked")
        and row["source_id"] not in revoked,
        "CONSENT_BLOCKED",
    )
    if row.get("consent_until"):
        _check(stamp(row["consent_until"]) > as_of, "CONSENT_EXPIRED")
    _check(
        all(
            isinstance(row[k], str) and row[k].strip()
            for k in (
                "root_family_id",
                "id",
                "source_id",
                "feature_version",
                "source_version",
            )
        ),
        "MISSING_LINEAGE",
    )
    kind = row["reward_kind"]
    _check(kind in TYPES, "UNKNOWN_REWARD")
    decision, features, available = map(
        stamp, (row["decided_at"], row["features_at"], row["available_at"])
    )
    _check(features <= decision <= available <= as_of, "FUTURE_INFORMATION")
    x = row["features"]
    _check(
        isinstance(x, list)
        and x
        and all(type(v) in (int, float) and isfinite(v) for v in x),
        "INVALID_FEATURES",
    )
    _check(
        type(row["reward"]) in (int, float) and isfinite(row["reward"]), "MISSING_LABEL"
    )
    prob = row.get("exploration_prob")
    if row["mechanism"] == "deterministic_rule":
        _check(prob is None, "DETERMINISTIC_MUST_BE_NULL")
    else:
        _check(
            row["mechanism"]
            in (
                "randomized_experiment",
                "epsilon_greedy",
                "thompson_sampling",
                "linucb",
            )
            and type(prob) in (int, float)
            and 0 < prob <= 1,
            "PROPENSITY_REQUIRED",
        )
    if kind == "CAUSAL":
        _check(
            prob is not None
            and row.get("preregistration")
            and row.get("verified_l3") is True,
            "NO_CAUSAL_BASIS",
        )
    usage = "DESCRIPTIVE_ONLY"
    if kind == "SYNTHETIC":
        _check(row.get("origin") == "SYNTHETIC", "INVALID_ORIGIN")
        usage = "SYNTHETIC_RESEARCH"
    elif row.get("use_for_training") is True:
        _check(
            row.get("origin") == "PROJECT"
            and kind in ("OBSERVED", "CAUSAL", "LIVE_PLATFORM"),
            "INELIGIBLE_LABEL",
        )
        _check(
            row.get("tier") in ("T2", "T3")
            and row.get("human_approved") is True
            and row.get("verified") is True
            and row.get("published") is True,
            "UNVERIFIED_OUTCOME",
        )
        trace = row["trace"]
        _check(
            set(TRACE_FIELDS) <= trace.keys()
            and trace["root_family_id"] == row["root_family_id"],
            "MISSING_TRACE",
        )
        _check(
            trace["article_features_pit_snapshot"] == x
            and trace["label_tier_and_propensity"]
            == {"tier": row["tier"], "exploration_prob": prob},
            "TRACE_MISMATCH",
        )
        usage = "APPROVED_RESEARCH"
    split = (
        "train" if decision < train_until else "dev" if decision < dev_until else "test"
    )
    _check(
        (split == "train" and available < train_until)
        or (split == "dev" and available < dev_until)
        or split == "test",
        "DELAYED_LABEL",
    )
    return {**deepcopy(row), "exploration_prob": prob, "split": split, "usage": usage}


def build_snapshot(rows, *, space, train_until, dev_until, as_of, revoked=()):
    dates = tuple(map(stamp, (train_until, dev_until, as_of)))
    _check(dates[0] < dates[1] < dates[2] and space, "Invalid chronology")
    clean = {}
    invalid = set()
    errors = Counter()
    families = defaultdict(set)
    sources = defaultdict(set)
    revocations = set(revoked) | {
        r["source_id"]
        for r in rows
        if r.get("space") == space and r.get("source_id") and r.get("revoked")
    }
    for r in rows:
        try:
            row = _sample(r, space, dates, revocations)
            identity = row["id"]
            if identity in clean:
                if checksum(clean[identity]) != checksum(row):
                    invalid.add(identity)
                    errors["ID_COLLISION"] += 1
                else:
                    errors["DUPLICATE"] += 1
                continue
            clean[identity] = row
            families[row["root_family_id"]].add(row["split"])
            sources[row["source_id"], row["source_version"]].add(row["split"])
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            errors[str(exc) if str(exc).isupper() else "MALFORMED"] += 1
    output = []
    for key, row in sorted(clean.items()):
        if key in invalid:
            errors["ID_COLLISION"] += 1
        elif len(families[row["root_family_id"]]) > 1:
            errors["FAMILY_LEAKAGE"] += 1
        elif len(sources[row["source_id"], row["source_version"]]) > 1:
            errors["SOURCE_LEAKAGE"] += 1
        else:
            output.append(row)
    quality = {
        "input": len(rows),
        "retained": len(output),
        "rejected": dict(errors),
        "splits": dict(Counter(r["split"] for r in output)),
        "usage": dict(Counter(r["usage"] for r in output)),
        "labels": dict(Counter(r["reward_kind"] for r in output)),
        "families": len({r["root_family_id"] for r in output}),
    }
    data = {
        "space": space,
        "rows": output,
        "quality": quality,
        "revoked": sorted(revocations),
        "schema_version": "research-1",
        "train_until": train_until,
        "dev_until": dev_until,
        "as_of": as_of,
        "family_split_hash": checksum(
            sorted({(r["root_family_id"], r["split"]) for r in output})
        ),
    }
    return {**data, "dataset_version": checksum(data)}


def verify(snapshot):
    data = {k: v for k, v in snapshot.items() if k != "dataset_version"}
    _check(checksum(data) == snapshot["dataset_version"], "SNAPSHOT_CHANGED")
    return snapshot


def training_rows(snapshot, kind, split="train", revoked=()):
    verify(snapshot)
    _check(kind in TYPES and split in ("train", "dev", "test"), "Invalid selection")
    rows = [
        deepcopy(row)
        for row in snapshot["rows"]
        if row["usage"] != "DESCRIPTIVE_ONLY"
        and row["reward_kind"] == kind
        and row["split"] == split
        and row["source_id"] not in revoked
    ]
    _check(
        rows and len({(len(r["features"]), r["feature_version"]) for r in rows}) == 1,
        "Empty or mixed feature snapshot",
    )
    return rows


_ARTIFACTS = ("samples.duckdb", "samples.parquet")


def _write_export(snapshot, directory):
    database, parquet = (directory / name for name in _ARTIFACTS)
    with duckdb.connect(str(database)) as conn:
        conn.execute(
            "CREATE TABLE samples(sample_id VARCHAR PRIMARY KEY, family VARCHAR, split VARCHAR, label VARCHAR, source_id VARCHAR, payload JSON)"
        )
        rows = [
            (
                r["id"],
                r["root_family_id"],
                r["split"],
                r["reward_kind"],
                r["source_id"],
                encoded(r),
            )
            for r in snapshot["rows"]
        ]
        if rows:
            conn.executemany("INSERT INTO samples VALUES (?,?,?,?,?,?)", rows)
        conn.execute(
            "CREATE TABLE manifest AS SELECT ? AS metadata",
            [encoded({k: v for k, v in snapshot.items() if k != "rows"})],
        )
        conn.execute("COPY samples TO ? (FORMAT PARQUET)", [str(parquet)])


def _export_rows(connection, query, params=()):
    rows = []
    for sample_id, family, split, kind, source, raw in connection.execute(
        query, params
    ).fetchall():
        row = json.loads(raw)
        _check(
            (sample_id, family, split, kind, source)
            == (
                row["id"],
                row["root_family_id"],
                row["split"],
                row["reward_kind"],
                row["source_id"],
            ),
            "Export index mismatch",
        )
        rows.append(row)
    return rows


def _inspect_export(directory, snapshot):
    """Verify all existing components before allowing an idempotent repair."""
    _check(not directory.is_symlink(), "Unexpected archive link")
    database, parquet = (directory / name for name in _ARTIFACTS)
    for path in (database, parquet):
        _check(not path.is_symlink(), "Unexpected archive link")
    expected = {k: v for k, v in snapshot.items() if k != "rows"}
    fields = "sample_id, family, split, label, source_id, payload"
    if database.exists():
        with duckdb.connect(str(database), read_only=True) as conn:
            manifest = json.loads(
                conn.execute("SELECT metadata FROM manifest").fetchone()[0]
            )
            _check(manifest == expected, "Snapshot mismatch")
            rows = _export_rows(
                conn, f"SELECT {fields} FROM samples ORDER BY sample_id"
            )
            verify({**manifest, "rows": rows})
    if parquet.exists():
        with duckdb.connect(":memory:") as conn:
            rows = _export_rows(
                conn,
                f"SELECT {fields} FROM read_parquet(?) ORDER BY sample_id",
                [str(parquet)],
            )
            verify({**expected, "rows": rows})
    return tuple(path.name for path in (database, parquet) if not path.exists())


def export_local(snapshot, path):
    """Verify both formats before publishing, then verify the winning export."""
    verify(snapshot)
    root = Path(path)
    root.mkdir(exist_ok=True, parents=True)
    directory = root / snapshot["dataset_version"]
    if _inspect_export(directory, snapshot):
        with TemporaryDirectory(dir=root, prefix=".shadow-export-") as area:
            staging = Path(area) / directory.name
            staging.mkdir()
            _write_export(snapshot, staging)
            _check(not _inspect_export(staging, snapshot), "Incomplete staged archive")
            try:
                staging.rename(directory)
            except OSError:
                if not directory.is_dir():
                    raise
                # A complete concurrent export wins. Repair only verified legacy
                # directories and create missing artifacts without overwriting.
                for name in _inspect_export(directory, snapshot):
                    try:
                        os.link(staging / name, directory / name)
                    except FileExistsError:
                        continue
    _check(not _inspect_export(directory, snapshot), "Incomplete published archive")
    return {"directory": directory.name, "verified_rows": len(snapshot["rows"])}


class Repository:
    """Store is the studio PostgreSQL adapter, not a discovery write role."""

    def __init__(self, store, space):
        _check(space, "Scope required")
        self.store, self.space = store, space

    def save(self, snapshot):
        verify(snapshot)
        _check(snapshot["space"] == self.space, "Scope mismatch")
        return self.store.save(
            self.space, "research_dataset", snapshot["dataset_version"], snapshot
        )

    def revoke(self, source_id, reason):
        _check(reason.strip() and source_id, "Revocation requires evidence")
        return self.store.save(
            self.space, "research_revoked", source_id, {"reason": reason}
        )

    def read(self, version):
        rows = self.store.read(self.space, "research_dataset", version)
        _check(rows, "Dataset missing")
        data = verify(rows[0]["body"])
        _check(
            data["space"] == self.space and data["dataset_version"] == version,
            "Scope mismatch",
        )
        revoked = set(data["revoked"]) | {
            r["name"] for r in self.store.read(self.space, "research_revoked")
        }
        if not any(r["source_id"] in revoked for r in data["rows"]):
            return data
        new = build_snapshot(
            data["rows"],
            space=self.space,
            revoked=revoked,
            **{k: data[k] for k in ("as_of", "train_until", "dev_until")},
        )
        return new

    def check_model(self, run):
        _check(
            run["space"] == self.space
            and run["dataset_version"]
            == self.read(run["dataset_version"])["dataset_version"],
            "Stale or revoked model",
        )
        return True
