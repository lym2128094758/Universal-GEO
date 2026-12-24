"""WP07 catalogue filtering and single-attempt governance for research runs."""

import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from statistics import median

from pydantic import BaseModel, ConfigDict, Field

from geo.infrastructure.llm.adapter import ModelError, Usage
from geo.infrastructure.llm.budget import Price
from geo.infrastructure.llm.inkstone import PILOT_MODEL

HOTFIX = Path("D:/gpt/outputs/GEO-MODEL-002-R2-HOTFIX")
TASKS = {
    "诊断": "diagnosis",
    "摘要": "generation",
    "改写": "generation",
    "提取": "extraction",
    "核验": "verification",
    "排序": "reranking",
    "复杂推理": "generation",
    "批量": "generation",
    "向量": "embedding",
}
SUPPLIERS = [
    "OpenAI Compatible",
    "DeepSeek",
    "书生端砚",
    "通义千问",
    "智谱GLM",
    "Kimi",
    "其他兼容接口",
    "本地生成",
    "本地Embedding",
    "本地Reranker",
    "本地NLI",
]


class Tariff(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version: str
    unit: str
    effective: datetime
    input: Decimal = Field(ge=0)
    output: Decimal = Field(ge=0)
    cached: Decimal = Field(ge=0)

    def estimate(self, usage):
        return Price(self.input, self.output, self.cached).charge(usage)


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    provider: str
    id: str
    version: str
    adapter: str | None = None
    context: int | None = Field(None, gt=0)
    max_output: int | None = Field(None, gt=0)
    reasoning: bool | None = None
    effort: tuple[str, ...] = ()
    json_mode: bool | None = None
    structured: bool | None = None
    stream: bool | None = None
    tools: bool | None = None
    cache: bool | None = None
    modalities: tuple[str, ...] = ("text",)
    tasks: tuple[str, ...] = ()
    validation: str = "未配置"
    expires: datetime | None = None
    prices: tuple[Tariff, ...] = ()

    def price(self, at):
        return max(
            (p for p in self.prices if p.effective <= at),
            key=lambda p: p.effective,
            default=None,
        )


def catalogue():
    entries = [Profile(provider=p, id="", version="unknown") for p in SUPPLIERS]
    entries[2] = Profile(
        provider=SUPPLIERS[2],
        id=PILOT_MODEL,
        version="pilot002-r2",
        adapter="intern_inkstone",
        reasoning=True,
        tasks=("改写",),
        validation="HISTORICAL_REPLAY_VERIFIED",
        prices=(
            Tariff(
                version="pilot002-r2-estimate",
                effective="2026-12-24T00:00:00Z",
                unit="墨点",
                input=1000,
                output=4000,
                cached=1000,
            ),
        ),
    )
    return entries


def select(profiles, task, at, prompt, output, unit, *, structured=False):
    if task not in TASKS or prompt < 0 or output <= 0:
        raise ValueError("invalid request")
    options = []
    for p in profiles:
        t = p.price(at)
        if (
            task not in p.tasks
            or p.validation not in ("REAL_PROVIDER_VERIFIED", "LOCAL_VERIFIED")
            or not p.adapter
        ):
            continue
        if (
            not t
            or t.unit != unit
            or (p.expires and p.expires <= at)
            or (structured and not p.structured)
        ):
            continue
        if (p.context or 0) < prompt + output or (p.max_output or 0) < output:
            continue
        if task == "复杂推理" and not p.reasoning:
            continue
        cost = t.estimate(
            Usage(prompt_tokens=prompt, completion_tokens=output, cached_tokens=0)
        )
        options.append((cost, p.id, p))
    if not options:
        raise ValueError("no verified route")
    return min(options, key=lambda v: v[:2])[2]


class Governor:
    """Per batch. No automatic retries and no network adapter constructed here."""

    def __init__(self):
        self.seen = set()
        self.paused = []
        self.ledger = []
        self.reviews = []

    def review(self, actor, reason):
        if not actor.strip() or not reason.strip() or not self.paused:
            raise ValueError("review required")
        self.reviews.append((actor, reason, self.paused))
        self.paused = []

    def once(self, request, profile, at, invoke, *, schema=None):
        if self.paused:
            raise ValueError("paused")
        key = str(request.trace_id)
        if key in self.seen:
            self.paused = ["DUPLICATE"]
            raise ValueError("duplicate")
        if (
            request.model != profile.id
            or not profile.price(at)
            or profile.validation not in ("REAL_PROVIDER_VERIFIED", "LOCAL_VERIFIED")
            or (profile.expires and profile.expires <= at)
        ):
            raise ValueError("unverified binding")
        self.seen.add(key)
        flags = []
        tariff = profile.price(at)
        cost = None
        response = None
        try:
            response = invoke(request, schema)
            u = response.usage
            cost = tariff.estimate(u)
            if response.model != profile.id or response.trace_id != request.trace_id:
                flags.append("MODEL_OR_TRACE_CHANGED")
            if not response.text.strip():
                flags.append("REASON_ONLY" if u.reasoning_tokens else "EMPTY")
            if (
                response.finish_reason == "length"
                or (u.completion_tokens or 0) >= request.max_tokens
            ):
                flags.append("EXHAUSTED")
            if schema:
                from jsonschema import ValidationError, validate

                try:
                    body = json.loads(response.text)
                    validate(body, schema)
                    if not body:
                        flags.append("EMPTY_JSON")
                except (ValueError, ValidationError):
                    flags.append("FORMAT")
            prior = [
                r["estimate"]
                for r in self.ledger
                if r["estimate"] is not None and r["price"] == tariff.version
            ]
            if cost is None:
                flags.append("RECONCILE")
            elif len(prior) >= 3 and cost > 3 * median(prior):
                flags.append("COST_SPIKE")
        except ModelError as e:
            flags.append(e.code)
        except Exception:
            flags.append("UNSETTLED")
            raise
        finally:
            if flags and self.ledger and flags[0] in self.ledger[-1]["flags"]:
                flags.append("REPEATED")
            self.paused = flags
            self.ledger.append(
                {
                    "trace": key,
                    "price": tariff.version,
                    "unit": tariff.unit,
                    "estimate": cost,
                    "actual": None,
                    "flags": flags,
                }
            )
        return response if not flags else None


def history(path=HOTFIX):
    rows = list(csv.DictReader((path / "model_usage.csv").open(encoding="utf-8-sig")))
    model = catalogue()[2]
    groups = defaultdict(Counter)
    mismatches = []
    for r in rows:
        usage = Usage(
            **{
                k: int(r[k]) if r[k] else None
                for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens")
            }
        )
        tariff = model.price(datetime.fromisoformat(r["timestamp"]))
        amount = Decimal(r["estimated_ink"] or 0)
        computed = tariff.estimate(usage)
        if computed is not None and amount != computed:
            mismatches.append(r["call_id"])
        groups[r["arm"]].update(
            calls=1,
            prompt=usage.prompt_tokens or 0,
            output=usage.completion_tokens or 0,
            reasoning=usage.reasoning_tokens or 0,
            ink=amount,
            ms=float(r["latency_ms"] or 0),
        )
    return {
        "calls": len(rows),
        "groups": dict(groups),
        "mismatches": mismatches,
        "unsettled": sum(not r["actual_ink"] for r in rows),
        "outcomes": Counter(r["outcome"] for r in rows),
        "model": model.id,
        "actual": sum(Decimal(r["actual_ink"]) for r in rows)
        if all(r["actual_ink"] for r in rows)
        else None,
        "estimate": sum(v["ink"] for v in groups.values()),
    }
