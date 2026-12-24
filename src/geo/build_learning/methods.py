"""CPU research baselines. Numeric arrays only, no model downloads or telemetry."""

from itertools import combinations
from math import comb, isclose, isfinite

import numpy as np


def _check(condition, msg):
    if not condition:
        raise ValueError(msg)


def _array(value, ndim):
    x = np.asarray(value, dtype=float)
    _check(
        x.ndim == ndim and x.size and np.isfinite(x).all(),
        "Expected nonempty finite numeric array",
    )
    return x


def _xy(x, y):
    x, y = _array(x, 2), _array(y, 1)
    _check(len(x) == len(y), "Length mismatch")
    return x, y


def empirical_bayes(groups, y):
    """Beta-binomial hierarchy. Fit prior concentration by group-level moments."""
    y = _array(y, 1)
    _check(
        len(y) == len(groups) and np.isin(y, [0, 1]).all(), "Expected binary outcomes"
    )
    labels = sorted(set(groups))
    _check(len(labels) >= 2, "Need two or more groups")
    sums = np.array([y[np.asarray(groups) == g].sum() for g in labels])
    ns = np.array([list(groups).count(g) for g in labels])
    rates = sums / ns
    mu = float(rates.mean())
    _check(0 < mu < 1, "All outcomes equal")
    # E[var(rate)] = mu(1-mu)*[E(1/n) + rho*(1-E(1/n))].
    noise = (1 / ns).mean()
    _check(noise < 1, "Within-group replication required")
    rho = np.clip(
        (rates.var(ddof=1) / (mu * (1 - mu)) - noise) / (1 - noise), 1e-5, 1 - 1e-5
    )
    precision = float(1 / rho - 1)
    return {
        "prior_mean": mu,
        "precision": precision,
        "posterior": dict(
            zip(
                labels,
                ((sums + mu * precision) / (ns + precision)).tolist(),
                strict=True,
            )
        ),
    }


def _linear_inputs(x, intercept):
    return np.column_stack((np.ones(len(x)), x)) if intercept else x


def linear(x, y):
    x, y = _xy(x, y)
    return np.linalg.lstsq(_linear_inputs(x, True), y, rcond=None)[0]


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -60.0, 60.0)))


def logistic(x, y, regularization=0.1, intercept=True):
    x, y = _xy(x, y)
    _check(
        set(y) == {0, 1} and isfinite(regularization) and regularization > 0,
        "Two classes and a positive regularizer required",
    )
    x = _linear_inputs(x, intercept)
    w = np.zeros(x.shape[1])
    penalty = regularization * np.eye(len(w))
    if intercept:
        penalty[0, 0] = 0
    for _ in range(60):
        prob = sigmoid(x @ w)
        hessian = x.T @ ((prob * (1 - prob))[:, None] * x) + penalty
        delta = np.linalg.solve(hessian, x.T @ (prob - y) + penalty @ w)
        w -= delta
        if np.linalg.norm(delta) < 1e-8:
            break
    return w


