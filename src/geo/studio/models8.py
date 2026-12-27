"""Bounded on-device inference. No discovery of credentials, downloads or remote URLs."""

import atexit
import base64
import ctypes
import hashlib
import json
import math
import multiprocessing
import os
import platform
import re
import secrets
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

import httpx

from geo.build_lab.contracts import REVISION
from geo.experiments.provenance import digest

BGE = (
    Path.home()
    / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
    / REVISION
)
LLAMA = Path.home() / "AppData/Local/Programs/Ollama/lib/ollama"
OLLAMA = Path.home() / ".ollama/models"
# Local baseline at the frozen BGE revision; integrity pins, not publisher attestations.
PINS = {
    "model_quantized.onnx": "16de7ea1146ca427e14938ec3e9abfdcaff0e6ac76434cd693ac35d761250bcb",  # pragma: allowlist secret
    "tokenizer.json": "249df0778f236f6ece390de0de746838ef25b9d6954b68c2ee71249e0a9d8fd4",  # pragma: allowlist secret
}
QWEN_PIN = "a3de86cd1c132c822487ededd47a324c50491393e6565cd14bafa40d0b8e686f"  # pragma: allowlist secret
GGUF = OLLAMA / "blobs" / ("sha256-" + QWEN_PIN)
DENSE = ("embedding", "similarity", "reranker", "dedup")
LANGUAGE = ("llm", "classification", "ner", "nli")
TASKS = DENSE + LANGUAGE + ("ocr",)
MIB = 2**20
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run(args, timeout=6, *, deadline=None, cancel=None, **kwargs):
    if deadline is not None:
        _check(deadline, cancel)
        try:
            child = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                creationflags=HIDDEN,
                **kwargs,
            )
        except OSError:
            return ""
        try:
            limit = min(deadline, time.monotonic() + timeout)
            with _watchdog(child, limit, cancel):
                output, errors = child.communicate()
            _check(deadline, cancel)
            return (
                (output or errors).decode("utf-8", errors="replace").strip()
                if child.returncode == 0
                else ""
            )
        finally:
            _stop(child)
    try:
        p = subprocess.run(
            args,
            check=False,
            timeout=timeout,
            capture_output=True,
            creationflags=HIDDEN,
            **kwargs,
        )
        return (
            (p.stdout or p.stderr).decode("utf-8", errors="replace").strip()
            if p.returncode == 0
            else ""
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _powershell():
    return (
        Path(os.environ.get("SystemRoot", r"C:\Windows"))
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )


def _ps(code):
    return [
        str(_powershell()),
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-Command",
        "$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
        + code,
    ]


def _memory():
    if os.name != "nt":
        return {"total_mib": None, "available_mib": None}

    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (key, ctypes.c_uint64)
            for key in (
                "total",
                "available",
                "page",
                "free_page",
                "virtual",
                "free_virtual",
                "extended",
            )
        ]

    m = Memory()
    m.length = ctypes.sizeof(m)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return {"total_mib": None, "available_mib": None}
    return {"total_mib": m.total // MIB, "available_mib": m.available // MIB}


def _gpus(*, deadline=None, cancel=None):
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    data = _run(
        [
            exe,
            "--query-gpu=name,memory.total,memory.free,driver_version",
            "--format=csv,noheader,nounits",
        ],
        deadline=deadline,
        cancel=cancel,
    )
    out = []
    for line in data.splitlines():
        pieces = line.split(", ")
        if len(pieces) == 4 and pieces[1].isdigit() and pieces[2].isdigit():
            out.append(
                {
                    "name": pieces[0],
                    "total_mib": int(pieces[1]),
                    "free_mib": int(pieces[2]),
                    "driver": pieces[3],
                }
            )
    return out


def _languages(*, deadline=None, cancel=None):
    return _run(
        _ps(
            "[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag }"
        ),
        deadline=deadline,
        cancel=cancel,
    ).splitlines()


def _packages():
    out = {}
    for key in (
        "onnxruntime",
        "onnxruntime-gpu",
        "tokenizers",
        "numpy",
        "torch",
        "transformers",
        "llama-cpp-python",
    ):
        try:
            out[key] = metadata.version(key)
        except metadata.PackageNotFoundError:
            out[key] = None
    providers = []
    if out["onnxruntime"] or out["onnxruntime-gpu"]:
        try:
            import onnxruntime

            providers = onnxruntime.get_available_providers()
        except (ImportError, OSError):
            pass
    return {
        "packages": out,
        "onnx_available": providers,
        "onnx_allowed": ["CPUExecutionProvider"],
        "llama_cpp": _run([str(LLAMA / "llama-server.exe"), "--version"]).splitlines()[
            :1
        ],
        "cuda_libraries": [
            p.name for p in LLAMA.glob("cuda_v*") if (p / "ggml-cuda.dll").is_file()
        ],
        "cuda_toolkit": bool(shutil.which("nvcc")),
        "ocr_languages": _languages(),
    }


def _disk():
    disks = {}
    for folder in (Path.home(), Path(__file__).resolve().parent, Path("E:/RAG")):
        if folder.is_dir() and folder.anchor not in disks:
            d = shutil.disk_usage(folder)
            disks[folder.anchor] = {
                "free_gib": round(d.free / 2**30, 1),
                "total_gib": round(d.total / 2**30, 1),
            }
    return disks


def inventory():
    """Static capability inventory never masquerades as a live inference."""
    b = _packages()
    cpu = _run(
        _ps(
            "Get-CimInstance Win32_Processor | Select-Object -First 1 Name, NumberOfCores | ConvertTo-Json -Compress"
        )
    )
    hw = {
        "cpu": json.loads(cpu)
        if cpu.startswith("{")
        else {"Name": platform.processor()},
        "logical_cores": os.cpu_count(),
        "ram": _memory(),
        "gpus": _gpus(),
        "disk": _disk(),
    }
    cached = [
        {"id": p.name.removeprefix("models--").replace("--", "/"), "format": "HF_CACHE"}
        for p in sorted(BGE.parent.parent.parent.glob("models--*"))
        if p.is_dir()
    ]
    cached += [
        {"id": p.stem, "format": "TORCH_CACHE"}
        for p in sorted((Path.home() / ".cache/torch/hub/checkpoints").glob("*.pth"))
    ]
    cached += [
        {"id": f"{p.parent.name}:{p.name}", "format": "OLLAMA_MANIFEST"}
        for p in sorted((OLLAMA / "manifests/registry.ollama.ai/library").glob("*/*"))
        if p.is_file()
    ]
    bge_ready = (
        all((BGE / name).is_file() for name in PINS)
        and "CPUExecutionProvider" in b["onnx_available"]
        and bool(b["packages"]["tokenizers"])
    )
    qwen_ready = GGUF.is_file() and (LLAMA / "llama-server.exe").is_file()
    capabilities = {}
    for task in TASKS:
        if task in DENSE:
            backend, ready = "BGE-M3 INT8 · CPU", bge_ready
        elif task in LANGUAGE:
            backend, ready = "Qwen3 8B Q4_K_M · 本地提示分类/生成", qwen_ready
        else:
            backend, ready = "Windows.Media.Ocr", bool(b["ocr_languages"])
        capabilities[task] = {
            "backend": backend,
            "available": ready,
            "status": "NOT_RUN",
        }
    capabilities["reranker"]["method"] = "BI_ENCODER_COSINE_NOT_CROSS_ENCODER"
    capabilities["nli"]["method"] = "PROMPT_CLASSIFICATION_NOT_DEDICATED_NLI"
    for key in ("reranker", "nli"):
        capabilities[key]["dedicated"] = {
            "installed": (_optional_dir(key) / "pins.json").is_file(),
            "status": "NOT_RUN",
        }
    gpus = hw["gpus"]
    recommendations = [
        {
            "tier": "最小",
            "profile": "CPU · BGE-M3 INT8 批量 2，Windows OCR",
            "available": bool(bge_ready and b["ocr_languages"]),
        },
        {
            "tier": "推荐",
            "profile": "BGE 与 Qwen3 8B Q4 分时运行，单并发，生成上下文 1024，保留至少 900 MiB 显存余量",
            "available": bool(qwen_ready and gpus and gpus[0]["free_mib"] >= 5900),
        },
        {
            "tier": "高性能",
            "profile": "专用交叉编码器或三分类 NLI，建议 16 GiB 显存和 32 GiB 内存；当前未安装或验证",
            "available": False,
        },
    ]
    return {
        "hardware": hw,
        "backends": b,
        "cache": cached,
        "capabilities": capabilities,
        "recommendations": recommendations,
        "external_calls": 0,
        "production": False,
    }


def _check(deadline, cancel):
    if cancel is not None and cancel.is_set():
        raise InterruptedError("本机任务已取消")
    if time.monotonic() >= deadline:
        raise TimeoutError("本机任务超时")


def _verify(path, expected, deadline, cancel):
    _check(deadline, cancel)
    if not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("权重摘要格式不正确")
    h = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            original = os.fstat(stream.fileno())
            if not original.st_size:
                raise ValueError("权重文件不能为空")
            while block := stream.read(4 * MIB):
                _check(deadline, cancel)
                h.update(block)
            final = path.stat()
            if (original.st_ino, original.st_size, original.st_mtime_ns) != (
                final.st_ino,
                final.st_size,
                final.st_mtime_ns,
            ):
                raise ValueError("校验期间模型文件发生变化")
            _check(deadline, cancel)
    except (TimeoutError, InterruptedError):
        raise
    except OSError:
        raise ValueError("本机权重缺失或不可读") from None
    if h.hexdigest() != expected:
        raise ValueError("权重完整性校验失败")
    return h.hexdigest()


def _spawn_worker(target, *args, duplex=False):
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe(duplex=duplex)
    worker = ctx.Process(target=target, args=(child, *args), daemon=True)
    try:
        worker.start()
        return parent, worker
    except BaseException:
        parent.close()
        if worker.pid is not None:
            _reap_worker(worker)
        else:
            worker.close()
        raise
    finally:
        child.close()


def _reap_worker(worker):
    if worker.is_alive():
        worker.terminate()
    worker.join(timeout=3)
    if worker.is_alive():
        worker.kill()
        worker.join(timeout=3)
    worker.close()


def _dense_worker(pipe):
    """A dedicated process makes a blocked native inference cancellable."""
    try:
        from geo.infrastructure.llm.local_models import LocalOnnxEmbedding

        model = LocalOnnxEmbedding(
            BGE / "model_quantized.onnx",
            BGE / "tokenizer.json",
            provider_version=REVISION,
            batch_size=4,
        )
        while (batch := pipe.recv()) is not None:
            pipe.send(model.embed_texts(batch))
        model.close()
    except (EOFError, BrokenPipeError):
        pass
    except Exception:  # noqa: BLE001 - do not expose paths or input in backend errors
        pipe.send(None)
    finally:
        pipe.close()


def _cos(x, y):
    return min(1.0, max(-1.0, math.fsum(a * b for a, b in zip(x, y, strict=True))))


def _dense_output(task, vectors, threshold):
    if task == "embedding":
        return vectors
    if task == "dedup":
        return [
            {"left": i, "right": j, "score": score}
            for i, x in enumerate(vectors)
            for j, y in enumerate(vectors[:i])
            if (score := _cos(x, y)) >= threshold
        ]
    scores = [
        {"index": i, "score": _cos(vectors[0], v)} for i, v in enumerate(vectors[1:])
    ]
    if task == "reranker":
        scores.sort(key=lambda item: (-item["score"], item["index"]))
    return scores


@contextmanager
def _runtime(use_gpu):
    # Windows' bundled llama-server loads CUDA plugins only beside its binary.
    # Put hardlinks in a private temp directory. Never mutate the installation.
    safe = {
        k: os.environ[k]
        for k in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP")
        if k in os.environ
    }
    safe["PATH"] = str(Path(safe.get("SYSTEMROOT", "/")) / "System32")
    if not use_gpu:
        yield LLAMA / "llama-server.exe", safe
        return
    with tempfile.TemporaryDirectory(prefix="geo8-llama-") as temp:
        home = Path(temp)
        for source in [
            *(LLAMA / "cuda_v13").glob("*.dll"),
            *LLAMA.glob("*.dll"),
            LLAMA / "llama-server.exe",
        ]:
            dest = home / source.name
            if not dest.exists():
                os.link(source, dest)
        yield home / "llama-server.exe", safe


def _stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)


