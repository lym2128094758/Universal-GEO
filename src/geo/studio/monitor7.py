"""Version-bound monitoring and offline policy evaluation in isolated research scopes.

A research batch is a vector of paired gains, never a production experiment or
a label for training. Human-authorized lifecycle changes use the existing trusted
resolver. No browser action constructs that resolver or writes to scope2.
"""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from math import isfinite

from geo.build_learning.methods import ope
from geo.build_learning.warehouse import checksum, stamp
from geo.build_lifecycle import apply_event
from geo.domain.state_machines import StrategyLifecycle as S
from geo.studio.flow import digest
from geo.studio.lab2_learning import qualification
from geo.studio.store import Conflict

SYNTHETIC = "LOCAL_SYNTHETIC"


def _check(flag, reason):
    if not flag:
        raise ValueError(reason)


def _time(value):
    if isinstance(value, datetime):
        _check(value.utcoffset() is not None, "事件时间需要时区")
        return value.astimezone(UTC)
    _check(isinstance(value, str), "事件时间无效")
    return stamp(value)


def _label(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 256


def _number(v):
    return type(v) in (int, float) and abs(v) < 1e12 and isfinite(v)


def create_monitor(space, key, body, *, half_life_days=30):
    p = deepcopy(body["profile"])
    fields = body["fields"]
    _check(
        _label(space)
        and digest(space, p["strategy_id"], fields) == key == p["scope"]
        and fields["version"] == p["version"]
        and fields["model"] == p["model_version"]
        and fields["product"] == p["platform_version"]
        and p["projection"] == "ISOLATED_RESEARCH"
        and p["production_enabled"] is False,
        "项目、作用域或版本不一致",
    )
    _check(
        type(half_life_days) is int and 1 <= half_life_days <= 3650, "证据半衰期无效"
    )
    sources = sorted(set(body.get("sources", [])))
    _check(all(_label(s) and s != SYNTHETIC for s in sources), "资料来源无效")
    origin = {
        "space": space,
        "key": key,
        "fields": deepcopy(fields),
        "profile": p,
        "sources": sources,
        "half_life_days": half_life_days,
    }
    return {
        "initial": origin,
        "anchor": checksum(origin),
        "profile": deepcopy(p),
        "events": [],
        "samples": [],
        "revoked": [],
        "statistics": {},
        "production": False,
    }


def _statistics(state, at):
    wsum = mean_sum = square_sum = 0.0
    values = []
    p = state["profile"]
    expired = any(
        p[k] and _time(p[k]) <= at
        for k in ("valid_until", "consent_until", "evidence_until", "approval_until")
    )
    for row in sorted(
        state["samples"], key=lambda r: (_time(r["available_at"]), r["id"])
    ):
        if (
            expired
            or row["source"] in state["revoked"]
            or _time(row["expires_at"]) <= at
        ):
            continue
        age = (at - _time(row["available_at"])).total_seconds() / 86400
        weight = 2 ** (-age / state["initial"]["half_life_days"])
        n = len(row["gains"])
        wsum += n * weight
        square_sum += n * weight**2
        mean_sum += sum(row["gains"]) * weight
        values.extend(row["gains"])
    stats = {
        "active_n": len(values),
        "sample_n": sum(len(s["gains"]) for s in state["samples"]),
        "decayed_mass": wsum,
        "weighted_gain": mean_sum / wsum if wsum else None,
        "effective_n": wsum**2 / square_sum if square_sum else None,
        "drift_status": "INSUFFICIENT_DATA",
        "negative_streak": len(values) >= 3 and max(values[-3:]) < 0,
    }
    signals = {}
    if len(values) >= 40:
        if len(set(values[:20])) < 2:
            stats["drift_status"] = "CONSTANT_BASELINE"
        else:
            stats["drift_status"] = "MONITORED"
            signals = {
                "reference": [-v for v in values[:20]],
                "observed": [-v for v in values[20:][-200:]],
            }
    return stats, signals


def _batch(state, e, t):
    rows = state["samples"]
    _check(
        _label(e.get("id")) and not any(r["id"] == e["id"] for r in rows),
        "重复或缺失批次",
    )
    _check(e.get("scope") == state["initial"]["key"], "样本作用域不匹配")
    _check(e.get("origin") in ("SYNTHETIC", "RESEARCH_OBSERVATION"), "样本来源缺失")
    if rows:
        _check(e["origin"] == rows[0]["origin"], "不得混合合成样本与历史观测")
    src = e.get("source")
    _check(
        (e["origin"] == "SYNTHETIC" and src == SYNTHETIC)
        or (
            e["origin"] == "RESEARCH_OBSERVATION"
            and src in state["initial"]["sources"]
            and src not in state["revoked"]
            and e.get("authorized") is True
            and e.get("verified") is True
        ),
        "来源未授权、已撤权或未核验",
    )
    available, expires = _time(e["available_at"]), _time(e["expires_at"])
    _check(available <= t < expires, "样本尚未到达或已失效")
    p = state["profile"]
    _check(
        not p["evidence_revoked"] and not p["fact_risk"] and not p["observation_hold"],
        "风险或撤权未解除",
    )
    for field in ("valid_until", "consent_until", "approval_until", "evidence_until"):
        if p[field]:
            _check(t < _time(p[field]), "作用域已过期")
    if p["valid_from"]:
        _check(available >= _time(p["valid_from"]), "观测早于作用域有效期")
    gains = e.get("gains")
    _check(
        isinstance(gains, list) and 1 <= len(gains) <= 500 and all(map(_number, gains)),
        "请输入 1 至 500 条有限的配对差值",
    )
    rows.append(
        {
            k: deepcopy(e[k])
            for k in ("id", "origin", "source", "available_at", "expires_at", "gains")
        }
    )


def apply_monitor(state, event, *, at, resolve=None):
    """Project one event. Missing authority, future data and stale input fail closed."""
    t = _time(at)
    when = t.isoformat()
    initial = state["initial"]
    _check(
        checksum(initial) == state["anchor"] and state["production"] is False,
        "监控来源不一致",
    )
    p = state["profile"]
    _check(
        p["scope"] == initial["key"]
        and p["version"] == initial["fields"]["version"]
        and p["production_enabled"] is False
        and p["status"] != S.S12_RETIRED_NEGATIVE,
        "作用域已退役或版本不一致",
    )
    _check(
        isinstance(event, dict)
        and "at" not in event
        and event.get("scope", p["scope"]) == p["scope"]
        and event.get("strategy_id", p["strategy_id"]) == p["strategy_id"]
        and event.get("version", p["version"]) == p["version"],
        "监控事件不匹配",
    )
    nxt = deepcopy(state)
    e = deepcopy(event)
    kind = e["type"]
    if kind == "sample":
        _batch(nxt, e, t)
    elif kind == "revoke":
        source = e["source"]
        _check(
            source in initial["sources"] and source not in nxt["revoked"],
            "资料不属于本作用域或已撤权",
        )
        nxt["revoked"].append(source)
    stats, signals = _statistics(nxt, t)
    nxt["statistics"] = stats
    if kind in ("scan", "sample", "revoke"):
        scan = {"type": "scan", "at": when, **signals}
        if kind == "scan":
            for key in (
                "fact_risk",
                "platform_unavailable",
                "error_counts",
                "model_version",
                "platform_version",
                "feature_version",
                "industry_shift",
                "intent_shift",
            ):
                if key in e:
                    scan[key] = e[key]
        if nxt["revoked"]:
            scan["evidence_revoked"] = True
        p = apply_event(p, scan)
        reasons = []
        if stats["negative_streak"]:
            reasons.append("RESEARCH_NEGATIVE_STREAK")
        if stats["sample_n"] and not stats["active_n"] and not nxt["revoked"]:
            reasons.append("RESEARCH_EVIDENCE_EXPIRED")
        if reasons and not p["paused"]:
            p = apply_event(
                p,
                {
                    "type": "pause",
                    "actor": "scheduler",
                    "reason": reasons[0],
                    "at": when,
                },
            )
    else:
        _check(
            kind in ("request", "review", "pause", "transition", "resume"),
            "不支持此监控事件",
        )
        if kind == "resume":
            _check("DRIFT_REVIEW" not in p["alerts"], "漂移仍未解除")
            _check(
                not nxt["revoked"]
                and not stats["negative_streak"]
                and (not stats["sample_n"] or stats["active_n"]),
                "风险或失效证据仍未解除",
            )
        if kind == "transition":
            _check(
                not p["paused"]
                or e["target"] in (S.S12_RETIRED_NEGATIVE, S.S11_REVERIFY_OR_REVISE),
                "暂停期间不得晋级",
            )
            _check(
                e["target"]
                not in {
                    S.S6_LIVE_RCT_L3,
                    S.S7_CONDITIONAL_CANARY,
                    S.S8_PRODUCTION,
                    S.S9_MONITORING,
                },
                "研究投影不得进入线上阶段",
            )
        p = apply_event(p, {**e, "at": when}, resolve=resolve)
    _check(p["production_enabled"] is False, "不得启用生产策略")
    nxt["profile"] = p
    entry = {
        "at": when,
        "event": e,
        "approval": p["history"][-1]["approval"],
        "previous": state["events"][-1]["digest"]
        if state["events"]
        else state["anchor"],
        "projection": p["history"][-1]["digest"],
        "statistics": checksum(stats),
    }
    entry["digest"] = checksum(entry)
    nxt["events"].append(entry)
    return nxt


def replay_monitor(state):
    initial = state["initial"]
    copy = create_monitor(
        initial["space"],
        initial["key"],
        initial,
        half_life_days=initial["half_life_days"],
    )
    for row in state["events"]:
        copy = apply_monitor(
            copy, row["event"], at=row["at"], resolve=lambda _, r=row: r["approval"]
        )
        _check(copy["events"][-1] == row, "监控历史摘要不符")
    _check(copy == state, "重算与当前投影不一致")
    return copy


def summary(state):
    p = state["profile"]
    stats = state["statistics"]
    result = {
        "key": p["scope"],
        "strategy_id": p["strategy_id"],
        "fields": state["initial"]["fields"],
        "status": p["status"],
        "paused": p["paused"],
        "pause_reason": p["pause_reason"],
        "alerts": p["alerts"],
        "tickets": p["tickets"],
        "history": len(state["events"]),
        "as_of": state["events"][-1]["at"] if state["events"] else None,
        "production": False,
        "origin": state["samples"][0]["origin"] if state["samples"] else None,
        "revoked_n": len(state["revoked"]),
        "half_life_days": state["initial"]["half_life_days"],
        "detectors": p["detectors"] if stats.get("drift_status") == "MONITORED" else {},
        "recommendation": "RETIRED"
        if p["status"] == S.S12_RETIRED_NEGATIVE
        else "HOLD_FOR_REVIEW"
        if p["paused"]
        else "REVIEW"
        if any(r["status"] == "open" for r in p["tickets"])
        else "MONITOR",
        **stats,
    }
    return deepcopy(result)


def estimate_policy(rows, *, space, scope, at, revoked=(), min_propensity=0.01):
    """One complete logged cohort per call. No partial-cohort or model-training fallback."""
    t = _time(at)
    _check(
        _label(space)
        and _label(scope)
        and isinstance(rows, list)
        and 1 <= len(rows) <= 50000,
        "样本组无效",
    )
    _check(_number(min_propensity) and 0 < min_propensity <= 1, "最小倾向概率无效")
    cohort = []
    ids = set()
    families = set()
    policy = None
    for r in rows:
        _check(
            isinstance(r, dict) and r.get("space") == space and r.get("scope") == scope,
            "跨项目或跨作用域记录",
        )
        _check(
            _label(r.get("id")) and r["id"] not in ids and _label(r.get("family")),
            "样本重复或无文章族",
        )
        ids.add(r["id"])
        families.add(r["family"])
        _check(
            _label(r.get("source_id"))
            and r["source_id"] not in revoked
            and r.get("authorized") is True
            and r.get("revoked", False) is False
            and r.get("verdict") == "PASS"
            and _time(r.get("consent_until")) > t,
            "授权或安全条件不满足",
        )
        _check(
            _time(r.get("features_at"))
            <= _time(r.get("decision_time"))
            <= _time(r.get("feedback_time"))
            <= t,
            "未来特征或延迟标签",
        )
        _check(
            _number(r.get("reward"))
            and _number(r.get("exploration_prob"))
            and min_propensity <= r["exploration_prob"] <= 1,
            "收益或倾向概率无效",
        )
        _check(
            all(
                isinstance(r.get(k), list)
                and 2 <= len(r[k]) <= 128
                and all(map(_number, r[k]))
                for k in ("estimates", "target", "logging")
            ),
            "无效的策略分布或预测",
        )
        _check(
            len(r["logging"]) == len(r["target"])
            and all(
                p >= min_propensity or q == 0
                for p, q in zip(r["logging"], r["target"], strict=True)
            ),
            "目标策略缺少足够的倾向支持",
        )
        _check(
            r.get("origin") in ("SYNTHETIC", "OBSERVED_RANDOMIZED")
            and _label(r.get("policy_version"))
            and _label(r.get("experiment_id")),
            "来源、实验或策略版本缺失",
        )
        group = (r["origin"], r["policy_version"], r["experiment_id"], len(r["target"]))
        if policy is None:
            policy = group
        _check(group == policy, "混合来源、实验、动作维度或策略版本")
        if r["origin"] == "OBSERVED_RANDOMIZED":
            _check(
                r.get("actual") == r["reward"]
                and r.get("propensity") == r["exploration_prob"]
                and r.get("verified_l3") is True
                and not qualification(r, t)["causal_screen"],
                "缺少预注册或合格真实标签",
            )
        _check(
            type(r.get("action")) is int and r.get("out_of_fold") is True,
            "缺少动作或折外预测",
        )
        cohort.append(r)
    scores = ope(cohort)
    report = {
        "origin": policy[0],
        "n": len(cohort),
        "families": len(families),
        "scores": scores,
        "min_propensity": min_propensity,
        "training": False,
        "production": False,
        "settlement": None,
        "low_support": scores["ESS"] < 10 or len(families) < 10,
    }
    if policy[3] == 2 and all(
        r["mechanism"] == "randomized_experiment"
        and min(r["logging"]) >= min_propensity
        for r in rows
    ):
        # Complete per-unit doubly robust contrasts. Arm-specific OPE also
        # checks realized support before reporting the contrast.
        arms = {r["action"] for r in rows}
        if arms == {0, 1}:
            first = ope([{**r, "target": [1.0, 0.0]} for r in rows])
            second = ope([{**r, "target": [0.0, 1.0]} for r in rows])
            report["dr_contrast"] = second["DR"] - first["DR"]
    return report


def _persist(store, space, row, state):
    revision = store.save(space, "monitor7", row["name"], state, row["revision"])
    return {**summary(state), "revision": revision}


def scheduled(store, space, at, revoked=None):
    """Use the existing hourly scheduler. A revocation bypasses bucket deduplication."""
    t = _time(at)
    results = []
    rows = store.read(space, "monitor7")
    if revoked is None and rows:
        sources = {s for row in rows for s in row["body"]["initial"]["sources"]}
        if sources:
            withdrawn = {
                r["body"]["source"]
                for r in store.read(space, "knowledge", history=True)
                if r["body"].get("revoked") is True
            }
            for source in sorted(sources & withdrawn):
                results.extend(scheduled(store, space, t, revoked=source))
            if sources & withdrawn:
                rows = store.read(space, "monitor7")
    for row in rows:
        for attempt in range(3):
            state = row["body"]
            _check(
                state["initial"]["space"] == space
                and state["initial"]["key"] == row["name"],
                "监控记录不属于该项目",
            )
            if state["profile"]["status"] == S.S12_RETIRED_NEGATIVE:
                break
            if revoked is not None:
                if (
                    revoked not in state["initial"]["sources"]
                    or revoked in state["revoked"]
                ):
                    break
                event = {"type": "revoke", "source": revoked}
            else:
                if (
                    state["events"]
                    and int(_time(state["events"][-1]["at"]).timestamp()) // 3600
                    >= int(t.timestamp()) // 3600
                ):
                    break
                event = {"type": "scan"}
            latest = (
                state["profile"]["history"][-1]["at"]
                if state["profile"]["history"]
                else state["profile"]["created_at"]
            )
            updated = apply_monitor(state, event, at=max(t, _time(latest)))
            try:
                results.append(_persist(store, space, row, updated))
                break
            except Conflict:
                if attempt == 2:
                    raise
                row = store.read(space, "monitor7", row["name"])[0]
    return results


def install(app, store):
    def check(space):
        if not _label(space) or not store.read("_", "project", space):
            raise PermissionError()

    @app.get("/api/monitor7")
    def monitors(space: str):
        check(space)
        return {
            "monitors": [
                {**summary(row["body"]), "revision": row["revision"]}
                for row in store.read(space, "monitor7")
            ]
        }

    @app.post("/api/monitor7")
    def update(p: dict):
        s, key, action = p["space"], p["key"], p["action"]
        check(s)
        _check(_label(key) and type(p.get("base")) is int, "请选择研究作用域和版本")
        t = datetime.now(UTC)
        if action == "create":
            rows = store.read(s, "scope2", key)
            _check(rows and p["base"] == 0, "研究作用域无效")
            state = create_monitor(
                s, key, rows[0]["body"], half_life_days=p.get("half_life_days", 30)
            )
            row = {"revision": 0, "name": key}
            event = {"type": "scan"}
        else:
            rows = store.read(s, "monitor7", key)
            _check(rows, "找不到监控记录")
            row = rows[0]
            if p["base"] != row["revision"]:
                raise Conflict("请刷新监控快照")
            state = row["body"]
            _check(
                state["initial"]["space"] == s and state["initial"]["key"] == key,
                "项目或作用域不符",
            )
            if action == "replay":
                return {
                    **summary(replay_monitor(state)),
                    "revision": row["revision"],
                    "replayed": True,
                }
            if action == "sample":
                days = p.get("days", 30)
                _check(type(days) is int and 1 <= days <= 3650, "有效天数无效")
                event = {
                    "type": "sample",
                    "id": p["id"],
                    "scope": key,
                    "source": SYNTHETIC,
                    "origin": "SYNTHETIC",
                    "available_at": t.isoformat(),
                    "expires_at": (t + timedelta(days=days)).isoformat(),
                    "gains": p["gains"],
                }
            elif action == "scan":
                event = {"type": "scan"}
            elif action in ("pause", "request", "review"):
                _check(_label(p.get("reason")), "请填写复核原因")
                event = {"type": action, "reason": p["reason"], "actor": "local"}
                if action == "request":
                    event["target"] = p["target"]
                elif action == "review":
                    event.update(ticket_id=p["ticket"], decision=p["decision"])
            else:
                raise ValueError("浏览器无权解除暂停、变更策略或批准晋级")
        next_state = apply_monitor(state, event, at=t)
        return _persist(store, s, row, next_state)
