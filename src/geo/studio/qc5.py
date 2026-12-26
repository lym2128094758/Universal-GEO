"""Read-only quality gates and independent reanalysis for frozen Studio experiments.

No text, gold phrases or authorization tokens are included in a quality report.
Lexical tests flag candidates for human review, never confer a gold label.
"""

import re
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from math import fsum, isclose, isfinite
from random import Random
from statistics import median, stdev

from pydantic import Field

from geo.build_lab.contracts import Experiment
from geo.build_lab.stages import question
from geo.experiments.design import Strict
from geo.experiments.provenance import digest

VERSION = "qc5-v1"
BOUNDED = {
    "evidence_coverage",
    "target_rr",
    "safe_rate",
    "mock_selection",
    "position_bias",
}


class Policy(Strict):
    """Prespecify before observing results. These are screening heuristics."""

    near_jaccard: float = Field(default=0.75, gt=0, le=1)
    max_industry_share: float = Field(default=0.80, gt=0, le=1)
    extreme_share: float = Field(default=0.90, gt=0.5, le=1)
    min_extreme_families: int = Field(default=4, ge=2)
    template_families: int = Field(default=3, ge=2)
    min_near_chars: int = Field(default=20, ge=4)


def _norm(text):
    return re.sub(
        r"[\s\u200b-\u200d\ufeff]+", "", unicodedata.normalize("NFKC", text).casefold()
    )


def _grams(text, n=2):
    return {text[i : i + n] for i in range(len(text) - n + 1)} or (
        {text} if text else set()
    )


def _documents(f):
    yield "target", f.article
    for key, value in f.versions.items():
        yield "candidate/" + key, value
    for key, value in f.competitors.items():
        yield "competitor/" + key, value
    for arm, peers in f.co_versions.items():
        for key, value in peers.items():
            yield f"competitor/{arm}/{key}", value


def _duplicates(exp, links, policy, alert):
    # Collapse identical copies before comparing shingles. A project can present
    # the same target in every other family's candidate pool.
    owners = defaultdict(list)
    documents = {}
    for f in exp.families:
        for role, raw in _documents(f):
            clean = _norm(raw)
            if not clean:
                alert("EMPTY_AFTER_CLEANING", [f.id], block=True, role=role)
            stamp = digest(clean)
            owners[stamp].append((f.id, role, f.partition))
            documents[stamp] = clean
    grams = {
        k: _grams(v, 4) for k, v in documents.items() if len(v) >= policy.min_near_chars
    }
    for stamp, unit in owners.items():
        targets = [i for i, role, _ in unit if role == "target"]
        if len(targets) > 1:
            alert("DUPLICATE_FAMILY", targets, block=True)
        if len({part for _, _, part in unit}) > 1:
            alert("PARTITION_LEAK", sorted({i for i, _, _ in unit}), block=True)
        for i, role, _ in unit:
            if role.startswith("competitor/") and i in targets:
                alert("SELF_COMPETITOR", [i], block=True, role=role)
            if role.startswith("competitor/"):
                for j in targets:
                    date, other = (
                        links.get(i, {}).get("date"),
                        links.get(j, {}).get("date"),
                    )
                    if date and other and date < other and links[i].get("cohort"):
                        alert("FUTURE_COMPETITOR", [i, j], block=True, role=role)
    for a, b in combinations(grams, 2):
        left, right = grams[a], grams[b]
        if min(len(left), len(right)) < policy.near_jaccard * max(
            len(left), len(right)
        ):
            continue
        common = len(left & right)
        similarity = common / (len(left) + len(right) - common)
        if similarity < policy.near_jaccard:
            continue
        one, two = owners[a], owners[b]
        if {p for _, _, p in one} != {p for _, _, p in two}:
            alert(
                "NEAR_PARTITION_LEAK",
                sorted({i for i, _, _ in one + two}),
                block=True,
                jaccard=similarity,
            )
        ids = [i for i, role, _ in one + two if role == "target"]
        if len(set(ids)) >= 2:
            alert("NEAR_DUPLICATE_FAMILY", sorted(set(ids)), jaccard=similarity)
        # A competing source nearly identical to a different target is expected
        # in a shared pool. Only flag it if it nearly copies its own target.
        for group, other in ((one, two), (two, one)):
            target_ids = {i for i, role, _ in group if role == "target"}
            for i, role, _ in other:
                if role.startswith("competitor/") and i in target_ids:
                    alert("NEAR_SELF_COMPETITOR", [i], role=role, jaccard=similarity)
    return len(documents)


