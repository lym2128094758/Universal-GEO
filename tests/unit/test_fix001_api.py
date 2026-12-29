"""Route policy tests over server-built candidate records."""

import pytest

from geo.studio.engine_v4_api import diffs
from geo.studio.engine_v4_scope import preview as old_preview
from geo.studio.fix001_api import candidate_view, permit, preview, public_view

T = "新轮学院是一所设计学校。白露公园位于西路。星光档案馆只接受指定学校。"
QS = ["新轮学院在哪一年建立？", "白露公园在哪里？"]


def run():
    z = preview(T, QS)
    for r in z["candidates"]:
        r["diff"] = diffs(T, r["text"])
    return z


def test_candidate_redaction():
    z = run()
    out = public_view(z)
    assert len(out["candidates"]) > 1
    assert out["original"] == T
    assert "完整原稿" not in out
    for x in out["candidates"]:
        assert not x["authorized_for_save"]
        if x["restricted"]:
            assert not set(x) & {"text", "diff", "search", "ranges", "external_prompt"}
            assert not x["external"]
    assert any(x["restricted"] for x in out["candidates"])


def test_metadata_export():
    z = public_view(run(), metadata_only=True)
    assert not set(z) & {"original", "questions", "diagnosis"}
    assert all(
        not set(x) & {"text", "diff", "search", "ranges", "proof"}
        for x in z["candidates"]
    )


def test_layer_enforces_action():
    z = run()
    rows = z["candidates"]
    denied = [r for r in rows if r["qualification"]["level"] < 3]
    assert denied
    for r in denied:
        for op in ("paste", "handoff", "draft", "judge", "simulate"):
            with pytest.raises(PermissionError):
                permit(z, r, op)
        if r["qualification"]["level"] < 2:
            assert "text" not in candidate_view(z, r, audited=True)


def test_old_record_cannot_draft():
    z = old_preview(T, QS)
    assert z["selector_version"] == "V4-S2"
    for r in z["candidates"][1:]:
        with pytest.raises(PermissionError):
            permit(z, r, "draft")
        assert candidate_view(z, r)["restricted"]


def test_review_runtime_missing_models(monkeypatch):
    from contextlib import nullcontext

    from geo.studio import engine_v4_local

    def missing(*_args, **_kwargs):
        raise OSError("local artifact unavailable")

    monkeypatch.setattr(engine_v4_local, "OfflineNLI", missing)
    monkeypatch.setattr(engine_v4_local.models8, "_local_chat_session", missing)
    monkeypatch.setattr(
        engine_v4_local.models8.service, "_lease", lambda *_: nullcontext()
    )
    monkeypatch.setattr(engine_v4_local.models8.service, "_release", lambda: None)
    result = engine_v4_local.machine(T, T + chr(10), QS)
    assert result["errors"] == {"B": "OSError", "AC": "OSError"}
    assert result["fix_review"] is None and result["machine_only"]
