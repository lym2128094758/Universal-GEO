"""WP13-A result extension and explicit no-release states."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from geo.shared.contracts.v1 import VerificationResult

POLICY_VERSION = "wp13a-deterministic-v1"
Mode = Literal["OFFLINE_RESEARCH", "CONTROLLED_EXPERIMENT", "PRODUCTION"]
Status = Literal[
    "PASS",
    "BLOCKED",
    "REVIEW_REQUIRED",
    "INSUFFICIENT_EVIDENCE",
    "VERIFIER_UNAVAILABLE",
    "NOT_APPLICABLE",
]


class DeterministicResult(VerificationResult):
    """An offline verification projection; the frozen formal result still requires a float."""

    rerank_delta: float | None
    edit_ratio: Annotated[float | None, Field(ge=0)]
    shrink_ratio: Annotated[float | None, Field(ge=0, le=1)]
    deterministic_status: Status
    policy_version: Literal["wp13a-deterministic-v1"] = POLICY_VERSION
    mode: Mode
    publication_eligible: Literal[False] = False


def result(run: UUID, key: UUID, mode: Mode, **values) -> dict:
    return DeterministicResult(
        schema_version="1.0",
        verification_id=key,
        run_id=run,
        mode=mode,
        overall_pass=False,
        rerank_delta=None,
        **values,
    ).model_dump(mode="json")
