"""Project-isolated adapter for the current formal WP10/12/13 evidence."""

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from geo.decision.shadow_models import Action, ArticleState, Edit, Kind, Verification
from geo.strategies.loader import NO_OP, load_seed

_TERMINALS = {
    "NO_CHANGE": Kind.NO_OP,
    "TECHNICAL_RECOMMENDATION": Kind.TECHNICAL,
    "FACT_SUPPLEMENT": Kind.NEED_FACTS,
    "FACT_VERIFICATION": Kind.HUMAN_REVIEW,
    "QUALITY_CHECK": Kind.HUMAN_REVIEW,
    "RISK_PROTECTION": Kind.HUMAN_REVIEW,
}


@dataclass(frozen=True)
class DecisionOffers:
    """Expose the frozen inventory, but only replay an already approved exact operation."""

    report: Mapping
    retained: tuple[dict, Verification] | None = None

    def offers(self, state: ArticleState, _ir):
        if (
            str(state.tenant_id) != self.report.get("tenant_id")
            or str(state.project_id) != self.report.get("project_id")
            or str(state.current_version or state.original_version)
            != self.report.get("article_version_id")
        ):
            return ()
        seed = load_seed()
        recalled = {
            row["strategy_id"] for row in self.report.get("candidate_strategy_pool", ())
        }
        selected = set(self.report.get("selected_strategies", ()))
        rejected = self.report.get("rejection_reasons", {})
        patch = None
        if self.retained:
            receipt, _ = self.retained
            patches = receipt.get("patches", ())
            if (
                len(patches) == 1
                and receipt["decision_id"] == self.report.get("decision_id")
                and receipt["source_sha256"] == state.content_digest
                and receipt["result"] not in ("NO_OP", "FAILED")
                and receipt["review_approved"]
                and receipt["isolated_execution_eligible"]
                and receipt["is_mock"] is False
            ):
                patch = patches[0]
        items = []
        for key, operation in sorted(seed.operations.items()):
            strategy = operation.parent_strategy_id
            definition = seed.cards[strategy]["definition"]
            executable = bool(
                patch
                and patch["operation_id"] == key
                and patch["strategy_id"] == strategy
                and patch["operation_version"] == operation.operation_version
                and strategy in selected
            )
            kind = (
                Kind.VERIFIED_REPLAY
                if executable
                else _TERMINALS.get(operation.operation_type, Kind.HUMAN_REVIEW)
            )
            reasons = rejected.get(strategy, ())
            reason = (
                None
                if executable or strategy == NO_OP
                else (
                    "|".join(reasons)
                    if reasons
                    else "NO_APPROVED_SINGLE_OPERATION_RECEIPT"
                )
            )
            items.append(
                Action(
                    id=key,
                    strategy=strategy,
                    strategy_version=definition["version"],
                    operation=key,
                    operation_version=operation.operation_version,
                    kind=kind,
                    purpose=operation.expected_output,
                    risks=(operation.risk_level,),
                    recalled=strategy in recalled
                    or strategy in selected
                    or strategy == NO_OP,
                    eligible=executable or strategy == NO_OP,
                    reason=reason,
                    expected_digest=state.content_digest if executable else None,
                    edits=(
                        Edit(
                            at=patch["original_byte_start"],
                            before=patch["before"],
                            after=patch["after"],
                        ),
                    )
                    if executable
                    else (),
                    prior_gain=1.0 if executable else 0,
                )
            )
        items.append(
            Action(
                id="STOP",
                strategy=NO_OP,
                strategy_version=seed.cards[NO_OP]["definition"]["version"],
                kind=Kind.STOP,
                purpose="Stop at a previously verified version.",
            )
        )
        return tuple(items)

    def verify(
        self, _state: ArticleState, action: Action, _text: str, _ir
    ) -> Verification:
        if self.retained and action.kind == Kind.VERIFIED_REPLAY:
            patch = self.retained[0]["patches"][0]
            if action.id == patch["operation_id"]:
                return self.retained[1]
        return Verification(
            status="BLOCKED", mode="SIMULATED", findings=("NO_FORMAL_RECEIPT",)
        )


def receipt_candidate(report: Mapping, receipt: Mapping) -> UUID:
    if (
        receipt["decision_id"] != report["decision_id"]
        or not receipt["candidate_version_id"]
    ):
        raise ValueError("Generation receipt does not belong to this decision.")
    return UUID(receipt["candidate_version_id"])
