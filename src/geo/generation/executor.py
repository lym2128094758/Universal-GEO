"""Dispatch only app-owned offline executors and reverify every proposed edit."""

import json
import re
from dataclasses import asdict
from time import perf_counter
from uuid import UUID

from jsonschema import ValidationError as SchemaError
from pydantic import ValidationError
from sqlalchemy import text

from geo.decision.plan_models import digest
from geo.document_processing.audience_layout import (
    OPERATION,
    POLICY,
    structure_audience,
)
from geo.generation import exec001_source, open_slots
from geo.generation.executor_registry import resolve
from geo.generation.external_dispatch import external_binding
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
from geo.generation.prompts import (
    PROMPT_VERSION,
    PilotBrief,
    make_open_request,
    make_request,
)
from geo.generation.quality import diagnose
from geo.generation.semantic_templates import POLICY as SEMANTIC_POLICY
from geo.generation.semantic_templates import PROFILES as SEMANTIC_PROFILES
from geo.generation.semantic_templates import evidence_spans
from geo.infrastructure.llm.adapter import Model, ModelError
from geo.infrastructure.llm.authorization import Authorization, request_fingerprint
from geo.infrastructure.llm.budget import BudgetLedger, tenant_connection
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
    external=None,
    external_material_id=None,
    pilot: PilotBrief | None = None,
) -> tuple[bytes, dict]:
    start = perf_counter()
    archive = book.archive
    models, calls, checks = [], [], []
    approved_requests = []
    policy = archive.get("operation_profile")
    is_open = policy == open_slots.PROFILE
    if (
        is_open
        and archive["disposition"] == "BOUNDED_SLOTS"
        and (external is None or pilot is None or gateway_engine is None)
    ):
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN", "R1 needs authorized WP07 dispatch."
        )
    if external is not None and (
        policy not in {SEMANTIC_POLICY, open_slots.PROFILE}
        or external_material_id is None
        or archive["disposition"] != "BOUNDED_SLOTS"
        or not is_open
        and len(archive["slots"]) != 1
    ):
        raise fail(
            "ERR_GENERATION_PROVIDER_FORBIDDEN",
            "External generation requires one approved slot.",
        )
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
        if spec.executor_id == exec001_source.PROFILE:
            program = exec001_source.from_slot(
                book.raw, book.ir, archive, slot, evidence
            )
            if (
                policy != exec001_source.PROFILE
                or program is None
                or local != {program.key: program.before}
                or digest({"bindings": program.ledger()})
                != slot["parameter_values"].get("evidence_digest")
            ):
                raise fail(
                    "ERR_GENERATION_SOURCE_STALE",
                    "Source evidence does not match approved program.",
                )
            book.stage(
                EditProposal(
                    block_id=program.key, action="replace", new_text=program.after
                ),
                slot,
                spec.executor_id,
                spec.executor_version,
                sorted(evidence),
                sha(program.before.encode()),
            )
            checks.append(
                {
                    "execution_origin": "ISOLATED_DETERMINISTIC",
                    "operation_id": spec.operation_id,
                    "operation_version": spec.operation_version,
                    "strategy_id": slot["strategy_id"],
                    "strategy_version": slot["strategy_version"],
                    "plan_revision": archive["plan_revision"],
                    "article_version_id": archive["article_version_id"],
                    "root_family_id": archive["root_family_id"],
                    "article_id": book.archive.get("source_article_id"),
                    **{
                        key: archive["scope"][key]
                        for key in ("tenant_id", "project_id")
                    },
                    "bindings": [
                        binding
                        | {
                            "authorization_as_of": archive["original_decision"][
                                "decision_timestamp"
                            ],
                            "source_material_id": archive["fact_refs"]
                            .get(binding["fact_id"], {})
                            .get("source_material_id"),
                            "valid_time": [
                                archive["fact_refs"]
                                .get(binding["fact_id"], {})
                                .get(key)
                                for key in ("valid_from", "valid_to")
                            ],
                            "system_time": archive["fact_refs"]
                            .get(binding["fact_id"], {})
                            .get("system_from"),
                        }
                        for binding in program.ledger()
                    ],
                    "claim_contexts": [
                        asdict(b.claim_context)
                        for b in program.bindings
                        if b.claim_context
                    ],
                }
            )
            check_budget(archive, book.patches)
            continue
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
        semantic = spec.executor_type == "SEMANTIC_CONTROLLED"
        if semantic and (gateway_engine is None or policy not in SEMANTIC_PROFILES):
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE",
                "Semantic preview requires WP07 dispatch.",
            )
        request = (
            make_open_request(
                archive,
                slot,
                local,
                evidence,
                book.raw.decode(),
                external_material_id,
                pilot,
            )
            if is_open
            else make_request(archive, slot, local, evidence, pilot=pilot)
        )
        if external is not None:
            binding = external_binding(external, request)
            request = request.model_copy(
                update={
                    "model": binding.model.name,
                    "material_ids": request.material_ids
                    if is_open
                    else (external_material_id,),
                }
            )
            gateway, model_config = external, binding.model
            approved_requests.append((request, model_config))
        else:
            if (
                semantic or spec.executor_type == "MOCK_INTERFACE_ONLY"
            ) and provider_factory is None:
                raise fail(
                    "ERR_GENERATION_OPERATION_UNAVAILABLE",
                    "This interface requires an app-owned fixture.",
                )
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
                    "Only the exact isolated Mock adapter is admitted.",
                )
            model_config = provider.model
            gateway = None
            if gateway_engine is not None:
                if provider.model.capabilities.max_context < 32768:
                    provider.model = provider.model.model_copy(
                        update={
                            "capabilities": provider.model.capabilities.model_copy(
                                update={"max_context": 32768}
                            ),
                        }
                    )
                model_config = provider.model
                gateway = ModelGateway(
                    Router({"generation": (Binding(model_config, provider),)}),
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
        if gateway is None:
            proposal, model, attempts = _mock_response(provider, request)
        else:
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
                    "WP07 dispatch could not produce an admissible response.",
                ) from None
            if response.is_mock != (external is None) or (
                response.is_mock and not response.model_snapshot_id
            ):
                raise fail(
                    "ERR_GENERATION_PROVIDER_FORBIDDEN", "Provider provenance changed."
                )
            if not response.is_mock and (
                response.ledger_call_id is None
                or response.finish_reason != "stop"
                or response.usage.prompt_tokens is None
                or response.usage.completion_tokens is None
            ):
                raise fail(
                    "ERR_GENERATION_RESPONSE_INVALID",
                    "Missing complete provider receipt.",
                )
            proposal = LLMControlledEditResponse.model_validate(parsed.model_dump())
            model = response.model_snapshot_id or "NOT_REPORTED"
            attempts = [
                {
                    "status": "WP07_GATEWAY_COMPLETED",
                    "fixture_usage"
                    if response.is_mock
                    else "provider_usage": response.usage.model_dump(),
                    "request_sha256": request_fingerprint(
                        request, model_config, RESPONSE_SCHEMA
                    ),
                    "response_sha256": sha(response.text.encode()),
                    "model_config_version": response.model_config_version,
                    "model_snapshot_id": response.model_snapshot_id,
                    "provider": response.provider,
                    "returned_model": response.model,
                    "provider_request_id": response.provider_request_id,
                    **(
                        {"material_ids": [str(value) for value in request.material_ids]}
                        if is_open
                        else {}
                    ),
                    "latency_ms": response.latency_ms,
                    "finish_reason": response.finish_reason,
                }
            ]
            if response.ledger_call_id:
                # All attempts for the exact run trace retain individual cost rows.
                # Use the settled success row for the DTO and keep the ledger authoritative.
                with tenant_connection(gateway_engine, book.ir.tenant_id) as db:
                    row = db.execute(
                        text("""
                        SELECT status, charged_cny, billing_unit, charged_ink_points
                        FROM geo_core.cost_ledger
                        WHERE call_id=:call AND trace_id=:trace
                    """),
                        {"call": response.ledger_call_id, "trace": request.trace_id},
                    ).one()
                if row.status != "settled" or row.charged_cny is None:
                    raise fail(
                        "ERR_GENERATION_COST_UNSETTLED",
                        "Provider charge requires reconciliation.",
                    )
                attempts[0].update(
                    ledger_call_id=str(response.ledger_call_id),
                    charged_cny=str(row.charged_cny),
                    billing_unit=row.billing_unit,
                )
                if row.charged_ink_points is not None:
                    attempts[0]["charged_ink_points"] = str(row.charged_ink_points)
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
            if not is_open and (source_marker[0] if source_marker else None) != (
                new_marker[0] if new_marker else None
            ):
                raise fail(
                    "ERR_GENERATION_ACTION_FORBIDDEN",
                    "An edit cannot change document block syntax.",
                )
            if is_open:
                recipe = open_slots.RECIPES[slot["strategy_id"]]
                if (
                    set(cited) != set(evidence)
                    or not proposal.self_check_frozen_intact
                    or not open_slots.structural_ok(recipe, before, edit.new_text)
                ):
                    raise fail(
                        "ERR_GENERATION_OPEN_SLOT_CONTRACT",
                        "R1 proposal violates the authorized slot.",
                    )
                checks.append({"status": "PENDING_INDEPENDENT_WP13", "block_id": key})
            elif semantic:
                spans = evidence_spans(
                    slot["strategy_id"], before, edit.new_text, policy
                )
                quality = diagnose(before, edit.new_text)
                if policy == SEMANTIC_POLICY and quality["new_repeated"]:
                    raise fail(
                        "ERR_GENERATION_REPEAT",
                        "The edit introduces repeated sentences.",
                    )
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
                        "quality": quality,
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
    for outbound, model_config in approved_requests:
        try:
            external.auth.check(
                book.ir.tenant_id, outbound, model_config, RESPONSE_SCHEMA
            )
        except ModelError as exc:
            raise fail(
                exc.code, "External authorization changed before candidate storage."
            ) from None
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
    semantic = book.archive.get("operation_profile") in SEMANTIC_PROFILES
    provider_calls = [
        a for call in calls for a in call["attempts"] if "provider_usage" in a
    ]
    external = bool(provider_calls)
    provider_name = provider_calls[0]["provider"] if external else "mock"
    contract = FrozenGenerationResult(
        schema_version="1.0",
        run_id=book.run,
        plan_id=book.archive["plan"]["plan_id"],
        provider_name=provider_name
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
        token_in=sum(a["provider_usage"]["prompt_tokens"] for a in provider_calls),
        token_out=sum(a["provider_usage"]["completion_tokens"] for a in provider_calls),
        api_cost_cny=sum(float(a["charged_cny"]) for a in provider_calls),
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
            "ISOLATED_EXTERNAL"
            if external
            else "ISOLATED_MOCK"
            if models
            else "DETERMINISTIC_PROGRAM"
            if book.patches
            else "TECHNICAL_TICKET"
            if book.archive["disposition"] == "TECHNICAL_TICKET"
            else "BYTE_IDENTITY"
        ),
        "is_mock": bool(models) and not external,
        "generation_mode": "ISOLATED_PREVIEW",
        "verification_status": "PENDING_WP13",
        "publication_eligible": False,
        "execution_eligible": False,
        "training_eligible": False,
    }
