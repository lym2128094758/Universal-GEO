"""Optional stricter verification port for isolated state transitions."""

from collections.abc import Callable

from geo.decision.shadow_models import Action, ArticleState, Verification
from geo.document_processing.ir import DocumentIR
from geo.verification.independent_shadow import audit


def require_independent(
    verifier: Callable[[ArticleState, Action, str, DocumentIR], Verification],
) -> Callable[[ArticleState, Action, str, DocumentIR], Verification]:
    def check(
        state: ArticleState, action: Action, candidate: str, ir: DocumentIR
    ) -> Verification:
        formal = verifier(state, action, candidate, ir)
        if formal.status != "PASS":
            return formal
        checked = audit(state.content.encode(), candidate.encode())
        if checked["status"] == "PASS":
            return formal
        codes = tuple(sorted({finding["code"] for finding in checked["findings"]}))
        return formal.model_copy(
            update={
                "status": "BLOCKED" if checked["status"] == "BLOCKED" else "REVIEW",
                "findings": (*formal.findings, *(codes or ("INDEPENDENT_UNKNOWN",))),
            }
        )

    return check
