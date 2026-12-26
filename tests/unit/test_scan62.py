import base64
from hashlib import sha256
from threading import Event

import pytest

from geo.studio import scan62


def encode(data):
    return base64.b64encode(data).decode("ascii")


def test_pdf_shape_and_early_limits(monkeypatch):
    monkeypatch.setattr(scan62, "MAX_ARTICLE_IMPORT_BYTES", 12)
    assert scan62.decode_pdf(encode(b"%PDF-1.4")) == b"%PDF-1.4"
    for bad in (None, "?", encode(b"%PDF-" + b"x" * 8), encode(b"plain text")):
        with pytest.raises(ValueError):
            scan62.decode_pdf(bad)


@pytest.mark.parametrize("page", [True, 0, -1, 1.5, "2", 2**31])
def test_page_parameter_rejects_invalid_values(page):
    with pytest.raises(ValueError, match="正整数页码"):
        scan62.render_page(b"%PDF-1.4", page)


def test_cancelled_render_stops_before_launch(monkeypatch):
    flag = Event()
    flag.set()

    def fail(*_args, **_kwargs):
        pytest.fail("Launch attempted after cancellation")

    monkeypatch.setattr(scan62.subprocess, "Popen", fail)
    with pytest.raises(InterruptedError):
        scan62.render_page(b"%PDF-1.4", 1, flag)


def test_ocr_reply_keeps_source_and_render_hash_separate(monkeypatch):
    original = b"%PDF-synthetic"
    image = b"image bytes"

    def render(data, page, cancel):
        assert data == original and page == 2 and cancel is None
        return image

    class Service:
        def infer(self, task, imgs, **options):
            assert (
                task == "ocr"
                and imgs == [encode(image)]
                and options["query"] == "zh-Hans-CN"
            )
            return {"output": [{"status": "PENDING_REVIEW", "text": "预约"}]}

    monkeypatch.setattr(scan62, "render_page", render)
    result = scan62.infer_page(
        Service(),
        data=encode(original),
        page=2,
        space="synthetic",
        language="zh-Hans-CN",
        cancel=None,
    )
    assert result["source"] == {
        "page": 2,
        "source_sha256": sha256(original).hexdigest(),
        "page_sha256": sha256(image).hexdigest(),
    }
    assert result["output"][0]["status"] == "PENDING_REVIEW"
