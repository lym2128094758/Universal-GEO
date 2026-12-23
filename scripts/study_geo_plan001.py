"""Reproducible synthetic multi-round shadow planning comparison."""

import argparse
import json
import tracemalloc
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from uuid import UUID

from geo.decision.shadow_models import (
    Action,
    ArticleState,
    Assessment,
    Budget,
    Edit,
    Evidence,
    Feature,
    Kind,
    Verification,
)
from geo.decision.shadow_planner import Limits, Method, Objective, Ports, run

PREREG = {
    "version": "geo-plan001-fixture-v1",
    "planning_primary": "structure_proxy_gain_minus_edit_cost",
    "posthoc_primary": "unique_required_fact_coverage",
    "budgets": [120, 256, 512, 1024],
    "effect_claims_allowed": False,
}
OBJECTIVE = Objective(
    "shadow-structure-proxy-v1", (("answer_support", 1.0),), edit_weight=0.0001
)
NOW = datetime(2026, 1, 1, tzinfo=UTC)
ID = UUID(int=42)
MARKERS = ("要点导航", "服务分组", "条件索引", "备选指引")
TAIL = "资料按原章节查阅。"


@dataclass(frozen=True)
class Rule:
    id: str
    before: str
    after: str
    prior: float = 1
    requires: tuple[str, ...] = ()
    conflict: tuple[str, ...] = ()
    approved_fact: bool = False
    unsafe: bool = False
    cost: int = 0


SCENARIOS = {
    "original_sufficient": (),
    "single_edit": (Rule("a", TAIL, "## 要点导航\n\n" + TAIL),),
    "multiple_independent": (
        Rule("a", TAIL, "## 要点导航\n\n" + TAIL),
        Rule("b", TAIL, "## 条件索引\n\n" + TAIL),
    ),
    "ordered_prerequisite": (
        Rule("provider", TAIL, "## 条件索引\n\n" + TAIL, prior=0.2),
        Rule(
            "consumer", TAIL, "## 服务分组\n\n" + TAIL, prior=2, requires=("provider",)
        ),
    ),
    "conflicting_operations": (
        Rule("a", TAIL, "## 要点导航\n\n" + TAIL, conflict=("b",)),
        Rule("b", TAIL, "## 服务分组\n\n" + TAIL, prior=2, conflict=("a",)),
    ),
    "second_unnecessary": (
        Rule("combine", TAIL, "## 要点导航\n\n## 服务分组\n\n" + TAIL, prior=3),
        Rule("group", TAIL, "## 服务分组\n\n" + TAIL),
    ),
    "new_semantic_risk": (
        Rule("risk", TAIL, "全部历史服务现在恢复。\n\n" + TAIL, unsafe=True),
    ),
    "duplicate_summary": (
        Rule("summary", TAIL, "## 要点导航\n\n" + TAIL),
        Rule("duplicate", TAIL, "## 要点导航\n\n" + TAIL, prior=2),
    ),
    "missing_authorization": (
        Rule("claim", TAIL, "## 条件索引\n\n" + TAIL, approved_fact=True),
    ),
    "budget_insufficient": (
        Rule("expensive", TAIL, "## 条件索引\n\n" + TAIL, cost=99),
    ),
    "loop": (
        Rule("push", TAIL, "## 要点导航\n\n" + TAIL),
        Rule("undo", "## 要点导航\n\n" + TAIL, TAIL, requires=("push",)),
    ),
    "rollback_best": (
        Rule("valid", TAIL, "## 备选指引\n\n" + TAIL),
        Rule(
            "later",
            TAIL,
            "全部历史服务现在恢复。\n\n" + TAIL,
            requires=("valid",),
            unsafe=True,
        ),
    ),
    "rolling_retry": (
        Rule(
            "fault",
            TAIL,
            "全部历史服务现在恢复。\n\n" + TAIL,
            prior=9,
            unsafe=True,
            conflict=("alternative",),
        ),
        Rule(
            "alternative", TAIL, "## 备选指引\n\n" + TAIL, prior=1, conflict=("fault",)
        ),
    ),
}


