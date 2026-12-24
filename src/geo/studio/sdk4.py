"""Research-only composition of frozen executors, DSL and verification.

The caller supplies server-resolved documents, scopes and knowledge. This module
never writes the production registry, edits a stored document or calls a model.
"""

from bisect import bisect_left
from collections import defaultdict
from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
from itertools import combinations
from math import ceil, isfinite, nextafter

from geo.build_strategy import catalog, execute, fingerprint
from geo.build_strategy.engine import EDIT
from geo.build_verify import verify
from geo.strategies.loader import load_seed
from geo.strategies.predicates import Signal, evaluate, validate_predicates
from geo.studio.flow import digest, spans
from geo.studio.research2 import CARDS, FIELDS, simulate

CATALOG = catalog()
OPS = {r["operation_id"]: r for r in CATALOG["operations"]}
GRAPH = load_seed().graph
VERSION = "research-sdk-1"


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _number(x):
    return type(x) in (int, float) and abs(x) < 1e15 and isfinite(x)


def _string(value, size=120):
    return isinstance(value, str) and 0 < len(value.strip()) <= size


class ExecutorRegistry:
    """Local aliases bind only frozen, version-matched operations."""

    def __init__(self):
        self._aliases = {}

    def register(self, alias, operation_id, version):
        _check(
            _string(alias) and alias.startswith("DISC_") and alias not in self._aliases,
            "重复或无效的研究执行器名称",
        )
        _check(
            _string(operation_id)
            and operation_id in OPS
            and version == OPS[operation_id]["executor_version"],
            "执行器不存在或版本不匹配",
        )
        self._aliases[alias] = operation_id

    def resolve(self, key):
        _check(_string(key), "原子操作名称无效")
        result = self._aliases.get(key, key)
        _check(result in OPS, "未注册的原子操作")
        return result


def _rule(node, parameters):
    """Only values may reference parameters. DSL validation checks bound types."""
    pending = [(node, 1)]
    count = 0
    bound = set()
    while pending:
        part, depth = pending.pop()
        count += 1
        _check(depth <= 12 and count <= 128 and isinstance(part, dict), "DSL 超出限制")
        if isinstance(part.get("value"), dict):
            value = part["value"]
            _check(
                value.keys() == {"param"}
                and _string(value["param"])
                and value["param"] in parameters,
                "未声明的阈值",
            )
            bound.add(value["param"])
            part["value"] = parameters[value["param"]]
        if "children" in part:
            children = part["children"]
            _check(isinstance(children, list) and len(children) <= 64, "DSL 分支无效")
            pending.extend((child, depth + 1) for child in children)
        if "child" in part:
            pending.append((part["child"], depth + 1))
    _check(bound == parameters.keys(), "存在未使用的阈值")
    validate_predicates([node], FIELDS)
    return node


def _normalize(spec, registry):
    _check(
        isinstance(spec, dict)
        and _string(spec.get("title"), 72)
        and not spec["title"].startswith("STR_CORE_"),
        "请填写独立研究候选名称",
    )
    parent = spec.get("parent")
    _check(_string(parent) and parent in CARDS, "父策略不存在")
    raw = spec.get("operations", CARDS[parent]["operation_ids"])
    _check(isinstance(raw, list) and 1 <= len(raw) <= len(OPS), "原子操作数量无效")
    ops = [registry.resolve(k) for k in raw]
    params = spec.get("parameters", {})
    _check(isinstance(params, dict) and all(_string(k) for k in params), "阈值参数无效")
    rule = _rule(deepcopy(spec.get("rule")), params)
    scope = spec.get("scope", {})
    _check(
        isinstance(scope, dict)
        and scope.keys() <= {"industry", "platform", "min_chars", "max_chars"}
        and all(_string(scope[k]) for k in ("industry", "platform") if k in scope)
        and all(
            type(scope[k]) is int and 0 <= scope[k] <= 500000
            for k in ("min_chars", "max_chars")
            if k in scope
        ),
        "适用范围无效",
    )
    after = spec.get("after", {})
    _check(
        isinstance(after, dict)
        and after.keys() <= set(ops)
        and all(
            isinstance(v, list)
            and len(v) <= len(ops)
            and all(_string(k) and k in ops for k in v)
            for v in after.values()
        ),
        "顺序依赖无效",
    )
    targets = spec.get("targets", {})
    _check(
        isinstance(targets, dict)
        and targets.keys() <= set(ops)
        and all(_string(v, 500000) for v in targets.values()),
        "目标块无效",
    )
    target = spec.get("target") or None
    _check(target is None or _string(target, 500000), "目标块无效")
    data = {
        "title": spec["title"].strip(),
        "parent": parent,
        "rule": rule,
        "operations": ops,
        "parameters": params,
        "scope": scope,
        "after": after,
        "target": target,
        "targets": targets,
    }
    for name in ("requires", "excludes"):
        ids = spec.get(name, [])
        _check(
            isinstance(ids, list)
            and len(ids) <= len(CARDS)
            and all(_string(i) and i in CARDS for i in ids),
            "未知前置或排除策略",
        )
        data[name] = sorted(set(ids))
    budget = spec.get("budget", len(ops))
    _check(type(budget) is int and 0 <= budget <= len(OPS), "操作预算无效")
    data["budget"] = budget
    data["version"] = spec.get("version", 1)
    _check(
        type(data["version"]) is int
        and data["version"] > 0
        or _string(data["version"]),
        "研究版本无效",
    )
    return deepcopy(data)


