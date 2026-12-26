"""Versioned projections on top of WP08. Extracted links are never approvals."""

import codecs
import io
import itertools
import re
import subprocess
from dataclasses import asdict
from datetime import date
from hashlib import sha256
from threading import Event, Thread, Timer
from uuid import NAMESPACE_URL, UUID, uuid5
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile
from zlib import error as DeflateError

from geo.document_processing.ax_audit import audit_ax
from geo.document_processing.ir import PASTE_PARSER_VERSION, parse_document
from geo.features.extractors import Context, extract_features
from geo.features.manifest import manifest

MAX_ARTICLE_IMPORT_BYTES = 12_000_000
MAX_ARTICLE_TEXT = 500_000
IMPORT_TEXT_TOO_LARGE = "正文超过 50 万字，请拆分后导入"
IMPORT_TOO_LARGE = "文件超过 12 MB，请拆分后导入"

TAGS = {
    "副标题": "SUBTITLE",
    "作者": "AUTHOR",
    "来源": "SOURCE",
    "发布时间": "PUBLISHED",
    "免责声明": "DISCLAIMER",
    "图": "CAPTION",
    "[^": "FOOTNOTE",
    "问：": "QUESTION",
    "答：": "ANSWER",
}
QUANTITY = re.compile(
    r"(?<!\d)(-?\d+(?:\.\d+)?)\s*(万元|人次|公里|小时|分钟|年|月|日|元|人|岁|天|次|%|％|GB|MB|kg|毫升|米|个|℃)"
)
RULES = {
    "Condition": r"(?:仅限|适用于|前提|如果|须|限于|除非)[^，。；\n]+",
    "TimeRange": r"(?:19|20)\d\d(?:年(?:\d+月(?:\d+日)?)?|-\d{2}-\d{2})",
    "Citation": r"https?://[^\s)）。，]+|\[\^?\d+\]|来源[：:].+",
    "Entity": r"(?:[\w·]{2,16}(?:公司|大学|学院|方案|中心|计划|产品))|[A-Za-z][\w-]{1,10}",
}


def pdf_text(raw, command=None, *, timeout=20):
    """Stream UTF-8 output with the same limit as the assembled article."""
    command = command or ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"]
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as process:
        input_pipe, output_pipe = process.stdin, process.stdout
        timed_out = Event()
        input_errors = []

        def stop():
            if process.poll() is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass

        def expire():
            if process.poll() is None:
                timed_out.set()
                stop()

        def feed():
            try:
                with input_pipe:
                    input_pipe.write(raw)
            except BrokenPipeError:
                pass
            except OSError as exc:
                input_errors.append(exc)

        reader = codecs.getincrementaldecoder("utf-8")()
        pieces = []
        chars = 0
        feeder = Thread(target=feed, name="geo-pdf-input", daemon=True)
        timer = Timer(timeout, expire)
        timer.daemon = True
        try:
            feeder.start()
            timer.start()
            while True:
                block = output_pipe.read1(65536)
                if timed_out.is_set():
                    raise subprocess.TimeoutExpired(command, timeout)
                text = reader.decode(block, final=not block)
                # Page separators become two newlines during article assembly.
                chars += len(text) + text.count("\f")
                if chars > MAX_ARTICLE_TEXT:
                    raise ValueError(IMPORT_TEXT_TOO_LARGE)
                pieces.append(text)
                if not block:
                    break
            code = process.wait()
            if timed_out.is_set():
                raise subprocess.TimeoutExpired(command, timeout)
            if code:
                raise subprocess.CalledProcessError(code, command)
            feeder.join()
            if input_errors:
                raise input_errors[0]
            return "".join(pieces)
        finally:
            timer.cancel()
            stop()
            process.wait()
            if feeder.ident is not None:
                feeder.join()
            if timer.ident is not None:
                timer.join()


