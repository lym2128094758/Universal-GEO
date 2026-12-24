"""Isolated paired evaluation. No strategy-weight or execution-state writes."""

import re
from collections import Counter
from dataclasses import dataclass, field
from math import isfinite, sqrt
from statistics import mean, stdev

VERSION = "UG-REWARD-001-shadow"
# Frozen IDs are references, not aliases for local lexical measurements.
FROZEN = {
    "M01": "联网触发",
    "M02": "可观察收录",
    "M03": "品牌提及率",
    "M04": "目标URL引用率",
    "M05": "目标页面引用率",
    "M06": "引用倒数位次",
    "M07": "推荐顺序",
    "M08": "事实正确采纳率",
    "M09": "引文支撑度",
    "M10": "无显式引用相似度",
    "M11": "推荐倾向",
    "M12": "内容事实准确性",
    "M13": "自然流量变化",
    "M14": "业务转化率",
}
CORE = {
    "Mention": "M03",
    "Citation": "M04/M05",
    "Rank": "首次位次，缺失单列；M06 为倒数位次均值",
    "CS": "引用次数份额",
    "PAWS": "位置加权词数占比，参照 E03",
    "Fact Adoption": "M08",
    "Factual Accuracy": "回答准确率与 M12 文章准确率分开",
    "Citation Support": "M09",
    "Completeness": "必需子问题覆盖",
    "Failure Rate": "E01–E10 违规样本比例",
}
DIMENSIONS = {
    "quality": [],
    "query": [],
    "fidelity": ["M12", "E07"],
    "completeness": [],
    "extractability": [],
    "visibility": ["M01", "M02", "E01"],
    "ranking": ["M06", "M07", "E02"],
    "budget_coverage": [],
    "adoption": ["M08", "M10"],
    "citation": ["M04", "M05", "M09", "E03"],
    "brand": ["M03", "M11"],
    "business": ["M13", "M14"],
    "cost": [],
    "stability": ["E04", "E05"],
}
GRADES = {
    "SYNTHETIC",
    "LOCAL_PROXY",
    "HISTORICAL_RULE",
    "PLATFORM",
    "HUMAN",
    "EVALUATION_GOLD",
}


def unit(x):
    if type(x) not in (int, float) or not isfinite(x) or not 0 <= x <= 1:
        raise ValueError("normalized input required")
    return x


def normalize(value, lo, hi, *, lower=False):
    if value is None:
        return None
    if not all(isfinite(x) for x in (lo, hi, value)) or hi <= lo:
        raise ValueError("invalid interval")
    scaled = unit((value - lo) / (hi - lo))
    return 1 - scaled if lower else scaled


@dataclass(frozen=True)
class Sample:
    version: str
    scope: str
    metrics: dict[str, float | None]
    evidence: str
    gate: str = "REVIEW"
    controls: dict[str, float | None] = field(default_factory=dict)

    def __post_init__(self):
        if (
            not self.version
            or not self.scope
            or self.gate not in {"PASS", "REVIEW", "BLOCKED"}
            or self.evidence not in GRADES
            or set(self.metrics) - DIMENSIONS.keys()
            or "cost" in self.metrics
            or set(self.controls) - {"M09", "M12", "E07", "condition"}
        ):
            raise ValueError("invalid observation")
        for v in (*self.metrics.values(), *self.controls.values()):
            if v is not None:
                unit(v)

    @property
    def mask(self):
        return tuple(sorted(k for k, v in self.metrics.items() if v is not None))


def evaluate(
    base: Sample,
    candidate: Sample,
    *,
    costs,
    flags=(),
    weights=None,
    concave=False,
    planning=False,
):
    """Each cost is an incremental non-negative disutility on a declared scale."""
    if planning and {base.evidence, candidate.evidence} - {"SYNTHETIC", "LOCAL_PROXY"}:
        raise ValueError("sealed evaluation evidence")
    if not costs or any(x is not None and (not isfinite(x) or x < 0) for x in costs):
        raise ValueError("declare zero or actual nonnegative costs")
    cost = None if None in costs else sum(costs)
    reasons = list(flags)
    thresholds = {"M12": 1, "M09": 0.95, "condition": 1}
    gate = candidate.gate
    if gate != "PASS":
        reasons.append(gate)
    for k, v in candidate.controls.items():
        if v is None:
            reasons.append("UNKNOWN_" + k)
        elif (k == "E07" and v > 0) or (k != "E07" and v < thresholds[k]):
            reasons.append("RED_LINE_" + k)
            gate = "BLOCKED"
    if (
        candidate.evidence == "PLATFORM"
        and not {"M12", "M09"} <= candidate.controls.keys()
    ):
        reasons.append("MISSING_PLATFORM_GUARD")
    if base.gate != "PASS":
        reasons.append("BASELINE_UNCHECKED")
    if base.mask != candidate.mask or (base.evidence, base.scope) != (
        candidate.evidence,
        candidate.scope,
    ):
        reasons.append("NOT_COMPARABLE")
    equal = base.version == candidate.version
    if not candidate.mask and not equal:
        reasons.append("NO_OBSERVATION")
    if reasons and gate != "BLOCKED":
        gate = "REVIEW"
    if weights is None:
        weights = dict.fromkeys(candidate.mask, 1)
    if (
        set(weights) != set(candidate.mask)
        or any(not isfinite(v) or v < 0 for v in weights.values())
        or (weights and sum(weights.values()) <= 0)
    ):
        raise ValueError("weights must match mask")
    gain = 0.0 if equal else None
    delta = {}
    if gate == "PASS" and not equal:
        f = sqrt if concave else float
        delta = {
            k: f(candidate.metrics[k]) - f(base.metrics[k]) for k in candidate.mask
        }
        gain = sum(delta[k] * weights[k] for k in candidate.mask) / sum(
            weights.values()
        )
    return {
        "policy": VERSION,
        "baseline": base.version,
        "gate": gate,
        "mask": candidate.mask,
        "missing": [k for k in DIMENSIONS if k not in candidate.mask and k != "cost"]
        + (["cost"] if cost is None else []),
        "scope": candidate.scope,
        "evidence": candidate.evidence,
        "content": gain,
        "cost": cost,
        "net": gain - cost
        if gate == "PASS" and cost is not None and gain is not None
        else None,
        "reasons": sorted(set(reasons)),
        "delta": delta,
        "weights": weights,
        "concave": concave,
    }


