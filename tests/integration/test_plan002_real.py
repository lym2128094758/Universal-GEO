"""Drive real API approvals and WP12/WP13 against fictional retained articles."""

import json
import os
import sys
from pathlib import Path
from time import perf_counter
from uuid import UUID

from test_geo_exec001_pipeline import actor, execute, setup

from geo.decision.plan002_state import load_context, measure, net_gain, slices
from geo.document_processing.ir import parse_document
from geo.experiments.local_pilot_retrieval import rank
from geo.verification.plan002_layout import proven_layout

sys.path.insert(0, str(Path("scripts").resolve()))
from plan002_articles import articles

_ = actor


def read_metrics(wp04, version, raw, row, encode, tokenizer_hash):
    ir = parse_document(
        raw.encode(),
        "markdown",
        version_id=UUID(version),
        tenant_id=wp04.tenants[0],
        source_uri="plan002:retained",
        parser_version="wp08-ir-3",
    )
    chunks = slices(raw, ir, encode, "structure")
    docs = {str(i): raw[c.start : c.end] for i, c in enumerate(chunks)}
    ordered = [chunks[int(x["key"])] for x in rank(row["query"], docs, None)["bm25"]]
    context = load_context(raw, ordered, encode, 256, "sentence")
    return measure(
        raw,
        ir,
        row["facets"],
        context,
        version=version,
        comparison_scope=f"bm25:structure:sentence:256:{tokenizer_hash}",
    )


def decide(wp04, project, headers, article, key, profile, remaining):
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    submitted = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        headers=headers(key + "-diagnosis"),
        json=scope | {"diagnosis_config": {"parser_version": "wp08-ir-3"}},
    )
    if submitted.status_code != 200:
        return None, {"status": submitted.status_code, "detail": submitted.json()}
    diagnosis = submitted.json()
    start = wp04.client.post(
        "/optimization-runs",
        headers=headers(key + "-decision"),
        json=scope
        | {
            "feature_snapshot_id": diagnosis["diagnosis_id"],
            "optimization_mode": profile,
            "query_intent": "definition",
            "budget": {"steps": 1, "added_chars": remaining, "cost_cny_1e4": 1000},
        },
    )
    if start.status_code != 202:
        return None, {
            "status": start.status_code,
            "detail": start.json(),
            "diagnosis": diagnosis,
        }
    report = wp04.client.get(
        f"/optimization-runs/{start.json()['run_id']}", headers=wp04.headers()
    )
    assert report.status_code == 200, report.json()
    return report.json(), diagnosis