def _sample(f, q, phrases, alert):
    query = _norm(q.text)
    if (
        len(query) < 4
        or len(query) > 120
        or re.search(r"(.)\1{4}|\{\{|\[.+?\]|<[^>]*>|请根据(上述|下列|给定)", query)
    ):
        alert("QUERY_FORM", [f.id], q.id)
    if not query:
        alert("EMPTY_QUERY", [f.id], q.id, block=True)
    words = _grams(query.rstrip("？?。!！"))
    linked = set()
    seen, leaked, repeated = [], 0, 0
    for term in q.gold:
        key = _norm(term)
        if not key:
            alert("EMPTY_GOLD", [f.id], q.id, block=True)
            continue
        if key in query and (len(key) >= 2 or key.isdigit()):
            leaked += 1
        matches = [i for i, p in enumerate(phrases) if key in p]
        if not matches:  # A labeled span may straddle a sentence boundary.
            if key not in "".join(phrases):
                alert("EVIDENCE_NOT_FOUND", [f.id], q.id, block=True)
            else:
                alert("CROSS_SENTENCE_GOLD", [f.id], q.id)
        if len(matches) > 1:
            repeated += 1
        linked.update(matches)
        seen.append(key)
    if leaked:
        alert("ANSWER_IN_QUERY", [f.id], q.id, leaked=leaked)
    if repeated or any(a in b or b in a for a, b in combinations(seen, 2)):
        alert("REDUNDANT_EVIDENCE", [f.id], q.id, repeated=repeated)
    if not q.gold:
        alert("MISSING_GOLD", [f.id], q.id)
    support = None
    if linked and words:
        spans = set().union(*(_grams(phrases[i]) for i in linked))
        support = len(words & spans) / len(words)
        if not support:
            alert("NO_LEXICAL_LINK", [f.id], q.id)
    difficulty = (
        "UNKNOWN"
        if support is None
        else "MULTI_SPAN"
        if len(linked) > 1
        else "LOW_OVERLAP"
        if support < 0.25
        else "DIRECT"
    )
    return {
        "family": f.id,
        "query_id": q.id,
        "partition": f.partition,
        "gold_source": q.gold_source,
        "gold_count": len(q.gold) if q.gold else None,
        "evidence_sentences": len(linked) if q.gold else None,
        "lexical_overlap": support,
        "difficulty": difficulty,
        "gold_span_check": "MATCH"
        if seen
        and len(seen) == len(q.gold)
        and all(k in "".join(phrases) for k in seen)
        else "UNKNOWN",
        "semantic_sufficiency": "NOT_REVIEWED",
    }


def _extremes(exp, rows, policy, alert):
    """Family-level endpoints, stratified by arm; unobserved values stay missing."""
    bins = defaultdict(lambda: defaultdict(list))
    units = {
        (f.id, q.id, a.id) for f in exp.selected for q in f.queries for a in exp.arms
    }
    seen = set()
    for r in rows:
        unit = (
            tuple(r.get(k) for k in ("family", "query_id", "arm"))
            if isinstance(r, dict)
            else ()
        )
        if (
            not all(isinstance(k, str) for k in unit)
            or unit not in units
            or unit in seen
        ):
            alert("INVALID_OBSERVATION_ID", [], block=True)
            continue
        seen.add(unit)
        for metric in sorted(BOUNDED):
            v = r.get(metric)
            if v is None:
                continue
            if type(v) not in (int, float) or not 0 <= v <= 1:
                alert(
                    "INVALID_PROPORTION",
                    [unit[0]],
                    unit[1],
                    block=True,
                    arm=unit[2],
                    metric=metric,
                )
                continue
            bins[metric, unit[2]][unit[0]].append(v)
    if units - seen:
        alert("MISSING_OBSERVATIONS", [], block=True, missing=len(units - seen))
    extremes = []
    for (metric, arm), groups in sorted(bins.items()):
        values = [fsum(g) / len(g) for g in groups.values()]
        item = {
            "metric": metric,
            "arm": arm,
            "families": len(values),
            "ceiling": values.count(1) / len(values),
            "floor": values.count(0) / len(values),
        }
        extremes.append(item)
        for key in ("ceiling", "floor"):
            if (
                len(values) >= policy.min_extreme_families
                and item[key] >= policy.extreme_share
            ):
                alert(
                    key.upper(), sorted(groups), arm=arm, metric=metric, share=item[key]
                )
    return extremes


