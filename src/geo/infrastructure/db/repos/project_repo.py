"""PostgreSQL projects backed by V1.0 content portfolios."""

import json
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import forbidden, invalid
from geo.application.content_models import ProjectFields, ProjectPatch, ProjectView

FIELDS = """portfolio_id AS project_id, tenant_id, portfolio_name AS name, description,
    domain AS business_type, status, industry_id, brand_id, product_id, target_platform_ids,
    project_config, created_at, COALESCE(updated_at, created_at) AS updated_at"""


def list_projects(db: Connection, limit: int, offset: int) -> list[ProjectView]:
    rows = db.execute(
        text(f"""SELECT {FIELDS} FROM geo_core.content_portfolios
                 ORDER BY created_at DESC, portfolio_id LIMIT :limit OFFSET :offset"""),
        {"limit": limit, "offset": offset},
    ).mappings()
    return [ProjectView.model_validate(dict(row)) for row in rows]


def get_project(db: Connection, project_id: UUID, *, lock: bool = False) -> ProjectView:
    query = f"SELECT {FIELDS} FROM geo_core.content_portfolios WHERE portfolio_id=:project_id"
    if lock:
        query += " FOR UPDATE"
    row = db.execute(text(query), {"project_id": project_id}).mappings().one_or_none()
    if row is None:
        raise forbidden()
    return ProjectView.model_validate(dict(row))


def _project_values(db: Connection, project: ProjectFields) -> dict:
    brand = project.brand_id
    if project.product_id:
        product_brand = db.scalar(
            text(
                "SELECT brand_id FROM geo_core.products_services WHERE product_id=:id"
            ),
            {"id": project.product_id},
        )
        if product_brand is None:
            raise forbidden()
        if brand is not None and brand != product_brand:
            raise invalid("The product does not belong to the selected brand.")
        brand = product_brand
    if (
        brand is not None
        and db.scalar(
            text("SELECT brand_id FROM geo_core.brands WHERE brand_id=:id"),
            {"id": brand},
        )
        is None
    ):
        raise forbidden()
    if (
        project.industry_id is not None
        and db.scalar(
            text("SELECT industry_id FROM geo_core.industries WHERE industry_id=:id"),
            {"id": project.industry_id},
        )
        is None
    ):
        raise invalid("Unknown industry.")
    platform_ids = list(dict.fromkeys(project.target_platform_ids))
    if platform_ids:
        found = db.scalars(
            text(
                "SELECT platform_id FROM geo_core.ai_platforms WHERE platform_id=ANY(CAST(:ids AS text[]))"
            ),
            {"ids": platform_ids},
        ).all()
        if len(found) != len(platform_ids):
            raise invalid("Unknown target platform.")
    return {
        **project.model_dump(),
        "brand_id": brand,
        "target_platform_ids": platform_ids,
        "project_config": json.dumps(project.project_config, allow_nan=False),
    }


def create_project(
    db: Connection, tenant_id: UUID, project: ProjectFields
) -> ProjectView:
    row = (
        db.execute(
            text(f"""INSERT INTO geo_core.content_portfolios
             (tenant_id, portfolio_name, description, domain, status, industry_id,
              brand_id, product_id, target_platform_ids, project_config)
             VALUES (:tenant_id, :name, :description, :business_type, :status, :industry_id,
              :brand_id, :product_id, :target_platform_ids, CAST(:project_config AS jsonb))
             RETURNING {FIELDS}"""),
            {"tenant_id": tenant_id, **_project_values(db, project)},
        )
        .mappings()
        .one()
    )
    return ProjectView.model_validate(dict(row))


def update_project(
    db: Connection, project_id: UUID, patch: ProjectPatch
) -> ProjectView:
    current = get_project(db, project_id, lock=True)
    changes = patch.model_dump(exclude_unset=True)
    if not changes:
        raise invalid("Supply at least one project field to update.")
    try:
        payload = ProjectFields.model_validate(
            current.model_dump(include=set(ProjectFields.model_fields)) | changes
        )
    except ValidationError:
        raise invalid() from None
    row = (
        db.execute(
            text(f"""UPDATE geo_core.content_portfolios SET
             portfolio_name=:name, description=:description, domain=:business_type, status=:status,
             industry_id=:industry_id, brand_id=:brand_id, product_id=:product_id,
             target_platform_ids=:target_platform_ids, project_config=CAST(:project_config AS jsonb),
             updated_at=clock_timestamp()
             WHERE portfolio_id=:project_id RETURNING {FIELDS}"""),
            {"project_id": project_id, **_project_values(db, payload)},
        )
        .mappings()
        .one()
    )
    return ProjectView.model_validate(dict(row))
