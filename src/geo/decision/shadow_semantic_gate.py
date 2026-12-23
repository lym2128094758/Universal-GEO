"""Optional stricter verification port for isolated state transitions."""

from collections.abc import Callable
from hashlib import sha256

from geo.decision.shadow_models import Action, ArticleState, Verification
from geo.document_processing.ir import DocumentIR
from geo.verification.independent_shadow import Evidence, IndependentNLIProvider, audit


def require_independent(
    verifier: Callable[[ArticleState, Action, str, DocumentIR], Verification],
    *,
    original: bytes | None = None,
    evidence: Callable[[ArticleState], tuple[Evidence, ...]] | None = None,
    nli: IndependentNLIProvider | None = None,
) -> Callable[[ArticleState, Action, str, DocumentIR], Verification]:
    def check(
        state: ArticleState, action: Action, candidate: str, ir: DocumentIR
    ) -> Verification:
        formal = verifier(state, action, candidate, ir)
        if formal.status != "PASS":
            return formal
        anchor = state.content.encode() if original is None else original
        pinned = getattr(state, "original_sha256", None)
        if pinned is not None and sha256(anchor).hexdigest() != pinned:
            return formal.model_copy(
                update={
                    "status": "BLOCKED",
                    "findings": (*formal.findings, "INDEPENDENT_ANCHOR_MISMATCH"),
                }
            )
        current_evidence = evidence(state) if evidence else ()
        checked = audit(
            anchor,
            candidate.encode(),
            facts=current_evidence,
            as_of=state.as_of if evidence else None,
            nli=nli,
        )
        if checked["nli"]["status"] == "ERROR":
            raise RuntimeError("Independent NLI failed during planning.")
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
