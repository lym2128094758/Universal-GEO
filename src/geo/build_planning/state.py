"""Finite, deterministic shadow planning. No article/strategy writes or provider I/O."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

Tag = Annotated[str, Field(min_length=1, max_length=256)]
Tags = frozenset[Tag]
Units = Annotated[StrictInt, Field(ge=0, le=10**9)]
Score = Annotated[StrictInt, Field(ge=-(10**9), le=10**9)]
NOOPS = frozenset({"NO_OP", "STR_CORE_0018", "S2-0018", "OP_18A"})


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Action(Contract):
    id: Tag
    strategy: Tag | None = None
    gain: Score
    cost: Units = 1
    risk: Units = 0
    limit: Annotated[StrictInt, Field(ge=1, le=64)] = 1
    requires: Tags = frozenset()
    any_of: tuple[Tags, ...] = ()
    prohibits: Tags = frozenset()
    provides: Tags = frozenset()
    invalidates: Tags = frozenset()
    after: Tags = frozenset()
    excludes: Tags = frozenset()
    facts: Tags = frozenset()
    evidence: Tags = frozenset()
    queries: Tags = frozenset()
    blocks: Tags = frozenset()
    removes: Tags = frozenset()
    adds: Tags = frozenset()
    version: Tag | None = None

    @model_validator(mode="after")
    def coherent(self):
        if (
            self.provides & self.invalidates
            or self.removes & self.adds
            or self.id in self.excludes
            or not all(self.any_of)
        ):
            raise ValueError("inconsistent effects or dependencies")
        if self.strategy in NOOPS or self.id in NOOPS:
            raise ValueError("NO_OP is implicit and never earns content gain")
        return self


class Bonus(Contract):
    members: Annotated[Tags, Field(min_length=2)]
    gain: Score


class Snapshot(Contract):
    article: Tag = "origin"
    features: Tags = frozenset()
    blocks: Tags = frozenset()
    history: tuple[Tag, ...] = ()
    versions: Tags = frozenset()
    used_evidence: Tags = frozenset()


class Problem(Snapshot):
    source: Literal["SYNTHETIC", "HISTORICAL_REPLAY", "LOCAL_PROXY"] = "LOCAL_PROXY"
    actions: Annotated[tuple[Action, ...], Field(max_length=256)]
    steps: Annotated[StrictInt, Field(ge=0, le=32)]
    budget: Units
    risk_budget: Units = 10**9
    spent: Units = 0
    strategies: Tags = frozenset()
    queries: Tags = frozenset()
    facts: dict[Tag, Tag] = Field(
        default_factory=dict
    )  # fact relation -> required evidence ID
    authorized: Tags = frozenset()
    failures: Tags = frozenset()
    checkpoints: tuple[Snapshot, ...] = ()
    synergy: Annotated[tuple[Bonus, ...], Field(max_length=1000)] = ()
    revocations: dict[Annotated[int, Field(ge=0)], Tags] = Field(default_factory=dict)

    @model_validator(mode="after")
    def coherent(self):
        ids = {a.id for a in self.actions}
        if len(ids) != len(self.actions) or self.budget < self.spent:
            raise ValueError("duplicate action or budget overrun")
        if any(not b.members <= ids.union(self.history) for b in self.synergy):
            raise ValueError("unknown synergy member")
        if any(
            not (a.excludes | a.after) <= ids.union(self.history) for a in self.actions
        ):
            raise ValueError("unknown dependency")
        return self


@dataclass(frozen=True, slots=True)
class State:
    features: Tags
    blocks: Tags
    versions: Tags
    used: Tags
    auth: Tags
    failures: Tags
    uses: tuple[int, ...]
    applied: Tags
    left: int
    risk: int
    steps: int
    # Future feasibility depends on the set of forbidden versions,
    # not the order of arrival. Immutable problem data never share caches.


@dataclass(frozen=True, slots=True)
class Node:
    state: State
    path: tuple[str, ...] = ()
    score: int = 0


class World:
    def __init__(self, p: Problem):
        self.p = p
        self.actions = {a.id: a for a in sorted(p.actions, key=lambda a: a.id)}
        self.index = {k: i for i, k in enumerate(self.actions)}
        self.conflicts = {
            k: a.excludes | frozenset(x.id for x in p.actions if k in x.excludes)
            for k, a in self.actions.items()
        }
        self.evidence = {
            a.id: a.evidence | frozenset(p.facts[f] for f in a.facts if f in p.facts)
            for a in p.actions
        }
        self.bonuses = {
            k: tuple(b for b in p.synergy if k in b.members) for k in self.actions
        }
        auth = p.authorized - p.revocations.get(0, frozenset())
        self.recovered = False
        snapshot = p
        if not p.used_evidence <= auth:
            snapshot = next(
                (s for s in reversed(p.checkpoints) if s.used_evidence <= auth), None
            )
            if snapshot is None:
                raise ValueError("revoked article requires a safe checkpoint")
            self.recovered = True
        self.root = Node(
            State(
                snapshot.features,
                snapshot.blocks,
                snapshot.versions | {snapshot.article},
                snapshot.used_evidence,
                auth,
                p.failures,
                tuple(snapshot.history.count(k) for k in self.actions),
                frozenset(snapshot.history),
                p.budget - p.spent,
                p.risk_budget,
                p.steps,
            )
        )
        self.checkpoint = snapshot.article

    def reject(self, s: State, a: Action):
        if not s.steps:
            return "STEP_LIMIT"
        if a.id in s.failures:
            return "PRIOR_FAILURE"
        if self.p.strategies and (a.strategy or a.id) not in self.p.strategies:
            return "STRATEGY"
        if a.queries and not a.queries & self.p.queries:
            return "UNRELATED_QUERY"
        if a.cost > s.left or a.risk > s.risk:
            return "BUDGET"
        if s.uses[self.index[a.id]] >= a.limit:
            return "USE_LIMIT"
        if a.version in s.versions:
            return "VERSION_CYCLE"
        if self.conflicts[a.id] & s.applied:
            return "EXCLUSION"
        if (
            a.prohibits & s.features
            or not a.after <= s.applied
            or not a.requires <= s.features
            or any(not g & s.features for g in a.any_of)
        ):
            return "PREREQUISITE"
        if not a.blocks <= s.blocks or not a.removes <= s.blocks or a.adds & s.blocks:
            return "BLOCK_VERSION"
        if a.facts - self.p.facts.keys() or not self.evidence[a.id] <= s.auth:
            return "UNAUTHORIZED"
        revoked = self.p.revocations.get(self.p.steps - s.steps + 1)
        if revoked and (revoked & s.used or revoked & self.evidence[a.id]):
            return "REVOCATION"
        return None

    def advance(self, n: Node, a: Action):
        s = n.state
        if self.reject(s, a):
            return None
        i = self.index[a.id]
        applied = s.applied | {a.id}
        gain = a.gain
        if a.id not in s.applied:
            gain += sum(b.gain for b in self.bonuses[a.id] if b.members <= applied)
        state = State(
            (s.features - a.invalidates) | a.provides,
            (s.blocks - a.removes) | a.adds,
            s.versions | {a.version} if a.version else s.versions,
            s.used | self.evidence[a.id],
            s.auth - self.p.revocations.get(self.p.steps - s.steps + 1, frozenset()),
            s.failures,
            s.uses[:i] + (s.uses[i] + 1,) + s.uses[i + 1 :],
            applied,
            s.left - a.cost,
            s.risk - a.risk,
            s.steps - 1,
        )
        return Node(state, n.path + (a.id,), n.score + gain)

    def replay(self, path):
        n = self.root
        for k in path:
            a = self.actions[k]
            new = self.advance(n, a)
            if new is None:
                raise ValueError(f"invalid plan {k}: {self.reject(n.state, a)}")
            n = new
        return n

    def optimistic(self, n: Node):
        """Every positive remaining use plus every unearned positive interaction.

        Relax cost, permissions, dependencies and exclusions. No future step can
        contribute more than one use; each bonus fires only on first completion.
        Integer arithmetic avoids floating point pruning of true optima.
        """
        s = n.state
        possible = []
        for a, used in zip(self.actions.values(), s.uses, strict=True):
            if a.gain > 0:
                possible.extend([a.gain] * min(s.steps, max(0, a.limit - used)))
        possible.sort(reverse=True)
        return (
            n.score
            + sum(possible[: s.steps])
            + sum(
                b.gain
                for b in self.p.synergy
                if b.gain > 0 and not b.members <= s.applied
            )
        )

    def explain(self, path):
        n = self.root
        result = []
        for k in path:
            a = self.actions[k]
            nxt = self.advance(n, a)
            result.append(
                {
                    "operation": k,
                    "base": a.gain,
                    "interaction": nxt.score - n.score - a.gain,
                    "cost": a.cost,
                    "risk": a.risk,
                    "remaining": nxt.state.left,
                    "blocks": sorted(nxt.state.blocks),
                    "features": sorted(nxt.state.features),
                    "authorized": sorted(nxt.state.auth),
                }
            )
            n = nxt
        return result
