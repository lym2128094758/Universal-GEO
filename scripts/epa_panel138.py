"""Freeze same-year EPA labels as bounded Chinese research drafts."""

import csv
import io
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import httpx

SOURCE = "美国EPA汽车趋势"
VERSION = "2025TrendsMY2024-7064184"
METRICS = (
    ("MFR_CITY_FE_LABEL", "城市燃油效率", "城市测试"),
    ("MFR_HWY_FE_LABEL", "公路燃油效率", "公路测试"),
)
FILES = Path(__file__).resolve().parents[1] / "research/corpus/epa-label-build138.json"
FIELDS = (
    "CAFE Mfr Code",
    "MODEL_YEAR",
    "MFR_DIVISION_SHORT_NM",
    "CARLINE_NAME",
    "DRIVE_SYSTEM",
    "FUEL_USAGE",
    "FUEL_USAGE_DESC",
    "FE_UNIT",
    "MODEL_TYPE_INDEX",
    "TRANS_TYPE_DESC",
    "Basic Engine Testgroup",
    *(name for name, _, _ in METRICS),
)


def load_rows(path, fetch):
    manifest = json.loads(FILES.read_text(encoding="utf8"))
    if not path.is_file() and fetch:
        r = httpx.get(manifest["source_url"], timeout=50, follow_redirects=True)
        r.raise_for_status()
        data = r.content
    else:
        data = path.read_bytes()
    if len(data) != manifest["bytes"] or sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError("EPA file differs from frozen snapshot")
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    if len(rows) != manifest["rows"] or any(field not in rows[0] for field in FIELDS):
        raise ValueError("EPA row count or schema differs from frozen release")
    return rows


def freeze(rows):
    groups = defaultdict(lambda: defaultdict(set))
    for row in rows:
        if (
            row["MODEL_YEAR"] != "2024"
            or row["FE_UNIT"] != "MPG"
            or row["FUEL_USAGE"] not in {"G", "GP", "GPR", "GM"}
            or not all(
                row[name].isdigit() and 0 < int(row[name]) <= 100
                for name, _, _ in METRICS
            )
            or not row["MODEL_TYPE_INDEX"].isdigit()
            or not row["DRIVE_SYSTEM"]
            or not row["CAFE Mfr Code"]
            or not re.fullmatch(r"[A-Za-z0-9 -]{2,32}", row["CARLINE_NAME"])
        ):
            continue
        key = tuple(
            row[n]
            for n in (
                "CAFE Mfr Code",
                "MFR_DIVISION_SHORT_NM",
                "CARLINE_NAME",
                "DRIVE_SYSTEM",
                "FUEL_USAGE",
            )
        )
        groups[key][int(row["MODEL_TYPE_INDEX"])].add(tuple(row[n] for n in FIELDS))
    candidates = []
    for family, vehicles in groups.items():
        versions = [
            dict(zip(FIELDS, next(iter(v)), strict=True))
            for _, v in sorted(vehicles.items())
            if len(v) == 1
        ]
        if not versions:
            continue
        base = versions[0]
        alternative = next(
            (r for r in versions[1:] if any(r[m] != base[m] for m, _, _ in METRICS)),
            None,
        )
        if alternative is not None:
            candidates.append((family, base, alternative))
    cases = []
    used = set()
    for family, first, second in sorted(
        candidates,
        key=lambda item: sha256(("GEO138|" + "|".join(item[0])).encode()).digest(),
    ):
        if family[0] in used:
            continue
        used.add(family[0])
        cases.append(article(family, first, second))
    if len(cases) < 12:
        raise ValueError("fewer than twelve independently grouped manufacturers")
    return cases, {
        "input_rows": len(rows),
        "eligible_groups": len(candidates),
        "eligible_manufacturers": len(cases),
        "alternative_candidates": len(cases) - 12,
    }