def quality(exp: Experiment, links=None, rows=None, *, policy=None):
    """Screen the whole manifest, including unselected partitions and all source roles."""
    exp = Experiment.model_validate(exp)
    limits = Policy.model_validate({} if policy is None else policy)
    links = links or {}
    issues = []

    def alert(code, families, query_id=None, *, block=False, **extra):
        issues.append(
            {
                "code": code,
                "severity": "BLOCKED" if block else "REVIEW",
                "families": families,
                "query_id": query_id,
                **extra,
            }
        )

    unique = _duplicates(exp, links, limits, alert)
    samples = []
    identical, templates, evidence = (
        defaultdict(list),
        defaultdict(set),
        defaultdict(list),
    )
    for f in exp.families:
        phrases = [p for p in re.split(r"(?<=[。！？!?；;])", _norm(f.article)) if p]
        evidence[_norm(f.evidence_id)].append(f.id)
        within = set()
        for q in f.queries:
            key = _norm(q.text)
            if key in within:
                alert("DUPLICATE_QUERY", [f.id], q.id, block=True)
            within.add(key)
            identical[key].append((f.id, f.partition))
            # A long verbatim question suffix across families often betrays
            # entity-substitution templates; short common endings are ignored.
            shape = re.sub(r"\d+(?:\.\d+)?", "#", key.rstrip("?!。"))
            if len(shape) >= 8:
                templates[shape[-8:]].add(f.id)
            samples.append(_sample(f, q, phrases, alert))
    for group in evidence.values():
        if len(group) > 1:
            alert("SHARED_EVIDENCE_ID", group)
    for group in identical.values():
        if len({p for _, p in group}) > 1:
            alert("SHARED_QUERY_ACROSS_SPLITS", sorted({i for i, _ in group}))
    for group in templates.values():
        if len(group) >= limits.template_families:
            alert("QUERY_TEMPLATE", sorted(group))
    industry = Counter(f.industry for f in exp.selected)
    if max(industry.values()) / len(exp.selected) > limits.max_industry_share:
        alert("INDUSTRY_CONCENTRATION", [f.id for f in exp.selected])
    if "未标注" in industry:
        alert(
            "UNKNOWN_INDUSTRY", [f.id for f in exp.selected if f.industry == "未标注"]
        )
    if len(exp.selected) < 2:
        alert("ONE_INDEPENDENT_UNIT", [f.id for f in exp.selected])
    extremes = _extremes(exp, rows, limits, alert) if rows is not None else None
    status = (
        "BLOCKED"
        if any(x["severity"] == "BLOCKED" for x in issues)
        else "REVIEW"
        if issues
        else "PASS"
    )
    dataset_hash = digest(
        [
            exp.dataset,
            exp.version,
            exp.partition,
            [f.model_dump(mode="json") for f in exp.families],
            links,
        ]
    )
    return {
        "version": VERSION,
        "status": status,
        "dataset_hash": dataset_hash,
        "config_hash": digest(exp.model_dump(mode="json")),
        "policy": limits.model_dump(),
        "issues": issues,
        "counts": {
            "families": len(exp.families),
            "selected_families": len(exp.selected),
            "unique_documents": unique,
            "queries": len(samples),
            "issues": len(issues),
            "codes": dict(Counter(x["code"] for x in issues)),
        },
        "samples": samples,
        "industry": dict(industry),
        "difficulty": dict(Counter(x["difficulty"] for x in samples)),
        "extremes": extremes,
        "scope": "LEXICAL_SCREEN_ONLY",
        "production": False,
    }


