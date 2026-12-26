"""Probe existing local PDF rasterization and OCR using two synthetic image pages."""

import argparse
import base64
import json
import subprocess
import unicodedata
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from geo.studio.article import read_document
from geo.studio.models8 import _languages, _ps, service

W, H = 1240, 1754
SAMPLES = {
    "en-US": "Library booking requires a reader card.",
    "zh-Hans-CN": "图书馆预约须出示借阅证。",
}
DRAW = r"""
Add-Type -AssemblyName System.Drawing
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
$raw=[Console]::In.ReadToEnd() | ConvertFrom-Json
$bitmap=[Drawing.Bitmap]::new($raw.w,$raw.h)
$graphics=[Drawing.Graphics]::FromImage($bitmap)
$graphics.Clear([Drawing.Color]::White)
$graphics.TextRenderingHint=[Drawing.Text.TextRenderingHint]::AntiAliasGridFit
$font=[Drawing.Font]::new($raw.font,48)
$graphics.DrawString($raw.text,$font,[Drawing.Brushes]::Black,70,100)
$stream=[IO.MemoryStream]::new()
$bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Jpeg)
[Convert]::ToBase64String($stream.ToArray())
"""


def image(text, language):
    payload = {
        "w": W,
        "h": H,
        "text": text,
        "font": "Microsoft YaHei" if language == "zh-Hans-CN" else "Arial",
    }
    result = subprocess.run(
        _ps(DRAW),
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=15,
        check=True,
    )
    return base64.b64decode(result.stdout.strip())


def stream(payload, props=""):
    return (
        f"<< /Length {len(payload)} {props} >>\nstream\n".encode()
        + payload
        + b"\nendstream"
    )


def image_pdf(images):
    kids = " ".join(f"{3 + i * 3} 0 R" for i in range(len(images)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(images)} >>".encode(),
    ]
    for i, jpg in enumerate(images):
        page = 3 + 3 * i
        objects.extend(
            [
                (
                    f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 620 877] "
                    f"/Resources << /XObject << /Image {page + 1} 0 R >> >> "
                    f"/Contents {page + 2} 0 R >>"
                ).encode(),
                stream(
                    jpg,
                    f"/Type /XObject /Subtype /Image /Width {W} /Height {H} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode",
                ),
                stream(b"q 620 0 0 877 0 0 cm /Image Do Q"),
            ]
        )
    result = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
    directory = len(result)
    result.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        result.extend(f"{offset:010d} 00000 n \n".encode())
    result.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{directory}\n%%EOF\n".encode()
    )
    return bytes(result)


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text) if not c.isspace())


def probe(out):
    raw = image_pdf([image(text, lang) for lang, text in SAMPLES.items()])
    try:
        read_document(raw, "pdf")
    except ValueError as exc:
        assert "扫描件" in str(exc)
        text_layer = "NONE"
    else:
        raise AssertionError("The synthetic PDF unexpectedly contains a text layer")
    enabled = _languages()
    rows = []
    with TemporaryDirectory(prefix="geo-ocr61-") as tmp:
        path = Path(tmp) / "synthetic.pdf"
        path.write_bytes(raw)
        for page, (lang, expected) in enumerate(SAMPLES.items(), 1):
            started = monotonic()
            rendered = subprocess.run(
                [
                    "pdftoppm",
                    "-f",
                    str(page),
                    "-l",
                    str(page),
                    "-singlefile",
                    "-scale-to",
                    "1600",
                    "-png",
                    str(path),
                ],
                capture_output=True,
                timeout=15,
                check=True,
            ).stdout
            assert rendered.startswith(b"\x89PNG") and len(rendered) < 3_000_000
            observed = service.infer(
                "ocr",
                [base64.b64encode(rendered).decode("ascii")],
                space="BUILD-061-synthetic",
                query=lang,
                timeout=25,
            )["output"][0]
            rows.append(
                {
                    "page": page,
                    "render_sha256": sha256(rendered).hexdigest(),
                    "language": lang,
                    "reference": expected,
                    "observed": observed["text"],
                    "review_status": observed["status"],
                    "exact_without_spaces": normalized(observed["text"])
                    == normalized(expected),
                    "milliseconds": round(1000 * (monotonic() - started)),
                }
            )
    assert len({r["render_sha256"] for r in rows}) == len(rows)
    (out / "双页合成扫描.pdf").write_bytes(raw)
    report = {
        "synthetic": True,
        "source_sha256": sha256(raw).hexdigest(),
        "text_layer": text_layer,
        "enabled_ocr_languages": enabled,
        "pages": rows,
    }
    with (out / "扫描识别实测.json").open("x", encoding="utf8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print([(r["page"], r["language"], r["exact_without_spaces"]) for r in rows])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    probe(args.output)


if __name__ == "__main__":
    main()
