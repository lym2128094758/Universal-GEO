"""Research-only, design-query-bound pool and multi-objective controls."""

import random
import re
from collections import Counter
from statistics import mean, pstdev

from geo.build_lab.mvp_engine import profile, proxy, retrieve
from geo.build_strategy import fingerprint
from geo.studio.core002_patch import (
    LOCK,
    REFERENCE,
    check,
    guard_model,
    patch,
    replay,
    statements,
)
from geo.studio.rd4_interventions import arms
from geo.studio.rd4_workbench import eligible
from scripts.rd4_matrix421 import split

OPS = {
    "A7": "OP_02B",
    "A8": "OP_03B",
    "A9": "OP_10C",
    "A10": "OP_14A",
    "A11": "OP_06B",
    "A12": "OP_01A",
}
POLICIES = ("weighted", "constrained", "worst", "pareto", "conservative")


def span_for(t, v):
    a = 0
    while a < min(len(t), len(v)) and t[a] == v[a]:
        a += 1
    n = 0
    while n < min(len(t), len(v)) - a and t[-1 - n] == v[-1 - n]:
        n += 1
    return a, len(t) - n, v[a : len(v) - n]


def contributions(text, questions):
    out = []
    for q in questions:
        for mode, budget in (("GE-01", 120), ("GE-02", 256)):
            snap = retrieve(profile(mode, budget=budget), q, split(text))
            out.append(proxy(q, snap))
    return out


def design_values(text, questions, anchors):
    out = []
    for q, u in zip(questions, anchors, strict=True):
        for mode, budget in (("GE-01", 120), ("GE-02", 256)):
            snap = retrieve(profile(mode, budget=budget), q, split(text))
            chunks = list(snap["parts"].values())
            # Exact design evidence, never reference labels or answer keys.
            visible = bool(u and any(u in s for s in chunks))
            out.append(0.75 * visible + 0.25 * proxy(q, snap))
    return out


def select(pool, policy):
    base = pool["A0"]
    ids = [k for k, z in pool.items() if z["ranked"] and k != "A0"]
    if policy == "random":
        return random.Random(62002 + int(base["sha"][:6], 16)).choice(["A0", *ids])
    if policy == "rule":
        return min(ids, key=lambda k: (pool[k]["cost"], k)) if ids else "A0"

    def values(k):
        return pool[k]["delta"]

    def value(k):
        delta = values(k)
        cost = pool[k]["cost"]
        score = mean(delta) - 0.02 * cost
        if policy == "weighted":
            return score
        if policy == "worst":
            return min(mean(delta[:2]), mean(delta[2:])) - 0.02 * cost
        if policy == "constrained":
            return score if min(delta) >= 0 else -1
        if policy == "pareto":
            if any(
                all(a >= b for a, b in zip(values(j), delta, strict=True))
                and mean(values(j)) > mean(delta)
                for j in ["A0", *ids]
            ):
                return -1
            return score
        if policy != "conservative":
            raise ValueError("unknown selector")
        return score - 0.3 * pstdev(delta) if min(delta) >= 0 else -1

    best = max(ids, key=lambda k: (value(k), -pool[k]["cost"], k), default="A0")
    return best if best != "A0" and value(best) > 1e-9 else "A0"


