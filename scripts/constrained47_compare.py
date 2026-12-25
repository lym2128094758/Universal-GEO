"""Paired offline diagnostic supplying fixture evidence through the same local model."""

import argparse
import json
from copy import deepcopy
from pathlib import Path
from time import monotonic

from geo.studio import models8
from scripts.constrained46_probe import trial, trials


class EvidenceView:
    def __init__(self, client, facts):
        self.client = client
        self.facts = facts
        self.actual_messages = None

    def post(self, url, *, json: dict, timeout):
        body = deepcopy(json)
        data = _read_option(body)
        ids = data["option"]["fact_ids"]
        evidence = [
            {
                k: f[k]
                for k in (
                    "fact_id",
                    "subject",
                    "kind",
                    "value",
                    "question",
                    "condition",
                )
                if k in f
            }
            for f in self.facts
            if f["fact_id"] in ids
        ]
        if not evidence or {f["fact_id"] for f in evidence} != set(ids):
            raise ValueError("Fixture evidence does not cover the selected facts")
        data["authorized_fixture_evidence"] = evidence
        body["messages"][1]["content"] = _dump(data)
        self.actual_messages = body["messages"]
        return self.client.post(url, json=body, timeout=timeout)


def _read_option(body):
    return json.loads(body["messages"][1]["content"])


def _dump(data):
    return json.dumps(data, ensure_ascii=False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("baseline", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding="utf8"))
    assert len(baseline["observations"]) == 24
    rows = list(trials())
    start = monotonic()
    observations = []
    with models8._local_chat_session(start + 240, None) as (client, profile):
        assert profile["version"] == baseline["profile"]["version"]
        for i, (case, original) in enumerate(
            zip(rows, baseline["observations"], strict=True), 1
        ):
            key, variant, fixture = case
            if variant != "fixture_query":
                continue
            assert original["operation"] == key and original["fixture"] == fixture
            ids = json.loads(original["prompt"][1]["content"])["option"]["fact_ids"]
            if not ids:
                observations.append(
                    {"operation": key, "paired": False, "reason": "NO_FACT_IDS"}
                )
                continue
            adapter = EvidenceView(client, fixture.get("facts", []))
            seen = trial(adapter, start + 240, key, variant, fixture, i)
            assert seen["prompt"] == original["prompt"]
            assert adapter.actual_messages != seen["prompt"]
            seen["prompt"] = adapter.actual_messages
            seen["paired"] = True
            seen["baseline"] = {
                k: original.get(k) for k in ("adapter", "verification", "ms")
            }
            observations.append(seen)
            print(
                key,
                original.get("adapter"),
                seen.get("adapter"),
                original.get("verification"),
                seen.get("verification"),
                flush=True,
            )
    result = {
        "scope": "production prompt unchanged; synthetic fixture evidence visible only in this diagnostic",
        "model": profile,
        "observations": observations,
        "total_ms": round(1000 * (monotonic() - start)),
    }
    with args.output.open("x", encoding="utf8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