def unpack(raw, fmt):
    if fmt not in (
        "text",
        "markdown",
        "html",
        "table",
        "snapshot",
        "rich",
        "pdf",
        "docx",
    ):
        raise ValueError("不支持此格式，请选择纯文本、Markdown、HTML、DOCX 或 PDF")
    if len(raw) > MAX_ARTICLE_IMPORT_BYTES:
        raise ValueError(IMPORT_TOO_LARGE)
    if fmt == "pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError("文件不是有效的 PDF，请检查格式后重新导入")
        doc = pdf_text(raw)
        return doc.split("\f"), "text", "page"
    if fmt == "docx":
        with ZipFile(io.BytesIO(raw)) as z:
            item = z.getinfo("word/document.xml")
            if item.file_size > 20_000_000:
                raise ValueError("DOCX 正文结构超过 20 MB，请拆分后导入")
            xml = z.read(item)
        if b"<!DOCTYPE" in xml.upper():
            raise ValueError("DOCX 包含不支持的文档类型定义，请重新另存")
        body = ElementTree.fromstring(xml).find("{*}body")
        if body is None:
            raise ValueError("DOCX 缺少正文节点，请重新另存")
        parts = []
        for element in body:

            def content(e):
                return "".join(x.text or "" for x in e.iterfind(".//{*}t"))

            if element.tag.split("}")[-1] == "tbl":
                rows = [
                    [content(cell).replace("|", r"\|") for cell in row.findall("{*}tc")]
                    for row in element.findall("{*}tr")
                ]
                if rows:
                    rows.insert(1, ["---"] * len(rows[0]))
                    parts.append("\n".join("|" + "|".join(row) + "|" for row in rows))
            elif element.tag.split("}")[-1] == "p":
                style = element.find(".//{*}pStyle")
                title = (
                    re.search(
                        r"(?:Heading|标题)([1-6])",
                        next(iter(style.attrib.values()), ""),
                    )
                    if style is not None
                    else None
                )
                parts.append(
                    ("#" * int(title[1]) + " " if title else "") + content(element)
                )
        return parts, "markdown", "body"
    return (
        [raw.decode("utf-8-sig")],
        {"snapshot": "html", "rich": "html", "table": "markdown"}.get(fmt, fmt),
        "source",
    )


def read_document(raw, fmt):
    try:
        pieces, kind, unit = unpack(raw, fmt)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("PDF 提取超时，请拆分后重试") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError("PDF 无法提取正文，请检查文件是否损坏或加密") from exc
    except UnicodeDecodeError as exc:
        raise ValueError("无法按 UTF-8 读取正文，请转换编码后重试") from exc
    except (
        BadZipFile,
        KeyError,
        ElementTree.ParseError,
        DeflateError,
        RuntimeError,
        EOFError,
        LookupError,
    ) as exc:
        raise ValueError("DOCX 容器或正文损坏，请用编辑器重新另存") from exc
    except OSError as exc:
        if fmt == "pdf":
            raise ValueError("本机 PDF 提取工具不可用，请先将内容另存为文本") from exc
        raise ValueError("无法读取本机文件，请确认文件可用") from exc
    spans = []
    offset = 0
    for n, p in enumerate(pieces, 1):
        spans.append([unit, n, offset, offset + len(p)])
        offset += len(p) + 2
    text = "\n\n".join(pieces)
    if not text.strip():
        raise ValueError("没有可提取的正文。扫描件请先进行文字识别")
    if "\x00" in text:
        raise ValueError("正文含空字符，请检查编码并另存为 UTF-8")
    if len(text) > MAX_ARTICLE_TEXT:
        raise ValueError(IMPORT_TEXT_TOO_LARGE)
    return {
        "text": text,
        "format": kind,
        "origin": {
            "sha256": sha256(raw).hexdigest(),
            "positions": spans,
            "format": fmt,
        },
    }


def parse_snapshot(text, fmt="markdown"):
    if not isinstance(text, str) or not text.strip() or len(text) > 500000:
        raise ValueError("invalid article")
    version = uuid5(NAMESPACE_URL, fmt + ":" + text)
    return parse_document(
        text.encode(),
        fmt,
        version_id=version,
        tenant_id=UUID(int=0),
        source_uri="studio://article/" + str(version),
        parser_version=PASTE_PARSER_VERSION,
    )


