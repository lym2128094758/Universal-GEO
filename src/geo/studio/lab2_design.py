"""Immutable paired studies for the studio. Only use local retrieval and the article flow."""

from contextlib import nullcontext
from datetime import UTC, datetime
from itertools import product
from random import Random
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from geo.build_lab.contracts import Experiment, default_config
from geo.build_lab.stages import index_for, observe
from geo.build_lab.stats import aggregate, strata
from geo.build_learning.warehouse import checksum
from geo.build_planning import ALGORITHMS
from geo.build_strategy import catalog
from geo.build_verify import verify
from geo.experiments.registration import Protocol
from geo.studio.flow import DOCUMENT_POLICIES

DESIGNS = (
    "单因素",
    "多因素",
    "全因子",
    "部分因子",
    "策略消融",
    "模块消融",
    "多轮对照",
    "算法对照",
    "模型对照",
    "查询联合优化",
    "跨行业泛化",
    "时间外验证",
)
MODELS = ("bm25", "bge_m3_pgvector", "rrf")
SPLITS = ("sentence", "paragraph", "fixed")
METRICS = ("evidence_coverage", "target_rr", "tokens", "safe_rate", "local_gain")
FLOW = {"策略消融", "多轮对照", "算法对照", "查询联合优化"}
FLOW_EXECUTOR = "lab2-flow-v2"
ARTICLE_PLANNERS = (*ALGORITHMS, *DOCUMENT_POLICIES)


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    dataset: Literal["demo", "project"] = "demo"
    title: str = Field(default="检索预算与证据保留", min_length=1, max_length=120)
    hypothesis: str = Field(
        default="切片方式影响预算内证据保留。", min_length=1, max_length=1000
    )
    design: str = "单因素"
    families: list[str] = Field(default_factory=list, max_length=20)
    queries: list[str] = Field(default_factory=list, max_length=30)
    strategies: list[str] = Field(default_factory=list, max_length=8)
    algorithm: str = "ROLLING_H2"
    alternative: str = "GREEDY"
    model: str = "bm25"
    challenger: str = "bge_m3_pgvector"
    split: str = "sentence"
    alternate_split: str = "fixed"
    budget: int = Field(default=64, ge=1, le=4096)
    rounds: int = Field(default=3, ge=1, le=10)
    seed: int = Field(default=42, ge=0, lt=2**31)
    primary: str = "evidence_coverage"
    arms: list[str] = Field(default_factory=list, max_length=12)
    industry: dict[str, str] = Field(default_factory=dict, max_length=20)
    cutoff: str = ""
    authorized: bool = False
    preregister: bool = False

    def expand(self):
        known = {s["strategy_id"]: str(s["version"]) for s in catalog()["strategies"]}
        if (
            self.design not in DESIGNS
            or self.primary not in METRICS
            or self.algorithm not in ARTICLE_PLANNERS
            or self.alternative not in ARTICLE_PLANNERS
            or self.model not in MODELS
            or self.challenger not in MODELS
            or self.split not in SPLITS
            or self.alternate_split not in SPLITS
            or not set(self.strategies) <= known.keys()
            or len(set(self.strategies)) != len(self.strategies)
            or not self.title.strip()
            or not self.hypothesis.strip()
        ):
            raise ValueError("实验参数非法或缺少假设")
        flow = self.design in FLOW
        if self.dataset != "project" and (flow or self.design == "时间外验证"):
            raise ValueError("正文与时间实验必须选择项目文章")
        if self.dataset == "project" and self.primary == "evidence_coverage":
            raise ValueError("项目文章没有独立金标，请改选其他指标")
        if self.primary == "local_gain" and not flow:
            raise ValueError("仅正文实验有局部收益")
        if not flow and self.strategies:
            raise ValueError("策略选择仅用于正文实验")
        if self.design == "策略消融" and len(self.strategies) < 2:
            raise ValueError("策略消融至少选择两条策略")
        if self.design == "算法对照" and self.algorithm == self.alternative:
            raise ValueError("选择两个不同的算法")
        if self.design == "多轮对照" and self.rounds < 2:
            raise ValueError("多轮对照至少应为两轮")
        if self.design == "模型对照" and self.model == self.challenger:
            raise ValueError("选择两个不同的本地检索模型")
        base = {"ranker": self.model, "split": self.split, "budget": self.budget}
        if flow:
            base |= {
                "planner": self.algorithm,
                "round": self.rounds,
                "strategies": {k: known[k] for k in self.strategies},
            }
        factors = {
            "模型对照": [{}, {"ranker": self.challenger}],
            "模块消融": [{}, {"reranker": "token_f1"}],
            "策略消融": [
                {},
                *(
                    {
                        "strategies": {
                            k: v
                            for k, v in base.get("strategies", {}).items()
                            if k != sid
                        }
                    }
                    for sid in self.strategies
                ),
            ],
            "多轮对照": [{"round": 1}, {"round": self.rounds}],
            "算法对照": [{}, {"planner": self.alternative}],
            "查询联合优化": [{}, {"epoch": "joint"}],
            "多因素": [
                {},
                {"split": self.alternate_split},
                {"budget": 2 * self.budget},
                {"reranker": "token_f1"},
            ],
        }
        if self.design in ("全因子", "部分因子"):
            # Resolution III, ABC=-1. Main effects are aliased with two-factor interactions.
            factors[self.design] = [
                {
                    "split": [self.split, self.alternate_split][a],
                    "budget": self.budget * (1 + b),
                    "reranker": ["none", "token_f1"][c],
                }
                for a, b, c in product(range(2), repeat=3)
                if self.design == "全因子" or (a + b + c) % 2 == 0
            ]
        options = factors.get(self.design, [{}, {"split": self.alternate_split}])
        items = [base | x for x in options]
        if len({checksum(i) for i in items}) != len(items):
            raise ValueError("实验臂重复，请检查两个切分选项")
        arms = [item | {"id": chr(65 + i)} for i, item in enumerate(items)]
        if self.arms:
            arms = [a for a in arms if a["id"] in self.arms]
            if len(arms) != len(self.arms) or len(arms) < 2 or arms[0]["id"] != "A":
                raise ValueError("保留基线 A 及至少一个有效对照")
            if self.design in {"全因子", "部分因子"} and len(arms) != len(items):
                raise ValueError("因子设计须保留完整设计矩阵")
        return arms


