"""Independent WP12 local source-size and fact-guard acceptance artifacts."""

import argparse
import csv
import json
import tracemalloc
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from geo.application.content_errors import ContentError
from geo.document_processing.ir import parse_document
from geo.generation.diff import markdown_diff
from geo.generation.fact_guard import verify_change
from geo.generation.generation_models import EditProposal
from geo.generation.patch_engine import PatchBook, check_budget, reproduce, sha

SIZES = (500, 2000, 5000, 10000, 30000, 100000)
PAIRS = (
    ("甲班学费3000元，乙班学费5000元。", "甲班学费5000元，乙班学费3000元。"),
    ("每月3000元。", "每年3000元。"),
    ("甲班不含住宿，乙班含住宿。", "甲班含住宿，乙班不含住宿。"),
    ("续航12小时。", "续航优秀。"),
    ("温度-10℃。", "温度10℃。"),
    ("由甲公司生产。", "由乙公司生产。"),
)


def fixture(length: int) -> str:
    pieces = [
        (
            "# 虚构说明\r\n\r\n资料层说明。🧪\r\n\r\n"
            "合同冻结段落，原样保留。\r\n\r\n此处是工程简介。\r\n\r\n"
            "|序号|状态|\r\n|---|---|\r\n|甲|待复核|\r\n\r\n"
            "~~~text\r\n原始配置禁止更改\r\n~~~\r\n\r\n"
        )
    ]
    sections = (
        "用户登记📎",
        "机械自检",
        "温度记录",
        "样本编号",
        "实物图例",
        "授权资料",
        "维护值班",
        "旅行路线",
        "前端配置",
        "术语复核",
        "故障分级",
        "变更说明",
    )
    verbs = ("归档", "复核", "上传", "说明", "读取", "转交", "登记")
    total = len(pieces[0])
    n = 0
    while total < length + 100:
        topic, action = (
            sections[n % len(sections)],
            verbs[(n * 7 + n // len(sections)) % len(verbs)],
        )
        n += 1
        segment = (
            f"## 第{n}段 {topic}\n\n虚构记录{n}在第{n % 19 + 1}站{action}。"
            f"设备系列 E-{n:04}，量程{n % 117}V。留档审批请参照 [原始证据][ref]。\n\n"
            "> 复核人员仅在对应编号内处理。\n\n"
        )
        if n % 17 == 0:
            segment += "此处是工程简介。\n\n"
        pieces.append(segment)
        total += len(segment)
    return "".join(pieces)[:length]


def bench(length: int) -> dict:
    source = fixture(length)
    raw = source.encode()
    version, tenant, run = uuid4(), uuid4(), uuid4()
    tracemalloc.start()
    start = perf_counter()
    ir = parse_document(
        raw,
        "markdown",
        version_id=version,
        tenant_id=tenant,
        source_uri="mock:performance",
    )
    parsed = perf_counter()
    rows = [
        {
            "block_id": str(block.block_id),
            "block_type": block.block_type,
            "byte_start": block.source_byte_start,
            "byte_end": block.source_byte_end,
            "sha256": block.content_sha256,
            "insertion_after": False,
            "access": "FROZEN"
            if block.block_type in {"TABLE", "CODE", "QUOTE"}
            or "合同冻结" in block.normalized_text
            else "EDITABLE",
        }
        for block in ir.blocks
    ]
    keys = [
        row["block_id"]
        for row in rows
        if row["block_type"] == "PARAGRAPH" and row["access"] == "EDITABLE"
    ][:2]
    slots = [
        {
            "strategy_id": "STR_CORE_0002",
            "operation_id": "OP_02B",
            "operation_version": "1.0.0",
            "step_order": order,
            "target_block_ids": [key],
            "kind": "replace",
            "budget": {"max_changed_chars": 16, "max_added_chars": 16},
        }
        for order, key in enumerate(keys, 1)
    ]
    archive = {
        "source_codepoints": len(source),
        "source_content_sha256": ir.content_sha256,
        "plan": {"plan_id": str(uuid4())},
        "budget": {"edit": 2000, "added": 32},
        "blocks": rows,
        "slots": slots,
    }
    edit_started = perf_counter()
    book = PatchBook(raw, ir, archive, run)
    for key, slot in zip(keys, slots, strict=True):
        original = book.current(key)
        replacement = "**要点：** " + original.decode()
        verify_change(original.decode(), replacement, key, {}, [])
        book.stage(
            EditProposal(block_id=key, action="replace", new_text=replacement),
            slot,
            "fixture-program",
            "1.0.0",
            [],
            sha(original),
        )
    output = book.finish()
    finish = perf_counter()
    edits = [asdict(patch) for patch in book.patches]
    markdown_diff(edits)
    diff = perf_counter()
    budget = check_budget(archive, book.patches)
    budget_end = perf_counter()
    rollback = sha(book.raw) == sha256(raw).hexdigest() and book.raw == raw
    rebuilt = reproduce(PatchBook(raw, ir, archive, run), edits) == output
    _, mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert (
        len(source) == length
        and len(edits) == 2
        and rebuilt
        and rollback
        and output != raw
    )
    return {
        "input_chars": len(source),
        "input_utf8_bytes": len(raw),
        "blocks": len(rows),
        "frozen_ranges": len(book.freezes),
        "patches": len(edits),
        "parse_ms": round((parsed - start) * 1000, 3),
        "patch_ms": round((finish - edit_started) * 1000, 3),
        "diff_ms": round((diff - finish) * 1000, 3),
        "budget_ms": round((budget_end - diff) * 1000, 3),
        "peak_python_bytes": mem,
        "original_integrity_and_rollback": rollback,
        "rebuild_equal": rebuilt,
        "edited_codepoints": budget["changed_codepoints"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    perf = args.output / "08_长文章性能测试"
    facts = args.output / "09_事实错误反例验证"
    perf.mkdir(parents=True, exist_ok=True)
    facts.mkdir(parents=True, exist_ok=True)
    rows = [bench(length) for length in SIZES]
    (perf / "WP12_长文章实测_Mock.json").write_text(
        json.dumps(rows, indent=2), encoding="utf-8"
    )
    with (perf / "WP12_长文章实测_Mock.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    checks = []
    for left, right in PAIRS:
        try:
            verify_change(left, right, str(uuid4()), {}, [])
        except ContentError as exc:
            checks.append(
                {"before": left, "after": right, "blocked": True, "code": exc.code}
            )
        else:
            raise AssertionError(f"Unsafe edit was accepted: {right}")
    (facts / "WP12_事实错误反例_Mock.json").write_text(
        json.dumps(checks, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