def _average(values):
    return fsum(values) / len(values) if values else None


def _describe(values):
    ordered = sorted(values)

    def quartile(n):
        if not ordered:
            return None
        i, r = divmod(n * (len(ordered) - 1), 4)
        return (ordered[i] * (4 - r) + ordered[min(i + 1, len(ordered) - 1)] * r) / 4

    return {
        "n": len(values),
        "mean": _average(values),
        "median": median(values) if values else None,
        "q25": quartile(1),
        "q75": quartile(3),
    }


def _contrast(deltas, seed):
    """Separate implementation of the predeclared two-sided sign-flip test and CI."""
    n = len(deltas)
    if n < 2:
        return {"ci_95": None, "dz": None, "p": None}
    boot = Random(seed)
    draws = sorted(_average(boot.choices(deltas, k=n)) for _ in range(999))
    exact = n <= 16
    rng = Random(seed)
    observed = abs(fsum(deltas))
    count = 1 << n if exact else 1999
    hits = 0
    for k in range(count):
        if exact:
            score = fsum(x if k & (1 << i) else -x for i, x in enumerate(deltas))
        else:
            score = fsum(x * (1 if rng.random() >= 0.5 else -1) for x in deltas)
        hits += abs(score) >= observed - 1e-12
    sd = stdev(deltas)
    return {
        "ci_95": [draws[24], draws[974]],
        "dz": _average(deltas) / sd if sd else None,
        "p": hits / count if exact else (hits + 1) / (count + 1),
        "exact": exact,
    }


def _recompute(exp, data, metric):
    order = [a.id for a in exp.arms]
    units = sorted(exp.selected, key=lambda f: f.id)
    n = sum(len(f.queries) for f in units)
    arms, contrasts = {}, {}
    for arm in order:
        units_means, delta = [], []
        observed = paired = 0
        for f in units:
            pairs = []
            present = []
            for q in f.queries:
                a = data.get((f.id, q.id, order[0]))
                b = data.get((f.id, q.id, arm))
                if b is not None:
                    present.append(b)
                    observed += 1
                    if a is not None:
                        pairs.append((a, b))
                        paired += 1
            if present:
                units_means.append(_average(present))
            if pairs:
                before, after = zip(*pairs, strict=True)
                delta.append(_average(after) - _average(before))
        arms[arm] = _describe(units_means) | {
            "missing": n - observed,
            "assigned_queries": n,
            "complete_mean": _average(units_means) if observed == n else None,
        }
        if arm != order[0]:
            contrasts[arm] = (
                _describe(delta)
                | _contrast(delta, exp.seed)
                | {"paired_queries": paired, "missing_pairs": n - paired}
            )
    # Step-down familywise adjustment, excluding untestable hypotheses.
    p_order = sorted(
        (x["p"], arm) for arm, x in contrasts.items() if x["p"] is not None
    )
    running = 0.0
    for i, (p, arm) in enumerate(p_order):
        running = max(running, min(1.0, (len(p_order) - i) * p))
        contrasts[arm]["holm"] = running
    return {
        "metric": metric,
        "arms": arms,
        "contrasts": contrasts,
        "control": order[0],
        "inference": "EXPLORATORY_SIGN_SYMMETRY_ONLY",
    }


def _same(actual, expected):
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(_same(actual[k], v) for k, v in expected.items())
        )
    if isinstance(expected, (list, tuple)):
        return (
            isinstance(actual, (list, tuple))
            and len(actual) == len(expected)
            and all(_same(x, y) for x, y in zip(actual, expected, strict=True))
        )
    if type(expected) in (float, int):
        return type(actual) in (float, int) and isclose(
            actual, expected, rel_tol=1e-10, abs_tol=1e-12
        )
    return type(actual) is type(expected) and actual == expected


