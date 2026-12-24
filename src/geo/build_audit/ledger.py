"""Reconcile the exported CSV against all seven ledgers and visible payloads."""

import json
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import file_digest

from geo.build_audit import cell, child, digest, read, rows, sources
from geo.generation.open_slots import BY_OPERATION


def manifest(root):
    checked = 0
    bad = []
    for line in (root / "SHA256SUMS.txt").read_text(encoding="utf-8-sig").splitlines():
        expected, name = line.split("  ", 1)
        path = child(root, name)
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected:
                bad.append(name)
        checked += 1
    if bad or not checked:
        raise ValueError(f"Frozen manifest mismatch: {bad}")
    return checked


def classify(text, finish, expects_json):
    if not isinstance(text, str) or not text.strip():
        return "EMPTY_TRUNCATED" if finish == "length" else "EMPTY_BODY"
    if finish == "length":
        return "VISIBLE_TRUNCATED"
    if not expects_json:
        return "TEXT"
    try:
        obj = json.loads(text)
    except ValueError:
        return "INVALID_JSON"
    if obj in ({}, [], None, ""):
        return "EMPTY_JSON"
    if not isinstance(obj, dict) or not obj.get("edits"):
        return "INVALID_EDIT_SCHEMA"
    return "EDIT_JSON"


def fingerprint(obj):
    return digest(json.dumps(obj, ensure_ascii=False, sort_keys=True))


def response_class(item, envelope, probe):
    if not envelope:
        if item["returned"]:
            raise ValueError("Returned model missing retained envelope")
        if item["outcome"] == "ERR_PROVIDER_HTTP_429":
            if probe.get("http") == 429 and probe.get("quota"):
                return "HTTP_429_QUOTA"
            if probe.get("http") == 429 and probe.get("rate_limit"):
                return "HTTP_429_RATE"
            return "HTTP_429_UNSPECIFIED"
        return item["outcome"]
    response = envelope["response"]
    if (
        response["is_mock"]
        or response["trace_id"] != item["trace"]
        or response["ledger_call_id"] != item["call_id"]
    ):
        raise ValueError("Receipt identity or provenance mismatch")
    if (
        response["model"] != item["returned"]
        or response["provider_request_id"] != item["provider_id"]
    ):
        raise ValueError("Model or provider identity mismatch")
    if response["model"] != item["model"]:
        return "MODEL_DRIFT"
    return classify(
        response["text"], response["finish_reason"], ":OP_" in item["template"]
    )


def indexed(root):
    requests = defaultdict(list)
    for pat in ["*/*/*request*.json", "*/*request*.json", "request.json"]:
        for path in root.glob(pat):
            obj = read(path).get("request", {})
            if obj.get("trace_id"):
                requests[(obj["trace_id"], obj["prompt_template_version"])].append(
                    (path, obj)
                )
    return requests