@contextmanager
def _watchdog(process, deadline, cancel):
    """Interrupt blocking Windows pipe writes, reads and HTTP waits from another thread."""
    finished = threading.Event()

    def supervise():
        while not finished.is_set():
            left = deadline - time.monotonic()
            if left <= 0 or cancel is not None and cancel.is_set():
                try:
                    process.terminate()
                except (OSError, ValueError):
                    pass
                return
            finished.wait(min(0.025, left))

    thread = threading.Thread(target=supervise, daemon=True, name="geo-local-deadline")
    try:
        thread.start()
        yield
    finally:
        finished.set()
        if thread.ident is not None:
            thread.join(timeout=1)


def _device(*, deadline=None, cancel=None):
    ram = _memory()["available_mib"]
    gpus = _gpus(deadline=deadline, cancel=cancel) if deadline is not None else _gpus()
    if (
        gpus
        and gpus[0]["free_mib"] >= 5900
        and (LLAMA / "cuda_v13/ggml-cuda.dll").is_file()
        and (ram or 0) >= 1152
    ):
        return "CUDA"
    if (ram or 0) >= 6656:
        return "CPU"
    raise ValueError("内存或显存余量不足，暂缓加载本地生成模型")


def _prompt(task, text, query):
    if task == "llm":
        return text
    instructions = {
        "nli": "按给定前提判断假设。仅输出 ENTAILMENT、CONTRADICTION 或 NEUTRAL 之一。",
        "classification": "根据文本选择一个候选类别。只输出类别原文。",
        "ner": "抽取原文中的组织名、地名、人名、品牌、型号。只输出 JSON 字符串数组，禁止代码块和说明，未识别时输出 []。",
    }
    if task == "ner":
        return (
            instructions[task]
            + '每个元素必须是文本中连续出现的原始子串，不要合并或补充地名。例如文本「去了广州和深圳」输出 ["广州","深圳"]。待标注文本：'
            + text
        )
    return (
        instructions[task]
        + "\n"
        + json.dumps(
            {"文本": text, "假设" if task == "nli" else "候选类别": query},
            ensure_ascii=False,
        )
    )


