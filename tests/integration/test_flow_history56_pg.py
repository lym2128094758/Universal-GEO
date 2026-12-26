"""History initialization exposes a bounded page and fetches only the selected body."""

import json
import os
from pathlib import Path
from uuid import UUID

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from geo.studio.api import studio
from geo.studio.store import Store


def test_flow_history_cursor_scope_size_and_full_detail(db):
    command.upgrade(Config("alembic.ini"), "head")
    shop = Store(db)
    owner, name = "研究草稿", "预约说明"
    fixture = {
        "name": name,
        "revision": 1,
        "algorithm": "AUTO",
        "rounds": [{"reward": {}}],
        "original": "合成稿用于测试历史传输体积。" * 4000,
    }
    keys = [str(UUID(int=i)) for i in range(1, 26)]
    for key in keys:
        shop.save(owner, "flow_run", key, fixture | {"execution_id": key})
    cross = str(UUID(int=100))
    other = str(UUID(int=101))
    shop.save("离线示例", "flow_run", cross, fixture | {"execution_id": cross})
    shop.save(
        owner, "flow_run", other, fixture | {"execution_id": other, "name": "其他文章"}
    )
    # Stable key order under equal timestamps, with the records kept in a disposable DB.
    with db.begin() as handle:
        handle.execute(
            text(
                "UPDATE geo_studio.records SET created='2026-12-25T00:00:00Z' WHERE kind='flow_run'"
            )
        )
    statements = []

    def record(_conn, _cursor, query, *_args):
        statements.append(query)

    scope = {
        "fields": {"platform": "合成平台", "product": "合成产品"},
        "profile": {"name": "测试范围"},
        "sources": ["not-in-picker"],
    }
    shop.save(owner, "scope2", "owned", scope)
    shop.save(owner, "scope2", "owned", scope | {"profile": {"name": "新版本范围"}}, 1)
    shop.save("离线示例", "scope2", "elsewhere", scope)
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        event.listen(db, "before_cursor_execute", record)
        try:
            picker = client.get("/api/research2/scope-options", params={"space": owner})
        finally:
            event.remove(db, "before_cursor_execute", record)
        assert picker.status_code == 200
        assert picker.json() == [
            {
                "key": "owned",
                "platform": "合成平台",
                "product": "合成产品",
                "label": "新版本范围",
            }
        ]
        assert len(statements) == 2
        assert all("flow_run" not in sql for sql in statements)
        assert (
            client.get(
                "/api/research2/scope-options", params={"space": "不存在"}
            ).status_code
            == 403
        )

        params = {"space": owner, "name": name}
        first = client.get("/api/flow/run-history", params=params)
        assert first.status_code == 200
        r = first.json()
        assert [x["execution_id"] for x in r["items"]] == keys[::-1][:12]
        assert len(r["items"]) == 12 and r["next"] == keys[-12]
        assert all(
            set(x) == {"execution_id", "created", "revision", "algorithm", "rounds"}
            for x in r["items"]
        )
        seen = []
        after = ""
        batches = []
        while not batches or after:
            response = client.get(
                "/api/flow/run-history", params=params | {"after": after}
            )
            assert response.status_code == 200
            page = response.json()
            batches.append(len(page["items"]))
            seen.extend(x["execution_id"] for x in page["items"])
            after = page["next"]
        assert seen == keys[::-1] and batches == [12, 12, 1]
        for forbidden in (cross, other, "unavailable"):
            assert (
                client.get(
                    "/api/flow/run-history", params=params | {"after": forbidden}
                ).status_code
                == 403
            )
            assert (
                client.get(
                    "/api/flow/run", params=params | {"execution_id": forbidden}
                ).status_code
                == 403
            )
        assert (
            client.get(
                "/api/flow/run-history", params=params | {"limit": 51}
            ).status_code
            == 422
        )
        assert (
            client.get(
                "/api/flow/run-history", params=params | {"limit": 0}
            ).status_code
            == 422
        )
        detail = client.get("/api/flow/run", params=params | {"execution_id": keys[0]})
        assert (
            detail.status_code == 200
            and detail.json()["original"] == fixture["original"]
        )
        assert detail.json()["rounds"][0]["step_change"]["local_gain"] is None
        previous = client.get("/api/flow/runs", params=params)
        assert len(previous.json()) == 25
        assert len(first.content) * 10 < len(detail.content) < len(previous.content)
        out = os.getenv("GEO_HISTORY56_RESULT")
        if out:
            Path(out).write_text(
                json.dumps(
                    {
                        "runs": 25,
                        "page_sizes": batches,
                        "metadata_initial_bytes": len(first.content),
                        "scope_picker_bytes": len(picker.content),
                        "initial_bytes": len(first.content) + len(picker.content),
                        "scope_picker_sql_count": len(statements),
                        "one_selected_run_bytes": len(detail.content),
                        "full_legacy_bytes": len(previous.content),
                        "scoped_cursor_and_detail": True,
                    },
                    indent=2,
                ),
                encoding="utf8",
            )
