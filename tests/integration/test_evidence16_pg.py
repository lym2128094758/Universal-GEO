"""Cross-check the project, flow, scope and review projections of the same evidence."""

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.flow import resources
from geo.studio.store import Store


def item(quote="青岚学费为16元"):
    return {
        "source": "费用公示",
        "id": "fee",
        "subject": "青岚",
        "attribute": "numeric_spec",
        "recorded": "2022-03-01",
        "start": "2022-03-01",
        "end": "2099-01-01",
        "reviewed": True,
        "authorized": True,
        "grade": "A",
        "value": "16元",
        "quote": quote,
        "span": [0, len(quote)],
        "source_text": quote,
        "version": "v1",
    }


def test_revoke_applies_to_older_keys_and_new_scopes(db):
    command.upgrade(Config("alembic.ini"), "head")
    s = "研究草稿"
    with TestClient(studio(db, workers=0), base_url="http://localhost") as c:
        store = Store(db)
        base = item()
        store.save(s, "knowledge", "original", base)
        assert len(resources(store, s, "")[0]) == 1
        store.save(
            s,
            "knowledge",
            "withdrawal",
            {**base, "revoked": True, "recorded": "2023-03-01"},
        )
        assert not resources(store, s, "")[0]
        historical = c.post(
            "/api/evidence", json={"space": s, "cutoff": "2022-06-15"}
        ).json()
        assert historical[0]["state"] == "REVIEWED_LOCAL"
        assert (
            c.post("/api/evidence", json={"space": s, "cutoff": "2024-06-15"}).json()
            == []
        )
        fields = {
            "platform": "本机",
            "product": "v1",
            "industry": "公共",
            "article_type": "指南",
            "intent": "咨询",
            "model": "本地",
            "start": "2020-01-01",
            "end": "2099-01-01",
        }
        payload = {
            "space": s,
            "action": "create",
            "strategy": "STR_CORE_0001",
            "fields": fields,
            "sources": [base["source"]],
        }
        bad = c.post("/api/research2/scope", json=payload)
        assert bad.status_code == 422
        assert store.read(s, "scope2") == []
        view = c.get("/api/project", params={"space": s}).json()
        relevant = [r for r in view["facts"] if r["source"] == base["source"]]
        assert (
            len(relevant) == 1
            and relevant[0]["revoked"]
            and not relevant[0]["authorized"]
        )
        other = {**base, "source": "仍有效公示", "id": "second"}
        store.save(s, "knowledge", "active", other)
        allowed = c.post(
            "/api/research2/scope",
            json={
                **payload,
                "sources": [other["source"]],
                "fields": {**fields, "platform": "乙"},
            },
        )
        assert allowed.status_code == 200 and allowed.json()["sources"] == [
            other["source"]
        ]
        for extras in (
            {"reviewed": False},
            {"authorized": False},
            {"end": "2023-01-01"},
        ):
            rejected = {**base, "id": str(len(store.read(s, "knowledge"))), **extras}
            rejected["source"] = "未就绪" + rejected["id"]
            store.save(s, "knowledge", rejected["source"], rejected)
            assert (
                c.post(
                    "/api/research2/scope",
                    json={**payload, "sources": [other["source"], rejected["source"]]},
                ).status_code
                == 422
            )
        assert "revoked" not in store.read(s, "knowledge", "original")[0]["body"]
        assert (
            c.post(
                "/api/research2/scope", json={**payload, "sources": [""]}
            ).status_code
            == 200
        )


def test_reject_cropped_source_numbers_before_persisting(db):
    command.upgrade(Config("alembic.ini"), "head")
    s = "研究草稿"
    with TestClient(studio(db, workers=0), base_url="http://localhost") as c:
        for index, source in enumerate(["116元", "-16元", "1.16元", "16元与116元"]):
            start = source.rindex("16元")
            record = {**item("16元"), "source_text": source, "span": [start, start + 3]}
            response = c.post(
                "/api/save",
                json={
                    "space": s,
                    "kind": "knowledge",
                    "name": str(index),
                    "body": record,
                },
            )
            assert response.status_code == 422
        assert not Store(db).read(s, "knowledge")
