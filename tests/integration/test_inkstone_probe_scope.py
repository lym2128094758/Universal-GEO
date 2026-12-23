from uuid import UUID, uuid4

import pytest

from geo.infrastructure.llm.adapter import Model, ModelError
from geo.infrastructure.llm.inkstone import PROVIDER
from scripts.geo_model_001b_probe import MODEL, authorize_isolated_probe, make_request


def test_probe_requires_isolated_scope_and_grant(wp04, monkeypatch):
    project = wp04.project()
    tenant = wp04.tenants[0]
    request = make_request(UUID(project["project_id"]), uuid4())
    model = Model(provider=PROVIDER, name=MODEL, config_version="test", external=True)
    url = wp04.db.url.render_as_string(hide_password=False)
    monkeypatch.setenv("GEO_MODEL_001B_TEST_DATABASE_URL", url)
    with pytest.raises(ModelError, match="ERR_PROBE_ISOLATION_UNCONFIRMED"):
        authorize_isolated_probe(request, model, tenant)
    with wp04.db.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE geo_core.content_portfolios SET portfolio_name=%s "
            "WHERE portfolio_id=%s",
            ("GEO-MODEL-001-B isolated probe", request.project_id),
        )
    with pytest.raises(ModelError, match="ERR_TENANT_FORBIDDEN"):
        authorize_isolated_probe(request, model, tenant)
    with pytest.raises(ModelError, match="ERR_PROBE_ISOLATION_UNCONFIRMED"):
        authorize_isolated_probe(request, model, wp04.tenants[1])