def proposals(t, qs, u):
    a, b = u["span"]
    x, y = u["block_span"]
    s = t[a:b]
    p = t[x:y]
    lead = t[:a]
    tail = t[b:]
    resume = re.sub(r"[?？]$", "", qs[0])
    alt = "请说明，" + resume.replace("什麼", "何種").replace("何時", "什么时候") + "？"
    stem = re.split(r"是|位於|位于|，|、|在|的", s)[0][:10]
    derived = f"{stem}有哪些相关事实？"

    def around(body):
        return lead + "\n\n" + body + "\n\n" + tail

    boundary = bool(
        re.search(
            r"仅|僅|除外|例外|不适用|限定|必须|条件|如果|只有|限於|限制|不得|若", s
        )
    )
    numeric = bool(re.search(r"\d", s) and LOCK.search(s))
    independent = not REFERENCE.search(s) and not re.search(
        "前者|后者|上述|該|所述|如前", s
    )

    def move(body):
        return body + "\n\n" + lead + tail

    candidates = {
        "A7": move("要点：\n" + s) if independent else t,
        "A8": around("问：" + derived + "\n答：" + s) if independent else t,
        "A9": t[:x] + "\n\n" + p + "\n\n" + t[y:] if not REFERENCE.search(p) else t,
        "A10": around("适用范围：\n" + s) if boundary else t,
        "A11": around(s) if numeric else t,
        "A12": move(s) if a and independent else t,
    }
    # Preserve source order for the second extractive route; no repeated body.
    more = {
        "A7": around("要点：\n" + s),
        "A8": around("问：" + alt + "\n答：" + s),
        "A9": around(s) if independent else t,
        "A10": around(s) if boundary else t,
        "A11": t[:x] + "\n\n" + p + "\n\n" + t[y:] if numeric else t,
        "A12": t[:x] + s + t[x:a] + tail if a > x and independent else t,
    }
    ablation = [
        t,
        lead + "\n\n问：" + qs[0] + "\n\n" + t[a:],
        lead + s + "\n\n" + s + tail,
        move(s),
        around("问：" + qs[0] + "\n答：" + s),
        around("问：" + alt + "\n答：" + s),
        around("问：" + derived + "\n答：" + s),
        move("要点：\n" + s),
        around("答：\n" + s),
        around(p)
        if p == s
        else t[:x] + "\n\n问：" + qs[0] + "\n答：" + p + "\n\n" + t[y:],
    ]
    return candidates, more, ablation


