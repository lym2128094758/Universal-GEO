from alembic import command
from alembic.config import Config


def test_disposable_governance_downgrade_roundtrip(db):
    config = Config("alembic.ini")
    for revision, present in (
        ("0008_wp06b_governance", True),
        ("-1", False),
        ("0008_wp06b_governance", True),
    ):
        if revision == "-1":
            command.downgrade(config, revision)
        else:
            command.upgrade(config, revision)
        with db.connect() as connection:
            assert (
                connection.exec_driver_sql(
                    "SELECT to_regclass('geo_core.fact_candidates') IS NOT NULL"
                ).scalar_one()
                is present
            )
            assert (
                "WITHOUT OVERLAPS"
                in connection.exec_driver_sql("""
                SELECT pg_get_constraintdef(oid) FROM pg_constraint
                WHERE conrelid='geo_core.factual_claims'::regclass AND contype='p'
            """).scalar_one()
            )