def content_stamp(store, space):
    return checksum(
        [
            [kind, r["name"], r["revision"]]
            for kind in ("knowledge", "profile")
            for r in store.read(space, kind)
        ]
    )


def prepare(store, space, c):
    arms = c.expand()
    links = {}
    selected = set(c.families)
    if c.dataset == "demo":
        families = default_config()["families"]
        if selected:
            families = [f for f in families if f["id"] in selected]
        if c.queries:
            for f in families:
                f["queries"] = [q for q in f["queries"] if q["id"] in c.queries]
            if set(c.queries) - {"price", "trial"}:
                raise ValueError("请选择示例问题的查询代号 price 或 trial")
    else:
        if not selected or not c.authorized:
            raise PermissionError("项目文章需明确本地研究授权")
        docs = {
            r["name"]: r for r in store.read(space, "article") if r["name"] in selected
        }
        families = []
        for name, row in sorted(docs.items()):
            doc = row["body"]
            from geo.studio.flow import digest

            ident = digest(space, name)[:60]
            if c.design in FLOW and doc["format"] not in ("text", "markdown"):
                raise ValueError("正文实验需要纯文本或 Markdown")
            queries = c.queries or doc.get("queries") or [doc.get("query", "")]
            if not queries or not all(
                isinstance(q, str) and 0 < len(q.strip()) <= 500 for q in queries
            ):
                raise ValueError("请配置目标查询")
            queries = list(dict.fromkeys(q.strip() for q in queries))
            if c.design in FLOW and (
                len(queries) > 12 or any(len(q) > 256 for q in queries)
            ):
                raise ValueError("正文实验最多 12 条查询，每条最多 256 字")
            if len(queries) > 30 or (c.design == "查询联合优化" and len(queries) < 2):
                raise ValueError("查询联合优化需要至少两个问题，每篇最多 30 个问题")
            industry = c.industry.get(name, "未标注").strip() or "未标注"
            links[ident] = {
                "name": name,
                "article_id": digest(space, name),
                "version_id": digest(digest(space, name), row["revision"], doc["text"]),
                "query_ids": {checksum(q)[:60]: digest(space, q) for q in queries},
                "revision": row["revision"],
                "hash": checksum(doc),
                "date": row["created"].astimezone(UTC).date().isoformat(),
            }
            families.append(
                {
                    "id": ident,
                    "article": doc["text"],
                    "industry": industry,
                    "partition": "test",
                    "authorized": True,
                    "evidence_id": checksum(links[ident]),
                    "competitors": {},
                    "queries": [
                        {
                            "id": checksum(q)[:60],
                            "intent": "未标注",
                            "text": q,
                            "gold_source": "missing",
                        }
                        for q in queries
                    ],
                }
            )
        if c.primary == "target_rr" and len(families) < 2:
            raise ValueError("目标排名需要至少两篇文章，以其他文章为竞争来源")
        if len({checksum("".join(f["article"].split())) for f in families}) != len(
            families
        ):
            raise ValueError("重复文章不能作为独立文章族")
        for f in families:
            f["competitors"] = {x["id"]: x["article"] for x in families if x != f}
    if not families or (selected and len(selected) != len(families)):
        raise ValueError("文章族为空或版本已不存在")
    if c.design == "跨行业泛化" and (
        len({f["industry"] for f in families} - {"未标注"}) < 2
        or any(f["industry"] == "未标注" for f in families)
    ):
        raise ValueError("至少两个行业且须标注全部文章")
    if c.design == "时间外验证":
        date = datetime.strptime(c.cutoff, "%Y-%m-%d").date().isoformat()
        for link in links.values():
            link["cohort"] = "early" if link["date"] < date else "holdout"
        if len({x["cohort"] for x in links.values()}) != 2:
            raise ValueError("按文章版本 UTC 时间划分，前后均须有文章")
        # Future competitors must never enter earlier contexts.
        for f in families:
            f["competitors"] = {
                k: v
                for k, v in f["competitors"].items()
                if links[k]["date"] <= links[f["id"]]["date"]
            }
            if c.primary == "target_rr" and not f["competitors"]:
                raise ValueError("早期文章缺少同时间竞争来源，请更换主指标")
    if sum(len(f["queries"]) for f in families) * len(arms) > 480:
        raise ValueError("请将实验分为不超过 480 个观测的批次")
    exp = Experiment.model_validate(
        {
            "dataset": c.dataset,
            "seed": c.seed,
            "question": c.title,
            "hypothesis": c.hypothesis,
            "arms": arms,
            "families": families,
        }
    )
    return exp, links