def _canonical(n):
    if "children" in n:
        children = sorted(set(map(_canonical, n["children"])))
        return children[0] if len(children) == 1 else digest(n["op"], children)
    if "child" in n:
        return digest("NOT", _canonical(n["child"]))
    if n["op"] in {"IN", "NOT_IN"}:
        return digest(n["field"], n["op"], sorted(set(n["value"])))
    return digest(n)


def _leaves(n):
    if "children" in n:
        for c in n["children"]:
            yield from _leaves(c)
    elif "child" in n:
        yield from _leaves(n["child"])
    else:
        yield n


def _domain(field, nodes):
    spec = FIELDS[field]
    if spec.kind == "boolean":
        return [False, True]
    if spec.kind == "category":
        return list(spec.choices)
    if spec.kind == "binary":
        return [0, 1]
    values = {0}
    for n in nodes:
        for v in n["value"] if isinstance(n["value"], list) else [n["value"]]:
            _check(_number(v), "数值阈值超出研究范围")
            values.add(v)
            if spec.kind == "count":
                values.update([max(0, v - 1), v + 1])
            else:
                values.update([nextafter(v, float("-inf")), nextafter(v, float("inf"))])
    return sorted(values)


def _analyze_rule(rule, issue):
    # Only diagnose contradictions in mandatory single-field clauses.
    fields = defaultdict(list)
    mandatory = defaultdict(list)
    for leaf in _leaves(rule):
        fields[leaf["field"]].append(leaf)

    def visit(n):
        if n["op"] == "AND":
            for c in n["children"]:
                visit(c)
        else:
            names = {a["field"] for a in _leaves(n)}
            if len(names) == 1:
                mandatory[next(iter(names))].append(n)

    visit(rule)
    examples = []
    baseline = {}
    domains = {}
    for name, nodes in fields.items():
        values = _domain(name, nodes)
        domains[name] = values
        valid = next(
            (
                v
                for v in values
                if all(
                    evaluate(n, {name: Signal(v)}, FIELDS, []) == "TRUE"
                    for n in mandatory[name]
                )
            ),
            None,
        )
        if valid is None and mandatory[name]:
            issue("CONDITION_CONFLICT", name)
        baseline[name] = Signal(valid if valid is not None else values[0])
    for name, values in domains.items():
        seen = set()
        for v in [None, *values]:
            signals = {**baseline, name: Signal(v)}
            result = evaluate(rule, signals, FIELDS, [])
            if result not in seen:
                examples.append(
                    {
                        "field": name,
                        "input": v,
                        "result": result,
                        "counterexample": result == "FALSE",
                    }
                )
                seen.add(result)
            if len(seen) == 3:
                break
    return examples, {name: s.value for name, s in baseline.items()}


