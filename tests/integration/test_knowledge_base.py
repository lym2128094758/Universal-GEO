from uuid import UUID, uuid4

import pytest

from geo.application.content_errors import ContentError


def test_knowledge_base_routes_to_visible_project(wp04, knowledge) -> None:
    project = UUID(wp04.project()["project_id"])
    with knowledge() as service:
        base = service.create_knowledge_base(project, "fixture")
        assert base == service.create_knowledge_base(project, "fixture")
        assert base["tenant_id"] == wp04.tenants[0]
        assert service.list_documents(project, base["knowledge_base_id"]) == []
        with pytest.raises(ContentError, match="not accessible"):
            service.create_knowledge_base(uuid4(), "wrong project")