def analyze(text, query="", fmt="markdown", *, _ir=None):
    ir = parse_snapshot(text, fmt) if _ir is None else _ir
    version = ir.article_version_id
    if _ir is not None and (
        ir.input_format != fmt or ir.content_sha256 != sha256(text.encode()).hexdigest()
    ):
        raise ValueError("article snapshot mismatch")
    ctx = Context(
        ir, audit_ax(ir), facts_available=False, query_terms=tuple(query.split())
    )
    features = extract_features(ctx)
    for spec in manifest()["features"]:
        features[spec["feature_id"]]["name"] = spec["feature_name"]
    graph = {
        key: []
        for key in (
            "Section",
            "Block",
            "Sentence",
            "Entity",
            "Claim",
            "Evidence",
            "Relation",
            "Condition",
            "TimeRange",
            "Citation",
            "TableCell",
        )
    }
    graph["Document"] = {
        "version": str(version),
        "hash": ir.content_sha256,
        "parser": ir.parser_version,
        "warnings": ir.warnings,
    }
    previous = None
    heading = None
    for b in ir.blocks:
        block = asdict(b)
        block["block_id"] = str(b.block_id)
        block["parent_block_id"] = str(b.parent_block_id) if b.parent_block_id else None
        s = b.normalized_text.strip()
        block["role"] = next(
            (v for k, v in TAGS.items() if s.startswith(k)), b.block_type
        )
        graph["Block"].append(block)
        if b.heading_level:
            heading = b.block_index
            previous = None
            graph["Section"].append(
                {"heading": heading, "path": b.heading_path, "level": b.heading_level}
            )
        if b.block_type == "TABLE_CELL":
            graph["TableCell"].append(block)
        if b.source_start is None or b.block_type in ("TABLE", "TABLE_ROW", "CODE"):
            continue
        for part in re.finditer(
            r"[^。！？；\n]+[。！？；]?", text[b.source_start : b.source_end]
        ):
            start = b.source_start + part.start()
            value = part[0]
            sid = len(graph["Sentence"])
            graph["Sentence"].append(
                {
                    "id": sid,
                    "block": b.block_index,
                    "section": heading,
                    "text": value,
                    "start": start,
                    "end": start + len(value),
                }
            )
            refs = {}
            for typ, pattern in RULES.items():
                refs[typ] = []
                for m in re.finditer(pattern, value):
                    node = {
                        "text": m[0],
                        "sentence": sid,
                        "start": start + m.start(),
                        "end": start + m.end(),
                    }
                    graph[typ].append(node)
                    refs[typ].append(m[0])
            for q in QUANTITY.finditer(value):
                ev = {
                    "sentence": sid,
                    "start": start + q.start(),
                    "end": start + q.end(),
                    "quote": q[0],
                    "version": str(version),
                }
                graph["Evidence"].append(ev)
                claim = {
                    "subject": refs["Entity"][0] if len(refs["Entity"]) == 1 else None,
                    "attribute": value[: q.start()].strip()[-12:] or None,
                    "value": q[1],
                    "unit": q[2],
                    "time": refs["TimeRange"],
                    "location": None,
                    "audience": None,
                    "conditions": refs["Condition"],
                    "negated": bool(re.search("不得|不含|禁止|不能|不适用", value)),
                    "exception": re.findall(r"除[^，。]+外", value),
                    "sources": refs["Citation"],
                    "evidence": ev,
                    "authorization": "UNKNOWN",
                    "confidence": None,
                    "status": "UNKNOWN",
                }
                graph["Claim"].append(claim)
                if previous is not None:
                    graph["Relation"].append(
                        {
                            "from_sentence": previous,
                            "to_sentence": sid,
                            "type": "POSSIBLE_CONTEXT",
                            "status": "UNKNOWN",
                        }
                    )
            if refs["Condition"] or refs["Entity"]:
                previous = sid
    intent = next(
        (
            name
            for pat, name in [
                ("多少|费用|价格", "数值"),
                ("条件|限制|适用", "适用边界"),
                ("对比|差异", "比较"),
                ("怎么|如何", "步骤"),
            ]
            if re.search(pat, query)
        ),
        "开放问题" if query else "未配置",
    )
    graph["diagnosis"] = {
        "version": "studio-research-1",
        "intent": intent,
        "unsupported": [c["evidence"] for c in graph["Claim"] if not c["sources"]],
        "recommendations": [
            {"strategy": "STR_CORE_0008", "reason": "数值句缺少就近来源，先核实授权"}
        ]
        if any(not c["sources"] for c in graph["Claim"])
        else [],
    }
    graph["features"] = features
    return graph