def _formal():
    for key, card in CARDS.items():
        conditions = card["definition"]["conditions"]
        nodes = [
            *conditions["applicable_all"],
            *({"op": "NOT", "child": n} for n in conditions["exclusion_any"]),
        ]
        yield (
            key,
            {
                "operations": card["operation_ids"],
                "rule": {"op": "AND", "children": nodes} if nodes else None,
                "targets": {},
                "target": None,
                "scope": {},
            },
        )


def _similarity(data, peers, issue, registry):
    others = list(_formal())
    for p in peers:
        p = p.get("body", p) if isinstance(p, dict) else {}
        other = _normalize(p, registry)
        others.append((str(p.get("candidate_id") or other["title"]), other))
    scores = []
    ops = set(data["operations"])
    terms = {_canonical(n) for n in _leaves(data["rule"])}
    canonical = _canonical(data["rule"])
    for key, other in others:
        shared = ops & set(other["operations"])
        op_score = len(shared) / len(ops | set(other["operations"]))
        same = bool(other["rule"] and canonical == _canonical(other["rule"]))
        other_terms = (
            {_canonical(n) for n in _leaves(other["rule"])} if other["rule"] else set()
        )
        rule_score = (
            1.0
            if same
            else min(0.95, len(terms & other_terms) / len(terms | other_terms))
        )
        score = round((op_score + rule_score) / 2, 6)
        scores.append(
            {
                "strategy_id": key,
                "score": score,
                "same_rule": same,
                "shared_operations": sorted(shared),
            }
        )
        if same and op_score == 1 and data["scope"] == other["scope"]:
            issue("SEMANTIC_DUPLICATE", key, "WARN")
        if shared and key != data["parent"]:
            issue("CROSS_COVERAGE", f"{key}: {','.join(sorted(shared))}", "WARN")
        if key not in CARDS:
            a = {data["targets"].get(k, data["target"]) for k in ops}
            b = {other["targets"].get(k, other["target"]) for k in other["operations"]}
            if (a & b) - {None}:
                issue("TARGET_CONFLICT", key, "WARN")
    return sorted(scores, key=lambda row: (-row["score"], row["strategy_id"]))


def _plan(data, issue, paused):
    ops = data["operations"]
    parent = data["parent"]
    owners = {k: OPS[k]["parent_strategy_id"] for k in ops}
    selected = set(owners.values())
    if parent not in selected:
        issue("SCOPE_CONFLICT", "请至少选择一个父策略操作")
    if len(ops) != len(set(ops)):
        issue("OPERATION_DUPLICATE", "同一操作只能注册一次")
    if len(ops) > data["budget"]:
        issue("RESOURCE_CONTENTION", f"{len(ops)} > {data['budget']}")
    if set(data["excludes"]) & selected or parent in data["requires"]:
        issue("DEPENDENCY_CONFLICT", "选中排除项或自依赖")
    for k in sorted(selected & set(paused)):
        issue("SCOPE_CONFLICT", f"PAUSED:{k}")
    missing = set(data["requires"]) - selected
    if missing:
        issue("DEPENDENCY_CONFLICT", "缺少前置操作 " + ",".join(sorted(missing)))
    targets = {k: data["targets"].get(k, data["target"]) for k in ops}
    clash = any(
        owners[a] != owners[b] and targets[a] and targets[a] == targets[b]
        for a, b in combinations(ops, 2)
    )
    context = (
        {"ctx.same_target_block": Signal(clash)}
        if clash or all(targets.values())
        else {}
    )
    graph = GRAPH.combine(sorted(selected), context)
    for err in graph.issues:
        if err.startswith(("SOFT_CONFLICT:", "RELATION_CONTEXT_UNKNOWN:")):
            issue("TARGET_CONFLICT", err, "WARN")
        else:
            issue("DEPENDENCY_CONFLICT", err)
    edges = {}
    for k in ops:
        deps = set(OPS[k]["predecessors"])
        if deps - set(ops):
            issue(
                "DEPENDENCY_CONFLICT", k + " 缺少 " + ",".join(sorted(deps - set(ops)))
            )
        edges[k] = (deps & set(ops)) | set(data["after"].get(k, []))
        required = GRAPH.prerequisites(owners[k], context)
        if owners[k] == parent:
            required.update(data["requires"])
        required.update(
            e["source"]
            for e in CATALOG["relations"]
            if e["kind"] == "PRECEDES"
            and e["target"] == owners[k]
            and e["condition"] is None
        )
        edges[k].update(i for i in ops if owners[i] in required)
    for a, b in combinations(ops, 2):
        if a in OPS[b]["conflicts"] or b in OPS[a]["conflicts"]:
            issue("OPERATION_CONFLICT", f"{a}, {b}")
        if (
            targets[a]
            and targets[a] == targets[b]
            and all(OPS[i]["route"] in EDIT for i in (a, b))
        ):
            issue("TARGET_CONFLICT", f"{a}, {b}")
    try:
        order = list(
            TopologicalSorter({k: sorted(v) for k, v in edges.items()}).static_order()
        )
    except CycleError as exc:
        issue("ORDER_DEPENDENCY", " → ".join(exc.args[1]))
        order = []
    if order and order != ops and len(set(ops)) == len(ops):
        issue("ORDER_DEPENDENCY", "已按前置关系重排", "INFO")
    return order, {k: sorted(v) for k, v in edges.items()}