def article(family, first, second):
    code, brand, car, _, _ = family
    alias = re.sub(r"[^A-Za-z0-9-]", "", car)[:16]
    owners = [f"{alias}甲", f"{alias}乙"]
    values = []
    for owner, row in zip(owners, (first, second), strict=True):
        for column, metric, condition in METRICS:
            values.append(
                {
                    "owner": owner,
                    "metric": metric,
                    "condition": condition,
                    "reading": int(row[column]),
                    "unit": "MPG",
                    "raw_row": row,
                    "raw_column": column,
                }
            )
    paragraph = "".join(clause(x) for x in values)
    title = f"{brand} {car}二零二四年款标签对照"
    introduction = (
        "这份对照说明分别列出同一车型的两个美国市场配置。车型别名只用于本页对照，"
        "核对具体配置时应以官方记录的车型索引和测试组为准。城市和公路属于不同测试工况，"
        "不能把一项的标签值当成另一项。"
    )
    configurations = "；".join(
        f"{owner}对应车型索引{row['MODEL_TYPE_INDEX']}，"
        f"驱动记为{row['DRIVE_SYSTEM']}，燃料分类记为{row['FUEL_USAGE']}，"
        f"变速类型为{row['TRANS_TYPE_DESC'] or '来源未注明'}"
        for owner, row in zip(owners, (first, second), strict=True)
    )
    sources = (
        "资料来自美国环保署汽车趋势报告配套数据的车型标签字段。"
        "本页按源表保留制造商标示的整数读数，不以未调整测试值替代标签值。"
        "MPG 使用每美制加仑行驶英里的原始单位。核对差异时同时查看车型代号、"
        "模型年份、驱动及燃料口径。官方同一车型可能有多个配置，"
        "本文的结果不能跨至未列出的版本、其他年款或充电工况。"
    )
    notes = (
        "对读步骤先确认配置，再决定问题涉及的是城市还是公路标签。"
        "对照时分别保留两个工况的读数。若问题问的是个人实际道路表现、"
        "拖挂、特殊天气或其他清单以外的运行方式，本页标签记录并不提供该答案。"
    )
    interpretation = (
        "同一标示车型的多个测试记录可能对应不同的发动机、变速器或配置。"
        "先核对资料中的品牌、车型名称和配置索引，再按本页甲乙别名对应到两行。"
        "如果记录仅有品牌而缺少配置编号，可回到官方数据继续检索，或者把配置记为待确认。"
        "车辆驱动与燃料类别在选择对照时已固定。若另行比较混合动力与普通汽油配置，"
        "仍需看清这两行使用的是汽油标签的相同计量口径，以及问题是否要求解释技术差异。"
        "表中的城市标签和公路标签分别使用官方附件中的制造商标签字段。"
        "同一附件还包含未调整值、调整后保留小数的值和计算说明，字段用途有区别。"
        "如果有意复算另一个字段，应同时记录字段名、来源版本和读数的精度。"
        "组合工况和城市或公路单项也各有对应记录。本文只采用单项标签，"
        "不能把两个单项标签相加来解释车辆的日常表现。"
        "若同一车型在其他报告版本中的数值不同，应先查报告版次、车型年款及记录修订缘由。"
        "报告值是对应测试和标签的可追溯口径，个人场景还可能受道路、负载和使用方式影响。"
        "本页的两份记录均只支持其明确的工况与车型配置。"
    )
    original = (
        f"# {title}\n\n{introduction}\n\n## 车型配置\n\n{configurations}。"
        f"\n\n## 标签读数\n\n{paragraph}\n\n## 核验口径\n\n{sources}"
        f"\n\n## 阅读说明\n\n{notes}\n\n## 读数追溯\n\n{interpretation}"
    )
    reference = values[0]
    return {
        "family": code,
        "title": title,
        "original": original,
        "paragraph": paragraph,
        "owner_scope": owners,
        "configuration_values": values,
        "reference": reference,
        "query": f"{owners[0]}城市燃油效率在城市测试中为多少MPG？请区分公路工况。",
        "comparison_query": "与".join(owners) + "城市燃油效率与公路燃油效率标签读数",
        "note": f"{reference['owner']}{reference['metric']}为{reference['reading']}MPG，"
        f"适用于{reference['condition']}，来源：{SOURCE}。",
    }


def clause(fact):
    return (
        f"{fact['owner']}在{fact['condition']}下{fact['metric']}为"
        f"{fact['reading']}{fact['unit']}。"
    )