def run_article(wp04, actor, row, encode, tokenizer_hash):
    original = row["source"]
    key = row["id"]
    project, headers, article = setup(wp04, actor, key, original)
    current = original
    result = row | {"rounds": [], "tokenizer_sha256": tokenizer_hash}
    initial = read_metrics(
        wp04, article["version_id"], original, row, encode, tokenizer_hash
    )
    eligible = [(0.0, original, initial, 0)]
    result["original_metrics"] = initial
    costs = []
    remaining = 700
    for number in range(1, 4):
        start = perf_counter()
        round_key = f"{key}-{number}"
        offers = []
        picks = []
        for profile in ("SOURCE_PRESERVING", "KNOWLEDGE_ENHANCED"):
            report, diagnosis = decide(
                wp04, project, headers, article, round_key + profile, profile, remaining
            )
            offers.append(
                {"profile": profile, "report": report, "diagnosis": diagnosis}
            )
            if report and report["selected_strategies"]:
                picks.append((profile, report))
        observation = {
            "round": number,
            "before_version": article["version_id"],
            "offers": offers,
        }
        result["rounds"].append(observation)
        if not picks:
            result["stop"] = (
                "CONTINUATION_SOURCE_DENIED"
                if number > 1
                and any(item["diagnosis"].get("status") == 403 for item in offers)
                else "NO_APPROVABLE_STRATEGY"
            )
            break
        profile, report = picks[0]
        evidence = execute(wp04, round_key, report, headers)
        receipt, wp13 = evidence["receipt"], evidence["wp13"]
        assert not receipt["is_mock"] and not wp13["publication_eligible"]
        assert evidence["diff"]["before"] == current
        candidate = evidence["diff"]["after"]
        assert candidate != current
        ident = receipt["candidate_version_id"]
        metrics = read_metrics(wp04, ident, candidate, row, encode, tokenizer_hash)
        cost = sum(patch["amount"]["changed"] for patch in receipt["patches"]) / max(
            1, len(original)
        )
        observation.update(
            profile=profile,
            execution=evidence,
            metrics=metrics,
            elapsed_s=perf_counter() - start,
            edit_cost=cost,
        )
        independent = wp13["validators"].get("independent_shadow") or {}
        layout = (
            independent.get("status") == "REVIEW_REQUIRED"
            and [item["operation_id"] for item in receipt["patches"]]
            == ["ISO_AUDIENCE_LAYOUT_001"]
            and proven_layout(current.encode(), candidate.encode())
        )
        accepted = wp13["deterministic_status"] == "PASS" and (
            independent.get("status") == "PASS" or layout
        )
        gain = net_gain(initial, metrics, [*costs, cost], accepted=accepted)
        observation.update(
            independent_status=independent.get("status"),
            exact_layout_proof=layout,
            net_gain=gain,
        )
        if not accepted:
            result["stop"] = "INDEPENDENT_OR_WP13_GATE"
            break
        if (
            metrics["sha256"]
            in {item.get("metrics", {}).get("sha256") for item in result["rounds"][:-1]}
            or metrics["sha256"] == initial["sha256"]
        ):
            result["stop"] = "REPEATED_CONTENT"
            break
        costs.append(cost)
        remaining -= sum(patch["amount"]["added"] for patch in receipt["patches"])
        current = candidate
        if gain is not None and gain > 0:
            eligible.append((gain, candidate, metrics, len(costs)))
        article = article | {"version_id": ident}
    else:
        result["stop"] = "ROUND_LIMIT"

    def retained(metrics):
        ident = metrics["article_version"]
        response = wp04.client.get(
            f"/article-versions/{ident}/integrity",
            headers=headers(key + "-final-integrity"),
        )
        return (
            response.status_code == 200
            and response.json()["retention"]["content_sha256"] == metrics["sha256"]
        )

    can_return = retained(initial)
    best = eligible[0]
    if not can_return:
        result["stop"] = "ORIGINAL_UNAVAILABLE"
    else:
        for item in sorted(eligible, key=lambda x: (-x[0], x[3])):
            if item[3] == 0 or retained(item[2]):
                best = item
                break
    return result | {
        "original_current_access": can_return,
        "accepted_rounds": len(costs),
        "selected_rounds": best[3],
        "final": best[1] if can_return else None,
        "terminal_metrics": best[2],
        "terminal_net_gain": best[0],
        "platform_gain": None,
        "causal_gain": None,
        "exploration_prob": None,
    }


def test_plan002_real_retained_article_cohort(wp04, actor, tmp_path):
    from hashlib import sha256

    from tokenizers import Tokenizer

    cache = Path(os.environ["USERPROFILE"]) / ".cache/huggingface/hub"
    tokenizers = list(
        cache.glob("models--gpahal--bge-m3-onnx-int8/snapshots/*/tokenizer.json")
    )
    # Development CI uses a deterministic per-character tokenizer with explicit provenance.
    if tokenizers:
        tokenizer = Tokenizer.from_file(str(tokenizers[0]))
        token_hash = sha256(tokenizers[0].read_bytes()).hexdigest()

        def encode(text):
            return tokenizer.encode(text, add_special_tokens=False).offsets
    else:
        token_hash = "unicode-codepoint-fallback"

        def encode(text):
            return [(i, i + 1) for i in range(len(text))]

    out = Path(os.getenv("GEO_PLAN002_OUTPUT", str(tmp_path)))
    out.mkdir(parents=True, exist_ok=True)
    fixtures = list(articles())
    assert (
        len(fixtures) == 18 and sum(len(x["source"]) >= 10_000 for x in fixtures) == 6
    )
    for row in fixtures:
        result = run_article(wp04, actor, row, encode, token_hash)
        assert result["rounds"]
        (out / f"{row['id']}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf8",
        )
