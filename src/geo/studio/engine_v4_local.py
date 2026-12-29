"""Private local inference. Model failure leaves explicit missing roles."""

import json
import os
import time
from pathlib import Path
from threading import Event

import httpx

from geo.build_verify.nli import OfflineNLI
from geo.studio import models8
from geo.studio.engine_v4_review import REASONS, review_pair


def machine(source, candidate, questions):
    from geo.studio.fix001_review import local_ballot

    ballot = None
    errors = {}
    origin = {}
    try:
        nli = OfflineNLI(
            Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb", batch_size=8
        )
        origin["B"] = nli.inference_contract
        infer = nli.infer_many
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        errors["B"] = type(exc).__name__
        infer = None
    votes = {}
    import secrets

    from geo.studio.engine_v4_review import prompts

    flip = bool(secrets.randbits(1))
    instructions = prompts(source, candidate, questions, flip)
    try:
        small = os.getenv("GEO_MVP_SMALL_MODEL")
        artifact = (
            models8.LocalChatArtifact(
                Path(small),
                "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",  # pragma: allowlist secret - public model digest
                "Qwen2.5 1.5B Q4_K_M",
            )
            if small
            else None
        )
        deadline = time.monotonic() + 300
        stop = Event()
        with models8.service._lease(deadline, stop):
            models8.service._release()
            with models8._local_chat_session(
                deadline, stop, context_size=4096, artifact=artifact
            ) as (client, backend):
                origin["AC"] = {k: backend[k] for k in ("version", "device_requested")}
                for role in "AC":
                    votes[role] = invoke_local(client, role, instructions[role][0])[
                        "answer"
                    ]
                ballot = local_ballot(client, source, candidate, questions, flip=flip)
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        httpx.HTTPError,
    ) as exc:
        # Partial responses are never substituted for an independent pair.
        errors["AC"] = type(exc).__name__
        votes.clear()

    def vote(role, prompt):
        if prompt != instructions[role][0]:
            raise ValueError("评审输入变化")
        return votes[role]

    vote.family = "Qwen"
    review = review_pair(
        source,
        candidate,
        questions,
        invoke=vote if votes else None,
        entail=infer,
        flip=flip,
    )
    return review | {
        "errors": errors,
        "origins": origin,
        "candidate_left": flip,
        "fix_review": ballot,
    }


def invoke_local(c, role, prompt):
    schema = {
        "type": "object",
        "properties": {
            "pick": {"type": "string", "enum": ["左", "右", "相当", "不明"]},
            "reason": {"type": "string", "enum": REASONS[role]},
        },
        "required": ["pick", "reason"],
        "additionalProperties": False,
    }
    body = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "seed": 137,
        "max_tokens": 80,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_object", "schema": schema},
    }
    start = time.monotonic()
    response = c.post("/v1/chat/completions", json=body, timeout=100)
    response.raise_for_status()
    obj = response.json()
    choice = obj["choices"][0]
    if choice["finish_reason"] != "stop":
        raise ValueError("incomplete review")
    result = json.loads(choice["message"]["content"])
    if (
        result.get("pick") not in ["左", "右", "相当", "不明"]
        or result.get("reason") not in REASONS[role]
    ):
        raise ValueError("schema")
    return {
        "answer": result,
        "elapsed": time.monotonic() - start,
        "usage": obj["usage"],
        "raw": choice["message"]["content"],
    }
