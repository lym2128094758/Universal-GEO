import json
import os
from pathlib import Path
from uuid import UUID

import pytest

from geo.experiments.paper_adapters import (
    Source,
    fixed_sources,
    paired_visibility,
    stages_before_after,
)
from geo.infrastructure.llm.adapter import LLMRequest, Message, Model
from geo.infrastructure.llm.mock import MockLLMProviderAdapter


def sample():
    original = tuple(
        Source(UUID(int=i), UUID(int=i + 10), body)
        for i, body in enumerate(
            (
                "夜校签到名单均在入口确认",
                "冷却管道保养",
                "电视屏幕出厂说明",
                "工单退回审核",
                "育苗温度比较",
            ),
            1,
        )
    )
    replacement = Source(
        original[0].family_id,
        UUID(int=50),
        "夜校签到、补课与导师交接，签到名单在入口确认",
    )
    return original, replacement


def mock_gateway(query, candidates, repeat):
    adapter = MockLLMProviderAdapter(
        Model(
            provider="mock", name="synthetic-fixed", config_version="1", is_mock=True
        ),
        ["合成回答保留第一项【来源1】。第二条观察见【来源2】。不合法编号[0][99]。"],
    )
    result = adapter.generate(
        LLMRequest(
            project_id=UUID(int=7),
            trace_id=UUID(int=repeat + 1),
            task_type="generation",
            messages=(
                Message(
                    role="user",
                    content=json.dumps(
                        {"query": query, "sources": [row.text for row in candidates]},
                        ensure_ascii=False,
                    ),
                ),
            ),
            max_tokens=256,
            prompt_template_version="synthetic-e2-e3-1",
        ),
        None,
        1.0,
    )
    assert result.is_mock
    return result.text


def test_e2_e3_adapters_version_pairs_and_stage_differences():
    original, new = sample()
    e2 = fixed_sources("夜校签到", original, new, mock_gateway, seed=11)
    assert len(e2) == 10
    assert {r["target_position"] for r in e2} == {1, 2, 3, 4, 5}
    assert paired_visibility(e2)["mean_delta"] == 0
    assert e2[0]["metrics"]["invalid_source_indices"] == [0, 99]
    assert fixed_sources(
        "夜校签到", original, new, mock_gateway, seed=11, order="random"
    ) == fixed_sources(
        "夜校签到",
        original,
        new,
        mock_gateway,
        seed=11,
        order="random",
    )
    with pytest.raises(ValueError):
        fixed_sources("x", original, new, mock_gateway, expected_count=3, seed=11)
    e3 = stages_before_after(
        "夜校签到 补课",
        original,
        new,
        mock_gateway,
        top_k=2,
        mock_reranker=lambda _, ranked: ranked[::-1],
    )
    assert e3["original"]["vectors"] == "NOT_RUN"
    assert e3["optimized"]["reranking"] == "MOCK"
    assert e3["stage_comparison"][1]["version_id"] == str(new.version_id)
    assert e3["stage_comparison"][1]["entered_context"]
    if directory := os.getenv("GEO_INFRA_R1_OUTPUT"):
        for name, data in (
            ("05_E2固定候选实验", {"records": e2, "summary": paired_visibility(e2)}),
            ("06_E3阶段检索实验", e3),
        ):
            out = Path(directory) / name
            out.mkdir(exist_ok=True, parents=True)
            (out / "实测_Mock.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
