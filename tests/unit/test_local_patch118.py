"""Test the recipe and provenance without launching a provider."""

import pytest

from geo.build_strategy import fingerprint
from scripts.run_local_patch118 import assessed, parse_choice, patch


def test_model_choice_is_bounded_and_byte_replayed():
    source = "青湾市设有管理部门。青湾市文献中心负责地方史资料保存及查询。"
    offset = source.index("青湾市文献")
    choices = [
        {"id": "P1", "boundary": offset, "right_source_sentence": source[offset:]}
    ]
    selected = parse_choice('{"option":"P1"}', choices)
    text, patches = patch("QWEN_BOUNDARY", source, selected)
    assert text.replace("\n\n", "") == source
    result = assessed(
        {
            "source": source,
            "source_sha256": fingerprint(source),
            "query": "青湾市文献中心负责什么？",
        },
        text,
        patches,
    )
    assert result["verdict"] == "PASS"
    assert parse_choice('{"option":"NO_OP"}', choices) is None


@pytest.mark.parametrize(
    "raw", ['{"option":"P1","option":"P2"}', '{"option":"P100"}', '["P1"]']
)
def test_invalid_output_never_edits(raw):
    with pytest.raises((ValueError, StopIteration)):
        parse_choice(raw, [{"id": "P1"}])
