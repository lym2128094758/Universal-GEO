"""Bounded local smoke test with synthetic prompts. Never sends data to a remote service."""

import argparse
import json
import math
import time
from pathlib import Path

from geo.studio import models8 as m

DRAW = r"""
Add-Type -AssemblyName System.Drawing
$bmp=[Drawing.Bitmap]::new(660,120)
$graphics=[Drawing.Graphics]::FromImage($bmp)
$graphics.Clear([Drawing.Color]::White)
$font=[Drawing.Font]::new('Arial',44)
$graphics.DrawString('GEO 2026',$font,[Drawing.Brushes]::Black,15,16)
$stream=[IO.MemoryStream]::new()
$bmp.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
[Convert]::ToBase64String($stream.ToArray())
"""

LANG = [
    ("llm", "请只回答两个汉字。中国的首都是哪里？", ""),
    ("classification", "这门写作课程每周三上课。", "教育|软件"),
    ("ner", "明天我会在北京参观故宫。", ""),
    ("nli", "本书售价为五十元。", "本书售价为六十元。"),
]
DOCS = ["自习室周二开放。", "河谷课程每期学费为 80 元。", "自习室周二开放。"]


def probe(out, parts):
    report = m.inventory()
    report.update(
        source="SYNTHETIC_LOCAL_SMOKE",
        started_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        evidence={},
        scope="SMOKE_NOT_ACCURACY",
        dedicated_nli="NOT_RUN",
        cross_encoder="NOT_RUN",
    )
    evidence = report["evidence"]

    def save():
        report["final_ram"] = m._memory()
        report["final_gpus"] = m._gpus()
        tmp = out.with_suffix(".partial.json")
        tmp.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        tmp.replace(out)

    def note(task, status, **kwargs):
        report["capabilities"][task]["status"] = status
        evidence[task] = {"status": status, **kwargs}
        print(task, status, flush=True)

    save()
    if "dense" in parts:
        try:
            for task in m.DENSE:
                query = "课程学费多少？" if task in ("similarity", "reranker") else ""
                result = m.service.infer(
                    task, DOCS, query=query, space="synthetic", timeout=70
                )
                output = result["output"]
                if task == "embedding":
                    output = {
                        "dimension": len(output[0]),
                        "norms": [
                            math.sqrt(math.fsum(x * x for x in v)) for v in output
                        ],
                    }
                note(
                    task,
                    "COMPLETED",
                    input=DOCS,
                    query=query,
                    output=output,
                    ms=result["ms"],
                    info=result["info"],
                )
        except (ValueError, OSError, RuntimeError, ImportError) as e:
            note(
                task,
                "FAILED",
                reason=type(e).__name__,
                detail=str(e) if isinstance(e, ValueError) else None,
            )
        finally:
            report["dense_unload"] = m.service.unload()
            save()
    if "ocr" in parts:
        try:
            image = m._run(m._ps(DRAW))
            result = m.service.infer(
                "ocr", [image], query="en-US", space="synthetic", timeout=20
            )
            note(
                "ocr",
                "COMPLETED",
                expected="GEO 2026",
                output=result["output"],
                ms=result["ms"],
                info=result["info"],
            )
        except (ValueError, OSError, RuntimeError) as e:
            note(
                "ocr",
                "FAILED",
                reason=type(e).__name__,
                detail=str(e) if isinstance(e, ValueError) else None,
            )
        save()
    if "language" in parts:
        start = time.monotonic()
        try:
            records, profile = m._language_batch(
                LANG, start + 170, None, isolate_errors=True
            )
            report["generation_profile"] = profile | {
                "total_ms": round((time.monotonic() - start) * 1000, 1)
            }
            for (task, text, query), r in zip(LANG, records, strict=True):
                note(
                    task,
                    "FAILED" if r["error"] else "COMPLETED",
                    error=r["error"],
                    input=text,
                    query=query,
                    output=r["value"],
                    ms=r["ms"],
                    usage=r["usage"],
                )
        except (ValueError, OSError, RuntimeError) as e:
            report["generation_failure"] = {
                "reason": type(e).__name__,
                "detail": str(e) if isinstance(e, ValueError) else None,
            }
            print("language unavailable", report["generation_failure"], flush=True)
        save()
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--run", nargs="+", choices=("dense", "ocr", "language"), default=[])
    args = p.parse_args()
    if (
        args.output.exists()
        or args.output.suffix != ".json"
        or args.output.with_suffix(".partial.json").exists()
    ):
        p.error("请选择新的 JSON 输出文件")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = probe(args.output, set(args.run))
    expected = set()
    for part in args.run:
        expected.update(
            {"dense": m.DENSE, "ocr": ["ocr"], "language": m.LANGUAGE}[part]
        )
    return int(
        any(report["capabilities"][k]["status"] != "COMPLETED" for k in expected)
    )


if __name__ == "__main__":
    raise SystemExit(main())