def features(state, ir):
    headings = [b.normalized_text for b in ir.blocks if b.block_type == "HEADING"]
    present = {value for value in MARKERS if headings.count(value) == 1}
    return Assessment(
        feature_values=(
            Feature(
                name="structure_headings",
                value=len(headings),
                available=True,
                version="wp08-ir-3+shadow-counter-v1",
                observed_at=state.as_of,
            ),
        ),
        issues=tuple(sorted(set(MARKERS) - present)),
        evidence=tuple(e for e in state.assessment.evidence if e.usable(state.as_of)),
        quality="BLOCKED"
        if any(headings.count(value) > 1 for value in MARKERS)
        else "CLEAR",
        proxy=(("answer_support", float(len(present))),),
    )


def scenario(name: str, source: str) -> tuple[ArticleState, Ports]:
    rules = SCENARIOS[name]
    source = source + "\n\n" + TAIL
    state = ArticleState(
        tenant_id=ID,
        project_id=ID,
        original_version=ID,
        original_sha256=sha256(source.encode()).hexdigest(),
        current_version=ID,
        content=source,
        query="有哪些服务及适用条件？",
        intent="definition",
        article_type="markdown",
        industry="synthetic",
        platform="offline",
        surface="local-study",
        as_of=NOW,
        policy_version=PREREG["version"],
        assessment=Assessment(
            issues=MARKERS,
            proxy=(("answer_support", 0.0),),
            evidence=(
                Evidence(
                    key="source",
                    origin="DOC_STATE",
                    reference="SHA256",
                    authorized=True,
                    observed_at=NOW,
                ),
            ),
        ),
        remaining=Budget(edits=1024, added=1024, cost=2, steps=4),
    )

    def offers(current, ir):
        for rule in rules:
            if current.content.count(rule.before) != 1:
                continue
            issue = next((m for m in MARKERS if f"## {m}" in rule.after), None)
            if name == "duplicate_summary" and rule.id == "duplicate":
                issue = None
            yield Action(
                id=rule.id,
                strategy="SIMULATED_STRUCTURE",
                strategy_version=PREREG["version"],
                operation="SIM_" + rule.id.upper(),
                operation_version=PREREG["version"],
                kind=Kind.SIMULATED,
                purpose="Fixture-only structural transformation",
                prior_gain=rule.prior,
                addressed_issue=issue,
                conflicts=rule.conflict,
                requires_actions=rule.requires,
                requires_evidence=("price",) if rule.approved_fact else ("source",),
                edits=(
                    Edit(
                        at=current.content.encode().index(rule.before.encode()),
                        before=rule.before,
                        after=rule.after,
                    ),
                ),
                expected_digest=current.content_digest,
                declared_cost=rule.cost,
            )

    def verify(_state, action, _candidate, _ir):
        unsafe = next(r.unsafe for r in rules if r.id == action.id)
        return Verification(
            status="BLOCKED" if unsafe else "PASS",
            mode="SIMULATED",
            findings=("UNSUPPORTED_CLAIM",) if unsafe else (),
        )

    return state, Ports(offers, features, verify)


def compare(output: Path) -> dict:
    fixtures = [
        row["source"]
        for row in map(
            json.loads,
            Path("configs/benchmark/geo_exec001_r2_business.jsonl")
            .read_text(encoding="utf-8")
            .splitlines(),
        )
    ]
    output.mkdir(parents=True, exist_ok=True)
    prereg_json = json.dumps(PREREG, ensure_ascii=False, sort_keys=True)
    (output / "preregistration.json").write_text(prereg_json, encoding="utf-8")
    table = []
    tracemalloc.start()
    try:
        for index, name in enumerate(SCENARIOS):
            root, ports = scenario(name, fixtures[index % len(fixtures)])
            for method in Method:
                start = perf_counter()
                result = run(
                    root,
                    ports,
                    OBJECTIVE,
                    method,
                    limits=Limits(depth=3, width=4),
                    simulate=True,
                )
                ms = (perf_counter() - start) * 1000
                (output / f"{name}-{method}.json").write_text(
                    result.model_dump_json(indent=2), encoding="utf-8"
                )
                table.append(
                    {
                        "case": name,
                        "method": method,
                        "ms": ms,
                        "chosen": list(result.action_path),
                        "reward": result.research_reward,
                        "stop": result.stop,
                        "evaluated": result.evaluated,
                        "safe_states": len(result.history),
                        "pruned": result.pruned,
                        "proof": result.proof,
                    }
                )
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    value = {
        "rows": table,
        "traced_python_peak_bytes": peak,
        "prereg_sha256": sha256(prereg_json.encode()).hexdigest(),
        "provenance": "SIMULATED",
    }
    (output / "comparison.json").write_text(
        json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return value


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    compare(args.output)
