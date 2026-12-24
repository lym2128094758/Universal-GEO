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
    from geo.build_lab.contracts import REVISION

    base = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    if all(
        (base / name).is_file() for name in ("model_quantized.onnx", "tokenizer.json")
    ):
        entries[8] = Profile(
            provider=SUPPLIERS[8],
            id="bge-m3-onnx-int8",
            version=REVISION,
            adapter="LocalOnnxEmbedding",
            tasks=("向量",),
            context=512,
            validation="本地权重已配置",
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

    def reconcile(self, trace, unit, actual, receipt_id):
        """An amount is actual only when it is bound to a unique invoice line."""
        row = next((r for r in self.ledger if r["trace"] == str(trace)), None)
        amount = Decimal(str(actual))
        if (
            not row
            or not receipt_id.strip()
            or row["unit"] != unit
            or not amount.is_finite()
            or amount < 0
            or row["actual"] is not None
            or any(r.get("receipt") == receipt_id for r in self.ledger)
        ):
            raise ValueError("invalid or duplicate settlement")
        row.update(actual=amount, receipt=receipt_id)
        return None if row["estimate"] is None else amount - row["estimate"]

    def stream(self, events, first_text_deadline):
        """Use adapter-relative monotonic seconds and visible text only."""
        if first_text_deadline <= 0 or self.paused:
            raise ValueError("invalid deadline or unresolved review")
        elapsed = 0
        visible = False
        for event in events:
            if event["seconds"] < elapsed:
                raise ValueError("nonmonotonic stream")
            elapsed = event["seconds"]
            if not visible and elapsed >= first_text_deadline:
                self.paused = ["NO_BODY_DEADLINE"]
                raise ModelError("NO_BODY_DEADLINE")
            visible = visible or bool(event.get("text", "").strip())
            yield event
        if not visible:
            self.paused = ["EMPTY_STREAM"]
            raise ModelError("EMPTY_STREAM")

    def wp07(
        self,
        gateway,
        tenant,
        request,
        task,
        at,
        profiles,
        prompt,
        unit,
        *,
        schema_type=None,
    ):
        """Fail closed unless a single WP07 binding and one attempt were authorized."""
        profile = select(
            profiles,
            task,
            at,
            prompt,
            request.max_tokens,
            unit,
            structured=schema_type is not None,
        )
        if request.task_type != TASKS[task] or request.model not in (None, profile.id):
            raise ValueError("task mismatch")
        chosen = request.model_copy(update={"model": profile.id})
        bindings = gateway.router.snapshot(chosen)
        policy = gateway.policies.get(request.task_type)
        if len(bindings) != 1 or not policy or policy.total_attempts != 1:
            raise ValueError("single attempt required")
        model = bindings[0].model
        if (
            model.provider != profile.adapter
            or model.config_version != profile.version
            or model.external != (profile.validation == "REAL_PROVIDER_VERIFIED")
            or model.is_mock
        ):
            raise ValueError("mismatched WP07 binding")

        def invoke(req, schema):
            if schema_type:
                return gateway.structured(tenant, req, schema_type)[0]
            return gateway.generate(tenant, req)

        return self.once(
            chosen,
            profile,
            at,
            invoke,
            schema=schema_type.model_json_schema() if schema_type else None,
        )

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
