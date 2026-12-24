"""Write an editable review workbook from the frozen, machine-checked draft."""

import argparse
import json
from pathlib import Path

import xlsxwriter
from openpyxl import load_workbook


def write(out):
    annotations = json.loads(
        (out / "06_必要证据与金标审查/annotations.json").read_bytes()
    )
    cases = {
        p.parent.name: json.loads(p.read_bytes())
        for p in (out / "04_Pilot003新增语料").glob("*/case.json")
    }
    path = out / "annotation_review.xlsx"
    with xlsxwriter.Workbook(
        path, {"strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        header = book.add_format(
            {
                "bg_color": "#17354F",
                "font_color": "#FFFFFF",
                "bold": True,
                "valign": "vcenter",
            }
        )
        normal = book.add_format({"text_wrap": True, "valign": "top"})
        edit = book.add_format(
            {"bg_color": "#FFF1C4", "text_wrap": True, "valign": "top"}
        )

        def sheet(name, titles, widths, rows, editable=0):
            page = book.add_worksheet(name)
            page.freeze_panes(1, 2)
            page.set_row(0, 30)
            page.write_row(0, 0, titles, header)
            for i, w in enumerate(widths):
                page.set_column(i, i, w)
            for i, row in enumerate(rows, 1):
                page.set_row(i, 102 if name != "原文" else 132)
                for k, value in enumerate(row):
                    page.write(
                        i, k, value, edit if k >= len(titles) - editable else normal
                    )
            page.autofilter(0, 0, len(rows), len(titles) - 1)
            if editable:
                for k in (len(titles) - editable, len(titles) - editable + 2):
                    page.data_validation(
                        1,
                        k,
                        len(rows),
                        k,
                        {
                            "validate": "list",
                            "source": ["通过", "争议", "需补料", "需改题", "需改标"],
                        },
                    )

        data = []
        evidence = []
        for q in annotations:
            key = q["article_family_id"]
            spans = q["evidence_spans"]
            source = cases[key]
            data.append(
                [
                    q["query_id"],
                    source["industry"],
                    source["title"],
                    q["query_text"],
                    q["intent"],
                    q["query_type"],
                    q["answerability"],
                    q["reference_answer"] or "证据不足",
                    "\n".join(s["quote"] for s in spans),
                    "\n".join(q["required_conditions"]),
                    "\n".join(q["required_negations"]),
                    "\n".join(q["acceptable_paraphrases"]),
                    "\n".join(q["forbidden_claims"]),
                    "\n".join(s["quote"] for s in q["optional_spans"]),
                    q["cross_paragraph"],
                    "程序校验完成，待独立核读",
                    None,
                    None,
                    None,
                    None,
                    None,
                ]
            )
            for s in spans:
                evidence.append(
                    [
                        q["query_id"],
                        s["fact_id"],
                        s["version"],
                        s["start"],
                        s["end"],
                        s["quote"],
                        s["necessary_for"],
                        "删除后会缺少" + s["necessary_for"],
                        "规则检索无其他整句",
                        "待复核",
                    ]
                )
        sheet(
            "逐题审核",
            [
                "题号",
                "行业",
                "原文",
                "问题",
                "意图",
                "类型",
                "可答性",
                "参考答案",
                "必要证据",
                "限定",
                "否定",
                "等价表达",
                "禁用说法",
                "补充证据",
                "跨段",
                "初审状态",
                "一审",
                "一审意见",
                "二审",
                "二审意见",
                "裁决",
            ],
            [
                14,
                14,
                26,
                39,
                16,
                12,
                20,
                36,
                54,
                38,
                36,
                34,
                30,
                32,
                12,
                23,
                16,
                34,
                16,
                34,
                32,
            ],
            data,
            5,
        )
        sheet(
            "证据定位",
            [
                "题号",
                "事实编号",
                "版本",
                "起点",
                "终点",
                "引文",
                "必要项",
                "删除测试",
                "等价证据",
                "范围核对",
            ],
            [14, 23, 18, 10, 10, 55, 24, 34, 28, 20],
            evidence,
        )
        sheet(
            "原文",
            ["文章族", "行号", "正文原行"],
            [13, 10, 96],
            [
                [k, i, p]
                for k, c in sorted(cases.items())
                for i, p in enumerate(c["source"].splitlines(), 1)
                if p
            ],
        )
    workbook = load_workbook(path, read_only=True)
    assert workbook["逐题审核"].max_row == len(data) + 1
    assert workbook["证据定位"].max_row == len(evidence) + 1
    assert list(workbook["逐题审核"].values)[1][3] == annotations[0]["query_text"]
    workbook.close()
    print(len(data), len(evidence))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    write(p.parse_args().out)
