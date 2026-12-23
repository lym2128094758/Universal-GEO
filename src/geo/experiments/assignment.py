"""Preregistered allocations for distinct article-family designs."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from random import Random
from typing import Literal
from uuid import UUID, uuid5

from pydantic import AwareDatetime, Field, model_validator

from geo.experiments.design import Strict, Text

Mode = Literal["paired", "blocked", "factorial_2x2", "multi_arm", "within_family"]
CELLS = ("G00", "G10", "G01", "G11")


class Assignment(Strict):
    experiment_id: UUID
    assignment_id: UUID
    family_id: UUID
    arm_id: Text | None
    decision_mechanism: Literal["deterministic_rule", "randomized_experiment"]
    exploration_prob: float | None = Field(gt=0, le=1)
    stratum: str
    assigned_at: AwareDatetime
    pair_id: UUID | None = None
    pair_side: Literal[0, 1] | None = None
    hold_reason: Literal["WAITING_FOR_STRATUM_PAIR"] | None = None

    @model_validator(mode="after")
    def validate_assignment(self) -> "Assignment":
        if (self.pair_id is None) != (self.pair_side is None):
            raise ValueError("Incomplete pair identity.")
        if (self.arm_id is None) != (self.hold_reason is not None):
            raise ValueError("An unassigned unit requires an explicit reason.")
        if (self.exploration_prob is not None) != (
            self.decision_mechanism == "randomized_experiment"
        ):
            raise ValueError("Probability requires an actual randomized assignment.")
        return self


def assign(
    experiment_id: UUID,
    families: Mapping[UUID, str],
    arms: Sequence[str],
    *,
    mode: Mode,
    seed: int,
    assigned_at: datetime,
) -> tuple[Assignment, ...]:
    if not families or not arms or len(set(arms)) != len(arms):
        raise ValueError("Unique arms and at least one family are required.")
    if mode == "paired" and len(arms) != 2:
        raise ValueError("Paired randomization requires exactly two arms.")
    if mode == "factorial_2x2" and tuple(arms) != CELLS:
        raise ValueError("Expected ordered 2x2 cells G00/G10/G01/G11.")
    if mode not in ("paired", "blocked", "factorial_2x2", "multi_arm", "within_family"):
        raise ValueError("Unknown allocation design.")
    if len(arms) < 2 and mode != "within_family":
        raise ValueError("Between-family designs require at least two arms.")

    result = []

    def emit(family, arm, probability=None, pair_id=None, side=None):
        result.append(
            Assignment(
                experiment_id=experiment_id,
                assignment_id=uuid5(experiment_id, f"{family}/{arm}"),
                family_id=family,
                arm_id=arm,
                decision_mechanism=(
                    "deterministic_rule"
                    if probability is None
                    else "randomized_experiment"
                ),
                exploration_prob=probability,
                stratum=families[family],
                assigned_at=assigned_at,
                pair_id=pair_id,
                pair_side=side,
                hold_reason="WAITING_FOR_STRATUM_PAIR" if arm is None else None,
            )
        )

    if mode == "within_family":
        for family in sorted(families):
            for arm in arms:
                emit(family, arm)
        return tuple(result)

    strata = defaultdict(list)
    for family in sorted(families):
        strata["" if mode == "multi_arm" else families[family]].append(family)
    rng = Random(seed)
    cycle = list(arms)
    rng.shuffle(cycle)
    offset = 0
    for stratum, group in sorted(strata.items()):
        rng.shuffle(group)
        if mode == "paired":
            for index in range(0, len(group) - 1, 2):
                left, right = group[index : index + 2]
                pair = uuid5(experiment_id, f"pair/{left}/{right}")
                flip = rng.randrange(2)
                emit(left, arms[flip], 0.5, pair, 0)
                emit(right, arms[1 - flip], 0.5, pair, 1)
            if len(group) % 2:
                emit(group[-1], None)
        else:
            for family in group:
                emit(family, cycle[offset % len(cycle)], 1 / len(cycle))
                offset += 1
    return tuple(result)
