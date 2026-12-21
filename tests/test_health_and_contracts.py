from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from geo.api.main import create_app
from geo.shared.contracts.core import ProjectRecord


@pytest.mark.parametrize(("available", "status"), [(True, 200), (False, 503)])
def test_health_response(available: bool, status: int) -> None:
    result = TestClient(create_app(lambda: available)).get("/system/health")
    assert result.status_code == status
    assert result.json()["database"] == ("up" if available else "down")
    if not available:
        assert result.json()["code"] == "ERR_DATABASE_UNAVAILABLE"


def test_record_requires_time_zone() -> None:
    data = {
        "tenant_id": uuid4(),
        "portfolio_id": uuid4(),
        "domain": "fixture",
        "portfolio_name": "fixture",
        "created_at": "2026-01-01T10:00:00+08:00",
    }
    record = ProjectRecord.model_validate(data)
    assert ProjectRecord.model_validate_json(record.model_dump_json()) == record
    data["created_at"] = datetime(2026, 1, 1)
    with pytest.raises(ValidationError):
        ProjectRecord.model_validate(data)
