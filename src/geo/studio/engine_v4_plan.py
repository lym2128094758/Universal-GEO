"""Post-registration preview. A new paragraph seam is distinct from the frozen V4 arm."""

import heapq
import re
from statistics import mean

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check, statements
from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import locations, measure, slices
from geo.studio.engine_v4 import optimize
from geo.studio.engine_v4_decision import decide
from geo.studio.engine_v4_oava import DEPEND, RICH


def seam(t, n):
    if (
        not 0 < n < len(t)
        or t[n - 1] != "。"
        or t[n].isspace()
        or RICH.search(t)
        or DEPEND.search(t[n:])
        or re.search(
            "如下|以下|但|仅限|且|例外|除外|否则|除非|如果|同年|之后|其余|而|依次|第一步|同时",
            t[max(n - 20, 0) : n + 8],
        )
    ):
        return None
    return t[:n] + "\n\n" + t[n:]


def prove_break(t, v, n):
    return bool(
        v
        and v == seam(t, n)
        and v[:n] + v[n + 2 :] == t
        and statements(t) == statements(v)
        and n in {b for _, b in spans(t)}
        and any(a == n for a, _ in spans(t))
        and check(t, v, [])[0] == "PASS"
    )


def expanded(t, qs, *, frozen=(), extra=None):
    out = optimize(t, qs, frozen=frozen, extra=extra)
    out["selector_version"] = "V4-S1"
    if out["blocked"] or extra is not None:
        return out
    anchors = [x["evidence"] for x in out["diagnosis"]]
    if not all(anchors):
        return out
    rows = out["candidates"]
    seen = set()
    for row in out["diagnosis"]:
        for n in row["span"]:
            if n in seen:
                continue
            seen.add(n)
            v = seam(t, n)
            if not prove_break(t, v, n):
                continue
            g, reason, w = check(t, v, qs)
            if w != g or g != "PASS":
                continue
            search = measure(v, qs, anchors)
            scores = [
                x["value"] - y["baseline"]
                for x, y in zip(search, out["diagnosis"], strict=True)
            ]
            rows.append(
                {
                    "id": f"split-{n}",
                    "operation": "seam",
                    "strategy": 10,
                    "name": "原句边界分段",
                    "text": v,
                    "proof": {
                        "state": "AUTO_PASS",
                        "proof_status": "AUTO_PASS",
                        "route": "N.seam",
                        "reasons": [],
                        "position": n,
                        "original_version": fingerprint(t),
                        "candidate_version": fingerprint(v),
                        "authorized_for_save": False,
                    },
                    "wp13": True,
                    "gate": g,
                    "gate_reason": reason,
                    "eligible": True,
                    "scores": scores,
                    "search": search,
                    "prompt": "",
                    "ranges": [],
                    "targets": [],
                    "cost": 2 / len(t),
                    "risk": "AUTO_PASS",
                    "authorized_for_save": False,
                }
            )
    winner = decide(out)["winners"]["constrained"]
    if winner != out["selected_id"]:
        out.update(
            selected_id=winner,
            reason="仅在完整原句之间分段，逐字还原通过，所有可见问题检索代理无损。尚无独立引用收益证明。",
        )
    return out


def graph(t, qs, limit=3):
    if limit not in (1, 2, 3):
        raise ValueError("depth")
    start = expanded(t, qs)
    anchors = [z["evidence"] for z in start["diagnosis"]]
    nodes = []
    cache = {}

    def step(body, path, spent, used):
        key = (fingerprint(body), tuple(sorted(used)), spent)
        if key in cache:
            return cache[key]
        idx = len(nodes)
        cache[key] = idx
        values = measure(body, qs, anchors)
        gains = [
            r["value"] - s["baseline"]
            for r, s in zip(values, start["diagnosis"], strict=True)
        ]
        node = {
            "hash": key[0],
            "depth": len(path),
            "cost": spent,
            "score": mean(gains),
            "worst": min(gains),
            "steps": path,
            "blocks": len(slices(body)),
            "features": len(locations(body, qs)),
            "next": {},
        }
        nodes.append(node)
        if len(path) >= limit or start["blocked"] or not all(anchors):
            return idx
        result = start if not path else expanded(body, qs)
        choices = [
            r
            for r in result["candidates"]
            if r["eligible"] and r["id"] not in ("noop", "joint")
        ]
        for r in choices[:4]:
            op = r["id"]
            v = r["text"]
            if v == body or check(t, v, qs)[0] != "PASS":
                continue
            if r["operation"] == "seam":
                n = r["proof"]["position"]
                identity = "N:" + str(len(body[:n].replace("\n", "")))
            else:
                identity = op + ":" + str(r["targets"])
            if (
                identity in used
                or len(v) <= len(body)
                or spent + len(v) - len(body) > 512
            ):
                continue
            j = step(
                v, [*path, identity], spent + len(v) - len(body), used | {identity}
            )
            node["next"][identity] = j
        return idx

    step(t, [], 0, set())
    return nodes


def plans(nodes):
    from functools import lru_cache

    from ortools.sat.python import cp_model

    def priority(i):
        n = nodes[i]
        return (n["worst"] >= 0, n["score"], -n["cost"], -i)

    def best(ids):
        return max(ids, key=priority)

    def greedy():
        i = 0
        while nodes[i]["next"]:
            j = best([i, *nodes[i]["next"].values()])
            if i == j:
                break
            i = j
        return i

    def beam():
        ids = {0}
        for _ in range(3):
            ids = set(
                sorted(
                    ids | {v for i in ids for v in nodes[i]["next"].values()},
                    key=priority,
                    reverse=True,
                )[:2]
            )
        return best(ids)

    @lru_cache(None)
    def dp(i):
        return best([i, *[dp(j) for j in nodes[i]["next"].values()]])

    def exhaustive(i, depth):
        return best(
            [
                i,
                *(
                    [exhaustive(j, depth - 1) for j in nodes[i]["next"].values()]
                    if depth
                    else []
                ),
            ]
        )

    def astar():
        heap = [(-1, 0)]
        seen = set()
        winner = 0
        while heap:
            neg, i = heapq.heappop(heap)
            if i in seen or -neg < nodes[winner]["score"]:
                continue
            seen.add(i)
            winner = best([winner, i])
            for j in nodes[i]["next"].values():
                bound = 1 if nodes[j]["next"] else nodes[j]["score"]
                heapq.heappush(heap, (-bound, j))
        return winner

    model = cp_model.CpModel()
    root = nodes[0]["next"]
    bits = {k: model.new_bool_var(k) for k in root}
    model.add(sum(bits.values()) <= 3)
    model.add(sum(bits[k] * nodes[v]["cost"] for k, v in root.items()) <= 512)
    model.maximize(
        sum(
            bits[k] * (round(nodes[v]["score"] * 1e7) - nodes[v]["cost"])
            for k, v in root.items()
        )
    )
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    if solver.solve(model) != cp_model.OPTIMAL:
        raise RuntimeError("CP-SAT")
    chosen = [k for k in bits if solver.value(bits[k])]
    path = [0]
    for k in chosen:
        if k in nodes[path[-1]]["next"]:
            path.append(nodes[path[-1]]["next"][k])
    answer = {
        "fixed": next((v for k, v in root.items() if k.startswith("E06:")), 0),
        "greedy": greedy(),
        "cp_sat": best(path),
        "look2": exhaustive(0, 2),
        "look3": exhaustive(0, 3),
        "beam": beam(),
        "astar": astar(),
        "enumerate": best(range(len(nodes))),
        "dp": dp(0),
    }
    assert answer["dp"] == answer["astar"] == answer["enumerate"]
    return answer