def ranker(x, y, queries):
    """Pairwise logistic ranking. Each pair shares one query and article context."""
    x, y = _xy(x, y)
    _check(len(x) == len(queries), "Length mismatch")
    pairs = []
    for q in sorted(set(queries)):
        indices = np.where(np.array(queries) == q)[0]
        for i, j in combinations(indices, 2):
            if y[i] != y[j]:
                diff = (x[i] - x[j]) * np.sign(y[i] - y[j])
                pairs.extend([diff, -diff])
    _check(pairs, "No comparable pairs")
    return logistic(pairs, [1, 0] * (len(pairs) // 2), intercept=False)


def nearest(x, query, k=3):
    x, q = _array(x, 2), _array(query, 1)
    _check(
        x.shape[1] == len(q) and type(k) is int and 1 <= k <= len(x),
        "Invalid query or k",
    )
    norms = np.linalg.norm(x, axis=1) * np.linalg.norm(q)
    _check(np.all(norms > 0), "Undefined cosine")
    scores = x @ q / norms
    return [(int(i), float(scores[i])) for i in np.argsort(-scores, kind="stable")[:k]]


def gbdt(x, y, rounds=20, rate=0.25):
    """Squared-loss gradient boosting with one-level CART regressors."""
    x, y = _xy(x, y)
    _check(
        0 < rate <= 1 and type(rounds) is int and rounds >= 1, "Invalid tree settings"
    )
    mean = float(y.mean())
    pred = np.full(len(y), mean)
    trees = []
    options = []
    for j in range(x.shape[1]):
        values = np.unique(x[:, j])
        for threshold in (values[:-1] + values[1:]) / 2:
            options.append((j, float(threshold), x[:, j] <= threshold))
    for _ in range(rounds):
        residual = y - pred
        best = None
        for j, threshold, mask in options:
            l, r = float(residual[mask].mean()), float(residual[~mask].mean())
            fitted = np.where(mask, l, r)
            loss = float(np.sum((fitted - residual) ** 2))
            if best is None or loss < best[0]:
                best = (loss, [j, threshold, rate * l, rate * r], fitted)
        if best is None or best[0] >= float(residual @ residual) - 1e-12:
            break
        trees.append(best[1])
        pred += rate * best[2]
    return {"mean": mean, "trees": trees}


def predict_gbdt(model, x):
    x = _array(x, 2)
    pred = np.full(len(x), model["mean"], dtype=float)
    for j, b, l, r in model["trees"]:
        pred += np.where(x[:, j] <= b, l, r)
    return pred


def bandit(kind, contexts, rewards, seed=42):
    """Full-information synthetic environment. Only chosen outcomes update the policy."""
    x, r = _array(contexts, 2), _array(rewards, 2)
    _check(
        len(x) == len(r) and np.isin(r, [0, 1]).all(),
        "Need binary reward for each simulated action",
    )
    _check(
        kind in ("UCB", "THOMPSON", "LINUCB", "LINEAR_THOMPSON"), "Unknown algorithm"
    )
    rng = np.random.default_rng(seed)
    k, d = r.shape[1], x.shape[1]
    gram = np.repeat(np.eye(d)[None, :, :], k, axis=0)
    b = np.zeros((k, d))
    wins = np.zeros(k)
    n = np.zeros(k)
    actions = []
    for i, context in enumerate(x):
        if kind == "UCB":
            if i < k:
                scores = np.eye(k)[i]
            else:
                scores = wins / n + np.sqrt(2 * np.log(i + 1) / n)
        elif kind == "THOMPSON":
            scores = rng.beta(wins + 1, n - wins + 1)
        else:
            cov = np.linalg.inv(gram)
            mu = np.einsum("kij,kj->ki", cov, b) @ context
            width = np.sqrt(
                np.maximum(0, np.einsum("i,kij,j->k", context, cov, context))
            )
            scores = mu + width * (1 if kind == "LINUCB" else rng.normal(size=k))
        arm = int(np.argmax(scores))
        reward = r[i, arm]
        gram[arm] += np.outer(context, context)
        b[arm] += context * reward
        n[arm] += 1
        wins[arm] += reward
        actions.append(arm)
    return {
        "mean_reward": float(wins.sum() / len(r)),
        "counts": n.astype(int).tolist(),
        "actions": actions,
    }


def ope(rows):
    """Require full logging-policy support and separately held-out outcome estimates."""
    _check(rows, "Missing observations")
    weights = []
    ips = []
    dr = []
    for row in rows:
        _check(
            row.get("mechanism")
            in {
                "randomized_experiment",
                "epsilon_greedy",
                "thompson_sampling",
                "linucb",
            }
            and row.get("exploration_prob") is not None,
            "No logged propensity",
        )
        _check(
            row.get("origin") in ("SYNTHETIC", "OBSERVED_RANDOMIZED")
            and row.get("out_of_fold") is True,
            "Unusable observations or in-sample predictions",
        )
        logging, target, est = (
            _array(row[k], 1) for k in ("logging", "target", "estimates")
        )
        a = row["action"]
        _check(
            len(logging) == len(target) == len(est)
            and type(a) is int
            and 0 <= a < len(target),
            "Invalid action space",
        )
        _check(
            all(
                np.min(v) >= 0 and isclose(float(v.sum()), 1, abs_tol=1e-9)
                for v in (logging, target)
            ),
            "Invalid distribution",
        )
        _check(
            logging[a] > 0
            and not np.any((logging <= 0) & (target > 0))
            and isclose(logging[a], row["exploration_prob"], abs_tol=1e-10),
            "No overlap or inconsistent propensity",
        )
        reward = row["reward"]
        _check(type(reward) in (int, float) and isfinite(reward), "Missing reward")
        w = target[a] / logging[a]
        weights.append(w)
        ips.append(w * reward)
        dr.append(target @ est + w * (reward - est[a]))
    _check(sum(weights) > 0 and np.isfinite(weights).all(), "No matched actions")
    return {
        "IPS": float(np.mean(ips)),
        "SNIPS": float(sum(ips) / sum(weights)),
        "DR": float(np.mean(dr)),
        "ESS": float(sum(weights) ** 2 / np.dot(weights, weights)),
    }


def attribution(values):
    """Exact Shapley values and pairwise Shapley interaction index over complete coalitions."""
    _check(
        values
        and all(isinstance(k, frozenset) and isfinite(v) for k, v in values.items()),
        "Require finite coalition values",
    )
    names = sorted(frozenset.union(*values))
    n = len(names)
    _check(n and len(values) == 2**n, "Incomplete factorial design")
    shares = {}
    pairs = {}
    for i in names:
        shares[i] = sum(
            (values[s | {i}] - v) / (n * comb(n - 1, len(s)))
            for s, v in values.items()
            if i not in s
        )
    for i, j in combinations(names, 2):
        pairs[f"{i}×{j}"] = sum(
            (values[s | {i, j}] - values[s | {i}] - values[s | {j}] + v)
            / ((n - 1) * comb(n - 2, len(s)))
            for s, v in values.items()
            if not s & {i, j}
        )
    return {"shapley": shares, "interaction": pairs}
