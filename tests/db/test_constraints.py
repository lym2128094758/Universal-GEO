from uuid import uuid4

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError


def test_exploration_probability_checks_and_type(migrated_db: Engine) -> None:
    with migrated_db.begin() as connection:
        run = connection.exec_driver_sql
        tenant = run(
            "INSERT INTO geo_core.tenants (tenant_name) VALUES ('fixture') RETURNING tenant_id"
        ).scalar_one()
        article = run(
            """
            INSERT INTO geo_core.source_articles (tenant_id,title,raw_body_uri,raw_html_uri,content_sha256)
            VALUES (%s,'fixture','fixture:raw','fixture:html',repeat('a',64)) RETURNING source_article_id
        """,
            (tenant,),
        ).scalar_one()
        statement = """
            INSERT INTO geo_core.generation_runs
            (tenant_id, trace_id, source_article_id, decision_action, decision_mechanism,
             exploration_prob, llm_model_snapshot_id, prompt_template_ver)
            VALUES (%s,%s,%s,'NO_OP',%s,%s,'fixture','fixture')
        """
        omitted = statement.replace("exploration_prob, ", "").replace(
            ",'NO_OP',%s,%s,", ",'NO_OP',%s,"
        )
        with pytest.raises(DBAPIError) as absent, connection.begin_nested():
            run(omitted, (tenant, uuid4(), article, "randomized_exploration"))
        assert absent.value.orig.sqlstate == "23514"
        for mechanism, probability, sqlstate in (
            ("randomized_exploration", None, "23514"),
            ("randomized_exploration", -0.1, "23514"),
            ("randomized_exploration", 0, "23514"),
            ("randomized_exploration", 1.1, "23514"),
            ("randomized_exploration", "not-a-number", "22P02"),
            ("deterministic_rule", 0.5, "23514"),
            ("model_greedy", 0.5, "23514"),
            ("human_override", 1.0, "23514"),
        ):
            with pytest.raises(DBAPIError) as exc, connection.begin_nested():
                run(statement, (tenant, uuid4(), article, mechanism, probability))
            assert exc.value.orig.sqlstate == sqlstate, (mechanism, probability)
        for mechanism, probability in (
            ("randomized_exploration", 0.5),
            ("randomized_exploration", 1.0),
            ("deterministic_rule", None),
            ("model_greedy", 1.0),
            ("human_override", None),
        ):
            assert (
                run(
                    statement, (tenant, uuid4(), article, mechanism, probability)
                ).rowcount
                == 1
            )


def test_bitemporal_overlap_enforces_frozen_valid_time_key(migrated_db: Engine) -> None:
    with migrated_db.begin() as connection:
        run = connection.exec_driver_sql
        tenant = run(
            "INSERT INTO geo_core.tenants (tenant_name) VALUES ('fixture') RETURNING tenant_id"
        ).scalar_one()
        material = run(
            """
            INSERT INTO geo_core.client_materials (tenant_id, zone_type, source_tier, raw_object_uri, sha256_hash)
            VALUES (%s,'fact','A','fixture:raw',repeat('a',64)) RETURNING material_id
        """,
            (tenant,),
        ).scalar_one()
        key = run("""SELECT pg_get_constraintdef(oid) FROM pg_constraint
                     WHERE conrelid='geo_core.factual_claims'::regclass AND contype='p'""").scalar_one()
        assert key == "PRIMARY KEY (claim_id, valid_period WITHOUT OVERLAPS)"
        claim_id = uuid4()
        statement = """
            INSERT INTO geo_core.factual_claims
            (claim_id,tenant_id,source_material_id,entity_key,claim_text,source_tier,valid_period,sys_period)
            VALUES (%s,%s,%s,'fixture','fixture','A',%s::tstzrange,%s::tstzrange)
        """
        valid = "[2026-01-01 00:00+00,2026-02-01 00:00+00)"
        system = "[2026-05-01 00:00+00,2026-06-01 00:00+00)"
        run(statement, (claim_id, tenant, material, valid, system))
        for other_system in (system, "[2026-07-01 00:00+00,2026-08-01 00:00+00)"):
            with pytest.raises(DBAPIError) as conflict, connection.begin_nested():
                run(statement, (claim_id, tenant, material, valid, other_system))
            assert conflict.value.orig.sqlstate == "23P01"
        adjacent = "[2026-02-01 00:00+00,2026-03-01 00:00+00)"
        assert (
            run(statement, (claim_id, tenant, material, adjacent, system)).rowcount == 1
        )
        with pytest.raises(DBAPIError) as empty, connection.begin_nested():
            run(statement, (claim_id, tenant, material, "empty", system))
        assert empty.value.orig.sqlstate == "23514"
