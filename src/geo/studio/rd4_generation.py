"""Isolated local generation with compact schema and per-request accounting."""

import json
from time import monotonic

from geo.build_strategy import fingerprint
from geo.studio import models8


def schema(kind):
    fields = {
        "plan": {"id": "integer", "goal": "string"},
        "answer": {"answer": "string", "quote": "string", "source": "string"},
        "question": {"question": "string"},
    }
    spec = fields.get(kind, {"text": "string"})
    return {
        "type": "object",
        "properties": {k: {"type": v} for k, v in spec.items()},
        "required": list(spec),
        "additionalProperties": False,
    }


def infer(client, kind, prompt, limit, seed=137, temperature=0.0, constrained=True):
    body = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "seed": seed,
        "max_tokens": limit,
        "stream": True,
        "stream_options": {"include_usage": True},
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if constrained:
        body["response_format"] = {"type": "json_object", "schema": schema(kind)}
    before = models8._memory()
    start = monotonic()
    first = None
    usage = None
    finish = None
    parts = []
    with client.stream(
        "POST", "/v1/chat/completions", json=body, timeout=145
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                continue
            obj = json.loads(line[5:])
            if obj.get("usage"):
                usage = obj["usage"]
            for c in obj.get("choices", []):
                text = c.get("delta", {}).get("content")
                if text:
                    if first is None:
                        first = monotonic() - start
                    parts.append(text)
                if c.get("finish_reason"):
                    finish = c["finish_reason"]
    return {
        "kind": kind,
        "prompt": prompt,
        "prompt_hash": fingerprint(prompt),
        "seed": seed,
        "temperature": temperature,
        "limit": limit,
        "constrained": constrained,
        "usage": usage,
        "raw": "".join(parts),
        "finish": finish,
        "elapsed": monotonic() - start,
        "ttft": first,
        "ram_free_mib": before["available_mib"],
    }
