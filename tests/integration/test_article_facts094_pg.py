"""Bind article facts to stored revisions and the active knowledge timeline."""

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import grant

from geo.build_strategy import fingerprint
from geo.studio.api import studio
from geo.studio.store import Store

TEXT = """# 青栈服务指南 🧪

2024年，青栈中心的报名价格为120元，来源：价格册。

2025年，青栈中心的报名价格为150元，来源：价格册。

2025年，青栈中心的报名价格为180元，来源：意见稿。

2026年，青栈中心的报名价格更正为165元。

2027年，青栈中心的报名价格已撤销。

青栈中心的目录收费为20元。

| 对象 | 目录收费 | 接待人数（预约时段） |
| --- | --- | --- |
| 青栈中心 | 25元 | 12人 |
| 星潭中心 | 20元 | 12人 |

青栈中心向学生提供目录查阅，除临时停用外。

青栈中心向教师提供目录查阅。

青栈中心向教师不提供目录查阅。

青栈中心适用于访客。

青栈中心位于北区。

青栈中心在预约时段下接待人数为12人。

青栈中心的接待时长为30分钟，仅限工作日。
"""


def test_versioned_article_facts_and_cross_paragraph_relationships(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    space, title = "fact-graph094", "组合事实"
    quote = "2025年，青栈中心的报名价格为150元，来源：价格册。"
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(url, body, expected=200):
            response = client.post("/api/" + url, json=body)
            assert response.status_code == expected, (url, response.text[:400])
            return response.json()

        post("projects", {"name": space})
        article = {
            "name": title,
            "text": TEXT,
            "format": "markdown",
            "query": "报名价格",
            "frozen": [],
        }
        post(
            "save", {"space": space, "kind": "article", "name": title, "body": article}
        )
        record = grant(("numeric_spec", "青栈中心", "150元", quote))
        record.update(source="价格册", version="第二版")
        post(
            "save",
            {"space": space, "kind": "knowledge", "name": "价格", "body": record},
        )
        args = {
            "space": space,
            "name": title,
            "revision": 1,
            "queries": ["报名价格"],
            "glossary": {"青栈中心": [], "星潭中心": []},
        }
        raw = post("deep3", {"text": TEXT, "queries": ["报名价格"]})["article_facts"]
        assert not any(f["evidence"] for f in raw["facts"])
        report = post("deep3", args | {"text": "这里是假稿。"})["article_facts"]
        assert (
            report["source_sha256"] == fingerprint(TEXT) and not report["publication"]
        )
        facts = {f["id"]: f for f in report["facts"]}
        by_quote = {f["as_written"]: f for f in facts.values()}
        saved = by_quote[quote]
        assert saved["authorization"] == "EXACT_ACTIVE"
        assert saved["evidence"][0]["source_version"] == "第二版"
        assert saved["evidence"][0]["span"] == [0, len(quote)]
        assert all(
            fact["authorization"] == "NO_EXACT_ACTIVE_EVIDENCE"
            for fact in facts.values()
            if fact["id"] != saved["id"]
        )
        pairs = {
            (facts[e["from"]]["value"], facts[e["to"]]["value"], e["relation"])
            for e in report["relationships"]
        }
        assert ("120元", "150元", "DISTINCT_PERIODS") in pairs
        assert ("150元", "180元", "CONFLICT") in pairs
        assert ("20元", "25元", "POSSIBLE_CONFLICT") in pairs
        assert ("150元", "165元", "CORRECTION_CANDIDATE") in pairs
        assert ("150元", "", "CANCELLATION_CANDIDATE") in pairs
        assert ("目录查阅", "目录查阅", "POSSIBLE_CONFLICT") in pairs
        assert by_quote["青栈中心位于北区。"]["location"] == "北区"
        assert by_quote["青栈中心适用于访客。"]["audience"] == ["访客"]
        assert by_quote["青栈中心向学生提供目录查阅，除临时停用外。"]["exceptions"] == [
            "除临时停用外"
        ]
        assert by_quote["青栈中心在预约时段下接待人数为12人。"]["conditions"] == [
            "预约时段"
        ]
        for fact in facts.values():
            for name, (a, b) in fact["locations"].items():
                lo, hi = fact["utf8_locations"][name]
                assert TEXT.encode()[lo:hi].decode() == TEXT[a:b]
        post(
            "save",
            {
                "space": space,
                "kind": "knowledge",
                "name": "撤回",
                "body": record | {"revoked": True},
            },
        )
        remapped = post("deep3", args)["article_facts"]
        assert not any(f["authorization"] == "EXACT_ACTIVE" for f in remapped["facts"])
        assert report["relationships"] == remapped["relationships"]
        assert store.read(space, "article", title)[0]["body"] == article
        post("deep3", args | {"revision": 2}, expected=409)