def reconcile(hotfix):
    roots = sources(hotfix)
    requests = {p: indexed(root) for p, root in roots.items()}
    receipts = {
        p.stem.removeprefix("provider-"): read(p)
        for root in roots.values()
        for pat in ["*/provider-*.json", "provider-*.json"]
        for p in root.glob(pat)
        if p.name not in {"provider-diagnosis.json", "provider-stop.json"}
    }
    ledgers = {}
    for pilot, root in roots.items():
        for charge in read(root / "ledger.json"):
            if charge["call_id"] in ledgers:
                raise ValueError("Duplicate ledger call")
            ledgers[charge["call_id"]] = (pilot, charge)
    entries = []
    replay = defaultdict(list)
    for item in sorted(rows(hotfix / "model_usage.csv"), key=lambda x: x["timestamp"]):
        ident = item["call_id"]
        pilot, charge = ledgers.pop(ident)
        if (
            pilot != item["pilot"]
            or charge["trace_id"] != item["trace"]
            or charge["outcome"] != item["outcome"]
            or charge["prompt_template_version"] != item["template"]
            or charge["requested_model"] != item["model"]
            or (charge["returned_model"] or "") != item["returned"]
            or Decimal(str(charge["charged_ink_points"]))
            != Decimal(item["estimated_ink"])
        ):
            raise ValueError("Ledger/export disagreement")
        usage = charge.get("usage_json") or {}
        for key in (
            "prompt_tokens",
            "completion_tokens",
            "reasoning_tokens",
            "total_tokens",
        ):
            if item[key] and int(item[key]) != usage.get(key):
                raise ValueError("Token disagreement")
        env = receipts.pop(ident, None)
        if env and env["response"]["usage"] != usage:
            raise ValueError("Receipt/ledger token disagreement")
        root = roots[pilot]
        probe = root / "provider-diagnosis.json"
        kind = response_class(item, env, read(probe) if probe.is_file() else {})
        response = env["response"] if env else {}
        text = response.get("text")
        if env:
            replay[item["trace"]].append(text)
        matches = requests[pilot].get((item["trace"], item["template"]), [])
        request = (
            env["request"] if env else matches[0][1] if len(matches) == 1 else None
        )
        if pilot == "002" and item["family"] == "UNKNOWN" and len(matches) == 1:
            # A failed continuation can retain the execution even when D has no raw draft.
            path = matches[0][0]
            evidence = read(
                path.with_name("execution-" + request["generation_run_id"] + ".json")
            )
            if evidence["receipt"]["trace_id"] != item["trace"]:
                raise ValueError("Unresolved trace")
            item.update(family=path.parent.parent.name, query=path.parent.name, arm="D")
        source = None
        if pilot in {"002", "003", "joint", "special"} and item["family"] != "UNKNOWN":
            source = cell(root, item["family"], item["query"])["arms"]["A"]["retained"]
        elif pilot == "review" and request:
            source = json.loads(request["messages"][-1]["content"])["source"]
        completion = usage.get("completion_tokens")
        reasoning = usage.get("reasoning_tokens")
        operation = item["template"].split(":")[-1]
        same = bool(completion and completion == reasoning)
        n = len(source) if source else None
        band = (
            "NA"
            if n is None
            else "1-500"
            if n <= 500
            else "501-2000"
            if n <= 2000
            else "2001+"
        )
        error = (
            kind
            if kind not in {"TEXT", "EDIT_JSON"}
            else item["verification"]
            if item["verification"] in {"FAILED", "BLOCKED", "REVIEW_REQUIRED"}
            else "OTHER"
        )
        entries.append(
            item
            | {
                "minute_utc": item["timestamp"][:16],
                "source_chars": n,
                "length_band": band,
                "source_sha256": digest(source) if source else None,
                "request_sha256": fingerprint(request) if request else None,
                "response_sha256": fingerprint(response) if response else None,
                "strategy": BY_OPERATION.get(operation, "NA"),
                "operation": operation if operation in BY_OPERATION else "NA",
                "non_reasoning_output_tokens": completion - reasoning
                if completion is not None and reasoning is not None
                else None,
                "all_reasoning": same,
                "visible_chars": len(text) if text is not None else None,
                "finish_reason": response.get("finish_reason"),
                "classification": kind,
                "failure_bucket": error,
                "max_tokens": request.get("max_tokens") if request else None,
            }
        )
    if ledgers or receipts:
        raise ValueError("Unreported calls")
    return entries, replay


def cost(records):
    return sum((Decimal(row["estimated_ink"]) for row in records), Decimal(0))


def aggregate(records):
    grouped = []
    for kind in (
        "pilot",
        "arm",
        "strategy",
        "operation",
        "length_band",
        "classification",
        "failure_bucket",
        "minute_utc",
    ):
        for key, count in Counter(row[kind] for row in records).items():
            group = [row for row in records if row[kind] == key]
            grouped.append(
                {
                    "dimension": kind,
                    "value": key,
                    "calls": count,
                    "returned": sum(bool(row["returned"]) for row in group),
                    "http_429": sum(
                        row["classification"].startswith("HTTP_429") for row in group
                    ),
                    "truncated": sum(row["finish_reason"] == "length" for row in group),
                    "latency_ms_mean": round(
                        sum(float(row["latency_ms"]) for row in group) / count, 2
                    ),
                    "estimated_ink": cost(group),
                    **{
                        k: sum(int(row[k] or 0) for row in group)
                        for k in (
                            "prompt_tokens",
                            "completion_tokens",
                            "reasoning_tokens",
                            "non_reasoning_output_tokens",
                            "total_tokens",
                        )
                    },
                }
            )
    return grouped
