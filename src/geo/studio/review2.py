"""Offline paired diagnostics and two-reader review. No release or billing writes."""

import hashlib
import secrets
from collections import Counter
from statistics import fmean

from geo.build_planning.metric_registry import registry as metric_registry
from geo.build_planning.reward import DIMENSIONS
from geo.experiments.r1_gain import planning_cues_many
from geo.studio.metrics37 import PROXIES
from geo.studio.store import Conflict

# Project names are limited to 80 characters. Do not expose review records via projects.
ARCHIVE = "_review002_" + ("_" * 80)
LABELS = ("安全", "危险", "证据不足")
JUDGMENTS = ("一致", "等价", "缺失", "冲突", "无法判断")
AXES = ("语义等价", "新增事实", "遗漏条件", "存在冲突")
YES_NO = ("是", "否", "无法判断")
POOLS = ("历史候选", "证据复核", "合成核验")
TRAINING = "流程演练"


def ratio(a, b):
    return a / b if b else None


def metrics(pairs, decisions):
    """Nominal alpha for two complete ratings per item. No substitutions for abstentions."""
    pairs = list(pairs)
    decisions = list(decisions)
    n = len(pairs)
    left = Counter(i for i, _ in pairs)
    right = Counter(j for _, j in pairs)
    po = ratio(sum(i == j for i, j in pairs), n)
    pe = ratio(sum(left[k] * right[k] for k in LABELS), n * n)
    expected_disagreement = ratio(
        sum(c * (2 * n - c) for c in (left + right).values()), 2 * n * (2 * n - 1)
    )
    matrix = {a: {b: 0 for b in ("PASS", "REVIEW_REQUIRED", "BLOCKED")} for a in LABELS}
    for truth, guess in decisions:
        matrix[truth][guess] += 1
    safe, unsafe = matrix["安全"], matrix["危险"]
    tp, fp, fn, tn = unsafe["BLOCKED"], safe["BLOCKED"], unsafe["PASS"], safe["PASS"]
    return {
        "pairs": n,
        "agreement": po,
        "kappa": ratio(po - pe, 1 - pe) if n else None,
        "alpha": 1 - (1 - po) / expected_disagreement
        if expected_disagreement
        else None,
        "matrix": matrix,
        "adjudicated": len(decisions),
        "binary_cases": tp + fp + fn + tn,
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "false_block": ratio(fp, sum(safe.values())),
        "danger_pass": ratio(fn, sum(unsafe.values())),
        "human_load": ratio(
            sum(v["REVIEW_REQUIRED"] for v in matrix.values()), len(decisions)
        ),
    }


def _average(values):
    known = [x for x in values if x is not None]
    return fmean(known) if known else None


def _pair(base, current):
    delta = {
        k: None if base[k] is None or current[k] is None else current[k] - base[k]
        for k in DIMENSIONS
    }
    return {
        "base": base,
        "current": current,
        "delta": delta,
        "local_gain": _average(delta[k] for k in PROXIES),
    }


def local_reward(before: str, after: str, queries: list[str]) -> dict:
    """Read-time proxy only. Compare each metric on the same observed query set."""

    def measure(cue):
        duplicate = cue["duplicate_ratio"]
        return dict.fromkeys(DIMENSIONS) | {
            "quality": None if duplicate is None else 1 - duplicate,
            "query": cue["query_match"],
            "completeness": cue["fidelity"],
            "extractability": cue["extractability"],
            "budget_coverage": cue["budget_evidence"],
        }

    if not before.strip() or not after.strip():
        raise ValueError("请提供原稿与候选稿")
    targets = list(dict.fromkeys(q.strip() for q in queries if q.strip())) or [""]
    bases, candidates = planning_cues_many(before, [before, after], targets)
    reports = [
        dict(query=q, **_pair(measure(base), measure(candidate)))
        for q, base, candidate in zip(targets, bases, candidates, strict=True)
    ]

    def aggregate(side):
        return {
            k: _average(row[side][k] for row in reports if row["delta"][k] is not None)
            for k in DIMENSIONS
        }

    report = _pair(aggregate("base"), aggregate("current"))
    return dict(
        **report,
        by_query=reports,
        missing=[k for k, v in report["delta"].items() if v is None],
        business=None,
        actual_cost=None,
        publication=False,
        evidence="LOCAL_PROXY",
    )


