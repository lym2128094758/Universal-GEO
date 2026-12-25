"""Assemble the offline paired-study kit without touching the checkout or original outputs."""

import argparse
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def restore(raw, expected):
    lf = raw.replace(b"\r\n", b"\n")
    for data in (raw, lf, lf.replace(b"\n", b"\r\n")):
        if digest(data) == expected:
            return data
    raise ValueError("runtime source unavailable at locked commit")


def bundle(final, target):
    frozen = (final / "reproduction/lock.json").read_bytes()
    if (
        digest(frozen)
        != "53766b0038fb700296f33d5b31a10fa8a3f3d3935cf436ba33afb590ab404485"  # pragma: allowlist secret - public file SHA256
    ):
        raise ValueError("unexpected study manifest")
    lock = json.loads(frozen)
    code = lock["code"]
    revision = code["base_commit"]
    if lock["source"] != "SYNTHETIC_LOCAL":
        raise ValueError("only the frozen BUILD-012 synthetic study is supported")
    raw = subprocess.check_output(
        [
            "git",
            "archive",
            "--format=zip",
            revision,
            "src/geo",
            "scripts/reproduce12.py",
            "configs/strategies",
            "configs/feature_manifest_v1.json",
            "configs/operations/operations_v1.json",
            "configs/geo_dsl_v1.schema.json",
            "configs/geo_dsl_v1_1.schema.json",
        ],
        cwd=PROJECT,
    )
    contents = {}
    changed = 0
    with ZipFile(io.BytesIO(raw)) as z:
        for key, expected in code["source_sha256"].items():
            source = z.read(key)
            contents["runtime/" + key] = restore(source, expected)
            changed += int(digest(source) != expected)
        for name in z.namelist():
            if (
                name in ("src/geo/__init__.py", "src/geo/build_strategy/routes.json")
                or name.startswith("configs/")
                and name.endswith(".json")
            ):
                contents.setdefault("runtime/" + name, z.read(name))
    for name in [
        "合成检索实验.pdf",
        "配对对照图.pdf",
        "配对对照图.png",
        "实验结果与证据.xlsx",
    ]:
        contents[name] = (final / name).read_bytes()
    for name in [*lock["inputs"], *lock["outputs"], "lock.json"]:
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("unexpected study path")
        data = (final / "reproduction" / name).read_bytes()
        if name == "lock.json":
            data = frozen
        elif digest(data) != (lock["inputs"] | lock["outputs"])[name]:
            raise ValueError("file differs from original: " + name)
        contents["reproduction/" + name] = data
    contents["rerun.py"] = Path(__file__).with_name("rerun19.py").read_bytes()
    contents["README.md"] = (
        "# 本地合成检索实验复现\n\n"
        "解压到新目录，在该目录运行下列命令。核对外层 ZIP 摘要后再执行。\n\n"
        "1. 统计复算只需要 Python 3.12 标准库。运行 `python -I -S reproduction/verify.py`，预期 MATCH。\n"
        "2. 重跑检索使用已有 CPython 3.12.14 项目虚拟环境。运行 `python -I -B rerun.py`，预期 FULL_RERUN_MATCH。"
        "脚本校验包内文件、56 份原始运行源码摘要、环境和结果。依赖见 reproduction/environment.json、uv.lock 和 pyproject.toml。"
        "不随包分发解释器或三方依赖，请将虚拟环境和临时文件放在本目录以外。\n\n"
        "输入为 4 个合成文章族，8 组配对，16 条观测。质控为 REVIEW。图表与工作簿供阅读，"
        "统计复算仅覆盖冻结的实验表格、文本和 SVG。没有真实平台、付费调用或收益结论。\n"
    ).encode()
    contents["files.json"] = json.dumps(
        {k: digest(v) for k, v in contents.items()}, indent=2, ensure_ascii=False
    ).encode()
    with TemporaryDirectory() as d:
        temp = Path(d) / "study.zip"
        with ZipFile(temp, "x", ZIP_DEFLATED) as z:
            for name, data in sorted(contents.items()):
                z.writestr(name, data)
        dest = Path(d) / "new"
        with ZipFile(temp) as z:
            if z.testzip() is not None:
                raise ValueError("invalid ZIP")
            z.extractall(dest)
        for args in (["-I", "-S", "reproduction/verify.py"], ["-I", "-B", "rerun.py"]):
            subprocess.run([sys.executable, *args], cwd=dest, check=True)
        with target.open("xb") as stream:
            stream.write(temp.read_bytes())
    print(
        json.dumps(
            {
                "files": len(contents),
                "locked": len(code["source_sha256"]),
                "converted": changed,
                "crc": "OK",
                "sha256": digest(target.read_bytes()),
            }
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("final", type=Path)
    p.add_argument("target", type=Path)
    args = p.parse_args()
    bundle(args.final, args.target)
