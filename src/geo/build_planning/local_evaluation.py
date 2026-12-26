"""Versioned local evidence evaluation for the isolated workbench."""

import json
import re
from collections import Counter
from hashlib import sha256
from statistics import fmean

from geo.application.hybrid_retrieval import TOKENIZER_VERSION, tokenize
from geo.build_planning.metric_registry import VERSION as METRIC_REGISTRY_VERSION
from geo.experiments.r1_gain import GUARD, PRONOUN, terms
from geo.verification.evidence_alignment import lexical_form, propositions

VERSION = "geo-local-evidence-v2"
PREDICTION_VERSION = "geo-query-action-heuristic-v1"
BUDGETS = (120, 256, 512, 1024, 2048)
SELECTION_BUDGET = 256


def _hash(text):
    return sha256(text.encode()).hexdigest()


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _mean(values):
    observed = [value for value in values if value is not None]
    return fmean(observed) if observed else None


def _claims(document):
    return [
        (clause, key)
        for clause in propositions(document)
        if (key := lexical_form(clause))
    ]


def unbound_query_insertions(original, candidate, queries, approved=()):
    """Detect new literal questions that are not a grounded question/answer pair."""

    def unbound(document, allowed):
        hits = Counter()
        lines = document.splitlines()
        for index, line in enumerate(lines):
            clean = re.sub(r"^#{1,6}[ \t]+", "", line.strip())
            question = clean.removeprefix("问：").strip()
            if question not in interrogatives:
                continue
            next_line = lines[index + 1].strip() if index + 1 < len(lines) else ""
            answer = next_line.removeprefix("答：").strip()
            claims = {key for _, key in _claims(answer)}
            if not (
                clean.startswith("问：")
                and next_line.startswith("答：")
                and claims
                and claims <= allowed
            ):
                hits[question] += 1
        return hits

    if candidate == original:
        return 0
    interrogatives = {
        query for query in queries if query.endswith(("？", "?")) and query in candidate
    }
    if not interrogatives:
        return 0
    supported = {key for body in (original, *approved) for _, key in _claims(body)}
    return sum((unbound(candidate, supported) - unbound(original, supported)).values())