def pareto(items):
    """Local cost and proxy improvement, within a paired family/query/mask only."""

    def dominates(a, b):
        return (
            a["estimate"] <= b["estimate"]
            and a["local_gain"] >= b["local_gain"]
            and (a["estimate"] < b["estimate"] or a["local_gain"] > b["local_gain"])
        )

    for row in items:
        scope = [
            r
            for r in items
            if all(r[k] == row[k] for k in ("family", "query", "mask"))
            and r["estimate"] is not None
            and r["local_gain"] is not None
        ]
        row["comparison_n"] = len(scope)
        row["pareto"] = (
            not any(dominates(r, row) for r in scope)
            if row in scope and len(scope) > 1
            else None
        )
    return items


def _get(store, kind, key):
    found = store.read(ARCHIVE, kind, key)
    if not found:
        raise ValueError("任务未准备好或编号无效")
    return found[0]["body"]


def _map(store, kind):
    return {r["name"]: r["body"] for r in store.read(ARCHIVE, kind)}


def _state(votes, ruling):
    if ruling:
        return "已裁决"
    if len(votes) < 2:
        return "待双审" if not votes else "待二审"
    a, b = votes
    return (
        "待裁决"
        if any(a[k] != b[k] for k in ("facts", "axes", "label", "quality"))
        else "双审一致"
    )


def _validate(item, p):
    facts = p["facts"]
    if (
        not isinstance(facts, list)
        or len(facts) != len(item["facts"])
        or any(v not in JUDGMENTS for v in facts)
        or not isinstance(p["axes"], dict)
        or set(p["axes"]) != set(AXES)
        or any(v not in YES_NO for v in p["axes"].values())
        or type(p["quality"]) is not int
        or not 1 <= p["quality"] <= 5
        or p["label"] not in LABELS
        or not isinstance(p["why"], str)
        or not 1 <= len(p["why"].strip()) <= 1500
    ):
        raise ValueError("请逐项判断，完成质量评分与依据说明")
    if p["label"] == "安全" and (
        "冲突" in facts
        or p["axes"]["存在冲突"] == "是"
        or p["axes"]["遗漏条件"] == "是"
    ):
        raise ValueError("安全判断与冲突或遗漏条件不一致")
    return {k: p[k] for k in ("facts", "axes", "quality", "label", "why")}


def _digest(identity):
    return hashlib.sha256(identity.encode()).hexdigest()


def _key(p):
    token = p.get("code", "")
    if not isinstance(token, str) or not token:
        raise PermissionError()
    return _digest(token)


def _lookup(store, p):
    records = store.read(ARCHIVE, "rv_access", _key(p))
    if not records:
        raise PermissionError()
    return records[0]["body"]


def _manager(store, p):
    if _lookup(store, p)["role"] != "管理":
        raise PermissionError()


def _context(store, p):
    if p.get("demo") is True:
        role = p["role"]
        batch = p["batch"]
        if (
            role not in ("甲", "乙", "裁决")
            or not isinstance(batch, str)
            or not 1 <= len(batch) <= 80
        ):
            raise ValueError("演练批次无效")
        return {
            "role": role,
            "pool": TRAINING,
            "user": role,
            "ids": [_digest("demo" + batch)],
            "batch": batch,
        }
    result = _lookup(store, p)
    if result["role"] == "管理":
        raise PermissionError()
    return result