def freeze(store, space, config):
    c = Study.model_validate(config)
    if not c.preregister:
        raise ValueError("须确认预注册")
    exp, links = prepare(store, space, c)
    at = datetime.now(UTC)
    uid = uuid4()
    scope = content_stamp(store, space) if c.dataset == "project" else None
    manifest = checksum(
        [space, c.model_dump(), links, exp.model_dump(mode="json"), scope]
    )
    original = exp.preregister(at)
    protocol = Protocol.model_validate(
        original.model_dump()
        | {
            "primary": [c.primary],
            "secondary": [k for k in METRICS if k != c.primary],
            "manifest_artifact_hash": manifest,
            "executor_version": FLOW_EXECUTOR if c.design in FLOW else "lab2-v1",
        }
    )
    return {
        "id": str(uid),
        "config": c.model_dump(),
        "links": links,
        "scope": scope,
        "protocol": protocol.model_dump(mode="json"),
        "stamp": protocol.preregistration_hash,
    }


def execute_study(store, job, pulse):
    p, s = job["payload"], job["space"]
    c = Study.model_validate(p["config"])
    exp, links = prepare(store, s, c)
    protocol = Protocol.model_validate(p["protocol"])
    if c.design in FLOW and protocol.executor_version != FLOW_EXECUTOR:
        raise ValueError("正文实验执行器版本已变化，请重新预注册")

    def check():
        expected = checksum(
            [s, c.model_dump(), links, exp.model_dump(mode="json"), p["scope"]]
        )
        if (
            protocol.preregistration_hash != p["stamp"]
            or protocol.manifest_artifact_hash != expected
            or links != p["links"]
        ):
            raise ValueError("预注册数据已变化，请重新预注册")
        if links and content_stamp(store, s) != p["scope"]:
            raise PermissionError("资料或策略版本已变化，须重新审核")
        latest = {r["name"]: r for r in store.read(s, "article")} if links else {}
        for v in links.values():
            current = latest.get(v["name"])
            if current is None:
                raise ValueError("原文已不可用，请重新预注册")
            if (
                current["revision"] != v["revision"]
                or checksum(current["body"]) != v["hash"]
            ):
                raise ValueError("版本已变化，请重新预注册")

        return latest

    check()
    cells = [(f, a) for f in exp.selected for a in exp.arms]
    Random(c.seed).shuffle(cells)
    checkpoint = job.get("checkpoint") or {}
    rows = checkpoint.get("rows", [])
    if rows and checkpoint.get("hash") != checksum([p["stamp"], rows]):
        raise ValueError("断点损坏")
    done = {(r["family"], r["arm"], r["query_id"]) for r in rows}
    total = sum(len(f.queries) for f, _ in cells)

    def save():
        pulse(
            {
                "done": len(rows),
                "total": total,
                "rows": rows,
                "hash": checksum([p["stamp"], rows]),
            }
        )

    save()
    with index_for(exp) if c.design not in FLOW else nullcontext() as index:
        for f, a in cells:
            joint = a.epoch == "joint"
            groups = [f.queries] if joint else [(q,) for q in f.queries]
            for group in groups:
                if all((f.id, a.id, q.id) in done for q in group):
                    continue
                current_articles = check()
                flow = None
                authorized = []
                target = f
                link = links.get(f.id, {})
                if c.design in FLOW:
                    from geo.studio.flow import resources, run_article

                    flow = run_article(
                        store,
                        s,
                        link["name"],
                        link["revision"],
                        [q.text for q in group],
                        list(a.strategies),
                        a.planner,
                        a.round,
                    )
                    facts, _, stamp = resources(store, s, flow["scope"])
                    if stamp != flow["stamp"]:
                        raise PermissionError("候选来源授权已变化，须重新审核")
                    authorized = [fact["quote"] for fact in facts]
                    target = f.model_copy(update={"versions": {a.id: flow["text"]}})
                body = target.versions.get(a.id, f.article)
                frozen = (
                    current_articles[link["name"]]["body"]["frozen"] if link else []
                )
                report = verify(f.article, body, frozen=frozen, authorized=authorized)
                local = exp.model_copy(update={"arms": (a,), "families": (target,)})
                with (
                    index_for(local)
                    if flow and local.dense
                    else nullcontext(index) as search
                ):
                    observations = [observe(exp, target, q, a, search) for q in group]
                for row in observations:
                    rows.append(
                        row
                        | {
                            "article_id": link.get("article_id", f.id),
                            "version_id": link.get("version_id"),
                            "target_query_id": link.get("query_ids", {}).get(
                                row["query_id"], row["query_id"]
                            ),
                            "experiment_id": p["id"],
                            "flow_experiment_id": flow.get("experiment_id")
                            if flow
                            else None,
                            "epoch": link.get("cohort", "baseline"),
                            "safe_rate": int(
                                report["status"] == "PASS"
                                and (not flow or flow["verdict"] in ("PASS", "NO_OP"))
                            ),
                            "verification": {
                                "status": report["status"],
                                "findings": report["findings"],
                                "input_hash": report["source_sha256"],
                                "output_hash": report["candidate_sha256"],
                            },
                            "local_gain": flow["local_gain"] if flow else None,
                            "flow_verdict": flow["verdict"] if flow else None,
                            **(
                                {
                                    "selected_checkpoint": flow["best"],
                                    "safe_checkpoints": len(flow["rounds"]),
                                    "local_evaluation": {
                                        key: flow["evaluation"][key]
                                        for key in (
                                            "version",
                                            "scope_id",
                                            "status",
                                            "score",
                                        )
                                    },
                                }
                                if flow
                                else {}
                            ),
                            "execution_id": flow["execution_id"] if flow else None,
                            "actual_text_changed": body != f.article,
                            "model_output": None,
                            "query_mode": "joint" if joint else "single",
                        }
                    )
                save()
    check()
    opts = {"metric": c.primary, "arms": list(protocol.arms), "seed": c.seed}
    return {
        "status": "COMPLETED",
        "id": p["id"],
        "stamp": p["stamp"],
        "dataset": c.dataset,
        "source": "SYNTHETIC_LOCAL" if not links else "PROJECT_LOCAL",
        "summary": aggregate(rows, **opts),
        "rows": rows,
        "done": len(rows),
        "total": total,
        "industry": strata(rows, "industry", **opts),
        "epoch": strata(rows, "epoch", **opts),
        "external_calls": 0,
        "causal": False,
        "production": False,
    }
