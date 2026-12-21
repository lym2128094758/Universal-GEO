from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.application.content_models import ProjectFields, ProjectPatch, ProjectView
from geo.infrastructure.db.repos import project_repo
from geo.infrastructure.db.repos.idempotency import replayable_write

router = APIRouter(prefix="/projects", tags=["projects"])
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0)]


@router.post("", status_code=201, response_model=ProjectView)
def create_project(
    payload: ProjectFields, tenant_id: Tenant, db: Database, key: IdempotencyKey
) -> JSONResponse:
    status, body = replayable_write(
        db,
        tenant_id,
        "projects.create",
        key,
        payload,
        lambda: (201, project_repo.create_project(db, tenant_id, payload)),
    )
    return JSONResponse(body, status_code=status)


@router.get("", response_model=list[ProjectView])
def projects(
    db: Database, limit: PageLimit = 50, offset: PageOffset = 0
) -> list[ProjectView]:
    return project_repo.list_projects(db, limit, offset)


@router.get("/{project_id}", response_model=ProjectView)
def project(project_id: UUID, db: Database) -> ProjectView:
    return project_repo.get_project(db, project_id)


@router.patch("/{project_id}", response_model=ProjectView)
def update_project(
    project_id: UUID,
    payload: ProjectPatch,
    tenant_id: Tenant,
    db: Database,
    key: IdempotencyKey,
) -> JSONResponse:
    status, body = replayable_write(
        db,
        tenant_id,
        f"projects.update:{project_id}",
        key,
        payload,
        lambda: (200, project_repo.update_project(db, project_id, payload)),
    )
    return JSONResponse(body, status_code=status)
