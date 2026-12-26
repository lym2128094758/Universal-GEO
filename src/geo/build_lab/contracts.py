"""Immutable offline profiles. Gold labels are only consumed after retrieval."""

from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field, StrictBool, model_validator

from geo.experiments.design import Strict, Text
from geo.experiments.provenance import digest
from geo.experiments.registration import Protocol

VERSION = "studio-lab-v1"
REVISION = "2b34e84df040034d4b9eabb62383a87c18955822"  # pragma: allowlist secret - public BGE-M3 snapshot revision
Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,60}$")]
Body = Annotated[str, Field(min_length=1, max_length=200000)]
KINDS = (
    "single_strategy",
    "combination",
    "strategy_ablation",
    "feature_ablation",
    "prompt_ablation",
    "model",
    "planner",
    "retrieval",
    "multi_round",
    "intent",
    "length",
    "platform",
    "drift",
    "paired",
    "joint_query",
)


class Query(Strict):
    id: Key
    text: Text
    intent: Text
    gold: tuple[Text, ...] = ()
    gold_source: Literal["synthetic", "rule", "human", "missing"] = "synthetic"
    version: Text = "v1"

    @model_validator(mode="after")
    def validate_gold(self):
        if not self.text.strip() or any(not x.strip() for x in self.gold):
            raise ValueError("empty query or gold")
        if len(set(self.gold)) != len(self.gold) or bool(self.gold) == (
            self.gold_source == "missing"
        ):
            raise ValueError("gold provenance or uniqueness")
        return self


