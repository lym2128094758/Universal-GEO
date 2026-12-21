"""Tenant-visible model usage and cost aggregates."""

from fastapi import APIRouter

from geo.api.content_dependencies import Database, Tenant
from geo.infrastructure.llm.budget import cost_summary

router = APIRouter()


@router.get("/system/costs")
def system_costs(tenant_id: Tenant, db: Database) -> list[dict]:
    return cost_summary(db, tenant_id)