def _scope(data, doc, scope, issue):
    limits = data["scope"]
    minimum, maximum = limits.get("min_chars", 0), limits.get("max_chars", 500000)
    if minimum > maximum or doc and not minimum <= len(doc["text"]) <= maximum:
        issue("SCOPE_CONFLICT", "文章长度超出范围")
    if doc:
        for k in ("industry", "platform"):
            if k in limits and limits[k] != scope.get(k):
                issue("SCOPE_CONFLICT", k + " 不匹配或缺失")


def _run(data, doc, query, facts, tenant, order, edges, issue):
    original = text = doc["text"]
    frozen = doc.get("frozen", [])
    completed = []
    edited = []
    results = []
    quotes = []
    if doc["format"] not in ("markdown", "text"):
        issue("SCOPE_CONFLICT", "请先转换为 Markdown 或纯文本")
        return results, text
    for k in order:
        op = OPS[k]
        version = fingerprint(text)
        target = data["targets"].get(k, data["target"])
        row = {
            "operation_id": k,
            "status": "BLOCKED",
            "changed": False,
            "reason": "",
            "input_sha256": version,
            "output_sha256": version,
        }
        results.append(row)
        if not set(edges[k]) <= set(completed):
            row["reason"] = "MISSING_PREDECESSOR"
            continue
        if target and text.count(target) != 1:
            row["reason"] = "AMBIGUOUS_TARGET" if target in text else "TARGET_MISMATCH"
            continue
        if op["route"] == "CONSTRAINED":
            row["reason"] = "MODEL_UNAVAILABLE"
            continue
        auto = not target and op["route"] in EDIT
        candidates = (m[0] for m in spans(text)) if auto else [target]
        for index, block in enumerate(candidates):
            if index >= 128:
                row["reason"] = "TARGET_SCAN_LIMIT"
                break
            if auto and text.count(block) != 1:
                row["reason"] = "AMBIGUOUS_TARGET"
                continue
            matched = [
                f
                for f in facts
                if op["fact_type"]
                and f.get("kind") == op["fact_type"]
                and f.get("subject")
                and f["subject"] in (block or text)
            ]
            values = defaultdict(set)
            for f in matched:
                values[f["subject"]].add(f.get("value"))
            if any(len(v) > 1 for v in values.values()):
                issue("FACT_SOURCE_CONFLICT", k)
                row["reason"] = "FACT_SOURCE_CONFLICT"
                break
            payload = {
                "tenant": tenant,
                "text": text,
                "version": version,
                "completed": completed,
                "query": query,
                "target": block,
                "frozen": frozen,
                "edited": edited,
                "facts": [{"version": version, **f} for f in matched],
            }
            result = execute(k, payload)
            row.update(status=result["status"], reason=result["reason"])
            if not result["changed"]:
                if result["status"] in ("DIAGNOSED", "BOUND", "PRESERVED"):
                    completed.append(k)
                if result["status"] != "BLOCKED":
                    break
                continue
            details = result["details"]
            after = result["text"]
            approved = [
                f["quote"]
                for f in matched
                if f.get("quote") and f["fact_id"] in details["fact_ids"]
            ]
            patches = [
                {"start": a, "end": b, "before": text[a:b], "after": c}
                for a, b, c in details["edits"]
            ]
            audit = verify(
                text,
                after,
                authorized=approved,
                frozen=frozen,
                source_sha256=version,
                patches=patches,
            )
            full = verify(original, after, authorized=[*quotes, *approved])
            verdict = max(
                [audit["status"], full["status"]],
                key=["PASS", "REVIEW_REQUIRED", "BLOCKED"].index,
            )
            row.update(
                verdict=verdict,
                proposed_sha256=fingerprint(after),
                fact_ids=details["fact_ids"],
            )
            if verdict != "PASS":
                row.update(status=verdict, reason="WP13")
                break
            quotes.extend(approved)
            edited, frozen = details["edited"], details["frozen"]
            text = after
            completed.append(k)
            row.update(changed=True, output_sha256=fingerprint(text))
            break
    return results, text