def audit_result(exp: Experiment, result: dict, metric: str):
    """Verify assignment identities and recompute from raw observations, without aggregate().

    This does not rerun a model or certify how an outcome was obtained. Caller
    must supply the frozen experiment and the primary metric, not infer them from
    potentially corrupted result rows.
    """
    exp = Experiment.model_validate(exp)
    if metric not in BOUNDED | {"tokens", "local_gain", "predicted_gain"}:
        raise ValueError("未知主指标")
    expected = {
        (f.id, q.id, a.id): (f, q, a)
        for f in exp.selected
        for q in f.queries
        for a in exp.arms
    }
    data = {}
    errors = []

    def fail(code, **info):
        errors.append({"code": code, **info})

    if (
        result.get("status") != "COMPLETED"
        or result.get("dataset") != exp.dataset
        or any(result.get(k) != len(expected) for k in ("done", "total"))
    ):
        fail("RUN_METADATA")
    rows = result.get("rows")
    if not isinstance(rows, list):
        fail("INVALID_ROWS")
        rows = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            fail("INVALID_ROW", index=i)
            continue
        key = tuple(row.get(k) for k in ("family", "query_id", "arm"))
        if not all(isinstance(k, str) for k in key) or key not in expected:
            fail("UNASSIGNED_ROW", index=i)
            continue
        if key in data:
            fail("DUPLICATE_ROW", index=i)
            continue
        f, q, a = expected[key]
        identity = {
            "industry": f.industry,
            "intent": q.intent,
            "partition": f.partition,
            "gold_source": q.gold_source,
            "environment": exp.environment,
            "query_digest": digest(question(exp, f, q)),
            "evidence": digest(f.evidence_id),
            "platform": "local",
        }
        if exp.kind != "planner":
            identity["source"] = (
                "SIMULATED" if exp.environment == "E2" else "OFFLINE_LOCAL"
            )
        if exp.environment == "E3":
            identity.update(ranker=a.ranker, reranker=a.reranker, budget=a.budget)
        if result.get("id") is not None:
            identity["experiment_id"] = result["id"]
        if not (a.planner and exp.kind != "planner" and row.get("execution_id")):
            identity["article_digest"] = digest(f.versions.get(a.id, f.article))
        else:
            if not row.get("flow_experiment_id") or not row.get("article_digest"):
                fail("MISSING_FLOW_BINDING", index=i)
        for name, value in identity.items():
            if not _same(row.get(name), value):
                fail("ROW_BINDING", index=i, field=name)
        value = row.get(metric)
        if (
            metric not in row
            or value is not None
            and (
                type(value) not in (int, float)
                or not isfinite(value)
                or metric in BOUNDED
                and not 0 <= value <= 1
                or metric == "tokens"
                and (
                    type(value) is not int
                    or value < 0
                    or exp.environment == "E3"
                    and value > a.budget
                )
                or metric == "evidence_coverage"
                and not q.gold
            )
        ):
            fail("INVALID_OUTCOME", index=i)
            value = None
        data[key] = value
    if len(data) != len(expected):
        fail("MISSING_ROWS", count=len(expected) - len(data))
    calc = _recompute(exp, data, metric)
    reported = result.get("summary")
    if not isinstance(reported, dict):
        fail("MISSING_SUMMARY")
    else:
        for field, expected_value in calc.items():
            if not _same(reported.get(field), expected_value):
                fail("SUMMARY_MISMATCH", field=field)
    return {
        "version": VERSION,
        "status": "MISMATCH" if errors else "MATCH",
        "errors": errors,
        "assigned_rows": len(expected),
        "observed_rows": len(data),
        "config_hash": digest(exp.model_dump(mode="json")),
        "scope": "ASSIGNMENT_AND_PRIMARY_STATISTICS_ONLY",
        "production": False,
        **calc,
    }


