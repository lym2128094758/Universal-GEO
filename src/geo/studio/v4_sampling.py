"""Offline multi-fidelity scheduling and prospective randomized allocation."""

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

LEVELS = (
    "program",
    "BM25",
    "BGE-M3",
    "RRF-rerank",
    "Qwen2.5-1.5B",
    "Qwen3-8B",
    "independent-review",
    "external-or-human",
)
POLICIES = ("random", "uncertainty", "diversity", "nonzero", "mf_evi")


@dataclass(frozen=True)
class Signals:
    nonzero: float
    potential: float
    uncertainty: float
    rarity: float
    diversity: float
    cost: float
    transfer: float

    def __post_init__(self):
        if (
            not math.isfinite(self.cost)
            or self.cost <= 0
            or not all(
                0 <= x <= 1
                for x in (
                    self.nonzero,
                    self.potential,
                    self.uncertainty,
                    self.rarity,
                    self.diversity,
                    self.transfer,
                )
            )
        ):
            raise ValueError("allocation signals")

    def weight(self, policy):
        if policy == "random":
            return 1.0
        if policy == "mf_evi":
            return (
                self.nonzero
                * (0.25 + self.potential + self.uncertainty)
                * (0.5 + self.rarity + self.diversity)
                * (0.5 + self.transfer)
                / self.cost
            )
        if policy not in POLICIES:
            raise ValueError("policy")
        return getattr(self, policy)


def probabilities(values, policy, epsilon=0.15):
    """Conditional distribution over the remaining pool before the next draw."""
    if not values or not 0 < epsilon <= 1:
        raise ValueError("exploration")
    scores = [v.weight(policy) for v in values]
    total = math.fsum(scores)
    return [
        epsilon / len(scores)
        + (1 - epsilon) * (s / total if total else 1 / len(scores))
        for s in scores
    ]


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


class Schedule:
    """Single writer. Callbacks must be idempotent and enforce their own I/O deadline."""

    def __init__(self, path, protocol, limits, attempts=2):
        self.path = Path(path)
        if (
            len(limits) != len(LEVELS)
            or any(type(n) is not int or n < 0 for n in limits)
            or limits[7]
            or attempts not in (1, 2, 3)
        ):
            raise ValueError("budget or external access")
        self.limits = tuple(limits)
        self.attempts = attempts
        self.identity = fingerprint([protocol, limits, attempts])
        self.jobs = {}
        if self.path.exists():
            disk = json.loads(self.path.read_text(encoding="utf8"))
            if disk["identity"] != self.identity or disk["checksum"] != fingerprint(
                disk["jobs"]
            ):
                raise ValueError("checkpoint mismatch")
            self.jobs = disk["jobs"]

    def save(self):
        self.path.parent.mkdir(exist_ok=True, parents=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "identity": self.identity,
                    "jobs": self.jobs,
                    "checksum": fingerprint(self.jobs),
                },
                allow_nan=False,
            ),
            encoding="utf8",
        )
        tmp.replace(self.path)

    def dispatch(self, level, input_id, callback):
        if type(level) is not int or not 0 <= level < 7:
            raise PermissionError("outside offline limits")
        key = fingerprint([self.identity, level, input_id])
        job = self.jobs.get(key, {"level": level, "tries": 0})
        if job.get("state") == "DONE":
            return job["value"]
        while job["tries"] < self.attempts:
            if (
                sum(v["tries"] for v in self.jobs.values() if v["level"] == level)
                >= self.limits[level]
            ):
                raise RuntimeError("level budget exhausted")
            job.update(tries=job["tries"] + 1, state="STARTED")
            self.jobs[key] = job
            self.save()
            try:
                value = callback()
                if value is None:
                    raise ValueError("missing observation")
                fingerprint(value)
            except (TimeoutError, OSError):
                job["state"] = "RETRY"
                self.save()
                continue
            except Exception:
                job["state"] = "INVALID"
                self.save()
                raise
            job.update(state="DONE", value=value)
            self.save()
            return value
        raise RuntimeError("attempts exhausted")