def _parse(task, answer, query, text):
    if not isinstance(answer, str) or len(answer) > 8192:
        raise ValueError("生成模型输出结构无效")
    answer = answer.strip()
    if not answer:
        raise ValueError("模型未返回可见答案")
    if task == "nli" and answer not in {"ENTAILMENT", "CONTRADICTION", "NEUTRAL"}:
        raise ValueError("无法解析三分类结果")
    if task == "classification" and answer not in query.split("|"):
        raise ValueError("模型未返回候选类别")
    if task == "ner":
        try:
            values = json.loads(answer)
        except json.JSONDecodeError:
            raise ValueError("实体输出不符合 JSON 契约") from None
        if (
            not isinstance(values, list)
            or len(values) > 10
            or any(
                not isinstance(v, str) or not v.strip() or v not in text for v in values
            )
        ):
            raise ValueError("实体缺少原文依据")
        return list(dict.fromkeys(values))
    return answer


@dataclass(frozen=True, slots=True)
class LocalChatArtifact:
    path: Path
    sha256: str
    label: str


@contextmanager
def _local_chat_session(deadline, cancel, *, context_size=1024, artifact=None):
    if context_size not in (1024, 4096):
        raise ValueError("Unsupported local context size")
    model = (
        artifact
        if artifact is not None
        else LocalChatArtifact(GGUF, QWEN_PIN, "Qwen3 8B Q4_K_M")
    )
    _verify(model.path, model.sha256, deadline, cancel)
    device = _device(deadline=deadline, cancel=cancel)
    before = _gpus(deadline=deadline, cancel=cancel)
    with _runtime(device == "CUDA") as (binary, env):
        if device == "CUDA":
            devices = _run(
                [str(binary), "--list-devices"],
                env=env,
                timeout=8,
                deadline=deadline,
                cancel=cancel,
            )
            if "CUDA0:" not in devices:
                if (_memory()["available_mib"] or 0) < 6656:
                    raise ValueError("CUDA 后端未就绪，CPU 内存不足")
                device = "CPU"
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1", 0))
            port = reserve.getsockname()[1]
        token = secrets.token_hex(32)
        args = [
            str(binary),
            "--offline",
            "--model",
            str(model.path),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--ctx-size",
            str(context_size),
            "--parallel",
            "1",
            "--threads",
            "4",
            "--threads-batch",
            "4",
            "--gpu-layers",
            "99" if device == "CUDA" else "0",
            "--cache-ram",
            "0",
            "--no-slots",
            "--no-cache-prompt",
            "--no-agent",
            "--no-webui",
            "--no-models-autoload",
            "--reasoning",
            "off",
            "--log-disable",
            "--no-warmup",
            "--fit",
            "off",
            "--batch-size",
            "128",
        ]
        _check(deadline, cancel)
        start = time.monotonic()
        process = subprocess.Popen(
            args,
            env=env | {"LLAMA_API_KEY": token},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=HIDDEN,
        )
        try:
            with (
                _watchdog(process, deadline, cancel),
                httpx.Client(
                    base_url=f"http://127.0.0.1:{port}",
                    trust_env=False,
                    follow_redirects=False,
                    headers={"Authorization": "Bearer " + token},
                ) as client,
            ):
                while True:
                    _check(deadline, cancel)
                    if process.poll() is not None:
                        raise ValueError("本地生成引擎未启动")
                    try:
                        if client.get("/health", timeout=0.4).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.1)
                load_ms = round((time.monotonic() - start) * 1000, 1)
                after = _gpus(deadline=deadline, cancel=cancel)
                yield (
                    client,
                    {
                        "backend": model.label,
                        "device_requested": device,
                        "gpu_free_before_mib": before[0]["free_mib"]
                        if before
                        else None,
                        "gpu_free_loaded_mib": after[0]["free_mib"] if after else None,
                        "load_ms": load_ms,
                        "version": model.sha256,
                        "unloaded": True,
                    },
                )
        except (
            httpx.HTTPError,
            KeyError,
            IndexError,
            TypeError,
            json.JSONDecodeError,
            OSError,
        ):
            _check(deadline, cancel)
            raise ValueError("本地生成进程通信或响应异常") from None
        finally:
            _stop(process)


