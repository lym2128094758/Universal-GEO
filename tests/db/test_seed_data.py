from pathlib import Path

from sqlalchemy.engine import Engine


def test_seed_replay_keeps_stable_keys_and_local_changes(migrated_db: Engine) -> None:
    seed = Path("scripts/db_seed.sql").read_text(encoding="utf-8")
    with migrated_db.begin() as connection:
        run = connection.exec_driver_sql
        run(
            "UPDATE geo_core.industries SET industry_name='fixture name' WHERE industry_id='education'"
        )
        run("DELETE FROM geo_core.ai_platforms WHERE platform_id='deepseek'")
        run(seed)
        run(seed)
        assert run(
            "SELECT industry_id, industry_name FROM geo_core.industries"
        ).all() == [("education", "fixture name")]
        assert run("SELECT platform_id FROM geo_core.ai_platforms").scalars().all() == [
            "deepseek"
        ]
