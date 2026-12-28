from xml.etree import ElementTree

import pytest

from scripts.v4_paper import PANELS, chart, paired


def test_identical_pairs_are_not_evidence_of_improvement():
    x = paired("A", "title", "family", "correct", [(0, 0), (1, 1)])
    assert (
        x["sign_flip"] == 1
        and x["lo"] == x["hi"] == x["difference"] == 0
        and x["ties"] == 2
    )


def test_unit_is_a_template_not_twenty_variants():
    z = paired("B", "demo", "template", "safe_auto", [(1, 0)] * 9)
    assert z["n"] == 9 and z["sign_flip"] == 2 / 512
    with pytest.raises(AssertionError):
        paired("B", "demo", "template", "safe_auto", [(float("nan"), 1)])


@pytest.mark.parametrize("panel", PANELS)
def test_plot_has_a_title_and_all_estimates(panel):
    rows = [
        {"contrast": k, "endpoint": m, "difference": 0, "lo": 0, "hi": 0}
        for k, m, _ in panel[3]
    ]
    svg = ElementTree.fromstring(chart(rows, panel))
    assert svg.find("{*}title").text == panel[1]
    assert len(svg.findall(".//{*}circle")) == len(panel[3])