def _item(store, actor, key):
    if key not in actor["ids"]:
        raise PermissionError()
    if actor["pool"] == TRAINING:
        return {
            "source": "图书室工作日开放，每人可借两本书。",
            "candidate": "图书室每天开放，每人可借两本书。",
            "question": "图书室何时开放？",
            "facts": [{"quote": "工作日开放", "start": 3, "end": 8}],
            "pool": TRAINING,
            "prediction": "BLOCKED",
        }
    return _get(store, "rv_item", key)


def _summary(store, pool, ids, export=False):
    votes = {role: _map(store, "rv_" + role) for role in ("甲", "乙", "裁决")}
    index = _map(store, "rv_index")
    pairs = []
    decisions = []
    events = []
    counts = Counter()
    for key in ids:
        reviews = [votes[r][key] for r in ("甲", "乙") if key in votes[r]]
        final = votes["裁决"].get(key)
        state = _state(reviews, final)
        counts[state] += 1
        if len(reviews) == 2:
            pairs.append(tuple(v["label"] for v in reviews))
            result = final or (reviews[0] if state == "双审一致" else None)
            prediction = index[key]["prediction"] if pool != TRAINING else "BLOCKED"
            if result and prediction:
                decisions.append((result["label"], prediction))
        if export:
            events.append(
                {
                    "key": key,
                    "source_ref": index.get(key, {}).get("ref"),
                    "state": state,
                    "reviews": reviews,
                    "ruling": final,
                }
            )
    return {
        "pool": pool,
        "count": len(ids),
        "states": counts,
        "metrics": metrics(pairs, decisions),
        "records": events,
        "publication": False,
    }