def build(doc, generated):
    t = doc["text"]
    qs = doc["questions"]
    if generated["retained"] != t or generated["diagnosis"]["queries"] != qs:
        raise ValueError("binding")
    job, ed = arms(t, qs)
    legacy = generated["drafts"]
    u = job["choices"][0] if job["choices"] else None
    candidates = {"A0": t, "A3": ed["E06"]["text"]}
    sources = {"A1": "plain", "A2": "geo", "A4": "evidence"}
    values = contributions(t, qs)[1::2]
    qualified = []
    for k in ("planned", "repair", "evidence"):
        v = legacy.get(k, {})
        if v.get("status") == "REVIEW_REQUIRED" and "text" in v:
            gain = [
                b - a
                for a, b in zip(values, contributions(v["text"], qs)[1::2], strict=True)
            ]
            if min(gain) >= 0:
                qualified.append((sum(gain), -len(v["patch"]["after"]), k))
    sources["A5"] = max(qualified)[2] if qualified else "fallback"
    for k, name in sources.items():
        candidates[k] = legacy.get(name, {}).get("text", t)
    joint = ed["E18"]["text"]
    candidates["A6"] = joint if joint != t else candidates["A5"]
    if joint == t:
        sources["A6"] = sources["A5"]
    if u:
        one, two, h = proposals(t, qs, u)
    else:
        one = two = dict.fromkeys(OPS, t)
        h = [t] * 10
    candidates.update(one)
    candidates.update({k + "B": v for k, v in two.items()})
    rejected = {}
    approved = {}
    model = generated.get("controlled", {})
    for key, z in model.items():
        try:
            if z["finish"] != "stop":
                raise ValueError("TRUNCATED")
            approved[key + "C"] = guard_model(t, u, z["raw"])
            candidates[key + "C"] = replay(t, approved[key + "C"])
        except (ValueError, TypeError, RecursionError) as exc:
            rejected[key + "C"] = str(exc)
            candidates[key + "C"] = t
    anchors = [next((s["text"] for s in eligible(t, [q])["choices"]), None) for q in qs]
    baseline = design_values(t, qs, anchors)
    unique = set()
    pool = {}
    checked = {}
    for k, v in candidates.items():
        operation = OPS.get(k.rstrip("BC"))
        if k == "A3" or k == "A6" and joint != t:
            operation = "OP_03B"
        if sources.get(k) in {"planned", "repair"}:
            operation = job["operation"]
        if k in ("A9", "A9B", "A11", "A11B", "A10B"):
            operation = None  # layout probes cannot claim semantic implementation
        changed = v != t
        code = fingerprint(v)
        if code not in checked:
            checked[code] = check(t, v, qs)
        gate, reason, wp = checked[code]
        source = legacy.get(sources.get(k), {})
        if changed and source.get("status") == "BLOCKED":
            gate, reason = "BLOCK", "HISTORICAL_LOCK"
        if changed and source.get("patch"):
            try:
                guard_model(
                    t,
                    job["choices"][generated["plan"]["index"]],
                    source["response"]["raw"],
                )
            except (ValueError, TypeError, RecursionError) as exc:
                gate, reason = "BLOCK", str(exc)
        if not changed and k != "A0":
            reason = rejected.get(k, source.get("status", "NO_MATCH_OR_FALLBACK"))
        if (
            changed
            and Counter(statements(v)) - Counter(statements(t))
            and any(
                n > max(1, Counter(statements(t))[s])
                for s, n in Counter(statements(v)).items()
            )
        ):
            gate, reason = "BLOCK", "DUPLICATE"
        nontrivial = changed and re.sub(r"\s", "", t) != re.sub(r"\s", "", v)
        if not changed:
            operation = None
        edit = None
        cost = 0.0
        if changed:
            a, b, s = span_for(t, v)
            if k in approved:
                edit = approved[k]
            elif source.get("patch"):
                orig = source["patch"]
                try:
                    edit = patch(
                        t,
                        orig["start"],
                        orig["end"],
                        orig["after"],
                        "REPLACE_SENTENCE",
                        "legacy " + k,
                    )
                except ValueError:
                    gate, reason = "BLOCK", "INVALID_LEGACY_RANGE"
            elif k.startswith("A12") and Counter(statements(t)) == Counter(
                statements(v)
            ):
                edit = patch(t, a, b, s, "MOVE_EXACT_SPAN", "lead " + k)
            elif (
                not nontrivial
                and v.count("\n") > t.count("\n")
                and v.replace("\n", "") == t.replace("\n", "")
            ):
                edit = patch(t, a, b, s, "SPLIT_PARAGRAPH", "layout " + k)
            else:
                kind = (
                    "QUESTION_ANSWER"
                    if "问：" in v and "答：" in v
                    else "EXTRACTIVE_SUMMARY"
                )
                edit = patch(t, a, b, s, kind, "projection " + k)
            if edit and (replay(t, edit) != v or replay(v, edit, undo=True) != t):
                raise ValueError("restore")
            cost = (b - a + len(s)) / max(1, len(t))
        delta = [
            b - a
            for a, b in zip(
                baseline,
                design_values(v, qs, anchors) if changed else baseline,
                strict=True,
            )
        ]
        if (
            changed
            and all(s in statements(v) for s in statements(t))
            and all(
                s in statements(t) or s.startswith(("#", "问：")) for s in statements(v)
            )
            and len(statements(v)) > len(statements(t))
        ):
            delta = [min(0, z) for z in delta]
        safe = gate == "PASS"
        eligible_rank = (
            safe
            and nontrivial
            and edit is not None
            and code not in unique
            and all(anchors)
        )
        if eligible_rank or k == "A0":
            unique.add(code)
        pool[k] = {
            "text": v,
            "operation": operation,
            "source": sources.get(k, k),
            "sha": code,
            "changed": changed,
            "substantive": nontrivial,
            "safety": gate,
            "wp13": wp,
            "reason": reason,
            "cost": cost,
            "delta": delta,
            "ranked": eligible_rank or k == "A0",
            "executable": safe
            and nontrivial
            and operation is not None
            and edit is not None,
            "fallback": not changed and k != "A0",
            "applicable": changed or k == "A0",
            "calls": int(bool(source.get("response")) or k.endswith("C")),
            "authorized_for_save": False,
            "patch": edit,
        }
    choices = {name: select(pool, name) for name in (*POLICIES, "random", "rule")}
    pool["A13"] = pool[choices["conservative"]] | {
        "source": choices["conservative"],
        "fallback": choices["conservative"] == "A0",
        "ranked": False,
    }
    return {
        "id": doc["id"],
        "pool": pool,
        "choices": choices,
        "ablation": h,
        "authorized_for_save": False,
    }
