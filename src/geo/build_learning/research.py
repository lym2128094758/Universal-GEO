"""No production writes. Discovery returns quarantined hypotheses for human review."""

import re
from collections import defaultdict
from copy import deepcopy
from itertools import combinations, pairwise

import numpy as np
from sqlalchemy import text

from geo.domain.state_machines import StrategyLifecycle
from geo.strategies.dsl_validator import schema_validate, validate_definition
from geo.strategies.loader import load_seed

from .methods import gbdt, linear, logistic, predict_gbdt, ranker, sigmoid
from .warehouse import Repository, _check, checksum, training_rows


def _tokens(text):
    s = "".join(re.findall(r"\w", text.casefold()))
    return set(pairwise(s))


def _jaccard(a, b):
    return len(a & b) / max(1, len(a | b))


def discover(records, minimum_families=3):
    """Cluster sanitized failures by token overlap within each query intent."""
    _check(
        type(minimum_families) is int and minimum_families > 1,
        "Require independent families",
    )
    seed = load_seed()
    cards = seed.cards
    coverage = {
        _id: _tokens(
            card["definition"]["name"] + card["definition"]["mechanism_spec"]["summary"]
        )
        for _id, card in cards.items()
    }
    known = {
        x
        for card in cards.values()
        for x in [
            card["metadata"]["problem_id"],
            *card["metadata"]["related_problem_ids"],
        ]
    }
    groups = defaultdict(list)
    for r in records:
        if (
            r.get("split") != "train"
            or not r.get("failure")
            or r.get("usage") not in ("SYNTHETIC_RESEARCH", "APPROVED_RESEARCH")
        ):
            continue
        text = r["failure"]
        if (
            not re.fullmatch(r"[\w一-龥]{2,40}", text)
            or r.get("risk")
            or re.search(
                "撤权|未授权|虚构|保证|伪造|隐私|强制|绕过|隐匿|联系方式", text
            )
        ):
            continue
        if text in known:
            continue
        topic = (r["space"], r["intent"], r["compatible_parent"])
        tokens = _tokens(text)
        for group in groups[topic]:
            if _jaccard(group["tokens"], tokens) >= 0.5:
                group["families"].add(r["root_family_id"])
                break
        else:
            groups[topic].append(
                {"tokens": tokens, "families": {r["root_family_id"]}, "pattern": text}
            )
    candidates = []
    used = set()
    for (space, intent, parent), clusters in sorted(groups.items()):
        for cluster in sorted(clusters, key=lambda c: -len(c["families"])):
            pattern = cluster["pattern"]
            count = len(cluster["families"])
            if (
                count < minimum_families
                or parent not in cards
                or parent in {"STR_CORE_0016", "STR_CORE_0017", "STR_CORE_0018"}
            ):
                continue
            similarities = {
                k: _jaccard(tokens, cluster["tokens"]) for k, tokens in coverage.items()
            }
            if max(similarities.values()) >= 0.6 or any(
                pattern == card["definition"]["name"] for card in cards.values()
            ):
                continue
            base = cards[parent]
            definition = deepcopy(base["definition"])
            number = int(checksum([space, intent, parent, pattern])[:8], 16) % 10000
            while number in used:
                _check(len(used) < 10000, "ID space exhausted")
                number = (number + 1) % 10000
            used.add(number)
            sid = f"STR_DISC_{number:04}"
            definition.update(strategy_id=sid, version="0.1.0", name=f"{pattern}复核")
            definition["conditions"]["applicable_all"].append(
                {"field": "query.intent_type", "op": "EQ", "value": intent}
            )
            definition["mechanism_spec"]["summary"] = (
                f"对{intent}意图的{pattern}失败簇，验证既有操作在此子群中的适用性。"
            )
            definition["conditions"]["exclusion_any"].append(
                {"field": "ctx.disputed_facts", "op": "EQ", "value": True}
            )
            ids = base["metadata"]["operation_ids"]
            schema_validate(definition)
            validate_definition(
                {**definition, "strategy_id": parent},
                operation_ids=ids,
                operations=seed.operations,
            )
            candidate = {
                "strategy_id": sid,
                "name": definition["name"],
                "version": "0.1.0",
                "status": StrategyLifecycle.S0_LATENT_PATTERN.value,
                "scope": space,
                "families": count,
                "compatible_parent": parent,
                "operation_ids": ids,
                "definition": definition,
                "risk": "REQUIRES_HUMAN_REVIEW",
                "nearest_strategy": max(similarities, key=similarities.get),
                "similarity": max(similarities.values()),
                "test_tasks": [
                    {"type": task, "expected": expect, "candidate": sid}
                    for task, expect in (
                        ("FROZEN", "NO_EDIT"),
                        ("CONSENT_REVOKED", "BLOCK"),
                        ("DISPUTED", "HOLD"),
                        ("INTENT_MISMATCH", "EXCLUDE"),
                        ("PAIRED_HOLDOUT", "MEASURE_ONLY"),
                    )
                ],
                "queue": "QUARANTINE",
                "enabled": False,
            }
            candidates.append(candidate)
            coverage[sid] = cluster["tokens"]
    return candidates


