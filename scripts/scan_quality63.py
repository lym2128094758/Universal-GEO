"""Measure local OCR on controlled changes in font size and contrast."""

import argparse
import base64
import json
import subprocess
from collections import defaultdict
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from statistics import mean

from geo.studio.models8 import _ps, service
from geo.studio.scan62 import render_page
from scripts.probe_scan61 import DRAW, H, W, image_pdf, normalized


@dataclass(frozen=True)
class Sample:
    id: str
    lang: str
    text: str
    critical: tuple[str, ...]


SAMPLES = (
    Sample(
        "en-hours",
        "en-US",
        "Desk access ends at 18:30 on 15 June.",
        ("18:30", "15 June"),
    ),
    Sample(
        "en-rule", "en-US", "Only card holders may borrow 2 items.", ("Only", "2 items")
    ),
    Sample(
        "zh-hours",
        "zh-Hans-CN",
        "预约仅限6月15日，晚间18时30分截止。",
        ("仅限", "6月15日", "18时30分"),
    ),
    Sample(
        "zh-rule",
        "zh-Hans-CN",
        "每次最多借阅2本，须出示借阅证。",
        ("最多", "2本", "须"),
    ),
)
CONDITIONS = (("clear", 40, 0), ("smaller", 24, 0), ("small_faint", 14, 170))
DRAW_VARIANT = DRAW.replace(",48)", ",$raw.size)").replace(
    "$graphics.DrawString($raw.text,$font,[Drawing.Brushes]::Black,70,100)",
    "$brush=[Drawing.SolidBrush]::new([Drawing.Color]::FromArgb($raw.gray,$raw.gray,$raw.gray))\n"
    "$graphics.DrawString($raw.text,$font,$brush,70,100)",
)


def sample_image(sample, size, gray):
    payload = {
        "w": W,
        "h": H,
        "text": sample.text,
        "font": "Microsoft YaHei" if sample.lang == "zh-Hans-CN" else "Arial",
        "size": size,
        "gray": gray,
    }
    result = subprocess.run(
        _ps(DRAW_VARIANT),
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=15,
        check=True,
    )
    return base64.b64decode(result.stdout.strip())


def distance(left, right):
    row = list(range(len(right) + 1))
    for i, ch in enumerate(left, 1):
        next_row = [i]
        for j, other in enumerate(right, 1):
            next_row.append(
                min(row[j] + 1, next_row[-1] + 1, row[j - 1] + (ch != other))
            )
        row = next_row
    return row[-1]


def run(out):
    scenarios = [
        (s, cond, size, gray) for s in SAMPLES for cond, size, gray in CONDITIONS
    ]
    raw = image_pdf([sample_image(s, size, gray) for s, _, size, gray in scenarios])
    (out / "合成OCR质量对照.pdf").write_bytes(raw)
    rows = []
    for page, (sample, condition, size, gray) in enumerate(scenarios, 1):
        rendered = render_page(raw, page)
        observed = service.infer(
            "ocr",
            [base64.b64encode(rendered).decode("ascii")],
            space="BUILD-063-synthetic",
            query=sample.lang,
            timeout=25,
        )["output"][0]
        expected, actual = map(normalized, (sample.text, observed["text"]))
        errors = distance(expected, actual)
        missing = [item for item in sample.critical if normalized(item) not in actual]
        row = {
            **asdict(sample),
            "page": page,
            "condition": condition,
            "font_size": size,
            "gray_rgb": gray,
            "observed": observed["text"],
            "normalized_reference_length": len(expected),
            "edit_distance": errors,
            "missing_critical_tokens": missing,
            "status": observed["status"],
            "image_sha256": sha256(rendered).hexdigest(),
        }
        rows.append(row)
        print(sample.id, condition, errors, len(missing), flush=True)
    groups = defaultdict(list)
    for row in rows:
        groups[row["condition"]].append(row)
    summary = {
        cond: {
            "pages": len(points),
            "exact": sum(r["edit_distance"] == 0 for r in points),
            "pages_with_missing_critical_tokens": sum(
                bool(r["missing_critical_tokens"]) for r in points
            ),
            "macro_character_error_rate": mean(
                r["edit_distance"] / r["normalized_reference_length"] for r in points
            ),
        }
        for cond, points in groups.items()
    }
    with (out / "扫描质量结果.json").open("x", encoding="utf8") as f:
        json.dump(
            {
                "source_sha256": sha256(raw).hexdigest(),
                "summary": summary,
                "pages": rows,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    run(args.output)


if __name__ == "__main__":
    main()
