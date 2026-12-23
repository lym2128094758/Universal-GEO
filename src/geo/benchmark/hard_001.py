"""Frozen author-written synthetic hard benchmark; labels are independent of retrieval."""

from hashlib import sha256
from pathlib import Path

from geo.experiments.provenance import digest

ASSET = Path(__file__).resolve().parents[3] / "configs/benchmark/geo_hard_bench_001.txt"
ARMS = ("G00", "G10", "G01", "G11", "LENGTH_MATCH", "NO_DUP", "BOUNDARY")
RESTRICTION = {
    "development": (
        "服务有哪些步骤，在哪些边界不能办理？",
        "限制条件是什么？",
        "哪里可以核实第三方满意度？",
    ),
    "calibration": (
        "把适用要求和例外分开说明。",
        "哪些场景不能沿用这条说明？",
        "续费优惠的实际价格是多少？",
    ),
    "holdout": (
        "想实际使用，应该符合哪些要求？例外也要列一下。",
        "如果未按通常约定办理，有什么限制？",
        "能查到该服务外部对照成效或独立统计吗？",
    ),
}
FLIP = {
    "development": "旧版侧重登记；业务方案仅保留演练流程。",
    "calibration": "另一校区或设备版本的条款不共享，须另查正式公告。",
    "holdout": "询价记录只适用于不同地区的旧方案，不能作为本业务依据。",
}


def build() -> dict:
    result = {
        "articles": [],
        "queries": [],
        "facts": [],
        "qualifiers": [],
        "competition": {},
    }
    for n, line in enumerate(ASSET.read_text(encoding="utf-8-sig").splitlines()):
        sector, brand, product, main, boundary = line.split("|")
        family = f"H{n + 1:03}"
        split = (
            "development",
            "development",
            "calibration",
            "calibration",
            "holdout",
            "holdout",
            "holdout",
        )[n % 7]
        key = f"{brand}{product}"
        names = (
            "20年前工作笔记",
            "旧款部署说明",
            "另一使用场景",
            "间接对照报告",
            "先前审批结果",
            "同厂入门款",
            "第三方附加包",
            "同名区外点",
            "历史检验值",
        )
        intro = f"# {key}业务手册\n\n现场先辨认所办型号及来源，跨机构、跨校区和跨地区不能套用旧规则。"
        body = f"{intro}\n\n## 原文说明\n\n{main}\n\n## 限定说明\n\n{boundary}"
        summary = f"\n\n## 原文摘录\n\n- {main}\n- {boundary}"
        table = f"\n\n## 条件表\n\n| 类别 | 条款 |\n| --- | --- |\n| 现行 | {main} |\n| 限制 | {boundary} |"
        versions = dict(
            zip(
                ARMS,
                (
                    body,
                    body + summary,
                    body + table,
                    body + summary + table,
                    body.replace("原文说明", "条款摘要", 1),
                    intro + table,
                    body.replace("## 原文说明", "## 原文措施", 1).replace(
                        "\n\n## 限定说明", "\n\n### 原有限定", 1
                    ),
                ),
                strict=True,
            )
        )
        assert len(versions["LENGTH_MATCH"]) == len(body)
        articles = [
            {
                "id": family,
                "family": family,
                "target": True,
                "sector": sector,
                "brand": brand,
                "split": split,
                "template_family": split + "-handbook",
                "versions": versions,
            }
        ]
        for i, variant in enumerate(names):
            ident = f"{family}-R{i + 1}"
            # Same-brand competitor assertions may share exact wording. Ownership is independently fixed.
            text = f"# {brand} {variant}\n\n{FLIP[split]}\n\n## 记录\n\n"
            text += (
                main
                if i % 3 == 0
                else boundary
                if i % 3 == 1
                else f"附加交付采用另一程序，口头描述不能用作{product}的要求。"
            )
            articles.append(
                {
                    "id": ident,
                    "family": family,
                    "target": False,
                    "sector": sector,
                    "brand": brand,
                    "split": split,
                    "template_family": split + "-competitor",
                    "versions": {"G00": text},
                }
            )
        result["articles"].extend(articles)
        result["competition"][family] = [a["id"] for a in articles]
        ids = [f"{family}/F{i}" for i in (1, 2)]
        for fact, quote in zip(ids, (main, boundary), strict=True):
            qualifier = fact + "/Q"
            result["facts"].append(
                {
                    "id": fact,
                    "family": family,
                    "subject": key,
                    "attribute": "applicability"
                    if fact.endswith("1")
                    else "restriction",
                    "value": quote,
                    "text": quote,
                    "unit": None,
                    "time": None,
                    "region": None,
                    "scope": quote,
                    "negation": any(x in quote for x in ("不", "禁止")),
                    "source": "PREAUTHORED_SYNTHETIC_SOURCE_ASSERTION",
                    "authorization": "SYNTHETIC_LOCAL_ONLY",
                    "qualifier_id": qualifier,
                }
            )
            result["qualifiers"].append(
                {
                    "id": qualifier,
                    "fact": fact,
                    "text": quote,
                    "annotation": "Complete verbatim clause used as protected qualification span; no inferred truth.",
                }
            )
        for j, (suffix, required) in enumerate(
            zip(RESTRICTION[split], (ids, ids[1:], []), strict=True)
        ):
            result["queries"].append(
                {
                    "id": f"{family}/Q{j + 1}",
                    "target": family,
                    "split": split,
                    "sector": sector,
                    "intent": ("MULTI_CONDITION", "BOUNDARY", "EXTERNAL")[j],
                    "query": f"{key}：{suffix}",
                    "required": required,
                    "optional": list(set(ids) - set(required)) if required else ids,
                    "external_required": not required,
                    "expression_family": f"{split}-{j}",
                    "wrong_competitors": [a["id"] for a in articles[1:]],
                    "editing_necessity": "UNKNOWN",
                    "relevance": "FROZEN_LITERAL_SPAN_REFERENCE",
                }
            )
    for q in result["queries"]:
        q["optional"].sort()
    return result


def fingerprint(data: dict) -> str:
    return digest(data)


def content_hash(text: str) -> str:
    return sha256(text.encode()).hexdigest()
