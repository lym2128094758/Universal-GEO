import json
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import pytest

from geo.document_processing.ax_audit import AXObservation, audit_ax
from geo.document_processing.ir import parse_document
from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.features.extractors import Context, extract_features
from geo.features.manifest import manifest
from geo.features.pit import dynamic_evidence, fanout_tail, title_rrf

SAMPLES = json.loads(
    (Path(__file__).parents[1] / "fixtures/wp08_samples_mock.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize("sample", SAMPLES, ids=[sample["id"] for sample in SAMPLES])
def test_independently_calculated_samples(sample):
    raw = sample["raw"].encode()
    identifiers = {
        "version_id": UUID(int=int(sample["id"])),
        "tenant_id": UUID(int=100),
        "source_uri": "fixture:local",
    }
    ir = parse_document(raw, sample["format"], **identifiers)
    assert parse_document(raw, sample["format"], **identifiers) == ir
    assert ir.content_sha256 == sha256(raw).hexdigest()
    assert [block.block_type for block in ir.blocks] == sample["blocks"]
    if sample["id"] == "07":
        title, heading, subheading, paragraph = ir.blocks
        assert [
            title.heading_level,
            heading.heading_level,
            subheading.heading_level,
        ] == [1, 2, 3]
        assert paragraph.heading_path == ("根标题", "一级", "二级")
    if sample["id"] in {"03", "08"}:
        rows = [block for block in ir.blocks if block.block_type == "TABLE_ROW"]
        cells = [block for block in ir.blocks if block.block_type == "TABLE_CELL"]
        assert [cell.parent_block_id for cell in cells] == [rows[0].block_id] * 2 + [
            rows[1].block_id
        ] * 2
        assert [cell.attributes["header"] for cell in cells] == [
            True,
            True,
            False,
            False,
        ]
    for block in ir.blocks:
        if block.position_status == "EXACT":
            piece = raw[block.source_byte_start : block.source_byte_end]
            assert piece.decode() == block.original_text
            assert sha256(piece).hexdigest() == block.content_sha256
    body = "\n".join(
        b.normalized_text
        for b in ir.blocks
        if b.block_type in {"PARAGRAPH", "LIST_ITEM", "TABLE_ROW"}
    )
    chunks = tuple(
        c.chunk_text for c in slice_document(body, ChunkPolicy(), markdown=False)
    )
    context = Context(ir, audit_ax(ir), facts_available=False, body_chunks=chunks)
    values = extract_features(context)
    again = extract_features(context)
    assert len(values) == 20
    for key, row in values.items():
        assert {k: v for k, v in row.items() if k != "elapsed_ms"} == {
            k: v for k, v in again[key].items() if k != "elapsed_ms"
        }
    for key, expected in sample["expected"].items():
        if key in {"F_ART_05", "F_ART_06"}:
            expected = expected * 1000 / len(context.text)
        assert values[key]["value"] == expected, (key, values[key])
    for key in sample["expected_missing"]:
        assert values[key]["value"] is None and values[key]["status"] != "AVAILABLE"
    if sample["freeze_index"] is not None:
        from datetime import UTC, datetime

        from geo.document_processing.frozen_blocks import freeze_blocks

        block = ir.blocks[sample["freeze_index"]]
        frozen = freeze_blocks(ir, {block.block_id: "合同条款"}, datetime.now(UTC))
        assert (
            raw[frozen[0].byte_start : frozen[0].byte_end].decode()
            == "合同条款：不接受转让。"
        )


def test_ax_and_evidence_and_query_adapters():
    from datetime import UTC, datetime, timedelta

    doc = parse_document(
        b"<p>x</p>",
        "html",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fixture",
    )
    assert audit_ax(doc)["flag"] is None
    assert audit_ax(doc, AXObservation(200, False, True))["flag"] == 1
    assert audit_ax(doc, AXObservation(403, True, False))["flag"] == 0
    spec = manifest()["features"][-1]
    assert spec["component_directions"] == [1] * 4 + [0] * 8
    now = datetime.now(UTC)
    evidence = dict.fromkeys(spec["components"], 0.0)
    del evidence["neg_fail_rate_30d"]
    evidence["fail_rate_30d"] = 0.3
    signed = dynamic_evidence(evidence, now, now)
    assert signed["neg_fail_rate_30d"] == -0.3
    assert dynamic_evidence(signed, now, now) == signed
    with pytest.raises(ValueError):
        dynamic_evidence(evidence, now + timedelta(seconds=1), now)
    assert fanout_tail(
        [0.3, 0.8, 0.9, 0.4, 0.2, 0.1], model="bge-reranker-v2-m3", is_mock=False
    ) == pytest.approx(0.15)
    with pytest.raises(ValueError):
        fanout_tail([0.3], model="bge-reranker-v2-m3", is_mock=True)
    args = {
        "query_id": "q",
        "query_version": "v",
        "tokenizer_version": "t",
        "embedding_space_id": "s",
        "model_version": "m",
        "k": 60,
    }
    fused = title_rrf("a", ["a", "b"], ["b", "a"], is_mock=False, **args)
    assert fused["score"] == pytest.approx((1 / 61 + 1 / 62) / (2 / 61))
    with pytest.raises(ValueError):
        title_rrf("a", ["a"], ["a"], is_mock=True, **args)


def test_conflicting_evidence_and_plugin_failure_stay_local():
    from geo.features.extractors import PLUGINS

    sentence = "星河学院课程包含120课时。"
    ir = parse_document(
        sentence.encode(),
        "text",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fixture",
    )
    facts = tuple(
        {
            "evidence_text": sentence,
            "entity_key": "星河学院",
            "numeric_payload": {"attribute": "课时", "value": value},
        }
        for value in (120, 140)
    )
    plugins = PLUGINS.copy()
    del plugins["F_ART_04"]
    values = extract_features(Context(ir, audit_ax(ir), facts), plugins)
    assert values["F_ART_04"]["status"] == "ERROR"
    assert values["F_ART_16"]["status"] == "UNCERTAIN"
    assert values["F_ART_16"]["value"] is None
    assert values["F_ART_07"]["status"] == "AVAILABLE"
    assert values["F_ART_07"]["value"] == 0
