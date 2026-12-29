import pytest

from geo.studio.bt3_transform import GRADES, proof
from geo.studio.engine_v3_guard import spans


def test_all_transforms_require_exact_target_and_qualifiers():
    s = "桃园是一座公园。北馆是一座图书馆。"
    a, b = spans(s)
    left, right = s[: a[1]], s[b[0] :]
    q = ["文中如何介绍「桃园」？", "文中如何介绍「北馆」？"]
    qa = "".join(
        "\n\n问：" + k + "\n答：" + v + "\n\n"
        for k, v in zip(q, [left, right], strict=True)
    )
    table = "青云电机在轻载下功率为20千瓦。白云电机在满载下功率为30千瓦。"
    rows = [
        (
            "EXTRACT",
            s,
            "\n\n问：两处是什么？\n答：" + s + "\n\n",
            [a, b],
            ["两处是什么？"],
        ),
        ("INDEX", s, qa, [a, b], q),
        ("BIND", s, qa, [a, b], q),
        ("COMPOSE", s, qa, [a, b], q),
        ("COPY", s, left + "\n\n" + s, [a], []),
        ("LIST", s, "- " + left + "\n\n" + s, [a], []),
        ("LABEL", s, "要点：\n\n" + s, [a], []),
        ("MOVE", s, right + "\n\n" + left, [b], []),
        ("SPLIT", s, left + "\n\n" + right, [a, b], []),
        ("MERGE", left + "\n\n" + right, s, spans(left + "\n\n" + right), []),
        (
            "REORDER",
            left + "\n\n" + right,
            right + "\n\n" + left,
            spans(left + "\n\n" + right),
            [],
        ),
        ("COMPRESS", "人数不少于三人。", "人数至少三人。", [(0, 8)], []),
        (
            "TABLE",
            table,
            "|主体|工况|指标|数值|单位|\n|---|---|---|---|---|\n|青云电机|轻载下|功率|20|千瓦|\n|白云电机|满载下|功率|30|千瓦|",
            spans(table),
            [],
        ),
    ]
    assert {x[0] for x in rows} == set(GRADES) - {"PARAPHRASE"}
    for op, source, text, rs, questions in rows:
        assert proof(source, text, op, rs, questions)["state"] == "EXACT_REPLAY"
        with pytest.raises(ValueError):
            proof(source, text + "新义。", op, rs, questions)
    assert proof(s, s + "新义。", "PARAPHRASE", [a])["state"] == "REVIEW_REQUIRED"
    with pytest.raises(ValueError):
        proof(s, qa.replace("桃园是一座", "桃园不是一座"), "INDEX", [a, b], q)
