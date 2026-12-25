"""Synthetic corruption and privacy checks. Never alter original archives."""

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from geo.studio import lab2
from geo.studio.replay18 import DETAILS, digest, pinned, rebuild, reconcile_calls


def sample():
    identity = {"family": "a", "query": "q", "arm": "B"}
    common = dict(**identity, trace="t", source_sha256=digest("来源"))
    index = dict(
        **common,
        byte_match="True",
        reconstructed_sha256=digest("样稿"),
        recheck="REVIEW",
        operations="",
        estimated_ink="0",
    )
    event = dict(**common, pilot="002", **dict.fromkeys(DETAILS, "test"))
    data = (
        dict(**identity, raw_complete="True"),
        {"source": "来源"},
        {"arms": {"B": {"raw": "样稿", "trace_id": "t"}}},
    )
    return [index], [event], {"t": ["样稿"]}, [data]


def test_readonly():
    args = sample()
    (rec,) = rebuild(*args)
    assert "样稿" not in json.dumps(rec, ensure_ascii=False)
    assert not rec["publication"] and not rec["reuse_for_new_article"]
    assert rebuild(*args, "t", include_text=True)[0]["responses"][0]["output"] == "样稿"
    for trace in (None, "", "other"):
        with pytest.raises(ValueError):
            rebuild(*args, trace, include_text=True)


@pytest.mark.parametrize(
    "case",
    [
        "source",
        "response",
        "arm",
        "reference",
        "repeat",
        "missing",
        "extra",
        "content",
        "pilot",
        "model",
    ],
)
def test_fail_closed(case):
    index, entries, visible, archive = sample()
    match case:
        case "source":
            archive[0][1]["source"] += " "
        case "response":
            visible["t"][0] += " "
        case "arm":
            entries[0]["arm"] = "C"
        case "reference":
            index[0]["reconstructed_sha256"] = digest("另稿")
        case "repeat":
            archive *= 2
        case "missing":
            archive.clear()
        case "extra":
            entries *= 2
        case "content":
            archive[0][2]["arms"]["B"]["raw"] += " "
        case "pilot":
            entries[0]["pilot"] = "003"
        case "model":
            entries[0]["model"] = ""
    with pytest.raises(ValueError):
        rebuild(index, entries, visible, archive)


def test_calls_by_identity():
    items = [
        {
            "call_id": key,
            "model": "mock",
            "request_sha256": "a",
            "response_sha256": "b",
            "template": "v1",
        }
        for key in "ab"
    ]
    reconcile_calls(items, list(reversed(items)))
    for key in items[0]:
        with pytest.raises(ValueError):
            reconcile_calls(items, [items[1], {**items[0], key: "other"}])
    with pytest.raises(ValueError):
        reconcile_calls(items, [items[0], items[0]])


def test_original_manifest_cannot_be_replaced_alongside_table(tmp_path):
    root = tmp_path / "01_历史审计"
    root.mkdir()
    files = [root / name for name in ("calls.csv", "replay.csv")]
    for f in files:
        f.write_bytes(b"trace\nt\n")

    def save():
        manifest = tmp_path / "SHA256SUMS.txt"
        manifest.write_text(
            "".join(f"{digest(f.read_bytes())}  01_历史审计/{f.name}\n" for f in files),
            encoding="utf8",
        )
        return digest(manifest.read_bytes())

    pin = save()
    assert pinned(tmp_path, pin)[0] == [{"trace": "t"}]
    files[0].write_bytes(b"trace\nx\n")
    with pytest.raises(ValueError):
        pinned(tmp_path, pin)
    save()
    with pytest.raises(ValueError):
        pinned(tmp_path, pin)


def test_replay_rejects_extra_input(monkeypatch):
    class Store:
        def read(self, *args):
            return args[-1] == "test"

    app = FastAPI()
    lab2.install(app, Store())
    monkeypatch.setattr(
        lab2,
        "inspect_history",
        lambda *args, **kwargs: pytest.fail("must reject before reading"),
    )
    with TestClient(app) as client:
        for name, params in [("visible", {"trace": "t"}), ("replay", {})]:
            data = {"space": "test", "local_only": True, **params}
            for patch in [
                {"source": "新正文"},
                {"local_only": 1},
                {"space": "other"},
                {"local_only": False},
            ]:
                with pytest.raises(PermissionError):
                    client.post("/api/lab2/" + name, json=data | patch)