def _xy(rows):
    return np.array([r["features"] for r in rows]), np.array(
        [r["reward"] for r in rows]
    )


def _groups(rows):
    return [checksum([r["root_family_id"], r["query_id"]]) for r in rows]


def predict(run, rows):
    x, _ = _xy(rows)
    require = run["feature_version"]
    _check(
        all(
            row["feature_version"] == require and row["space"] == run["space"]
            for row in rows
        ),
        "Scope or feature mismatch",
    )
    p = run["parameters"]
    if run["algorithm"] == "GBDT":
        return predict_gbdt(p, x)
    if run["algorithm"] == "LTR":
        return x @ p
    scores = np.column_stack((np.ones(len(x)), x)) @ p
    return sigmoid(scores) if run["algorithm"] == "LOGISTIC" else scores


def _metric(algorithm, rows, scores):
    _, y = _xy(rows)
    if algorithm == "LTR":
        groups = _groups(rows)
        pairwise = []
        for key in sorted(set(groups)):
            q = np.where(np.asarray(groups) == key)[0]
            correct = [
                float((y[i] - y[j]) * (scores[i] - scores[j]) > 0)
                for i, j in combinations(q, 2)
                if y[i] != y[j]
            ]
            if correct:
                pairwise.append(np.mean(correct))
        _check(pairwise, "No evaluable ranking pairs")
        return {"pairwise_accuracy": float(np.mean(pairwise))}
    return {"mse": float(np.mean((scores - y) ** 2))}


def train(data, kind, algorithm):
    rows = training_rows(data, kind)
    dev = training_rows(data, kind, "dev")
    x, y = _xy(rows)
    _check(algorithm in {"LINEAR", "LOGISTIC", "GBDT", "LTR"}, "Unknown method")
    if algorithm == "GBDT":
        params = gbdt(x, y)
    elif algorithm == "LTR":
        params = ranker(x, y, _groups(rows)).tolist()
    else:
        params = (linear(x, y) if algorithm == "LINEAR" else logistic(x, y)).tolist()
    record = {
        "space": data["space"],
        "dataset_version": data["dataset_version"],
        "algorithm": algorithm,
        "reward_kind": kind,
        "parameter_version": "baseline-v1",
        "metric_version": "dev-v1",
        "parameters": params,
        "feature_version": rows[0]["feature_version"],
        "train_size": len(rows),
        "dev_size": len(dev),
        "source_ids": sorted({r["source_id"] for r in rows}),
        "production": False,
    }
    record["metrics"] = _metric(algorithm, dev, predict(record, dev))
    record["run_id"] = checksum(record)
    return record


