from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import ProgrammingError


def test_roles_have_only_expected_database_permissions(migrated_db: Engine) -> None:
    with migrated_db.begin() as connection:
        run = connection.exec_driver_sql
        roles = ("role_prod_app", "role_trainer_ro", "role_discovery_ro")
        for role in roles:
            run(f"SET LOCAL ROLE {role}")
            assert run("SELECT current_user").scalar_one() == role
            assert run("""SELECT NOT (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb)
                          FROM pg_roles WHERE rolname=current_user""").scalar_one()
            if role == "role_discovery_ro":
                assert run(
                    "SELECT NOT has_schema_privilege(current_user,'geo_core','USAGE')"
                ).scalar_one()
                run("CREATE TABLE geo_discovery.fixture_proposal (id int)")
                run("INSERT INTO geo_discovery.fixture_proposal VALUES (1)")
                assert (
                    run("SELECT id FROM geo_discovery.fixture_proposal").scalar_one()
                    == 1
                )
                run("DROP TABLE geo_discovery.fixture_proposal")
                denied = "SELECT * FROM geo_core.ai_platforms"
            else:
                assert (
                    run("SELECT platform_id FROM geo_core.ai_platforms").scalar_one()
                    == "deepseek"
                )
                assert run(
                    "SELECT NOT has_schema_privilege(current_user,'geo_discovery','USAGE')"
                ).scalar_one()
                denied = (
                    "INSERT INTO geo_core.ai_platforms (platform_id, platform_name) VALUES ('fixture','fixture')"
                    if role == "role_trainer_ro"
                    else "UPDATE geo_core.geo_strategies SET lifecycle_status='S8_PRODUCTION'"
                )
            with pytest.raises(ProgrammingError) as error, connection.begin_nested():
                run(denied)
            assert error.value.orig.sqlstate == "42501"
            run("RESET ROLE")


def test_role_script_is_replayable(migrated_db: Engine) -> None:
    script = Path("scripts/db_roles.sql").read_text(encoding="utf-8")
    with migrated_db.begin() as connection:
        connection.execute(text(script))
        connection.execute(text(script))
        assert not connection.exec_driver_sql(
            "SELECT has_table_privilege('role_discovery_ro','geo_core.ai_platforms','SELECT')"
        ).scalar_one()
