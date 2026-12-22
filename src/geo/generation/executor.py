"""Dispatch only app-owned offline executors and reverify every proposed edit."""

import json
import re
from dataclasses import asdict
from time import perf_counter
from uuid import UUID

from jsonschema import ValidationError as SchemaError
from pydantic import ValidationError

from geo.document_processing.audience_layout import (
    OPERATION,
    POLICY,
    structure_audience,
)
from geo.generation.executor_registry import resolve
from geo.generation.fact_guard import verify_change
from geo.generation.generation_models import (
    RESPONSE_SCHEMA,
    RESPONSE_VALIDATOR,
    EditProposal,
    FrozenGenerationResult,
    LLMControlledEditResponse,
)
from geo.generation.patch_engine import PatchBook, check_budget, fail, sha
from geo.generation.programs import append_evidence, expand_brand, technical_ticket
from geo.generation.prompts import PROMPT_VERSION, make_request
from geo.generation.semantic_templates import POLICY as SEMANTIC_POLICY
from geo.generation.semantic_templates import evidence_spans
from geo.infrastructure.llm.adapter import Model, ModelError
from geo.infrastructure.llm.authorization import Authorization, request_fingerprint
from geo.infrastructure.llm.budget import BudgetLedger
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.router import Binding, ModelGateway, RetryPolicy, Router


def _mock_response(
    provider: MockLLMProviderAdapter, request
) -> tuple[LLMControlledEditResponse, str, list]:
    attempts = []
    for attempt in range(3):
        try:
            response = provider.generate(request, RESPONSE_SCHEMA, timeout=5)
            if not response.is_mock or not response.model_snapshot_id:
                raise fail(
                    "ERR_GENERATION_PROVIDER_FORBIDDEN",
                    "Only an isolated mock adapter is admitted.",
                )
            if len(response.text.encode()) > 262144:
                raise ValueError("Mock response exceeds size limit.")
            value = json.loads(response.text)
            RESPONSE_VALIDATOR.validate(value)
            proposal = LLMControlledEditResponse.model_validate(value)
            attempts.append(
                {
                    "attempt": attempt + 1,
                    "status": "VALIDATED_SCHEMA",
                    "fixture_usage": response.usage.model_dump(),
                    "request_sha256": request_fingerprint(
                        request, provider.model, RESPONSE_SCHEMA
                    ),
                    "response_sha256": sha(response.text.encode()),
                    "model_config_version": response.model_config_version,
                    "model_snapshot_id": response.model_snapshot_id,
                }
            )
            return proposal, response.model_snapshot_id, attempts
        except (ValueError, ValidationError, SchemaError, ModelError) as exc:
            attempts.append({"attempt": attempt + 1, "status": type(exc).__name__})
    raise fail(
        "ERR_GENERATION_RESPONSE_INVALID",
        "Mock provider output failed all bounded schema attempts.",
    )


def _built_in_mock(
    archive: dict, slot: dict, before: dict[str, str]
) -> MockLLMProviderAdapter:
    proposals = [
        {"block_id": key, "action": "replace", "new_text": "**要点：** " + original}
        for key, original in before.items()
    ]
    response = {
        "plan_id": archive["plan"]["plan_id"],
        "edits": proposals,
        "cited_fact_ids": [],
        "self_check_frozen_intact": True,
    }
    return MockLLMProviderAdapter(
        Model(
            provider="mock",
            name="scripted-summary-fixture",
            config_version="wp12-a-1",
            is_mock=True,
        ),
        [json.dumps(response, ensure_ascii=False)],
    )


