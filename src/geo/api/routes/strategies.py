"""Read-only frozen catalog routes."""

from fastapi import APIRouter

from geo.api.content_dependencies import Database
from geo.application.content_errors import ContentError
from geo.infrastructure.db.repos.strategy_repo import catalog, operations_for
from geo.strategies.predicates import DSLValidationError

router = APIRouter(tags=["strategies"])


@router.get("/strategies")
def list_strategies(db: Database) -> dict:
    return {"strategies": catalog(db)}


@router.get("/strategies/{strategy_id}")
def strategy_detail(strategy_id: str, db: Database) -> dict:
    try:
        rows = catalog(db, strategy_id)
    except DSLValidationError as exc:
        raise ContentError(
            422, "ERR_DSL_ID_PATTERN", "Invalid strategy identifier."
        ) from exc
    if not rows:
        raise ContentError(404, "ERR_STRATEGY_NOT_FOUND", "Strategy not found.")
    row = rows[0]
    return row | {
        "operations": operations_for(db, row["strategy_id"], row["strategy_version"])
    }