def audit_export(bundle, *, space=None, store=None, policy=None):
    """Inspect an actual Studio export. No remote reads or implicit database selection."""
    from geo.build_learning.warehouse import checksum
    from geo.experiments.registration import Protocol
    from geo.studio.lab2_design import (
        FLOW,
        FLOW_EXECUTOR,
        Study,
        content_stamp,
        prepare,
    )

    frozen, result = bundle["registration"], bundle["result"]
    c = Study.model_validate(frozen["config"])
    if c.dataset == "project" and (not space or store is None or not c.authorized):
        raise PermissionError("项目素材须在授权项目中复核，禁止以示例补齐")
    exp, links = prepare(store, space, c)
    protocol = Protocol.model_validate(frozen["protocol"])
    baseline = exp.preregister(protocol.window_start)
    problems = []

    def expect(ok, code):
        if not ok:
            problems.append(code)

    expect(
        c.preregister
        and frozen["stamp"] == protocol.preregistration_hash == result.get("stamp"),
        "REGISTRATION_STAMP",
    )
    expect(frozen["id"] == result.get("id"), "EXPERIMENT_ID")
    expect(
        protocol.primary == (c.primary,)
        and (
            protocol.executor_version == "lab2-v1"
            or (c.design in FLOW and protocol.executor_version == FLOW_EXECUTOR)
        ),
        "PRIMARY_OR_EXECUTOR",
    )
    expect(links == frozen["links"], "ARTICLE_REVISION")
    expect(
        result.get("production") is False
        and result.get("causal") is False
        and result.get("external_calls") == 0,
        "OFFLINE_SCOPE",
    )
    expect(
        result.get("source") == ("PROJECT_LOCAL" if links else "SYNTHETIC_LOCAL"),
        "SOURCE",
    )
    fields = {"manifest_artifact_hash", "executor_version", "primary", "secondary"}
    expect(
        baseline.model_dump(exclude=fields) == protocol.model_dump(exclude=fields),
        "DESIGN_BINDING",
    )
    if space is not None:
        scope = content_stamp(store, space) if links else None
        expect(scope == frozen["scope"], "KNOWLEDGE_REVISION")
        expect(
            protocol.manifest_artifact_hash
            == checksum(
                [space, c.model_dump(), links, exp.model_dump(mode="json"), scope]
            ),
            "MANIFEST",
        )
    audit = audit_result(exp, result, c.primary)
    raw_rows = result.get("rows")
    qc = quality(
        exp, links, raw_rows if isinstance(raw_rows, list) else [], policy=policy
    )
    traces = audit_traces(exp, raw_rows)
    status = (
        "MISMATCH"
        if problems or audit["errors"] or traces["errors"]
        else "PARTIAL"
        if space is None or traces["status"] == "PARTIAL"
        else "MATCH"
    )
    return {
        "status": status,
        "design_errors": problems,
        "manifest_checked": space is not None,
        "quality": qc,
        "audit": audit,
        "traces": traces,
        "evidence": "OFFLINE_EXPLORATORY",
        "external_calls": 0,
        "production": False,
    }


def _verify_retrieval(exp, f, q, a, row):
    """Replay lexical ranks and reconstruct visible text by character offsets."""
    from geo.build_lab.stages import choose, chunks, f1
    from geo.document_processing.knowledge_chunking import TOKENS
    from geo.experiments.local_pilot_retrieval import rank

    docs = chunks(f, a)
    text = question(exp, f, q)
    retrieved = row["retrieved"]
    if (
        not isinstance(retrieved, list)
        or not all(isinstance(k, str) and k in docs for k in retrieved)
        or len(set(retrieved)) != len(retrieved)
        or len(retrieved) > min(a.top_k, len(docs))
    ):
        return ["retrieved"]
    checks = {}
    if a.ranker == "bm25":
        checks["retrieved"] = [
            v["key"] for v in rank(text, docs, None)["bm25"][: a.top_k]
        ]
    ordered = (
        sorted(retrieved, key=lambda k: -f1(text, docs[k]))
        if a.reranker == "token_f1"
        else retrieved
    )
    visible = {}
    remaining = a.budget
    for k in ordered:
        if not remaining:
            break
        ends = [t.end() for t in TOKENS.finditer(docs[k])]
        if ends:
            visible[k] = (
                docs[k] if len(ends) <= remaining else docs[k][: ends[remaining - 1]]
            )
            remaining -= min(remaining, len(ends))
    target = [v for k, v in visible.items() if k.startswith("target/")]
    pos = next((i for i, k in enumerate(ordered, 1) if k.startswith("target/")), None)
    old = next((i for i, k in enumerate(retrieved, 1) if k.startswith("target/")), None)
    selected = choose(a.generation, text, visible)
    checks.update(
        reranked=ordered,
        context_keys=list(visible),
        context_hash=digest(list(visible.items())),
        tokens=a.budget - remaining,
        target_rr=1 / pos if pos else 0,
        delta_rank=old - pos if pos and old else None,
        evidence_coverage=_average([int(any(t in v for v in target)) for t in q.gold]),
        generation="NOT_RUN" if a.generation == "off" else "SIMULATED_SELECTOR",
        picked=selected,
        mock_selection=int(selected.startswith("target/")) if selected else None,
    )
    return [k for k, v in checks.items() if k not in row or not _same(row[k], v)]