def execute(
    book: PatchBook,
    facts: dict[str, str],
    provider_factory=None,
    *,
    brand_alias=None,
    gateway_engine=None,
) -> tuple[bytes, dict]:
    start = perf_counter()
    archive = book.archive
    models, calls, checks = [], [], []
    if archive["disposition"] == "PRESERVE_ORIGINAL":
        output = book.finish()
        return output, _receipt(book, output, models, calls, checks, start)
    if archive["disposition"] == "TECHNICAL_TICKET":
        output = book.finish()
        order = technical_ticket(archive)
        return output, _receipt(book, output, models, calls, checks, start) | {
            "work_order": order
        }
    if (
        archive["disposition"] != "BOUNDED_SLOTS"
        or archive["unbound"]
        or not archive["slots"]
    ):
        raise fail(
            "ERR_GENERATION_PLAN_BLOCKED",
            "Plan contains a non-executable disposition or unbound operation.",
        )
    for slot in archive["slots"]:
        spec = resolve(slot)
        local = {key: book.current(key).decode() for key in slot["target_block_ids"]}
        if any(
            book.blocks[key]["block_type"] not in spec.supported_block_types
            for key in local
        ):
            raise fail(
                "ERR_GENERATION_TARGET_FORBIDDEN",
                "Block type is unavailable for this executor.",
            )
        if any(len(value) > 4096 for value in local.values()):
            raise fail(
                "ERR_GENERATION_CONTEXT_LIMIT",
                "The bound source block exceeds the local context cap.",
            )
        evidence = {key: facts[key] for key in slot["allowed_fact_ids"]}
        if spec.operation_id == OPERATION:
            if (
                archive.get("operation_profile") != POLICY
                or len(local) != 1
                or evidence
            ):
                raise fail(
                    "ERR_GENERATION_OPERATION_UNAVAILABLE",
                    "Invalid profile or evidence contract.",
                )
            key, before = next(iter(local.items()))
            layout = structure_audience(before)
            if layout is None:
                raise fail(
                    "ERR_GENERATION_TARGET_FORBIDDEN",
                    "The approved source is no longer an audience list.",
                )
            book.stage(
                EditProposal(
                    block_id=key, action="replace", new_text=layout["display"]
                ),
                slot,
                spec.executor_id,
                spec.executor_version,
                [],
                sha(before.encode()),
            )
            check_budget(archive, book.patches)
            continue
        if spec.executor_type == "DETERMINISTIC_PROGRAM":
            for key, before in local.items():
                alias = None
                if spec.operation_id == "OP_09A":
                    edit, alias = expand_brand(key, before, brand_alias)
                    citations = []
                else:
                    edit, citations = append_evidence(
                        spec.operation_id, key, before, evidence
                    )
                checks.append(
                    verify_change(
                        before,
                        edit.new_text,
                        key,
                        evidence,
                        citations,
                        known_alias=alias,
                    )
                )
                book.stage(
                    edit,
                    slot,
                    spec.executor_id,
                    spec.executor_version,
                    citations,
                    sha(before.encode()),
                )
            check_budget(archive, book.patches)
            continue
        semantic_mock = spec.executor_type == "SEMANTIC_MOCK_ONLY"
        if semantic_mock and (
            gateway_engine is None
            or archive.get("operation_profile") != SEMANTIC_POLICY
        ):
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE",
                "Semantic Mock requires WP07 dispatch.",
            )
        if (
            spec.executor_type in {"MOCK_INTERFACE_ONLY", "SEMANTIC_MOCK_ONLY"}
            and provider_factory is None
        ):
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE",
                "This mock interface requires an app-owned fixture.",
            )
        request = make_request(archive, slot, local, evidence)
        provider = (
            provider_factory(archive, slot, local)
            if provider_factory
            else _built_in_mock(archive, slot, local)
        )
        if (
            type(provider) is not MockLLMProviderAdapter
            or not provider.model.is_mock
            or provider.model.external
        ):
            raise fail(
                "ERR_GENERATION_PROVIDER_FORBIDDEN",
                "Only the exact isolated mock adapter is admitted.",
            )
        if gateway_engine is None:
            proposal, model, attempts = _mock_response(provider, request)
        else:
            # Fixture-only routing envelope; no provider capability claim is made.
            if provider.model.capabilities.max_context < 32768:
                provider.model = provider.model.model_copy(
                    update={
                        "capabilities": provider.model.capabilities.model_copy(
                            update={"max_context": 32768}
                        ),
                    }
                )
            gateway = ModelGateway(
                Router({"generation": (Binding(provider.model, provider),)}),
                Authorization(gateway_engine),
                BudgetLedger(gateway_engine),
                policies={
                    "generation": RetryPolicy(
                        timeout=5,
                        total_timeout=12,
                        network_attempts=3,
                        total_attempts=3,
                    )
                },
            )
            try:
                response, parsed = gateway.structured(
                    book.ir.tenant_id, request, LLMControlledEditResponse
                )
            except ModelError as exc:
                raise fail(
                    "ERR_GENERATION_RESPONSE_INVALID"
                    if exc.code
                    in {
                        "ERR_SCHEMA_INVALID",
                        "ERR_MODEL_JSON_SYNTAX",
                        "ERR_MODEL_JSON_SCHEMA",
                    }
                    else exc.code,
                    "WP07 mock dispatch could not produce an admissible response.",
                ) from None
            if not response.is_mock or not response.model_snapshot_id:
                raise fail(
                    "ERR_GENERATION_PROVIDER_FORBIDDEN",
                    "An isolated mock response is required.",
                )
            proposal = LLMControlledEditResponse.model_validate(parsed.model_dump())
            model = response.model_snapshot_id
            attempts = [
                {
                    "status": "WP07_GATEWAY_COMPLETED",
                    "fixture_usage": response.usage.model_dump(),
                    "request_sha256": request_fingerprint(
                        request, provider.model, RESPONSE_SCHEMA
                    ),
                    "response_sha256": sha(response.text.encode()),
                    "model_config_version": response.model_config_version,
                    "model_snapshot_id": response.model_snapshot_id,
                }
            ]
        models.append(model)
        calls.append(
            {
                "step_order": slot["step_order"],
                "attempts": attempts,
                "prompt_version": request.prompt_template_version,
            }
        )
        if proposal.plan_id != UUID(archive["plan"]["plan_id"]):
            raise fail(
                "ERR_GENERATION_PLAN_MISMATCH", "Provider output binds the wrong plan."
            )
        if {str(item.block_id) for item in proposal.edits} != local.keys():
            raise fail(
                "ERR_GENERATION_TARGET_FORBIDDEN",
                "Provider output deviates from the slot target.",
            )
        cited = [str(value) for value in proposal.cited_fact_ids]
        for edit in proposal.edits:
            key = str(edit.block_id)
            if (
                edit.action not in spec.supported_actions
                or "\r" in edit.new_text
                or "\n" in edit.new_text
            ):
                raise fail(
                    "ERR_GENERATION_ACTION_FORBIDDEN",
                    "Unsupported action or cross-block edit.",
                )
            before = local[key]
            structural = r"^[ \t]*(?:#+ |[-*+] |[>] |\|)"
            source_marker, new_marker = (
                re.match(structural, item) for item in (before, edit.new_text)
            )
            if (source_marker[0] if source_marker else None) != (
                new_marker[0] if new_marker else None
            ):
                raise fail(
                    "ERR_GENERATION_ACTION_FORBIDDEN",
                    "An edit cannot change document block syntax.",
                )
            if semantic_mock:
                spans = evidence_spans(slot["strategy_id"], before, edit.new_text)
                if cited or not spans or not proposal.self_check_frozen_intact:
                    raise fail(
                        "ERR_GENERATION_SEMANTIC_PROOF",
                        "Output has no admissible source proof.",
                    )
                checks.append(
                    {
                        "status": "CLOSED_SOURCE_VARIANT_PASS",
                        "block_id": key,
                        "evidence_spans": spans,
                        "semantic_entailment": "NOT_RUN",
                    }
                )
            else:
                checks.append(
                    verify_change(
                        before if edit.action == "replace" else "",
                        edit.new_text,
                        key,
                        evidence,
                        cited,
                    )
                )
            book.stage(
                edit,
                slot,
                spec.executor_id,
                spec.executor_version,
                cited,
                sha(before.encode()),
            )
        check_budget(archive, book.patches)
    output = book.finish()
    return output, _receipt(book, output, models, calls, checks, start)


