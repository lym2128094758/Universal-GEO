"""WP10 observations and operation eligibility for the isolated R1 contract."""

from dataclasses import replace
from uuid import UUID

from sqlalchemy import text

from geo.decision.solver_cpsat import Option
from geo.generation.open_slots import CONCLUSION, GENRES, RECIPES, target_for


def isolated(db, project: UUID) -> bool:
    return (
        db.scalar(
            text("""
            SELECT project_config @> jsonb_build_object(
                'isolated_unpublished',true,'geo_model_002_r1',true
            ) FROM geo_core.content_portfolios WHERE portfolio_id=:project
        """),
            {"project": project},
        )
        is True
    )


def observations(original, blocks, facts, query):
    observed = {"high_traffic": False}
    header = next((row for row in blocks if row["type"] == "TITLE"), None)
    raw = original.encode()
    if header and header["byte_start"] is not None:
        title = raw[header["byte_start"] : header["byte_end"]].decode()
        observed["protected_genre"] = bool(GENRES.search(title))
    # The original predicate incorrectly used the lead-window flag as both
    # document-wide existence and absence in the lead.
    observed["existing_conclusion"] = bool(CONCLUSION.search(original))
    for fact in facts:
        entity, quote = fact["entity_key"], fact["evidence_text"]
        if not entity or entity not in original or not quote:
            continue
        payload = fact["numeric_payload"]
        value = payload.get("value")
        if payload.get("attribute") == "verified_qa_fact" and isinstance(value, dict):
            if value.get("question") == query and quote not in original:
                observed["uncovered_subquery"] = True
        elif (
            payload.get("attribute") == "tier_AB_unique_fact" and quote not in original
        ):
            observed["unique_fact_gap"] = True
        elif payload.get("attribute") == "terminology_glossary" and isinstance(
            value, dict
        ):
            terms = (value.get("term"), value.get("alias"))
            if (
                all(
                    isinstance(term, str) and term and term in original
                    for term in terms
                )
                and terms[0] != terms[1]
            ):
                observed["terminology_conflict"] = True
    return observed


def operation_option(result, option: Option, blocks, raw, facts, format_ok, query):
    strategy = result["strategy_id"]
    recipe = RECIPES.get(strategy)
    reasons = result["rejection_reasons"]
    result["research_executor_available"] = bool(recipe and format_ok)
    if not recipe or not format_ok:
        reasons.append("R1_OPERATION_UNAVAILABLE")
        result["planning_eligible"] = False
        return replace(option, eligible=False)
    relevant = [
        fact
        for fact in facts
        if str(fact["claim_id"]) in result["authorized_fact_ids"]
        and fact["numeric_payload"].get("attribute") == recipe.fact_type
        and fact["evidence_text"]
    ]
    if strategy == "STR_CORE_0003":
        relevant = [
            fact
            for fact in relevant
            if isinstance(value := fact["numeric_payload"].get("value"), dict)
            and value.get("question") == query
        ]
    if strategy != "STR_CORE_0015" and recipe.fact_type:
        source = raw.decode()
        relevant = [fact for fact in relevant if fact["evidence_text"] not in source]
    if recipe.fact_type and len(relevant) != 1:
        reasons.append("R1_UNIQUE_AUTHORIZED_FACT_REQUIRED")
    fact = relevant[0] if len(relevant) == 1 else None
    target = target_for(strategy, blocks, raw, fact)
    if target is None:
        reasons.append("R1_NO_SAFE_BOUND_TARGET")
    if (
        strategy == "STR_CORE_0001"
        and target
        and not CONCLUSION.search(raw[target["byte_end"] :].decode())
    ):
        reasons.append("R1_NO_CONCLUSION_AFTER_LEAD")
    if result["lifecycle"] != "S2_CANDIDATE_DSL":
        reasons.append("R1_ISOLATED_LIFECYCLE_GUARD")
    eligible = option.eligible and not reasons
    result["planning_eligible"] = eligible
    result["target_block_ids"] = [target["block_id"]] if target else []
    result["authorized_fact_ids"] = [str(fact["claim_id"])] if fact else []
    if target is None:
        return replace(option, eligible=False)
    length = len(raw.decode())
    excerpt = raw[target["byte_start"] : target["byte_end"]].decode()
    sizes = {
        "OP_01A": 104,
        "OP_02B": 240,
        "OP_03B": 82,
        "OP_09C": 42,
        "OP_10A": 54,
        "OP_11B": 48,
        "OP_13B": 54,
        "OP_14A": 84,
        "OP_15C": 28,
    }
    budget_chars = min(
        sizes[recipe.operation],
        max(30, len(excerpt) + 36) if recipe.action == "replace" else 240,
        length * option.edit // 10000,
    )
    edit = (budget_chars * 10000 + length - 1) // length if length else 0
    result["r1_changed_cap"] = budget_chars
    added = min(option.added, budget_chars)
    if not budget_chars or (recipe.action == "insert_after" and added < 12):
        reasons.append("R1_BLOCK_BUDGET")
        eligible = False
        result["planning_eligible"] = False
    return replace(option, edit=min(edit, option.edit), added=added, eligible=eligible)
