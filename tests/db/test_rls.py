import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.exc import ProgrammingError


def test_prod_role_cannot_read_or_update_other_tenants(migrated_db: Engine) -> None:
    with migrated_db.begin() as connection:
        run = connection.exec_driver_sql
        a, b = run(
            "INSERT INTO geo_core.tenants (tenant_name) VALUES ('A'),('B') RETURNING tenant_id"
        ).scalars()
        for tenant, title in ((a, "fixture A"), (b, "fixture B")):
            run(
                "INSERT INTO geo_core.content_portfolios (tenant_id,domain,portfolio_name) VALUES (%s,'fixture',%s)",
                (tenant, title),
            )

        run("SET LOCAL ROLE role_prod_app")
        assert run("SELECT current_user").scalar_one() == "role_prod_app"
        assert run("SELECT count(*) FROM geo_core.content_portfolios").scalar_one() == 0
        assert (
            run(
                "UPDATE geo_core.content_portfolios SET portfolio_name='blocked'"
            ).rowcount
            == 0
        )
        insert = "INSERT INTO geo_core.content_portfolios (tenant_id,domain,portfolio_name) VALUES (%s,'fixture','new')"
        with pytest.raises(ProgrammingError) as missing, connection.begin_nested():
            run(insert, (a,))
        assert missing.value.orig.sqlstate == "42501"

        run("SELECT set_config('geo.tenant_id', %s, true)", (str(a),))
        assert run(
            "SELECT portfolio_name FROM geo_core.content_portfolios"
        ).scalars().all() == ["fixture A"]
        assert (
            run(
                "UPDATE geo_core.content_portfolios SET portfolio_name='blocked' WHERE tenant_id=%s",
                (b,),
            ).rowcount
            == 0
        )
        with pytest.raises(ProgrammingError) as foreign, connection.begin_nested():
            run(insert, (b,))
        assert foreign.value.orig.sqlstate == "42501"
        assert run(insert, (a,)).rowcount == 1
        assert (
            run(
                "UPDATE geo_core.content_portfolios SET portfolio_name='updated' WHERE tenant_id=%s",
                (a,),
            ).rowcount
            == 2
        )
        run("SELECT set_config('geo.tenant_id', %s, true)", (str(b),))
        assert run(
            "SELECT portfolio_name FROM geo_core.content_portfolios"
        ).scalars().all() == ["fixture B"]