def _receipt(
    book: PatchBook,
    output: bytes,
    models: list,
    calls: list,
    checks: list,
    start: float,
) -> dict:
    unique_models = list(dict.fromkeys(models))
    prompt_versions = list(dict.fromkeys(call["prompt_version"] for call in calls))
    semantic = book.archive.get("operation_profile") == SEMANTIC_POLICY
    contract = FrozenGenerationResult(
        schema_version="1.0",
        run_id=book.run,
        plan_id=book.archive["plan"]["plan_id"],
        provider_name="mock"
        if models
        else "deterministic_program"
        if book.patches
        else "none",
        model_snapshot_id=(",".join(unique_models) if models else "NOT_CALLED"),
        prompt_version=(
            ",".join(prompt_versions)
            if semantic and models
            else PROMPT_VERSION
            if models
            else "NOT_CALLED"
        ),
        edits=[
            {"block_id": p.block_id, "action": p.action, "new_text": p.after}
            for p in book.patches
        ],
        cited_fact_ids=sorted({f for p in book.patches for f in p.cited_fact_ids}),
        token_in=0,
        token_out=0,
        api_cost_cny=0,
        latency_ms=round((perf_counter() - start) * 1000),
    )
    return {
        "result": contract.model_dump(mode="json", exclude_unset=True),
        "source_sha256": sha(book.raw),
        "generated_sha256": sha(output),
        "patches": [asdict(item) for item in book.patches],
        "fact_checks": checks,
        "budget": check_budget(book.archive, book.patches),
        "freeze": {"verified": True, "range_count": len(book.freezes)},
        "calls": calls,
        "execution_class": (
            "ISOLATED_MOCK"
            if models
            else "DETERMINISTIC_PROGRAM"
            if book.patches
            else "TECHNICAL_TICKET"
            if book.archive["disposition"] == "TECHNICAL_TICKET"
            else "BYTE_IDENTITY"
        ),
        "is_mock": bool(models),
        "generation_mode": "ISOLATED_PREVIEW",
        "verification_status": "PENDING_WP13",
        "publication_eligible": False,
        "execution_eligible": False,
        "training_eligible": False,
    }
