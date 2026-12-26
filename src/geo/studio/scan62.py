"""Render one explicitly selected PDF page for local OCR review."""

import base64
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from geo.studio.article import MAX_ARTICLE_IMPORT_BYTES
from geo.studio.models8 import HIDDEN, _check, _stop, _watchdog

PNG_LIMIT = 3_000_000


def decode_pdf(encoded):
    if not isinstance(encoded, str) or len(encoded) > 4 * (
        (MAX_ARTICLE_IMPORT_BYTES + 2) // 3
    ):
        raise ValueError("请选择 12 MB 以内的 PDF")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise ValueError("PDF 数据编码无效") from None
    if not raw.startswith(b"%PDF-") or len(raw) > MAX_ARTICLE_IMPORT_BYTES:
        raise ValueError("请选择 12 MB 以内的有效 PDF")
    return raw


def render_page(raw, page, cancel=None):
    if type(page) is not int or not 1 <= page < 2**31:
        raise ValueError("请输入正整数页码")
    deadline = monotonic() + 20
    _check(deadline, cancel)
    with TemporaryDirectory(prefix="geo-pdf-ocr-") as directory:
        source = Path(directory) / "page-source.pdf"
        source.write_bytes(raw)
        cmd = [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-singlefile",
            "-scale-to",
            "1600",
            "-png",
            str(source),
        ]
        try:
            child = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                creationflags=HIDDEN,
            )
        except FileNotFoundError as exc:
            raise ValueError("本机尚无 PDF 页面渲染工具") from exc
        try:
            with _watchdog(child, deadline, cancel):
                image = child.stdout.read(PNG_LIMIT + 1)
                _check(deadline, cancel)
                if len(image) > PNG_LIMIT:
                    raise ValueError("页面图像超过 3 MB")
                if child.wait() != 0:
                    _check(deadline, cancel)
                    raise ValueError("无法渲染该页，请核对页码或 PDF 文件")
                _check(deadline, cancel)
        finally:
            _stop(child)
            child.stdout.close()
    if not image.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("未读取到该页，请核对页码")
    return image


def infer_page(service, *, data, page, space, language, cancel):
    started = monotonic()
    raw = decode_pdf(data)
    image = render_page(raw, page, cancel)
    result = service.infer(
        "ocr",
        [base64.b64encode(image).decode("ascii")],
        space=space,
        query=language,
        cancel=cancel,
        timeout=35,
    )
    return {
        **result,
        "ms": round(1000 * (monotonic() - started), 3),
        "source": {
            "page": page,
            "source_sha256": sha256(raw).hexdigest(),
            "page_sha256": sha256(image).hexdigest(),
        },
    }