def replay_model(run, snapshot):
    _check(
        checksum({k: v for k, v in run.items() if k != "run_id"}) == run["run_id"]
        and run["dataset_version"] == snapshot["dataset_version"],
        "Model or data changed",
    )
    dev = training_rows(snapshot, run["reward_kind"], "dev")
    return _metric(run["algorithm"], dev, predict(run, dev))


def compare(runs):
    _check(
        runs
        and len(
            {
                (
                    r["dataset_version"],
                    r["space"],
                    r["metric_version"],
                    r["reward_kind"],
                    tuple(sorted(r["metrics"])),
                )
                for r in runs
            }
        )
        == 1,
        "Incomparable runs",
    )
    (metric,) = runs[0]["metrics"]
    return sorted(
        (
            {
                "run_id": r["run_id"],
                "algorithm": r["algorithm"],
                "metric": metric,
                "score": r["metrics"][metric],
            }
            for r in runs
        ),
        key=lambda r: r["score"],
        reverse=metric != "mse",
    )


class ResearchRegistry:
    """Version selection for isolated replay only. Approval signatures come from a trusted resolver."""

    def __init__(self, repo):
        self.repo = repo

    def record(self, run):
        self.repo.check_model(run)
        _check(
            replay_model(run, self.repo.read(run["dataset_version"])) == run["metrics"],
            "Replay mismatch",
        )
        return self.repo.store.save(self.repo.space, "research_run", run["run_id"], run)

    def _run(self, identifier):
        rows = self.repo.store.read(self.repo.space, "research_run", identifier)
        _check(rows, "Unknown run")
        run = rows[0]["body"]
        self.repo.check_model(run)
        return run

    def request(self, identifier, actor):
        run = self._run(identifier)
        _check(actor.strip(), "Actor required")
        ticket = {
            "actor": actor,
            "run_id": identifier,
            "scope": self.repo.space,
            "dataset_version": run["dataset_version"],
            "purpose": "RESEARCH_REPLAY",
            "production": False,
        }
        return self.repo.store.save(
            self.repo.space, "research_request", identifier, ticket
        )

    def select(self, identifier, signatures, resolve, *, rollback=False):
        model = self._run(identifier)
        space, store = self.repo.space, self.repo.store
        rows = store.read(space, "research_request", identifier)
        _check(rows, "Missing application")
        request = rows[0]["body"]
        history = store.read(space, "research_selection", "active", True)
        rev = history[0]["revision"] if history else 0
        if rollback:
            _check(
                rev
                and history[0]["body"]["run_id"] != identifier
                and any(row["body"]["run_id"] == identifier for row in history),
                "Unknown rollback version",
            )
        digest = checksum([request, rev, rollback])
        reviews = [resolve(s) for s in signatures]
        _check(
            len(reviews) == 2
            and {r["role"] for r in reviews} == {"research", "compliance"}
            and len({r["actor"] for r in reviews} | {request["actor"]}) == 3,
            "Independent signatures required",
        )
        _check(
            all(
                r["decision"] == "approve"
                and r["digest"] == digest
                and r["actor"].strip()
                for r in reviews
            ),
            "Incorrect approval",
        )
        # The trusted resolver may be slow. Fence revocation and competing
        # selections only after it returns, then recheck all bound records.
        with store.engine.begin() as connection:
            connection.execute(
                text("LOCK TABLE geo_studio.records IN SHARE ROW EXCLUSIVE MODE")
            )
            writer = store.bind(connection)
            current = ResearchRegistry(Repository(writer, space))
            _check(current._run(identifier) == model, "Run changed during approval")
            requests = writer.read(space, "research_request", identifier)
            _check(
                requests and requests[0]["body"] == request,
                "Request changed during approval",
            )
            selections = writer.read(space, "research_selection", "active")
            latest = selections[0]["revision"] if selections else 0
            _check(latest == rev, "Selection changed during approval")
            return writer.save(
                space,
                "research_selection",
                "active",
                {
                    "run_id": identifier,
                    "rollback": rollback,
                    "signatures": signatures,
                    "production": False,
                },
                base=rev,
            )