def inspect_candidate(
    spec,
    doc=None,
    query="",
    peers=None,
    *,
    scope=None,
    facts=(),
    tenant="",
    paused=(),
    registry=None,
):
    """Compile and optionally dry-run. Authorization is never read from the spec."""
    registry = registry or ExecutorRegistry()
    data = _normalize(spec, registry)
    _check(isinstance(query, str) and len(query) <= 512, "查询过长")
    _check(
        peers is None or isinstance(peers, (list, tuple)) and len(peers) <= 256,
        "候选比较超出限制",
    )
    _check(scope is None or isinstance(scope, dict), "缺少研究范围")
    if doc is not None:
        _check(
            isinstance(doc, dict)
            and _string(doc.get("text"), 500000)
            and _string(doc.get("format")),
            "文章无效",
        )
    issues = []

    def issue(kind, detail, severity="BLOCK"):
        issues.append({"kind": kind, "detail": detail, "severity": severity})

    examples, baseline = _analyze_rule(data["rule"], issue)
    _scope(data, doc, scope or {}, issue)
    order, edges = _plan(data, issue, paused)
    similar = _similarity(data, peers or [], issue, registry)

    def blocked():
        return any(r["severity"] == "BLOCK" for r in issues)

    sim = {
        "result": "NOT_RUN",
        "trace": [],
        "operations": [],
        "model_calls": 0,
        "publication": False,
        "persisted": False,
        "changed": False,
    }
    if doc is not None:
        sim.update(simulate(data["rule"], doc, query))
        sim["source_sha256"] = sim["output_sha256"] = fingerprint(doc["text"])
        if sim["result"] == "TRUE" and not blocked():
            _check(not facts or _string(tenant), "知识关联需要项目标识")
            runs, text = _run(
                data, doc, query, facts, tenant or "local-preview", order, edges, issue
            )
            if blocked():
                sim["rolled_back"] = True
                text = doc["text"]
            sim.update(
                operations=runs,
                output_sha256=fingerprint(text),
                changed=text != doc["text"],
            )
    return {
        "status": "QUARANTINE",
        "enabled": False,
        "sdk": VERSION,
        "executor_version": CATALOG["version"],
        "digest": digest(VERSION, CATALOG["version"], data),
        "binding": digest(tenant, doc, query, scope, list(facts), sorted(paused)),
        "order": order,
        "edges": edges,
        "conflicts": issues,
        "similar": similar,
        "examples": examples,
        "baseline": baseline,
        "requirements": {
            k: {
                "fact_type": OPS[k]["fact_type"],
                "route": OPS[k]["route"],
                "source": OPS[k]["required_fact_source"],
            }
            for k in order
        },
        "eligible": not blocked(),
        "simulation": sim,
    }


def compare_versions(old, new):
    registry = ExecutorRegistry()
    left, right = (_normalize(x, registry) for x in (old, new))
    return {
        k: {"before": left[k], "after": right[k]} for k in left if left[k] != right[k]
    }


def replay(spec, doc, query, record, *, tenant, scope=None, facts=(), paused=()):
    """Recompute a research trace only for the identical inputs and SDK version."""
    _check(_string(tenant) and isinstance(record, dict), "历史回放缺少项目或运行记录")
    binding = digest(tenant, doc, query, scope, list(facts), sorted(paused))
    data = _normalize(spec, ExecutorRegistry())
    _check(
        record.get("binding") == binding
        and record.get("digest") == digest(VERSION, CATALOG["version"], data),
        "历史请求指纹或候选版本不一致",
    )
    actual = inspect_candidate(
        spec, doc, query, scope=scope, facts=facts, tenant=tenant, paused=paused
    )
    return {
        "match": actual["simulation"] == record.get("simulation"),
        "recomputed": actual,
    }


