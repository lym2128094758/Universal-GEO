"""Replay EXP-002 HARD-002 ranks under four independently named context policies."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from run_geo_exp002_extension import POLICY

from geo.document_processing.knowledge_chunking import slice_document
from geo.experiments.context_packing import Packing, Passage, QualifierKind, Span, pack

# Independently identified literal scope spans. Other qualifier kinds stay UNKNOWN.
ANNOTATIONS = {
    "EDUC/F1": {
        QualifierKind.POPULATION: "未满十二岁学员",
        QualifierKind.TIME: "十八点前",
    },
    "EDUC/F2": {
        QualifierKind.TIME: "十六点前",
        QualifierKind.NEGATION: "口头转告不生效",
    },
    "IND/F1": {
        QualifierKind.QUANTITY: "0.2",
        QualifierKind.UNIT: "兆帕",
        QualifierKind.CONDITION: "且排空阀已经关闭",
    },
    "IND/F2": {QualifierKind.NEGATION: "禁止远程复位"},
    "SaaS/F1": {QualifierKind.SUBJECT: "审计企业版", QualifierKind.TIME: "180天"},
    "SaaS/F2": {QualifierKind.CONDITION: "经租户管理员批准后"},
    "RETAIL/F1": {
        QualifierKind.LOCATION: "华东",
        QualifierKind.TIME: "签收后7天",
        QualifierKind.EXCEPTION: "激活过校验凭据的设备除外",
    },
    "RETAIL/F2": {
        QualifierKind.QUANTITY: "两个探头",
        QualifierKind.SCOPE: "只能提交配件补寄申请",
    },
    "B2B/F1": {QualifierKind.POPULATION: "年度驻场客户", QualifierKind.TIME: "闭园后"},
    "B2B/F2": {QualifierKind.CONDITION: "须由合同联系人签认后"},
    "LOCAL/F1": {QualifierKind.LOCATION: "本街道", QualifierKind.QUANTITY: "每户4人"},
    "LOCAL/F2": {
        QualifierKind.TIME: "二十点前",
        QualifierKind.NEGATION: "逾时取消不退",
    },
}


def spans(text, terms):
    data = text.encode()
    for id_, (quote, kind) in terms.items():
        start = 0
        raw = quote.encode()
        while (position := data.find(raw, start)) >= 0:
            yield Span(id_, position, position + len(raw), kind)
            start = position + len(raw)


def replay(prior, target):
    read = lambda n: json.loads((prior / n).read_text(encoding="utf8"))
    corpus, versions = read("corpus.json"), read("versions.json")
    related = {}
    for sector, family in corpus.items():
        docs = {
            key: val["text"]
            for key, val in family["documents"].items()
            if key != "target"
        }
        docs.update({x["id"]: x["text"] for x in family["related"]})
        for arm, version in versions[sector].items():
            related[sector, arm] = {
                f"{doc}/{c.chunk_index}": (doc, body, c)
                for doc, body in {"target": version, **docs}.items()
                for c in slice_document(body, POLICY)
            }
    target.mkdir(parents=True, exist_ok=True)
    stats = defaultdict(list)
    with (
        (prior / "rankings.jsonl").open(encoding="utf8") as source,
        (target / "packing_trace.jsonl").open("w", encoding="utf8") as output,
    ):
        for row in map(json.loads, source):
            if row["split"] != "HOLDOUT" or row["method"] != "rrf":
                continue
            sector, arm, query_id = (row[key] for key in ("family", "arm", "query_id"))
            family = corpus[sector]
            needed = family["queries"][query_id]["required"]
            passages = []
            for hit in row["chunk_rank"]:
                key = hit["key"]
                doc, version, chunk = related[sector, arm][key]
                role = {
                    "sibling": "same_brand",
                    "target": "target",
                    "repost": "repost",
                }.get(doc, "competitor")
                # Quotes in same-brand alternatives are tracked for that scope only.
                allowed = role in {"target", "repost", "same_brand"}
                facts = (
                    tuple(
                        spans(
                            chunk.chunk_text,
                            {fid: (family["facts"][fid], None) for fid in needed},
                        )
                    )
                    if allowed
                    else ()
                )
                qualified = tuple(
                    Span(
                        f"{fact.id}:{q.kind.value}",
                        fact.byte_start + q.byte_start,
                        fact.byte_start + q.byte_end,
                        q.kind,
                    )
                    for fact in facts
                    for q in spans(
                        family["facts"][fact.id],
                        {
                            kind.value: (quote, kind)
                            for kind, quote in ANNOTATIONS[fact.id].items()
                        },
                    )
                    if q.kind is not None
                )
                position = (
                    version.find(chunk.chunk_text)
                    if version.count(chunk.chunk_text) == 1
                    else -1
                )
                start = len(version[:position].encode()) if position >= 0 else None
                passages.append(
                    Passage(key, chunk.chunk_text, facts, qualified, role, start)
                )
            for policy in Packing:
                for budget in (120, 256, 512, 1024):
                    result = pack(passages, budget, policy)
                    result.update(
                        query=query_id,
                        arm=arm,
                        snapshot=row["index_snapshot"],
                        preregistration=row["preregistration_sha256"],
                    )
                    output.write(json.dumps(result, ensure_ascii=False) + "\n")
                    scores = {
                        scope: len(ids) / len(needed)
                        for scope, ids in result["contribution"].items()
                    }
                    stats[arm, policy, budget].append(
                        (result["used"], result["utilization"], scores)
                    )
    value = [
        {
            "arm": arm,
            "policy": policy,
            "budget": budget,
            "queries": len(rows),
            "zero_token_queries": sum(used == 0 for used, _, _ in rows),
            "avg_utilization": mean(rate for _, rate, _ in rows),
            **{key: mean(scores[key] for _, _, scores in rows) for key in rows[0][2]},
        }
        for (arm, policy, budget), rows in sorted(stats.items())
    ]
    (target / "packing_summary.json").write_text(
        json.dumps(value, indent=2) + "\n", encoding="utf8"
    )
    (target / "qualifiers.json").write_text(
        json.dumps(
            {
                fact: {
                    kind: {"state": "ANNOTATED", "source_quote": marked[kind]}
                    if kind in marked
                    else {"state": "UNKNOWN"}
                    for kind in QualifierKind
                }
                for fact, marked in ANNOTATIONS.items()
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    replay(arguments.prior, arguments.output)