class LocalEvidence:
    """Original-source query references are computed once and held across rounds."""

    def __init__(self, source, queries, approved=()):
        self.source = source
        self.digest = _hash(source)
        self.source_claims = dict.fromkeys(key for _, key in _claims(source)).keys()
        self.guards = {key for key in self.source_claims if GUARD.search(key)}
        self.approved_sources = tuple(approved)
        self.approved = {
            key for passage in self.approved_sources for _, key in _claims(passage)
        }
        self.queries = tuple(dict.fromkeys(queries))
        query_terms = [terms(query) for query in self.queries]
        self.reference = [set() for _ in self.queries]
        for claim in self.source_claims | self.approved:
            tokens = terms(claim)
            for query, references in zip(query_terms, self.reference, strict=True):
                if len(tokens & query) >= 2:
                    references.add(claim)
        self.scope_id = _hash(
            json.dumps(
                [
                    self.digest,
                    list(zip(self.queries, map(sorted, self.reference), strict=True)),
                    TOKENIZER_VERSION,
                    BUDGETS,
                ],
                ensure_ascii=False,
            )
        )
        self.original = self.observe(source)

    def observe(self, document):
        claims = _claims(document)
        known = Counter(key for _, key in claims)
        window = {budget: set() for budget in BUDGETS}
        used = 0
        for line in document.splitlines(keepends=True):
            position = 0
            for clause, key in _claims(line):
                end = line.index(clause, position) + len(clause)
                used += len(tokenize(line[position:end]))
                position = end
                for budget in BUDGETS:
                    if used <= budget:
                        window[budget].add(key)
            used += len(tokenize(line[position:]))
            if used > BUDGETS[-1]:
                break
        query_rows = []
        for query, reference in zip(self.queries, self.reference, strict=True):
            relevant = reference & known.keys()
            total = len(reference)
            query_rows.append(
                {
                    "query": query,
                    "coverage": _ratio(len(relevant), total),
                    "required_unique_evidence": total,
                    "covered_unique_evidence": len(relevant),
                    "extractable_without_initial_pronoun": _ratio(
                        sum(not PRONOUN.search(key) for key in relevant), total
                    ),
                    "token_coverage": {
                        str(b): _ratio(len(reference & window[b]), total)
                        for b in BUDGETS
                    },
                }
            )
        metrics = {
            "exact_or_normalized_source_retention": _ratio(
                len(self.source_claims & known.keys()), len(self.source_claims)
            ),
            "original_condition_retention": _ratio(
                len(self.guards & known.keys()), len(self.guards)
            ),
            "authorized_evidence_coverage": _ratio(
                len(self.approved & known.keys()), len(self.approved)
            ),
            "query_evidence_coverage": _mean(r["coverage"] for r in query_rows),
            "extractable_coverage": _mean(
                r["extractable_without_initial_pronoun"] for r in query_rows
            ),
            "repeated_claim_fraction": _ratio(len(claims) - len(known), len(claims)),
            "budget_coverage": {
                str(b): _mean(r["token_coverage"][str(b)] for r in query_rows)
                for b in BUDGETS
            },
        }
        return metrics, query_rows

    def compare(
        self, document, *, verdict, edit_characters=0, attempted_edit_characters=0
    ):
        if verdict not in ("PASS", "REVIEW_REQUIRED", "BLOCKED"):
            raise ValueError("unrecognized verification verdict")
        same = document == self.source
        base, baseline_queries = self.original
        current, queries = self.original if same else self.observe(document)
        missing = [
            key
            for key in (
                "query_evidence_coverage",
                "extractable_coverage",
                "authorized_evidence_coverage",
                "original_condition_retention",
            )
            if current[key] is None or base[key] is None
        ]
        mask = {
            "paired_dimensions": sorted(
                key
                for key in base
                if key != "budget_coverage"
                and base[key] is not None
                and current[key] is not None
            ),
            "paired_budgets": [
                b
                for b in base["budget_coverage"]
                if base["budget_coverage"][b] is not None
                and current["budget_coverage"][b] is not None
            ],
            "paired_queries": [
                a["coverage"] is not None and b["coverage"] is not None
                for a, b in zip(baseline_queries, queries, strict=True)
            ],
        }
        width = str(SELECTION_BUDGET)
        comparable = (
            base["budget_coverage"][width] is not None
            and current["budget_coverage"][width] is not None
            and base["query_evidence_coverage"] is not None
            and current["query_evidence_coverage"] is not None
            and all(
                (a["coverage"] is None) == (b["coverage"] is None)
                for a, b in zip(baseline_queries, queries, strict=True)
            )
        )
        score = None
        status = verdict
        if verdict == "PASS":
            if same:
                score, status = 0.0, "NO_OP"
            elif unbound_query_insertions(
                self.source, document, self.queries, self.approved_sources
            ):
                status = "QUERY_LEAKAGE"
            elif not comparable:
                status = "UNOBSERVED"
            elif any(
                prior["coverage"] is not None
                and updated["coverage"] < prior["coverage"]
                for prior, updated in zip(baseline_queries, queries, strict=True)
            ):
                status = "QUERY_REGRESSION"
            else:
                # One preregistered local selection measure. Other values remain diagnostics.
                score = (
                    current["budget_coverage"][width] - base["budget_coverage"][width]
                )
                status = "COMPARABLE"
        return {
            "version": VERSION,
            "metric_registry": METRIC_REGISTRY_VERSION,
            "observation_mask": mask,
            "source_sha256": self.digest,
            "scope_id": self.scope_id,
            "candidate_sha256": _hash(document),
            "status": status,
            "verified": verdict,
            "score": score,
            "selection_metric": "query_evidence_coverage_at_256_retrieval_tokens",
            "tokenizer": TOKENIZER_VERSION,
            "measured_scope": "LOCAL_TEXT",
            "base": base,
            "current": current,
            "queries": queries,
            "baseline_queries": baseline_queries,
            "missing": missing,
            "cost": {
                "kept_path_edit_characters": edit_characters,
                "attempted_edit_characters": attempted_edit_characters,
                "model_calls": 0,
            },
            "unobserved": {
                key: None
                for key in (
                    "sentence_semantic_readability",
                    "document_semantic_readability",
                    "bm25_retrieval_delta",
                    "dense_retrieval_delta",
                    "rrf_retrieval_delta",
                    "reranking_delta",
                    "model_answer_adoption",
                    "citation",
                    "brand",
                    "model_call_cost",
                    "long_term_stability",
                )
            },
            "actual_cost": None,
            "observed_platform": None,
            "causal_gain": None,
        }


def better_checkpoint(candidate, incumbent):
    """Never choose a blocked, unmeasured, degraded or more expensive tie."""
    if (candidate["version"], candidate["scope_id"]) != (
        incumbent["version"],
        incumbent["scope_id"],
    ):
        raise ValueError("cannot rank checkpoints with different observation scopes")
    if (
        candidate.get("observation_mask") != incumbent.get("observation_mask")
        or candidate.get("missing") != incumbent.get("missing")
        or candidate.get("verified", "PASS") != "PASS"
    ):
        return False
    left, right = candidate["score"], incumbent["score"]
    if left is None:
        return False
    if right is None or left > right:
        return True
    return left == right and (
        candidate["cost"]["kept_path_edit_characters"]
        < incumbent["cost"]["kept_path_edit_characters"]
    )