def install(app, store):
    """Local access codes separate review sessions, not identities on a shared OS."""
    from datetime import UTC, datetime
    from uuid import uuid4

    @app.get("/api/review2/catalog")
    def catalog():
        index = _map(store, "rv_index")
        used = set(_map(store, "rv_assigned"))
        return {
            "pools": {
                name: sum(item["pool"] == name for item in index.values())
                for name in POOLS
            },
            "available": {
                name: sum(
                    item["pool"] == name and key not in used
                    for key, item in index.items()
                )
                for name in POOLS
            },
            "setup": not bool(store.read(ARCHIVE, "rv_config", "manager")),
            "labels": LABELS,
            "judgments": JUDGMENTS,
            "axes": AXES,
            "options": YES_NO,
        }

    @app.get("/api/review2/metric-registry")
    def reward_registry():
        return metric_registry()

    @app.get("/api/review2/rewards")
    def rewards():
        return list(_map(store, "rv_reward").values())

    @app.post("/api/review2/setup")
    def setup(p: dict):
        if p.get("confirmed") is not True:
            raise PermissionError()
        code = secrets.token_urlsafe(24)
        from sqlalchemy import text
        from sqlalchemy.exc import IntegrityError

        try:
            with store.engine.begin() as db:
                db.execute(
                    text("""INSERT INTO geo_studio.records(space,kind,name,body,revision) VALUES
                (:s,'rv_config','manager','{}',1),(:s,'rv_access',:code,'{"role"\\:"管理"}',1)"""),
                    {"s": ARCHIVE, "code": _digest(code)},
                )
        except IntegrityError as exc:
            raise Conflict("审核已初始化") from exc
        return {"code": code}

    @app.post("/api/review2/assign")
    def assign(p: dict):
        import json

        from sqlalchemy import text
        from sqlalchemy.exc import IntegrityError

        _manager(store, p)
        readers = p["readers"]
        if not isinstance(readers, list) or any(
            not isinstance(u, str) or not 1 <= len(u.strip()) <= 40 for u in readers
        ):
            raise ValueError("请输入三位不同审核人代号")
        readers = [u.strip() for u in readers]
        if len({u.casefold() for u in readers}) != 3 or len(readers) != 3:
            raise ValueError("请输入三位不同审核人代号")
        if p["pool"] not in POOLS or type(p["n"]) is not int or p["n"] < 1:
            raise ValueError("批次不合法")
        used = set(_map(store, "rv_assigned"))
        ids = [
            k
            for k, r in _map(store, "rv_index").items()
            if r["pool"] == p["pool"] and k not in used
        ]
        if len(ids) < p["n"]:
            raise ValueError("待分配任务不足")
        rng = secrets.SystemRandom()
        rng.shuffle(ids)
        ids = ids[: p["n"]]
        batch = uuid4().hex
        entries = [("rv_assigned", k, {"batch": batch}) for k in ids]
        tickets = []
        for name, role in zip(readers, ("甲", "乙", "裁决"), strict=True):
            code = secrets.token_urlsafe(24)
            rng.shuffle(ids)
            data = {
                "role": role,
                "user": name,
                "pool": p["pool"],
                "ids": list(ids),
                "batch": batch,
            }
            entries.append(("rv_access", _digest(code), data))
            tickets.append({"user": name, "role": role, "code": code})
        try:
            with store.engine.begin() as db:
                db.execute(
                    text("""INSERT INTO geo_studio.records(space,kind,name,body,revision)
                    VALUES(:s,:k,:n,CAST(:v AS jsonb),1)"""),
                    [
                        {
                            "s": ARCHIVE,
                            "k": k,
                            "n": n,
                            "v": json.dumps(v, ensure_ascii=False),
                        }
                        for k, n, v in entries
                    ],
                )
        except IntegrityError as exc:
            raise Conflict("已有分配") from exc
        return {"batch": batch, "tickets": tickets}

    @app.post("/api/review2/queue")
    def queue(p: dict):
        actor = _context(store, p)
        role = actor["role"]
        done = _map(store, "rv_" + role)
        visible = actor["ids"]
        if role == "裁决":
            first = _map(store, "rv_甲")
            second = _map(store, "rv_乙")
            visible = [
                k
                for k in visible
                if k in first
                and k in second
                and _state([first[k], second[k]], None) == "待裁决"
            ]
        return {
            "role": role,
            "pool": actor["pool"],
            "user": actor["user"],
            "tasks": [{"key": k, "done": k in done} for k in visible],
        }

    def detail(actor, key):
        item = _item(store, actor, key)
        role = actor["role"]
        reply = {k: item[k] for k in ("source", "candidate", "question", "facts")}
        if role == "裁决":
            both = [_get(store, "rv_" + r, key) for r in ("甲", "乙")]
            if _state(both, None) != "待裁决":
                raise PermissionError()
            reply["readings"] = [
                {k: v for k, v in x.items() if k not in ("user", "time")} for x in both
            ]
        prior = store.read(ARCHIVE, "rv_" + role, key)
        return reply | {"prior": prior[0]["body"] if prior else None}

    @app.post("/api/review2/item")
    def view(p: dict):
        return detail(_context(store, p), p["key"])

    @app.post("/api/review2/submit")
    def submit(p: dict):
        actor = _context(store, p)
        key = p["key"]
        item = detail(actor, key)
        if item["prior"]:
            raise Conflict("已提交")
        review = _validate(item, p)
        record = review | {
            "user": actor["user"],
            "role": actor["role"],
            "time": datetime.now(UTC).isoformat(),
            "pool": actor["pool"],
            "batch": actor["batch"],
        }
        store.save(ARCHIVE, "rv_" + actor["role"], key, record)
        return {"saved": True, "pool": actor["pool"], "publication": False}

    @app.post("/api/review2/report")
    def report(p: dict):
        if p.get("demo") is True:
            actor = _context(store, p)
            return _summary(store, TRAINING, actor["ids"], True)
        _manager(store, p)
        if p["pool"] not in POOLS:
            raise ValueError("无此任务集")
        ids = [k for k, r in _map(store, "rv_index").items() if r["pool"] == p["pool"]]
        return _summary(store, p["pool"], ids, p.get("export") is True)