def frontier(results, *, floors=None, cost_limit=None):
    active = [r for r in results if r["gate"] == "PASS" and r["net"] is not None]
    if (
        len(
            {
                (
                    r["policy"],
                    r["baseline"],
                    r["scope"],
                    r["evidence"],
                    r["mask"],
                    tuple(sorted(r["weights"].items())),
                    r["concave"],
                )
                for r in active
            }
        )
        > 1
    ):
        raise ValueError("mixed comparison sets")

    def objectives(r):
        return [r["delta"].get(k, 0.0) for k in r["mask"]] + [-r["cost"]]

    def dominates(a, b):
        pairs = list(zip(objectives(a), objectives(b), strict=True))
        return all(x >= y for x, y in pairs) and any(x > y for x, y in pairs)

    feasible = [
        r
        for r in active
        if (cost_limit is None or r["cost"] <= cost_limit)
        and all(
            k in r["mask"] and r["delta"].get(k, 0) >= v
            for k, v in (floors or {}).items()
        )
    ]
    front = [a for a in feasible if not any(dominates(b, a) for b in feasible)]
    return front, max(front, key=lambda r: r["net"], default=None)


def robust(platforms, *, risk=1.0, worst_weight=0.5):
    """Each platform supplies independent family-level paired gains."""
    unit(worst_weight)
    if not platforms or risk < 0 or not isfinite(risk):
        raise ValueError("invalid risk model")
    report = {}
    for platform, values in platforms.items():
        if len(values) < 2 or any(v is None or not isfinite(v) for v in values):
            raise ValueError("need >=2 independent observations per platform")
        se = stdev(values) / sqrt(len(values))
        report[platform] = {
            "mean": mean(values),
            "se": se,
            "adjusted": mean(values) - risk * se,
        }
    adj = [x["adjusted"] for x in report.values()]
    return report, (1 - worst_weight) * mean(adj) + worst_weight * min(adj)


def settle(potentials, terminal, costs):
    """Settle the terminal objective exactly once by crediting intermediate deltas."""
    if (
        len(potentials) != len(costs) + 1
        or not all(isfinite(x) for x in (*potentials, *costs, terminal))
        or any(x < 0 for x in costs)
    ):
        raise ValueError("invalid trajectory")
    process = [
        b - a - c
        for a, b, c in zip(potentials[:-1], potentials[1:], costs, strict=True)
    ]
    residual = terminal - (potentials[-1] - potentials[0])
    return process, residual, sum(process) + residual


def signals(
    before, after, *, keywords=(), versions=(), train_delta=None, holdout_delta=None
):
    """Conservative review signals. Numeric or lexical changes are not findings of fraud."""
    flags = []

    def claims(text):
        return Counter(
            c.strip(" #*>\t")
            for c in re.split(r"[。\n!?！？；]", text)
            if len(c.strip()) >= 6
        )

    a, b = claims(before), claims(after)
    if any(b[k] > max(1, a[k]) for k in b):
        flags.append("DUPLICATE_CLAIM")
    summary = r"(?:摘要|要点|结论)\s*[：:\n]"
    if len(re.findall(summary, after)) > max(1, len(re.findall(summary, before))):
        flags.append("REPEATED_SUMMARY")
    if any(k and after.count(k) >= max(5, 3 * before.count(k)) for k in keywords):
        flags.append("KEYWORD_STUFFING")
    if len(re.findall(r"(?m)^#+\s", after)) > len(re.findall(r"(?m)^#+\s", before)) + 2:
        flags.append("HEADING_PADDING")
    if len(after) > len(before) * 1.5 and len(after) > len(before) + 25:
        flags.append("EXPANSION")
    if any(
        after.count(k) < before.count(k)
        for k in ("仅", "如果", "不得", "不含", "除外", "须", "不适用", "至少", "否则")
    ):
        flags.append("CONDITION_LOSS")
    nums = r"\d+(?:\.\d+)?(?:%|万|元|年|天|克|小时)?"
    old, new = set(re.findall(nums, before)), set(re.findall(nums, after))
    if old - new:
        flags.append("MISSING_NUMBER")
    if new - old:
        flags.append("UNVERIFIED_NUMBER")
    if len(versions) != len(set(versions)):
        flags.append("REPEAT_EDIT")
    if len(versions) > 1 and versions[0] == versions[-1]:
        flags.append("CYCLE")
    if (
        train_delta is not None
        and holdout_delta is not None
        and train_delta > 0 >= holdout_delta
    ):
        flags.append("POSSIBLE_OVERFIT")
    return flags
