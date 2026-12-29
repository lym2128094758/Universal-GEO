"""Versioned local-only language tasks on the existing authenticated inference session."""

import hashlib
import json
import time
from pathlib import Path
from uuid import uuid4

import httpx

TASKS = frozenset(
    [
        "ARTICLE_UNDERSTANDING",
        "QUERY_UNDERSTANDING",
        "ENTITY_EXTRACTION",
        "RELATION_EXTRACTION",
        "FACT_EXTRACTION",
        "COREFERENCE_RESOLUTION",
        "EVIDENCE_SELECTION",
        "STRATEGY_ANALYSIS",
        "EDIT_GENERATION",
        "FACT_VERIFICATION",
        "SEMANTIC_REVIEW",
        "ANSWER_GENERATION",
        "CITATION_ANALYSIS",
    ]
)


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def atomic(path, record):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix("." + uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def parse_fields(raw, fields):
    def unique(pairs):
        if len({k for k, v in pairs}) != len(pairs):
            raise TypeError("duplicate field")
        return dict(pairs)

    value = json.loads(raw, object_pairs_hook=unique)
    if (
        not isinstance(value, dict)
        or set(value) != set(fields)
        or not all(isinstance(v, str) for v in value.values())
    ):
        raise TypeError("invalid structured output")
    return value


def schema(keys):
    return {
        "type": "object",
        "properties": {k: {"type": "string"} for k in keys},
        "required": list(keys),
        "additionalProperties": False,
    }


def request(
    client,
    model,
    version,
    task,
    prompt,
    *,
    revision,
    limit,
    fields=(),
    cache=None,
    seed=5271,
):
    if (
        task not in TASKS
        or not all([model, version, revision, prompt.strip()])
        or not 1 <= limit < 4096
    ):
        raise ValueError("invalid task contract")
    params = {
        "seed": seed,
        "temperature": 0.0,
        "max_tokens": limit,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if fields:
        params["response_format"] = {"type": "json_object", "schema": schema(fields)}
    spec = {
        "model": model,
        "version": version,
        "task": task,
        "revision": revision,
        "input": fingerprint(prompt),
        "params": params,
        "context": 4096,
        "gateway": "bt5.1",
    }
    key = fingerprint(spec)
    p = Path(cache) / (key + ".json") if cache else None
    if p and p.exists():
        prior = json.loads(p.read_text(encoding="utf8"))
        if prior["spec"] != spec or prior["digest"] != fingerprint(prior["response"]):
            raise ValueError("cache integrity")
        response = prior["response"]
        if prior.get("key") != key or (
            response["status"] == "complete"
            and (
                response["finish"] != "stop"
                or response["parsed"]
                != (
                    parse_fields(response["raw"], fields) if fields else response["raw"]
                )
            )
        ):
            raise ValueError("cache response mismatch")
        return prior | {"cached": True}
    start = time.monotonic()
    result = {
        "status": "unavailable",
        "failure": None,
        "usage": None,
        "raw": "",
        "parsed": None,
        "finish": None,
    }
    try:
        conn, info = client()
        if info["version"] != version:
            raise ValueError("model artifact drift")
        res = conn.post(
            "/v1/chat/completions",
            json=params | {"messages": [{"role": "user", "content": prompt}]},
            timeout=180,
        )
        res.raise_for_status()
        payload = res.json()
        choice = payload["choices"][0]
        raw = choice["message"]["content"]
        finish = choice["finish_reason"]
        result.update(
            raw=raw,
            usage=payload.get("usage"),
            finish=finish,
            device=info.get("device_requested"),
            load_ms=info.get("load_ms"),
        )
        if finish != "stop":
            result.update(status="incomplete", failure=str(finish))
        elif not isinstance(raw, str) or not raw.strip():
            result.update(status="invalid", failure="empty")
        else:
            value = parse_fields(raw, fields) if fields else raw
            if fields and (
                not isinstance(value, dict)
                or set(value) != set(fields)
                or not all(isinstance(v, str) for v in value.values())
            ):
                raise TypeError("schema")
            result.update(status="complete", parsed=value)
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as e:
        result.update(status="invalid", failure=type(e).__name__)
    except (httpx.HTTPError, OSError, TimeoutError, RuntimeError) as e:
        result.update(
            status="unavailable",
            failure=type(e).__name__
            + (
                " " + str(e.response.status_code)
                if isinstance(e, httpx.HTTPStatusError)
                else ""
            ),
        )
    result["seconds"] = time.monotonic() - start
    record = {
        "key": key,
        "spec": spec,
        "response": result,
        "digest": fingerprint(result),
        "cached": False,
    }
    if p:
        atomic(
            p
            if result["status"] != "unavailable"
            else p.with_suffix("." + uuid4().hex + ".failed.json"),
            record,
        )
    return record
