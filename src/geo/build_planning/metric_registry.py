"""Versioned evidence requirements for six classes of GEO gain."""

VERSION = "geo-gain-registry-v1"

_METRICS = (
    (
        "predicted",
        "query_action_priority",
        "PLAN_BEFORE_EXECUTION",
        "versioned operations, grants, query, and predicted cost",
    ),
    (
        "local",
        "query_evidence_coverage_at_256_retrieval_tokens",
        "VERIFIED_LOCAL_DOCUMENT",
        "paired original and candidate, fixed query evidence, actual editing characters",
    ),
    (
        "model_answer",
        "answer_adoption_and_support",
        "MEASURED_MODEL_ANSWER",
        "paired prompts and model version, logged answers, and evidence labels",
    ),
    (
        "platform",
        "observed_platform_citation",
        "OBSERVED_PLATFORM",
        "paired snapshots from the named platform and observation windows",
    ),
    (
        "causal",
        "causal_lift",
        "IDENTIFIED_CAUSAL_EFFECT",
        "auditable allocation, comparison units, time windows, and identification assumptions",
    ),
    (
        "business",
        "real_business_outcome",
        "OBSERVED_BUSINESS",
        "authorized settlement or conversion observations with attributable costs",
    ),
)


def registry():
    return {
        "version": VERSION,
        "metrics": [
            {"class": group, "metric": metric, "evidence": evidence, "requires": proof}
            for group, metric, evidence, proof in _METRICS
        ],
        "missing": None,
        "selection": "local",
        "experimental_weights_enabled": False,
    }
