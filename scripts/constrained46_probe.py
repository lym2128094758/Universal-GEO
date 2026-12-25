"""Run the exact constrained operation prompts on one installed loopback model."""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import monotonic
from uuid import UUID

from geo.build_strategy import adapt_response, execute, model_request
from geo.build_verify import verify
from geo.infrastructure.llm.adapter import LLMResponse, Usage
from geo.studio import models8

MODEL = "Qwen3 8B Q4_K_M"
WRONG_QUERY = "北极星到地球有多远？"


def trials():
    # Reuse the audited synthetic DTOs, removing their pre-built model response.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests/unit"))
    from test_build_strategy import INVENTORY, example

    for key, operation in INVENTORY.items():
        if operation["route"] != "CONSTRAINED":
            continue
        base = example(key)
        base.pop("response", None)
        base.pop("source", None)
        for variant, payload in (
            ("fixture_query", base),
            ("unrelated_query", {**base, "query": WRONG_QUERY}),
        ):
            yield key, variant, payload


def trial(client, deadline, key, variant, payload, index):
    trace = UUID(int=index)
    try:
        request = model_request(
            key, payload, trace_id=trace, model=MODEL, max_tokens=160
        )
    except ValueError as exc:
        return {
            "operation": key,
            "variant": variant,
            "preflight": str(exc),
            "model_called": False,
        }

    body = {
        "messages": [m.model_dump() for m in request.messages],
        "max_tokens": request.max_tokens,
        "temperature": 0,
        "seed": 42,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    started = monotonic()
    r = client.post(
        "/v1/chat/completions", json=body, timeout=max(0.1, deadline - monotonic())
    )
    result = {
        "operation": key,
        "variant": variant,
        "http": r.status_code,
        "model_called": True,
        "ms": int(1000 * (monotonic() - started)),
        "fixture": payload,
        "prompt": body["messages"],
    }
    if r.status_code != 200:
        return result
    message = r.json()
    choice = message["choices"][0]
    usage = message.get("usage") or {}
    response = LLMResponse(
        text=choice["message"].get("content") or "",
        provider="local-llama",
        requested_model=MODEL,
        model=MODEL,
        model_snapshot_id=models8.QWEN_PIN,
        model_config_version="offline-check46",
        prompt_template_version=request.prompt_template_version,
        finish_reason=choice["finish_reason"],
        usage=Usage(
            source="provider",
            **{
                k: usage.get(k)
                for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            },
        ),
        latency_ms=result["ms"],
        trace_id=trace,
    )
    result["response"] = response.model_dump(mode="json")
    try:
        adapted = adapt_response(request, response)
    except ValueError as exc:
        result["adapter"] = str(exc)
        return result
    candidate = execute(key, {**payload, **adapted})
    result["adapter"] = "MATCH"
    result["execution"] = {
        k: candidate[k] for k in ("status", "changed", "reason", "publish")
    }
    if candidate["changed"]:
        edits = [
            {"start": a, "end": b, "before": payload["text"][a:b], "after": text}
            for a, b, text in candidate["details"]["edits"]
        ]
        audit = verify(
            payload["text"],
            candidate["text"],
            frozen=payload["frozen"],
            source_sha256=payload["version"],
            authorized=[f["value"] for f in payload.get("facts", [])],
            patches=edits,
            as_of=datetime(2026, 12, 25, tzinfo=UTC),
        )
        result["verification"] = audit["status"]
        result["findings"] = [r["code"] for r in audit["findings"]]
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    rows = list(trials())
    assert len(rows) == 24 and len({r[0] for r in rows}) == 12
    if args.output.exists():
        raise ValueError("Choose a new output file")
    args.output.parent.mkdir(exist_ok=True)
    result = {
        "suite": "24 synthetic DTOs, 12 operations, paired by supplied query",
        "operator_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "observations": [],
        "source_sha256": {
            name: sha256(Path(name).read_bytes()).hexdigest()
            for name in (
                "scripts/constrained46_probe.py",
                "src/geo/studio/models8.py",
                "tests/unit/test_build_strategy.py",
            )
        },
    }
    started = monotonic()
    deadline = started + 240
    try:
        with models8._local_chat_session(deadline, None) as (client, profile):
            result["profile"] = profile
            for i, row in enumerate(rows, 1):
                record = trial(client, deadline, *row, i)
                result["observations"].append(record)
                print(
                    i,
                    record["operation"],
                    record["variant"],
                    record.get("adapter", record.get("preflight")),
                    record.get("verification"),
                    flush=True,
                )
    except ValueError as exc:
        result["failure"] = str(exc)
    result["total_ms"] = int((monotonic() - started) * 1000)
    with args.output.open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    if len(result["observations"]) != len(rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
