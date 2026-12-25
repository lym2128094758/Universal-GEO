"""A hit can save parsing only. It never permits skipping byte verification."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch

import pytest

from geo.studio import article, objects27

RAW = "合成文本。\r\n第二行。".encode()


def test_cache_scope_and_mutation(tmp_path):
    origin = article.read_document(RAW, "text")["origin"]
    for space in ("甲项目", "乙项目"):
        objects27.persist(tmp_path, space, RAW, origin["sha256"])
    with patch.object(article, "read_document", wraps=article.read_document) as reader:
        first = objects27.checked_origin(tmp_path, "甲项目", origin)
        first["positions"].clear()
        again = objects27.checked_origin(tmp_path, "甲项目", origin)
        assert again["positions"] and again == origin and reader.call_count == 1
        assert objects27.checked_origin(tmp_path, "乙项目", origin) == origin
        assert reader.call_count == 2
        objects27.checked_origin(
            tmp_path, "甲项目", article.read_document(RAW, "markdown")["origin"]
        )
        assert reader.call_count == 4
    for change in [[], [["source", True, 0, len(RAW.decode())]]]:
        with pytest.raises(ValueError):
            objects27.checked_origin(tmp_path, "甲项目", origin | {"positions": change})
    for space in ("甲项目", "乙项目"):
        obj = (
            tmp_path / "objects" / sha256(space.encode()).hexdigest() / origin["sha256"]
        )
        obj.write_bytes(RAW[::-1])
        with pytest.raises(ValueError):
            objects27.checked_origin(tmp_path, space, origin)


def test_cached_origin_rejects_unknown_or_missing_raw_file(tmp_path):
    origin = article.read_document(RAW, "text")["origin"]
    path = objects27.persist(tmp_path, "甲项目", RAW, origin["sha256"])
    objects27.checked_origin(tmp_path, "甲项目", origin)
    with pytest.raises(ValueError):
        objects27.checked_origin(tmp_path, "乙项目", origin)
    path.unlink()
    with pytest.raises(ValueError):
        objects27.checked_origin(tmp_path, "甲项目", origin)


def test_concurrent_checks_do_not_retain_mutable_client_objects(tmp_path):
    origin = article.read_document(RAW, "text")["origin"]
    objects27.persist(tmp_path, "甲项目", RAW, origin["sha256"])
    with ThreadPoolExecutor(4) as pool:
        rows = list(
            pool.map(
                lambda i: objects27.checked_origin(
                    tmp_path, "甲项目", deepcopy(origin)
                ),
                range(20),
            )
        )
    assert all(x == origin for x in rows)
    assert len({id(x["positions"]) for x in rows}) == len(rows)


def test_origin_eviction_rechecks_source(tmp_path, monkeypatch):
    from collections import OrderedDict

    monkeypatch.setattr(objects27, "_ORIGINS", OrderedDict())
    monkeypatch.setattr(objects27, "_MAX_ORIGINS", 2)
    origin = article.read_document(RAW, "text")["origin"]
    with patch.object(article, "read_document", wraps=article.read_document) as parse:
        for owner in ["一", "二", "一", "三", "二"]:
            objects27.persist(tmp_path, owner, RAW, origin["sha256"])
            objects27.checked_origin(tmp_path, owner, origin)
        assert parse.call_count == 4
    assert len(objects27._ORIGINS) == 2
    assert all(type(v) is bytes and len(v) == 32 for v in objects27._ORIGINS.values())
