"""Source tags and evidence gates shared by the isolated experiment runners."""

import json
from collections.abc import Iterable
from enum import StrEnum
from hashlib import sha256

from geo.experiments.design import Strict


def digest(payload: object) -> str:
    encoded = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    return sha256(encoded).hexdigest()


class EvidenceState(StrEnum):
    SUPPORTED = "SUPPORTED"
    REFUTED = "REFUTED"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_RUN = "NOT_RUN"


class Profile(Strict):
    environment: str
    source: str
    simulated: bool
    real_model: bool
    web: bool = False
    published: bool = False
    customer_authorized: bool = False
    formal_evidence: bool = False


def fact_outcome(labels: Iterable[EvidenceState]) -> dict:
    labels = tuple(labels)
    if EvidenceState.REFUTED in labels:
        refuted = labels.count(EvidenceState.REFUTED)
        supported = labels.count(EvidenceState.SUPPORTED)
        unresolved = any(
            x in labels for x in (EvidenceState.UNKNOWN, EvidenceState.NOT_RUN)
        )
        return {
            "state": EvidenceState.REFUTED,
            "value": None if unresolved else supported / (supported + refuted),
            "gate": False,
        }
    if not labels or EvidenceState.UNKNOWN in labels:
        state = EvidenceState.UNKNOWN
    elif EvidenceState.NOT_RUN in labels:
        state = EvidenceState.NOT_RUN
    elif EvidenceState.SUPPORTED in labels:
        return {"state": EvidenceState.SUPPORTED, "value": 1.0, "gate": True}
    else:
        state = EvidenceState.NOT_APPLICABLE
    return {"state": state, "value": None, "gate": False}
