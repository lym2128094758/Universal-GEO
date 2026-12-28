import base64
import io
import secrets
import zipfile
from xml.etree import ElementTree

import pytest

from geo.studio.engine_v1 import OBJECTIVES, approved, transact
from geo.studio.store import Conflict
from tests.integration.test_engine_v1 import QS, T
from tests.integration.test_engine_v1 import unit as engine_fixture

unit = engine_fixture


@pytest.mark.parametrize("place", ["预约", "社区服务", "报修"])
def test_guarded(unit, monkeypatch, place):
    st, p, _ = unit
    if place != "预约":
        doc = st.read("东区", "article", "预约")[0]["body"]
        st.save(
            "东区",
            "article",
            place,
            doc | {"name": place, "text": place + "窗口受理申请。" + T},
        )
        p = {"space": "东区", "name": place, "revision": 1}
        r = transact(
            st, p | {"action": "plan", "purpose": OBJECTIVES[0], "queries": QS}
        )
        p.update(task=r["task"], slots=[x["slot"] for x in r["actions"]])
        p["digest"] = transact(st, p | {"action": "ticket"})["digest"]
    opts = transact(st, p | {"action": "deterministic"})["options"]
    v = next(x for x in opts if x["method"] == "短答" and x["wp13"] == "PASS")
    body = v["text"]
    a = p | {"action": "revise", "base": 0, "text": body}
    r = transact(st, a)
    assert r["body"]["status"] == "PENDING"
    with pytest.raises(Conflict):
        transact(st, a)
    code = secrets.token_urlsafe(32)
    auth = p | {
        "action": "approve_revision",
        "base": 1,
        "digest": r["body"]["digest"],
        "code": code,
        "reason": "隔离测试，原句逐项核对",
        "confirm": True,
    }
    with pytest.raises(PermissionError):
        transact(st, auth)
    monkeypatch.setenv("GEO_STUDIO_REVIEWER", "fixture-reviewer")
    monkeypatch.setenv("GEO_STUDIO_REVIEW_SPACE", "东区")
    monkeypatch.setenv("GEO_STUDIO_REVIEW_CODE", code)
    with pytest.raises(PermissionError):
        transact(st, auth | {"space": "西区"})
    assert (
        transact(st, auth | {"action": "return_revision"})["body"]["status"]
        == "RETURNED"
    )
    bad = transact(st, a | {"base": 2, "text": body.replace("关闭", "永久开放")})
    with pytest.raises(PermissionError):
        transact(st, auth | {"base": 3, "digest": bad["body"]["digest"]})
    transact(st, a | {"base": 3})
    assert transact(st, auth | {"base": 4})["body"]["status"] == "APPROVED"
    for fmt in ("txt", "md", "docx"):
        data = base64.b64decode(
            approved(st, p | {"action": "approved", "format": fmt})["file"]
        )
        if fmt == "docx":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                root = ElementTree.fromstring(z.read("word/document.xml"))
                assert (
                    "\n".join("".join(x.itertext()) for x in root.findall(".//{*}p"))
                    == body
                )
        else:
            assert data.decode() == body
    approved(st, p | {"action": "restore"})
    with pytest.raises(PermissionError):
        approved(st, p | {"action": "approved"})
