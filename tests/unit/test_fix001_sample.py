import json

import pytest

from scripts.fix001_sample import (
    aggregate,
    canonical,
    duplicate,
    evidence,
    opportunity,
    partitions,
    seal,
)

A = "青山地區的東岸主峰海拔三千一百公尺，附近有兩處步道。"
B = "藍海地區的西岸機場只有在風速低於限制時才允許飛機起降。"
Q = ["青山地區的東岸主峰海拔多少？", "藍海地區的西岸機場何時允許起降？"]


def test_whole_title_groups_distributed_source_rows_without_truncation():
    page = "青" * 10001
    source = {
        "data": [
            {"title": "岛", "paragraphs": [{"context": s} for s in blocks]}
            for blocks in [[A, page], [A, B]]
        ]
    }
    assert aggregate(source) == {"岛": A + "\n\n" + page + "\n\n" + B}
    assert canonical("ＡＢ １２。") == canonical("ab12")


def test_opportunity_requires_two_distinct_sentences_not_two_hits_on_one():
    good = {"text": A + B, "questions": Q}
    bad = {"text": A, "questions": Q}
    assert opportunity(good) and not opportunity(bad)
    assert not opportunity({"text": A + "其中" + B, "questions": Q})
    assert not opportunity({"text": A, "questions": [Q[0], "東岸主峰海拔為多少？"]})
    panels = partitions(
        [("one", bad), ("two", bad), ("three", good), ("four", good)], 1, 1
    )
    assert panels == {"natural": [("one", bad)], "opportunity": [("three", good)]}


def test_mapping_binds_full_context_and_qualifiers():
    row = {"context": B, "fact": B, "answers": ["風速"]}
    assert evidence(A + "\n\n" + B, row)["source_range"] == [
        len(A) + 2,
        len(A) + 2 + len(B),
    ]
    assert "只有" in evidence(B, row)["qualifiers"]
    for body in (A, B + "\n\n" + B):
        with pytest.raises(ValueError):
            evidence(body, row)
    with pytest.raises(ValueError):
        evidence(B, row | {"answers": ["首都"]})


def test_cosine_and_lsa_boundaries():
    assert duplicate(0.74, 0) and duplicate(0.32, 0.96)
    assert not duplicate(0.31, 0.999) and not duplicate(0.73, 0.95)


def test_seal_design_isolated_and_fail_closed(tmp_path):
    rows = []
    labels = {}
    sources = {}
    for i in range(3):
        k = str(i)
        title = "题" + k
        rows.append(
            (
                title,
                {
                    "id": k,
                    "questions": [v + k for v in Q],
                    "text": A + B,
                    "sector": "示例",
                    "group": "source",
                    "panel": False,
                    "vector": False,
                },
            )
        )

        def ref(q, k=k):
            return evidence(
                A + B,
                {"context": A + B, "fact": A, "answers": ["主峰"], "query": q + k},
            )

        labels[k] = {"design": [ref(q) for q in Q], "hidden": [ref("留出问题")]}
        sources[title] = [i]
    seal(tmp_path, rows, labels, sources, "F")
    design = (tmp_path / "sealed/design.json").read_text(encoding="utf8")
    assert "留出问题" not in design and "source_range" not in design
    assert len(json.loads(design)) == 3
    rows[0][1]["hidden"] = "bad"
    with pytest.raises(ValueError, match="fields"):
        seal(tmp_path, rows, labels, sources, "F")
    del rows[0][1]["hidden"]
    sources["题2"] = [0]
    with pytest.raises(ValueError, match="duplicate"):
        seal(tmp_path, rows, labels, sources, "F")
    sources["题2"] = [2]
    rows[0][1]["questions"].reverse()
    with pytest.raises(ValueError, match="split"):
        seal(tmp_path, rows, labels, sources, "F")