def _language_batch(items, deadline, cancel, *, isolate_errors=False):
    with _local_chat_session(deadline, cancel) as (client, info):
        records = []
        for task, text, query in items:
            _check(deadline, cancel)
            started = time.monotonic()
            payload = {
                "messages": [{"role": "user", "content": _prompt(task, text, query)}],
                "max_tokens": 96,
                "temperature": 0,
                "seed": 42,
                "stream": False,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            if task == "ner":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "entities",
                        "schema": {
                            "type": "array",
                            "items": {"type": "string"},
                            "maxItems": 10,
                        },
                    },
                }
            r = client.post(
                "/v1/chat/completions",
                json=payload,
                timeout=max(0.1, deadline - time.monotonic()),
            )
            if r.status_code != 200:
                raise ValueError(f"本机生成失败 HTTP {r.status_code}")
            raw = r.json()
            choice = raw["choices"][0]
            error = None
            try:
                if choice["finish_reason"] != "stop":
                    raise ValueError("本地模型未正常完成生成")
                parsed = _parse(task, choice["message"]["content"], query, text)
            except ValueError as e:
                if not isolate_errors:
                    raise
                parsed = None
                error = str(e)
            records.append(
                {
                    "task": task,
                    "value": parsed,
                    "error": error,
                    "usage": raw.get("usage"),
                    "ms": round((time.monotonic() - started) * 1000, 1),
                }
            )
    return records, info