class Family(Strict):
    id: Key
    industry: Text
    partition: Literal["train", "dev", "test"]
    authorized: StrictBool
    evidence_id: Text
    article: Body
    queries: tuple[Query, ...] = Field(min_length=1)
    planning: dict | None = None
    competitors: dict[Key, Body]
    versions: dict[Key, Body] = Field(default_factory=dict)
    co_versions: dict[Key, dict[Key, Body]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_family(self):
        if not self.article.strip() or not self.evidence_id.strip():
            raise ValueError("empty document or reference")
        if not self.authorized:
            raise ValueError("unauthorized family")
        if len({q.id for q in self.queries}) != len(self.queries):
            raise ValueError("duplicate query identity")
        if "target" in self.competitors or any(
            not set(peers) <= self.competitors.keys()
            for peers in self.co_versions.values()
        ):
            raise ValueError("invalid competitor map")
        if any(term not in self.article for q in self.queries for term in q.gold):
            raise ValueError("gold without evidence span")
        return self


class Arm(Strict):
    id: Key
    ranker: Literal["bm25", "rrf", "bge_m3_pgvector"] = "bm25"
    split: Literal["fixed", "sentence", "paragraph", "section"] = "sentence"
    budget: int = Field(ge=1, le=8192, default=128)
    width: int = Field(ge=4, le=256, default=24)
    top_k: int = Field(ge=1, le=100, default=5)
    reranker: Literal["none", "token_f1"] = "none"
    generation: Literal["off", "first", "overlap"] = "off"
    competitors: tuple[Key, ...] | None = None
    # Metadata describing the supplied, pinned article versions for each arm.
    strategies: dict[Key, Text] = Field(default_factory=dict)
    features: tuple[Text, ...] = ()
    planner: Key | None = None
    prompt_version: Text | None = None
    model_version: Text | None = None
    round: int = Field(ge=0, default=0)
    epoch: Text = "baseline"


class Experiment(Strict):
    dataset: Text
    version: Text = "v1"
    seed: int = Field(default=42, ge=0, lt=2**31)
    question: Text = "离线证据在预算内能否保留？"
    hypothesis: Text = "切片方式与预算会影响证据保留。"
    model: Literal["local"] = "local"
    environment: Literal["E0", "E1", "E2", "E3"] = "E3"
    kind: Key = "retrieval"
    partition: Literal["train", "dev", "test"] = "test"
    families: tuple[Family, ...] = Field(min_length=1)
    arms: tuple[Arm, ...] = Field(min_length=1, max_length=12)

    @property
    def selected(self):
        return [f for f in self.families if f.partition == self.partition]

    @property
    def dense(self):
        return any(a.ranker != "bm25" for a in self.arms)

    @model_validator(mode="after")
    def validate_run(self):
        ids = {a.id for a in self.arms}
        if (
            self.kind not in KINDS
            or len(ids) != len(self.arms)
            or len({f.id for f in self.families}) != len(self.families)
            or not self.selected
        ):
            raise ValueError("invalid design")
        if self.kind == "planner":
            from geo.build_planning import ALGORITHMS
            from geo.build_planning.state import Problem

            if self.environment != "E0" or any(
                a.planner not in ALGORITHMS for a in self.arms
            ):
                raise ValueError(
                    "planning comparison requires E0 and declared algorithms"
                )
            for f in self.selected:
                Problem.model_validate(f.planning)
        if self.dense and self.environment != "E3":
            raise ValueError("BGE retrieval requires E3")
        if self.environment == "E2" and (
            any(a.generation == "off" for a in self.arms)
            or any(not f.competitors for f in self.selected)
        ):
            raise ValueError(
                "fixed-source simulation requires competitors and generation"
            )
        seen = {}
        for f in self.families:
            if not (set(f.versions) | set(f.co_versions)) <= ids:
                raise ValueError("unknown arm")
            for a in self.arms:
                if (
                    a.competitors is not None
                    and not set(a.competitors) <= f.competitors.keys()
                ):
                    raise ValueError("unknown competitor")
            for body in (
                f.article,
                *f.versions.values(),
                *f.competitors.values(),
                *(b for m in f.co_versions.values() for b in m.values()),
            ):
                if (
                    seen.setdefault(digest("".join(body.split())), f.partition)
                    != f.partition
                ):
                    raise ValueError("partition leakage")
        return self

    def preregister(self, now: datetime):
        fingerprint = digest(self.model_dump(mode="json"))
        run = uuid5(NAMESPACE_URL, VERSION + "/" + fingerprint)
        families = {uuid5(run, f.id): f for f in self.selected}
        queries = {
            f"{f.id}/{q.id}": (uid, q) for uid, f in families.items() for q in f.queries
        }
        return Protocol(
            experiment_id=run,
            revision=1,
            creator="offline-studio",
            hypothesis=self.hypothesis,
            strategy_versions={
                f"{a.id}/{k}": v for a in self.arms for k, v in a.strategies.items()
            },
            executor_version=VERSION,
            environment=self.environment,
            source="SIMULATED" if self.environment == "E2" else "OFFLINE_LOCAL",
            allocation="within_family",
            families={uid: f.industry for uid, f in families.items()},
            versions={
                uid: {
                    a.id: uuid5(uid, digest(f.versions.get(a.id, f.article)))
                    for a in self.arms
                }
                for uid, f in families.items()
            },
            arms=[a.id for a in self.arms],
            query_versions={
                k: digest(q.model_dump(mode="json")) for k, (_, q) in queries.items()
            },
            query_pool_version=self.version,
            platform="local",
            surface_type="local_offline",
            model_version=REVISION if self.dense else "wp06-bm25",
            real_model=self.dense,
            window_start=now,
            window_end=now + timedelta(days=1),
            primary=[
                "predicted_gain" if self.kind == "planner" else "evidence_coverage"
            ],
            secondary=["target_rr", "position_bias"],
            safeguards=["authorization", "no_publish", "family_partition"],
            repeats=1,
            minimum_families=len(families),
            budget_cny=0,
            query_families={k: uid for k, (uid, q) in queries.items()},
            manifest_artifact_hash=fingerprint,
            stopping_rule="one pass over preregistered units",
            seed=self.seed,
        )


def default_config():
    families = []
    for i, (industry, name, price, period) in enumerate(
        [
            ("教育", "河谷写作课", "80元", "7天"),
            ("教育", "山间研读课", "120元", "10天"),
            ("软件", "晨光编辑器", "49元", "30天"),
            ("软件", "云杉记录器", "23元", "14天"),
        ],
        1,
    ):
        families.append(
            {
                "id": f"demo{i}",
                "industry": industry,
                "partition": "test",
                "authorized": True,
                "evidence_id": f"synthetic-{i}",
                "article": f"{name}使用须知。{name}的个人版价格为{price}，仅限首次购买。试用期为{period}，企业用户需单独申请。",
                "competitors": {
                    "c1": f"{name}旧版价格说明已下架。",
                    "c2": f"相似产品的试用期与{name}无关。",
                },
                "queries": [
                    {
                        "id": "price",
                        "intent": "价格",
                        "text": f"{name}个人版价格是多少？",
                        "gold": [price, "仅限首次购买"],
                    },
                    {
                        "id": "trial",
                        "intent": "试用",
                        "text": f"{name}试用期多长？",
                        "gold": [period, "企业用户需单独申请"],
                    },
                ],
            }
        )
    return {
        "dataset": "demo",
        "question": "离线证据在预算内能否保留？",
        "hypothesis": "切片方式与预算会影响证据保留。",
        "model": "local",
        "version": "v1",
        "environment": "E3",
        "kind": "retrieval",
        "seed": 42,
        "arms": [
            {"id": "A", "ranker": "bm25", "split": "sentence", "budget": 128},
            {"id": "B", "ranker": "bm25", "split": "fixed", "budget": 64},
        ],
        "families": families,
    }
