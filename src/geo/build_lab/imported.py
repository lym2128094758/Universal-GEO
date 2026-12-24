"""E4-E6 observation intake only. No network interface or platform automation."""

from collections import defaultdict
from datetime import date
from typing import Literal

from pydantic import Field, StrictBool, model_validator

from geo.experiments.design import Platform, Strict, Text
from geo.experiments.provenance import digest

from .contracts import Key
from .stats import aggregate, strata


class Record(Strict):
    family: Key
    query_id: Key
    arm: Key
    industry: Text
    platform: Platform
    product: Text
    model_version: Text
    epoch: Text
    observed: date
    evidence: Text
    authorization: Text
    authorized: StrictBool
    state: Literal["OBSERVED", "NOT_INDEXED", "FAILED", "UNKNOWN", "NO_ANSWER"]
    value: float | None

    @model_validator(mode="after")
    def valid(self):
        if (
            not self.authorized
            or not self.authorization.strip()
            or not self.evidence.strip()
            or (self.state == "OBSERVED") != (self.value is not None)
        ):
            raise ValueError("unauthorized or missing outcome")
        return self


class Imported(Strict):
    environment: Literal["E4", "E5", "E6"]
    metric: Literal["M03", "M04", "M05", "M06", "M08", "M09", "M12", "M13", "M14"]
    dataset: Text
    version: Text
    protocol_ref: Text
    arms: tuple[Key, ...] = Field(min_length=1)
    seed: int = 42
    records: tuple[Record, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def valid(self):
        if (self.environment == "E6") != (self.metric in ("M13", "M14")):
            raise ValueError("wrong measurement environment")
        if (
            any(r.value is not None and not 0 <= r.value <= 1 for r in self.records)
            and self.metric != "M13"
        ):
            raise ValueError("invalid proportion")
        return self


def imported_analysis(config, output, progress=None):
    from .runner import write

    c = Imported.model_validate(config)
    groups = defaultdict(list)
    seal = digest(c.model_dump(mode="json"))
    if progress:
        progress(0, len(c.records))
    for r in c.records:
        key = (r.platform, r.product, r.model_version, r.epoch)
        groups[key].append(
            r.model_dump(mode="json", exclude={"authorization", "evidence"})
            | {"receipt": digest(r.model_dump(mode="json"))}
        )
    opts = {"arms": list(c.arms), "metric": "value", "seed": c.seed}
    groups_out = [
        {
            "profile": list(k),
            "summary": aggregate(v, **opts),
            "industry": strata(v, "industry", **opts),
        }
        for k, v in groups.items()
    ]
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "import.json"
    if manifest.exists():
        import json

        if json.loads(manifest.read_bytes())["digest"] != seal:
            raise ValueError("frozen import changed")
    write(manifest, {"digest": seal, "protocol_ref": c.protocol_ref})
    result = {
        "status": "COMPLETED",
        "done": len(c.records),
        "total": len(c.records),
        "summary": groups_out,
        "environment": c.environment,
        "rows": [r for group in groups.values() for r in group],
        "metric": c.metric,
        "inference": "AUTHORIZED_IMPORT_ONLY",
    }
    write(output / "results.json", result)
    if progress:
        progress(len(c.records), len(c.records))
    return result