def _rates(threshold, positives, negatives, prior=0):
    if threshold is None or not positives or not negatives:
        return None
    tp = len(positives) - bisect_left(positives, threshold)
    tn = bisect_left(negatives, threshold)
    return 0.5 * (
        (tp + prior) / (len(positives) + 2 * prior)
        + (tn + prior) / (len(negatives) + 2 * prior)
    )


def _labels(rows):
    return tuple(
        sorted(r["value"] for r in rows if r["success"] is flag)
        for flag in (True, False)
    )


def _fit(rows, fixed, prior):
    positive, negative = _labels(rows)
    if not positive or not negative:
        return None
    values = set(positive + negative) | {fixed}
    return max(
        values,
        key=lambda t: (_rates(t, positive, negative, prior), -abs(t - fixed), -t),
    )


def calibrate(rows, *, fixed, industry=None, platform=None, length=None, quantile=0.5):
    """Fit x >= threshold on authorized train data. Test labels never choose a threshold.

    The Bayesian score averages the Beta(1,1) posterior means of sensitivity
    and specificity. Conditional methods fit empirical balanced accuracy within
    the requested stratum. The quantile method uses a nearest-rank cutoff.
    """
    _check(
        isinstance(rows, list)
        and len(rows) <= 50000
        and _number(fixed)
        and _number(quantile)
        and 0 <= quantile <= 1,
        "样本数量或阈值无效",
    )
    _check(length is None or type(length) is int and length >= 0, "文长无效")
    _check(all(v is None or _string(v) for v in (industry, platform)), "分层无效")
    seen = set()
    families = {}
    accepted = []
    excluded = defaultdict(int)
    for row in rows:
        _check(isinstance(row, dict), "样本无效")
        if row.get("authorized") is not True or row.get("revoked", False) is not False:
            excluded["authorization"] += 1
            continue
        if row.get("future", False) is not False or row.get("split") not in (
            "train",
            "test",
        ):
            excluded["split_or_leakage"] += 1
            continue
        if not _number(row.get("value")) or type(row.get("success")) is not bool:
            excluded["missing"] += 1
            continue
        key = row.get("id")
        family = row.get("family", key)
        _check(
            _string(key) and _string(family) and key not in seen, "样本 ID 缺失或重复"
        )
        _check(
            families.setdefault(family, row["split"]) == row["split"],
            "文章族跨训练与留出集",
        )
        seen.add(key)
        accepted.append(row)

    def band(n):
        return (
            bisect_left([500, 2000, 5000, 10000, 30000], n)
            if type(n) is int and n >= 0
            else None
        )

    methods = {}
    for method in (
        "fixed",
        "industry",
        "platform",
        "length",
        "quantile",
        "bayesian",
        "feedback",
    ):

        def select(r, method=method):
            if method == "industry":
                return industry is not None and r.get("industry") == industry
            if method == "platform":
                return platform is not None and r.get("platform") == platform
            if method == "length":
                return length is not None and band(r.get("length")) == band(length)
            return True

        train = [r for r in accepted if r["split"] == "train" and select(r)]
        test = [r for r in accepted if r["split"] == "test" and select(r)]
        if method == "fixed":
            threshold = fixed
        elif method == "quantile":
            threshold = (
                sorted(r["value"] for r in train)[
                    max(0, ceil(quantile * len(train)) - 1)
                ]
                if train
                else None
            )
        else:
            threshold = _fit(train, fixed, 1 if method == "bayesian" else 0)
        methods[method] = {
            "threshold": threshold,
            "n": len(train),
            "test_n": len(test),
            "balanced_accuracy": _rates(threshold, *_labels(test)),
        }
    return {
        "methods": methods,
        "excluded": dict(excluded),
        "operator": "GE",
        "eligible_n": len(accepted),
        "status": "RESEARCH_ONLY",
        "production": False,
        "quantile": quantile,
        "strata": {"industry": industry, "platform": platform, "length": length},
    }
