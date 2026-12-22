"""FastAPI 单体入口。"""

from collections.abc import Callable

from fastapi import FastAPI, Response
from sqlalchemy import text
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from geo.api.content_dependencies import install_content_errors
from geo.api.routes import (
    articles,
    costs,
    decisions,
    diagnosis,
    generation,
    materials,
    plans,
    projects,
    strategies,
    verification,
)
from geo.application.health import database_health
from geo.infrastructure.db.session import create_db_engine, database_url


def probe_database() -> bool:
    try:
        engine = create_db_engine(database_url())
        try:
            with engine.connect() as connection:
                return (
                    connection.scalar(
                        text(
                            "SELECT current_setting('server_version_num')::int / 10000 = 18 "
                            "AND to_regclass('geo_core.strategy_transition_evidence') IS NOT NULL "
                            "AND EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
                        )
                    )
                    is True
                )
        finally:
            engine.dispose()
    except (ArgumentError, ValueError, SQLAlchemyError):
        return False


def create_app(probe: Callable[[], bool] = probe_database) -> FastAPI:
    app = FastAPI(title="Universal GEO")
    install_content_errors(app)
    app.include_router(projects.router)
    app.include_router(articles.router)
    app.include_router(materials.router)
    app.include_router(costs.router)
    app.include_router(diagnosis.router)
    app.include_router(strategies.router)
    app.include_router(decisions.router)
    app.include_router(plans.router)
    app.include_router(generation.router)
    app.include_router(verification.router)

    @app.get("/system/health")
    def health(response: Response) -> dict[str, str]:
        result = database_health(probe)
        if result["database"] == "down":
            response.status_code = 503
            result["code"] = "ERR_DATABASE_UNAVAILABLE"
        return result

    return app


app = create_app()