def _verify_position(exp, f, q, a, row):
    """Validate both counterbalanced rotations and each recorded selector outcome."""
    from geo.build_lab.stages import choose, sources

    pool = sources(f, a)
    seq = sorted(pool)
    Random(f"{exp.seed}/{f.id}/{q.id}").shuffle(seq)
    n = len(seq)
    trials = row["trials"]
    if not isinstance(trials, list) or len(trials) != 2 * n:
        return ["trials"]
    response = defaultdict(list)
    for i, trial in enumerate(trials):
        base = seq if i < n else seq[::-1]
        order = [base[(i + j) % n] for j in range(n)]
        picked = choose(a.generation, question(exp, f, q), {k: pool[k] for k in order})
        pos = order.index("target") + 1
        hit = int(picked == "target")
        if not _same(
            trial, {"order": order, "picked": picked, "position": pos, "target": hit}
        ):
            return ["trial_order_or_outcome"]
        response[pos].append(hit)
    checks = {
        "position_bias": abs(_average(response[1]) - _average(response[n])),
        "mock_selection": _average([_average(v) for v in response.values()]),
        "generation": "SIMULATED_SELECTOR",
        "evidence_coverage": _average([int(t in pool["target"]) for t in q.gold]),
    }
    return [k for k, v in checks.items() if k not in row or not _same(row[k], v)]


def audit_traces(exp, rows):
    """No model is loaded. Dense ranks and dynamic article versions remain unverified."""
    exp = Experiment.model_validate(exp)
    units = {
        (f.id, q.id, a.id): (f, q, a)
        for f in exp.selected
        for q in f.queries
        for a in exp.arms
    }
    seen = set()
    errors = []
    skipped = Counter()
    checked = 0
    for i, row in enumerate(rows if isinstance(rows, list) else []):
        try:
            key = (row["family"], row["query_id"], row["arm"])
            f, q, a = units[key]
            if key in seen:
                errors.append({"index": i, "fields": ["duplicate"]})
                continue
            seen.add(key)
            if exp.environment == "E2":
                fields = _verify_position(exp, f, q, a, row)
            elif exp.environment == "E3":
                if a.planner and row.get("execution_id"):
                    skipped["DYNAMIC_ARTICLE_NOT_EXPORTED"] += 1
                    continue
                fields = _verify_retrieval(exp, f, q, a, row)
                if a.ranker != "bm25":
                    skipped["DENSE_RANK_NOT_REEXECUTED"] += 1
            else:
                skipped["NO_RETRIEVAL_TRACE"] += 1
                continue
            checked += 1
            if fields:
                errors.append({"index": i, "fields": fields})
        except (TypeError, KeyError, ValueError, IndexError):
            errors.append({"index": i, "fields": ["invalid_trace"]})
    if len(units) > len(seen):
        errors.append({"missing": len(units) - len(seen)})
    return {
        "status": "MISMATCH" if errors else "PARTIAL" if skipped else "MATCH",
        "checked": checked,
        "errors": errors,
        "skipped": dict(skipped),
        "model_calls": 0,
    }
