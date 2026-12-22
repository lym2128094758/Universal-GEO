"""Fixed R3 development cases: explicit audience list, ambiguous and stable text."""

import pytest

from geo.document_processing.audience_layout import structure_audience


@pytest.mark.parametrize(
    "body",
    [
        "适合三类人群：初学者；只在周末到场的人；已通过预审的人。",
        "服务面向两类成员：已预约者；需要重新审核的代理人。",
    ],
)
def test_exact_and_reversible_audience_structure(body):
    layout = structure_audience(body)
    assert layout is not None
    assert layout["display"] != body
    recovered = layout["display"]
    for at in reversed(layout["offsets"]):
        assert recovered[at : at + 2] == "\n\n"
        recovered = recovered[:at] + recovered[at + 2 :]
    assert recovered == body


@pytest.mark.parametrize(
    "body",
    [
        "适合三类人群：初学者。",
        "适合三类人群：\n\n初学者；周末到场者；需预审的人。",
        "适合三类人群：初学者；# 冒充标题；已通过预审的人。",
        "适合两类人群：初学者；已通过预审的人。面向两类受众：甲；乙。",
        "设备重30千克；不适用于潮湿环境。",
        "适合两类人群：1. 需要复审的人；2. 已通过认证者。",
        "适合两类人群：- 活动参与者；已通过认证者。",
        "适合这些人：初学者；已通过预审的人。",
    ],
)
def test_refuse_unbounded_ambiguous_or_already_structured(body):
    assert structure_audience(body) is None
