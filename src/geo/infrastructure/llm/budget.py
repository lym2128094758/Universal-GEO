"""Atomic tenant reservations and append-only attempt accounting."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import ROUND_UP, Decimal
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from geo.infrastructure.llm.adapter import (
    LLMRequest,
    LLMResponse,
    Model,
    ModelError,
    Usage,
)
from geo.infrastructure.llm.inkstone import PILOT_MODEL, PROVIDER

ZERO = Decimal(0)
MILLION = Decimal(1_000_000)
QUANTUM = Decimal("0.000000000001")


@dataclass(frozen=True)
class Price:
    input: Decimal
    output: Decimal
    cached: Decimal

    def charge(
        self, usage: Usage, *, unknown_cache_is_miss: bool = False
    ) -> Decimal | None:
        if usage.prompt_tokens is None or usage.completion_tokens is None:
            return None
        # Unknown cache splits are not reported as exact billed cost.
        if (
            usage.cached_tokens is None
            and self.cached != self.input
            and not unknown_cache_is_miss
        ):
            return None
        cached = usage.cached_tokens or 0
        return self._round(
            (usage.prompt_tokens - cached) * self.input
            + cached * self.cached
            + usage.completion_tokens * self.output
        )

    def ceiling(self, model: Model, request: LLMRequest) -> Decimal:
        return self._round(
            max(self.input, self.cached) * model.capabilities.max_context
            + self.output * request.max_tokens
        )

    @staticmethod
    def _round(value: Decimal) -> Decimal:
        return (value / MILLION).quantize(QUANTUM, rounding=ROUND_UP)


@dataclass(frozen=True)
class Reservation:
    call_id: UUID
    price: Price | None
    billing_unit: str = "CNY"


@contextmanager
def tenant_connection(engine: Engine, trusted_tenant: UUID) -> Iterator[Connection]:
    with engine.begin() as db:
        db.exec_driver_sql("SET LOCAL ROLE role_prod_app")
        db.execute(
            text(
                "SELECT set_config('geo.tenant_id',:tenant,true), "
                "set_config('app.current_tenant_id',:tenant,true)"
            ),
            {"tenant": str(trusted_tenant)},
        )
        yield db


class BudgetLedger:
    def __init__(
        self, engine: Engine, *, uncapped_pilot_scope: tuple[UUID, UUID] | None = None
    ) -> None:
        self.engine = engine
        self.uncapped_pilot_scope = uncapped_pilot_scope

    def _uncapped_pilot(
        self, db: Connection, tenant: UUID, request: LLMRequest, model: Model
    ) -> bool:
        if (
            self.uncapped_pilot_scope != (tenant, request.project_id)
            or not model.external
            or model.is_mock
            or model.provider != PROVIDER
            or model.name != PILOT_MODEL
            or request.task_type != "generation"
            or db.engine.url.host != "127.0.0.1"
            or not (db.engine.url.database or "").startswith("geo_test_")
        ):
            return False
        return bool(
            db.scalar(
                text(
                    """SELECT EXISTS (
                    SELECT 1 FROM geo_core.content_portfolios
                    WHERE tenant_id=:tenant AND portfolio_id=:project
                      AND project_config @> jsonb_build_object('isolated_unpublished',true,'geo_model_002_synthetic',true)
                    )"""
                ),
                {"tenant": tenant, "project": request.project_id},
            )
        )

    def reserve(self, tenant: UUID, request: LLMRequest, model: Model) -> Reservation:
        call_id = uuid4()
        unit = "INK_POINT" if model.provider == PROVIDER else "CNY"
        with tenant_connection(self.engine, tenant) as db:
            params = {
                "tenant": tenant,
                "mock": model.is_mock,
                "trace": request.trace_id,
                "unit": unit,
            }
            # Transaction-scoped lock serializes all reservations for this tenant and ledger class.
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
                {"key": f"geo.wp07:{tenant}:{model.is_mock}"},
            )
            if request.generation_run_id and not db.scalar(
                text("""
                SELECT EXISTS(SELECT 1 FROM geo_core.generation_runs g
                JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
                WHERE g.run_id=:run AND g.trace_id=:trace AND a.portfolio_id=:project)
            """),
                params
                | {"run": request.generation_run_id, "project": request.project_id},
            ):
                raise ModelError("ERR_TENANT_FORBIDDEN")

            price = None
            price_version = None
            distillation = False
            if model.external or model.catalogue_id is not None:
                row = (
                    db.execute(
                        text("""
                    SELECT p.*, m.allows_distillation FROM geo_core.llm_prices p
                    JOIN geo_core.llm_models m ON m.llm_model_id=p.model_id
                    WHERE p.model_id=:id AND m.provider_name=:provider AND p.is_test=:mock
                      AND p.billing_unit=:unit
                      AND effective_at<=clock_timestamp()
                      AND (expires_at IS NULL OR expires_at>clock_timestamp())
                    ORDER BY effective_at DESC,price_version DESC LIMIT 1
                """),
                        {
                            "id": model.catalogue_id,
                            "provider": model.provider,
                            "mock": model.is_mock,
                            "unit": unit,
                        },
                    )
                    .mappings()
                    .one_or_none()
                )
                if row is None:
                    raise ModelError("ERR_MODEL_PRICE_UNAVAILABLE")
                price = Price(
                    row["input_per_million"],
                    row["output_per_million"],
                    row["cached_per_million"],
                )
                price_version = row["price_version"]
                distillation = row["allows_distillation"]

            reserve = price.ceiling(model, request) if price else ZERO
            if price is not None and not self._uncapped_pilot(
                db, tenant, request, model
            ):
                limits = db.execute(
                    text("""
                    SELECT COALESCE(daily_ink_points,daily_cny),
                           COALESCE(monthly_ink_points,monthly_cny),COALESCE(task_ink_points,task_cny)
                    FROM geo_core.llm_budget_limits
                    WHERE tenant_id=:tenant AND is_mock=:mock AND billing_unit=:unit
                """),
                    params,
                ).one_or_none()
                if limits is None:
                    raise ModelError("ERR_BUDGET_EXHAUSTED")
                totals = db.execute(
                    text("""
                    SELECT
                      COALESCE(sum(COALESCE(charged_ink_points,reserved_ink_points,charged_cny,reserved_cny)) FILTER
                         (WHERE created_at>=date_trunc('day',now(),'UTC') OR charged_cny IS NULL),0),
                      COALESCE(sum(COALESCE(charged_ink_points,reserved_ink_points,charged_cny,reserved_cny)) FILTER
                         (WHERE created_at>=date_trunc('month',now(),'UTC') OR charged_cny IS NULL),0),
                      COALESCE(sum(COALESCE(charged_ink_points,reserved_ink_points,charged_cny,reserved_cny)) FILTER (WHERE trace_id=:trace),0)
                    FROM geo_core.cost_ledger WHERE tenant_id=:tenant AND is_mock=:mock AND billing_unit=:unit
                """),
                    params,
                ).one()
                if any(
                    used >= cap or used + reserve > cap
                    for used, cap in zip(totals, limits, strict=True)
                ):
                    raise ModelError("ERR_BUDGET_EXHAUSTED")

            db.execute(
                text("""
                INSERT INTO geo_core.cost_ledger(call_id,tenant_id,project_id,trace_id,generation_run_id,
                    task_type,provider,requested_model,model_config_version,prompt_template_version,schema_version,
                    allows_distillation,is_mock,price_model_id,price_version,reserved_cny,status,
                    billing_unit,reserved_ink_points)
                VALUES (:call,:tenant,:project,:trace,:run,:task,:provider,:model,:config,:prompt,:schema,
                    :distillation,:mock,:price_id,:version,:reserve,'reserved',:unit,:ink)
            """),
                params
                | {
                    "call": call_id,
                    "project": request.project_id,
                    "run": request.generation_run_id,
                    "task": request.task_type,
                    "provider": model.provider,
                    "model": model.name,
                    "config": model.config_version,
                    "prompt": request.prompt_template_version,
                    "schema": request.schema_version,
                    "distillation": distillation,
                    "price_id": model.catalogue_id if price else None,
                    "version": price_version,
                    "reserve": reserve if unit == "CNY" else ZERO,
                    "ink": reserve if unit == "INK_POINT" else None,
                },
            )
        return Reservation(call_id, price, unit)

    def settle(
        self,
        tenant: UUID,
        reservation: Reservation,
        response: LLMResponse | None,
        outcome: str,
        *,
        ambiguous: bool = False,
    ) -> None:
        charge = ZERO
        status = "released"
        if response is not None:
            charge = (
                reservation.price.charge(
                    response.usage,
                    unknown_cache_is_miss=reservation.billing_unit == "INK_POINT",
                )
                if reservation.price
                else ZERO
            )
            status = "settled" if charge is not None else "pending"
        elif ambiguous:
            charge, status = None, "pending"
        with tenant_connection(self.engine, tenant) as db:
            db.execute(
                text("""
                UPDATE geo_core.cost_ledger SET charged_cny=:charge,charged_ink_points=:ink,
                    status=:status,outcome=:outcome,
                    returned_model=:returned, model_snapshot_id=:snapshot,provider_request_id=:provider_id,
                    usage_json=CAST(:usage AS jsonb),settled_at=clock_timestamp()
                WHERE call_id=:call AND tenant_id=:tenant AND status='reserved'
            """),
                {
                    "call": reservation.call_id,
                    "tenant": tenant,
                    "charge": charge
                    if reservation.billing_unit == "CNY" or charge is None
                    else ZERO,
                    "ink": charge if reservation.billing_unit == "INK_POINT" else None,
                    "status": status,
                    "outcome": outcome,
                    "returned": response.model if response else None,
                    "snapshot": response.model_snapshot_id if response else None,
                    "provider_id": response.provider_request_id if response else None,
                    "usage": json.dumps(response.usage.model_dump())
                    if response
                    else None,
                },
            )


def cost_summary(db: Connection, tenant: UUID) -> list[dict]:
    rows = db.execute(
        text("""
        SELECT is_mock, task_type, billing_unit, count(*) AS attempts, count(*) FILTER (WHERE charged_cny IS NULL) AS unresolved,
            sum(charged_cny) AS settled_cny,
            COALESCE(sum(reserved_cny) FILTER (WHERE charged_cny IS NULL),0) AS outstanding_cny,
            COALESCE(sum(charged_cny) FILTER (WHERE created_at>=date_trunc('day',now(),'UTC')),0) AS daily_settled_cny,
            COALESCE(sum(charged_cny) FILTER (WHERE created_at>=date_trunc('month',now(),'UTC')),0) AS monthly_settled_cny,
            sum(charged_ink_points) AS settled_ink_points,
            sum(reserved_ink_points) FILTER (WHERE charged_ink_points IS NULL) AS outstanding_ink_points
        FROM geo_core.cost_ledger WHERE tenant_id=:tenant
        GROUP BY is_mock,task_type,billing_unit ORDER BY is_mock,task_type,billing_unit
    """),
        {"tenant": tenant},
    ).mappings()
    return [dict(row) for row in rows]
