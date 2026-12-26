"""Compare the workbench routing projection with the frozen WP09 PostgreSQL seed."""

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from geo.infrastructure.db.repos.strategy_repo import REVISION
from geo.strategies.loader import load_seed
from geo.studio.api import studio


def test_workbench_routing_reuses_exact_wp09_operation_contract(db):
    command.upgrade(Config("alembic.ini"), "head")
    bundle = load_seed()
    with (
        db.connect() as connection,
        TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as client,
    ):
        wp_records = connection.execute(
            text("SELECT operation_id,definition FROM geo_core.strategy_operations")
        ).all()
        wp_cards = connection.execute(
            text("""
            SELECT strategy_id,strategy_version,dsl_payload
            FROM geo_core.geo_strategies WHERE catalog_revision=:rev
            """),
            {"rev": REVISION},
        ).all()
        payload = client.get("/api/bootstrap").json()["catalog"]
    frozen = dict(wp_records)
    operations = {entry["operation_id"]: entry for entry in payload["operations"]}
    assert len(frozen) == len(operations) == 62
    assert frozen.keys() == operations.keys() == bundle.operations.keys()
    for identifier, definition in frozen.items():
        assert {k: operations[identifier][k] for k in definition} == definition
        assert definition == bundle.operations[identifier].model_dump(mode="json")
    strategies = {row["strategy_id"]: row for row in payload["strategies"]}
    assert len(strategies) == len(wp_cards) == 18
    for identifier, version, definition in wp_cards:
        assert strategies[identifier]["version"] == version
        assert strategies[identifier]["definition"] == definition
    edges = [edge.model_dump(mode="json") for edge in bundle.graph.edges]
    assert payload["relations"] == edges and len(edges) == 32
