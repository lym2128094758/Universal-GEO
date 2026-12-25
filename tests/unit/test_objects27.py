from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Barrier

import pytest

from geo.studio import objects27
from geo.studio.dr2 import files

RAW = "😀合成材料\r\n".encode() * 800
KEY = sha256(RAW).hexdigest()


def test_concurrent_publish(tmp_path, monkeypatch):
    barrier = Barrier(6, timeout=10)
    publish = objects27.publish

    def synchronized(temp, final):
        assert temp.read_bytes() == RAW
        barrier.wait()
        publish(temp, final)

    monkeypatch.setattr(objects27, "publish", synchronized)
    with ThreadPoolExecutor(max_workers=6) as pool:
        paths = list(
            pool.map(lambda i: objects27.persist(tmp_path, "本机", RAW, KEY), range(6))
        )
    assert len(set(paths)) == 1 and paths[0].read_bytes() == RAW
    assert not list((tmp_path / "incoming").iterdir())
    assert [v for k, v in files(tmp_path).items() if k.startswith("objects/")] == [
        paths[0]
    ]


@pytest.mark.parametrize("stage", ["flush", "publish"])
def test_failure_cannot_expose_a_partial_blob(tmp_path, monkeypatch, stage):
    def failure(*args):
        assert not any(k.startswith("objects/") for k in files(tmp_path))
        raise OSError("injected interruption")

    if stage == "flush":
        monkeypatch.setattr(objects27.os, "fsync", failure)
    else:
        monkeypatch.setattr(objects27, "publish", failure)
    with pytest.raises(OSError, match="injected"):
        objects27.persist(tmp_path, "本机", RAW, KEY)
    assert not list((tmp_path / "incoming").iterdir())
    assert not any(k.startswith("objects/") for k in files(tmp_path))


def test_same_length_corruption_and_wrong_input_are_not_repaired(tmp_path):
    with pytest.raises(ValueError, match="摘要"):
        objects27.persist(tmp_path, "本机", RAW + b" ", KEY)
    path = objects27.persist(tmp_path, "本机", RAW, KEY)
    broken = RAW[::-1]
    path.write_bytes(broken)
    with pytest.raises(ValueError, match="摘要"):
        objects27.persist(tmp_path, "本机", RAW, KEY)
    assert path.read_bytes() == broken