_OCR = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.DataWriter, Windows.Storage.Streams, ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null=[Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
function Wait-WinRTValue($async, $type) {
    $f = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Length -eq 1 -and
        $_.GetGenericArguments().Length -eq 1
    } | Select-Object -First 1
    $task=$f.MakeGenericMethod($type).Invoke($null,@($async))
    $task.GetAwaiter().GetResult()
}
$inputData=[Console]::In.ReadToEnd() | ConvertFrom-Json
$lang=[Windows.Globalization.Language]::new($inputData.language)
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if ($null -eq $engine) {throw 'No OCR engine'}
$stream=[Windows.Storage.Streams.InMemoryRandomAccessStream]::new()
$writer=[Windows.Storage.Streams.DataWriter]::new($stream.GetOutputStreamAt(0))
$writer.WriteBytes([Convert]::FromBase64String($inputData.image))
$null=Wait-WinRTValue $writer.StoreAsync() ([uint32])
$stream.Seek(0)
$decoder=Wait-WinRTValue ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap=Wait-WinRTValue $decoder.GetSoftwareBitmapAsync() ([Windows.Graphics.Imaging.SoftwareBitmap])
$result=Wait-WinRTValue $engine.RecognizeAsync($bitmap) ([Windows.Media.Ocr.OcrResult])
[PSCustomObject]@{text=$result.Text;language=$engine.RecognizerLanguage.LanguageTag} | ConvertTo-Json -Compress
"""


def _png(data):
    try:
        blob = base64.b64decode(data, validate=True)
    except (ValueError, TypeError):
        raise ValueError("OCR 仅接收 PNG Base64 数据") from None
    if len(blob) < 33 or blob[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
        raise ValueError("无效的 PNG")
    w, h = struct.unpack(">II", blob[16:24])
    if not 0 < w <= 4096 or not 0 < h <= 4096 or w * h > 8_000_000:
        raise ValueError("图片过大或尺寸无效")


def _ocr(image, language, deadline, cancel):
    _png(image)
    if language not in _languages(deadline=deadline, cancel=cancel):
        raise ValueError("本机未启用指定 OCR 语言")
    _check(deadline, cancel)
    payload = json.dumps({"language": language, "image": image}).encode()
    p = subprocess.Popen(
        _ps(_OCR),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.PIPE,
        creationflags=HIDDEN,
    )
    try:
        with _watchdog(p, deadline, cancel):
            try:
                data, _ = p.communicate(payload)
            except OSError:
                _check(deadline, cancel)
                raise
        _check(deadline, cancel)
        if p.returncode:
            raise ValueError("本地 OCR 引擎不可用")
        return json.loads(data.decode("utf-8-sig")) | {"status": "PENDING_REVIEW"}
    finally:
        _stop(p)


class LocalService:
    """Serialize large models to bound RAM/VRAM and scope the in-memory LRU to a project."""

    def __init__(self, cache_size=128):
        if type(cache_size) is not int or not 0 <= cache_size <= 512:
            raise ValueError("缓存上限无效")
        self.lock = threading.Lock()
        self.process = self.pipe = None
        self.cache = OrderedDict()
        self.cache_size = cache_size

    @contextmanager
    def _lease(self, deadline, cancel):
        while True:
            _check(deadline, cancel)
            if self.lock.acquire(
                timeout=max(0.0, min(0.025, deadline - time.monotonic()))
            ):
                break
        try:
            _check(deadline, cancel)
            yield
        finally:
            self.lock.release()

    def _release(self):
        if self.process is not None:
            pipe, worker = self.pipe, self.process
            self.pipe = self.process = None
            try:
                _reap_worker(worker)
            finally:
                pipe.close()

    def unload(self):
        with self.lock:
            self._release()
            self.cache.clear()
            return {"loaded": False, "entries": 0}

    def _run_dense(self, texts, deadline, cancel):
        if self.process and not self.process.is_alive():
            self._release()
        if self.process is None:
            if (_memory()["available_mib"] or 0) < 1450:
                raise ValueError("可用内存不足，暂缓加载 BGE")
            for name, expected in PINS.items():
                _verify(BGE / name, expected, deadline, cancel)
            _check(deadline, cancel)
            self.pipe, self.process = _spawn_worker(_dense_worker, duplex=True)
        try:
            _check(deadline, cancel)
            with _watchdog(self.process, deadline, cancel):
                self.pipe.send(texts)
                result = self.pipe.recv()
            _check(deadline, cancel)
            if (
                not isinstance(result, list)
                or len(result) != len(texts)
                or any(
                    not isinstance(v, list)
                    or len(v) != 1024
                    or any(
                        type(x) not in (int, float) or not -1.001 <= x <= 1.001
                        for x in v
                    )
                    or not math.isclose(math.fsum(n * n for n in v), 1.0, abs_tol=1e-4)
                    for v in result
                )
            ):
                raise ValueError("本机 BGE 未能生成有效向量")
            return result
        except (InterruptedError, TimeoutError, ValueError):
            self._release()
            raise
        except (OSError, EOFError):
            self._release()
            _check(deadline, cancel)
            raise ValueError("本地向量进程意外退出") from None

    def _vectors(self, texts, space, deadline, cancel):
        # Bind cache entries to the validated artifacts, including the tokenizer.
        keys = [digest([REVISION, PINS, space, s]) for s in texts]
        batch = {k: t for k, t in zip(keys, texts, strict=True) if k not in self.cache}
        found = {k: self.cache[k] for k in keys if k in self.cache}
        if batch:
            values = self._run_dense(list(batch.values()), deadline, cancel)
            found.update(zip(batch, values, strict=True))
        _check(deadline, cancel)
        staged = self.cache.copy()
        for k in keys:
            staged[k] = found[k]
            staged.move_to_end(k)
            if len(staged) > self.cache_size:
                staged.popitem(last=False)
        return (
            [found[k].copy() for k in keys],
            staged,
            {
                "cache_hits": len(keys) - len(batch),
                "computed": len(batch),
                "cache_entries": len(staged),
                "backend": "BGE-M3 INT8",
                "version": REVISION,
                "device": "CPU",
                "batch_size": 4,
            },
        )

    def infer(
        self,
        task,
        texts,
        *,
        query="",
        timeout=120,
        cancel=None,
        space="",
        threshold=0.92,
        backend="default",
    ):
        if (
            not isinstance(task, str)
            or task not in TASKS
            or not isinstance(space, str)
            or not space.strip()
        ):
            raise ValueError("需要项目标识和受支持的任务")
        if (
            backend not in ("default", "dedicated")
            or backend == "dedicated"
            and task not in ("reranker", "nli")
        ):
            raise ValueError("不支持指定的本机后端")
        limit = 4_000_000 if task == "ocr" else 700 if task in LANGUAGE else 4096
        if (
            not isinstance(texts, list)
            or not 1
            <= len(texts)
            <= (2 if task == "ocr" else 8 if task in LANGUAGE else 32)
            or not all(
                isinstance(t, str) and 0 < len(t) <= limit and t.strip() for t in texts
            )
            or not isinstance(query, str)
            or len(query) > 256
        ):
            raise ValueError("输入批次、长度或查询无效")
        if (
            task in ("reranker", "similarity", "nli", "classification")
            and not query.strip()
        ):
            raise ValueError("需要查询、假设或类别")
        if task == "classification" and (
            not 2 <= len(query.split("|")) <= 12
            or len(set(query.split("|"))) != len(query.split("|"))
            or not all(x.strip() == x and x for x in query.split("|"))
        ):
            raise ValueError("以 | 分隔候选类别")
        if (
            type(timeout) not in (int, float)
            or not 0 < timeout <= 180
            or type(threshold) not in (int, float)
            or not 0 <= threshold <= 1
        ):
            raise ValueError("超时或阈值无效")
        start = time.perf_counter()
        deadline = time.monotonic() + timeout
        with self._lease(deadline, cancel):
            staged = None
            if backend == "dedicated":
                self._release()
                output, info = _optional(task, texts, query, deadline, cancel)
            elif task in DENSE:
                items = [query, *texts] if task in ("similarity", "reranker") else texts
                vectors, staged, info = self._vectors(items, space, deadline, cancel)
                output = _dense_output(task, vectors, threshold)
            elif task in LANGUAGE:
                self._release()
                results, info = _language_batch(
                    [(task, t, query) for t in texts], deadline, cancel
                )
                output = [r["value"] for r in results]
                info["usage"] = [r["usage"] for r in results]
            else:
                output = [
                    _ocr(t, query or "zh-Hans-CN", deadline, cancel) for t in texts
                ]
                info = {
                    "backend": "Windows.Media.Ocr",
                    "device": "SYSTEM",
                    "version": platform.version(),
                }
            _check(deadline, cancel)
            if staged is not None:
                self.cache = staged
            return {
                "task": task,
                "status": "COMPLETED",
                "output": output,
                "info": info,
                "ms": round((time.perf_counter() - start) * 1000, 3),
                "external_calls": 0,
                "production": False,
            }


service = LocalService()
atexit.register(service.unload)


def _optional_dir(task):
    return (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local/share")))
        / "UniversalGEO/Studio/models8"
        / task
    )


def _optional_pins(task, deadline, cancel):
    if task not in ("reranker", "nli"):
        raise ValueError("专用 ONNX 仅用于重排和自然语言推断")
    root = _optional_dir(task)
    try:
        pins = json.loads((root / "pins.json").read_bytes())
    except (OSError, ValueError):
        raise ValueError("专用权重未安装或校验清单不可读") from None
    if not isinstance(pins, dict) or set(pins) != {
        "tokenizer.json",
        "config.json",
        "model.onnx",
    }:
        raise ValueError("专用权重校验清单不完整")
    for name, h in pins.items():
        _verify(root / name, h, deadline, cancel)
    return root, digest(pins)


def _cross_score(root, query, texts):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    cfg = json.loads((root / "config.json").read_bytes())
    limit = cfg["max_position_embeddings"]
    if not 32 <= limit <= 8192:
        raise ValueError("重排上下文长度无效")
    t = Tokenizer.from_file(str(root / "tokenizer.json"))
    t.no_truncation()
    t.no_padding()
    pad = cfg["pad_token_id"]
    t.enable_padding(pad_id=pad, pad_token=t.id_to_token(pad))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(
        str(root / "model.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    fields = {
        "input_ids": "ids",
        "attention_mask": "attention_mask",
        "token_type_ids": "type_ids",
    }
    types = {"tensor(int32)": np.int32, "tensor(int64)": np.int64}
    inputs = {x.name: types[x.type] for x in session.get_inputs()}
    if not {"input_ids", "attention_mask"} <= inputs.keys() <= fields.keys():
        raise ValueError("重排输入不匹配")
    scores = []
    for pos in range(0, len(texts), 4):
        pairs = t.encode_batch([(query, x) for x in texts[pos : pos + 4]])
        if any(len(item.ids) > limit for item in pairs):
            raise ValueError("重排文本超长，请先切片")
        batch = {
            name: np.asarray(
                [getattr(item, fields[name]) for item in pairs], dtype=dtype
            )
            for name, dtype in inputs.items()
        }
        logits = session.run(["logits"], batch)[0]
        if logits.shape != (len(pairs), 1) or not np.isfinite(logits).all():
            raise ValueError("重排输出不匹配")
        scores.extend(float(row[0]) for row in logits)
    return [
        {"index": i, "score": scores[i]}
        for i in sorted(range(len(scores)), key=lambda i: -scores[i])
    ]


def _optional_worker(pipe, task, root, query, texts):
    try:
        if task == "nli":
            from geo.build_verify.nli import OfflineNLI

            predictions = OfflineNLI(root, cache_size=0).infer_many(
                [(t, query) for t in texts]
            )
            result = [
                {"label": p.label.value, "confidence": p.confidence}
                for p in predictions
            ]
        else:
            result = _cross_score(root, query, texts)
        pipe.send(result)
    except Exception:  # noqa: BLE001 - fail closed at process boundary
        pipe.send(None)
    finally:
        pipe.close()


def _optional(task, texts, query, deadline, cancel):
    root, version = _optional_pins(task, deadline, cancel)
    if (_memory()["available_mib"] or 0) < (
        root / "model.onnx"
    ).stat().st_size * 2 / MIB + 1024:
        raise ValueError("加载专用模型所需内存不足")
    _check(deadline, cancel)
    parent, worker = _spawn_worker(_optional_worker, task, root, query, texts)
    try:
        _check(deadline, cancel)
        with _watchdog(worker, deadline, cancel):
            result = parent.recv()
        _check(deadline, cancel)
        if not isinstance(result, list) or len(result) != len(texts):
            raise ValueError("已安装的 ONNX 权重不符合推理契约")
        return result, {
            "backend": "ONNX_DEDICATED",
            "version": version,
            "device": "CPU",
            "unloaded": True,
        }
    except (EOFError, OSError):
        _check(deadline, cancel)
        raise ValueError("专用推理进程意外退出") from None
    finally:
        try:
            _reap_worker(worker)
        finally:
            parent.close()