def checked_span(source, pair):
    """Offsets are Unicode code points in the unmodified string, end exclusive."""
    if (
        not isinstance(source, str)
        or not isinstance(pair, (list, tuple))
        or len(pair) != 2
        or not all(type(v) is int for v in pair)
        or not 0 <= pair[0] < pair[1] <= len(source)
    ):
        raise ValueError("位置必须为原文内的非空整数区间")
    return pair


def check_frozen(source, ranges):
    if not isinstance(ranges, list):
        raise TypeError("冻结范围必须为列表")
    for pair in ranges:
        checked_span(source, pair)


def anchored_value(value, quote, *, source=None, offset=0):
    """A selected substring may not truncate a signed or grouped numeric token."""
    raw = str(value)
    if value is None or not raw.strip() or raw not in quote:
        return False
    if not re.search(r"\d", raw):
        return True
    numbers = list(
        re.finditer(
            r"[+＋−﹣－-]?(?:\d{1,3}(?:[,，]\d{3})+|\d+)(?:[.．]\d+)?(?:[eE][+-]?\d+)?",
            source if source is not None else quote,
        )
    )
    interior = {pos for n in numbers for pos in range(n.start() + 1, n.end())}
    return any(
        offset + m.start() not in interior and offset + m.end() not in interior
        for m in re.finditer(re.escape(raw), quote)
    )


def project_evidence(rows, cutoff):
    """Project latest decisions by source/id without modifying historical bodies."""
    as_of = date.fromisoformat(cutoff)
    latest = {}
    revoked = set()
    for row in sorted(
        rows, key=lambda x: (date.fromisoformat(x["body"]["recorded"]), x["created"])
    ):
        record = row["body"]
        if date.fromisoformat(record["recorded"]) > as_of:
            continue
        if record.get("revoked"):
            revoked.add(record["source"])
        latest[record["source"], record["id"]] = record
    return [
        {**r, "revoked": True, "authorized": False} if r["source"] in revoked else r
        for r in latest.values()
    ]


def timeline(records, cutoff):
    """Rebuild source versions as known at cutoff. All intervals half open."""
    visible = {}
    revoked = set()
    as_of = date.fromisoformat(cutoff)
    for r in sorted(records, key=lambda r: date.fromisoformat(r["recorded"])):
        if date.fromisoformat(r["recorded"]) <= as_of:
            visible[r["source"], r["id"]] = r
            if r.get("revoked"):
                revoked.add(r["source"])
    groups = {}
    for r in visible.values():
        if (
            r["source"] in revoked
            or r.get("authorized") is not True
            or r.get("reviewed") is not True
        ):
            continue
        r = {
            **r,
            **{
                k: date.fromisoformat(r[k]).isoformat()
                for k in ("start", "end", "recorded")
            },
        }
        if r["start"] >= r["end"]:
            raise ValueError("invalid validity")
        a, b = checked_span(r["source_text"], r["span"])
        if r["source_text"][a:b] != r["quote"] or not anchored_value(
            r["value"], r["quote"], source=r["source_text"], offset=a
        ):
            raise ValueError("bad source anchor")
        groups.setdefault((r["subject"], r["attribute"], r.get("scope")), []).append(r)
    results = []
    for key, rows in groups.items():
        points = sorted({r[k] for r in rows for k in ("start", "end")})
        for a, b in itertools.pairwise(points):
            subset = [r for r in rows if r["start"] <= a and b <= r["end"]]
            if subset:
                results.append(
                    {
                        "key": key,
                        "start": a,
                        "end": b,
                        "state": "CONFLICT"
                        if len({(r["value"], r.get("unit")) for r in subset}) > 1
                        else "REVIEWED_LOCAL",
                        "evidence": [
                            {
                                **{
                                    k: r[k]
                                    for k in (
                                        "source",
                                        "version",
                                        "grade",
                                        "span",
                                        "quote",
                                        "value",
                                    )
                                },
                                **(
                                    (
                                        {"exclusive": True, "redacted": True}
                                        if r.get("redacted") is True
                                        else {"exclusive": True}
                                    )
                                    if r["attribute"] == "tier_AB_unique_fact"
                                    and r.get("exclusive") is True
                                    and r["source_text"] == r["quote"] == r["value"]
                                    else {}
                                ),
                            }
                            for r in subset
                        ],
                    }
                )
    return results
