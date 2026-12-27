"""Matched interventions and strict shadow eligibility. No reference or answer fields."""

import re
from collections import Counter

from geo.build_verify import verify
from geo.studio.rd4_workbench import SCOPE, eligible, sequence_review

NAMES = [
    "原文",
    "原句复制",
    "原句前移",
    "原句后移",
    "只加问题",
    "只加答句标记",
    "短问答",
    "换问法",
    "无关键词标记",
    "整段问答",
    "条件保留摘录",
    "模型局部重写",
    "同段调序",
    "等长无关标记",
    "等长相关片段",
    "单句摘要",
    "多问摘要",
    "证据索引",
    "多问共同定位",
]
DEPLOY = {
    "E02",
    "E03",
    "E05",
    "E06",
    "E07",
    "E08",
    "E09",
    "E10",
    "E12",
    "E15",
    "E16",
    "E17",
    "E18",
}


def preserve(before, after):
    # Reversibility by literal identity for full sentences; no semantic inference.
    def fragments(t):
        return Counter(x.strip() for x in re.split(r"(?<=[。！？])|\n", t) if x.strip())

    return not (fragments(before) - fragments(after))


def delta(t, a, b, after):
    return {"start": a, "end": b, "before": t[a:b], "after": after}


def arms(t, qs, fmt="markdown", frozen=()):
    job = eligible(t, qs, fmt, frozen)
    original = {
        "text": t,
        "status": "ORIGINAL",
        "cost": 0,
        "evidence": [],
        "safe": True,
        "authorized_for_save": False,
    }
    results = {
        f"E{i:02}": {**original, "status": "NO_SLOT", "safe": False}
        for i in range(len(NAMES))
    }
    results["E00"] = original
    results["E11"] = {**original, "status": "MODEL_SEPARATE", "safe": False}
    if not job["choices"]:
        return job, results
    u = job["choices"][0]
    a, b = u["span"]
    x, y = u["block_span"]
    q = qs[0]
    s = t[a:b]
    p = t[x:y]
    if (
        frozen
        or any(re.search(r"[\n\r<>|\[\]\x60]", v) for v in qs[:2])
        or t.count(s) != 1
    ):
        return job, results

    def put(k, left, right, after, ids=None, proven=False):
        if not 0 <= left <= right <= len(t):
            raise ValueError("Invalid slot")
        patch = delta(t, left, right, after)
        v = t[:left] + after + t[right:]
        if v == t:
            return
        review = verify(
            t, v, source_sha256=job["version"], queries=qs[:2], patches=[patch]
        )
        code = review["status"]
        flags = dict(Counter(z["code"] for z in review["findings"]))
        order = sequence_review(t, v)
        # Literal, deterministic proof limited to a closed set of non-assertive labels.
        allowed = k in {"E05", "E08"} and proven and preserve(t, v) and not order
        results[k] = {
            "text": v,
            "status": code,
            "codes": flags,
            "patch": patch,
            "cost": right - left + len(after),
            "evidence": ids or [u["id"]],
            "order": order,
            "safe": bool(allowed and code == "PASS"),
            "authorized_for_save": False,
        }

    put("E01", b, b, "\n\n" + s + "\n\n")
    put("E02", 0, b, s + "\n\n" + t[:a])
    put("E03", a, len(t), t[b:] + "\n\n" + s)
    put("E04", a, a, "\n\n问：" + q + "\n\n")
    put("E05", a, b, "\n\n答：\n" + s + "\n\n", proven=True)
    qa = "\n\n问：" + q + "\n答：" + s + "\n\n"
    put("E06", a, b, qa)
    alt = next((z for z in qs if z.startswith("请说明，")), None)
    if alt:
        put("E07", a, b, "\n\n问：" + alt + "\n答：" + s + "\n\n")
    put("E08", a, b, "\n\n问：要点？\n答：\n" + s + "\n\n", proven=True)
    put("E09", x, y, "\n\n问：" + q + "\n答：" + p + "\n\n")
    sentences = [m for m in re.finditer(r"[^。！？]+[。！？]", p)]
    group = [m[0] for m in sentences if m[0].strip() == s or SCOPE.search(m[0])]
    if s in group and 1 < len(group) < len(sentences):
        put("E10", x, x, "要点与限制：\n" + "".join(group) + "\n\n")
    if a > x:
        put("E12", x, b, s + t[x:a])
    extra = len(qa) - len(s)
    for k, fragment in (("E13", "·"), ("E14", s)):
        addition = (fragment * (extra // len(fragment) + 1))[:extra]
        put(k, a, a, addition)
    if len(t) > 4 * len(s) and a > 0:
        put("E15", 0, 0, "要点：\n" + s + "\n\n")
    secondary = eligible(t, [qs[1]], fmt, frozen)["choices"] if len(qs) > 1 else []
    v = next(
        (r for r in secondary if r["block"] != u["block"] and r["text"] != s), None
    )
    if v:
        ids = [u["id"], v["id"]]
        put("E16", 0, 0, "要点：\n" + s + "\n\n" + v["text"] + "\n\n", ids)
        c, d = v["block_span"]
        lo, hi = min(x, c), max(y, d)
        if (y <= c or d <= x) and len(qs[1]) <= 180:
            start, end = sorted([(x, y, q), (c, d, qs[1])])
            put(
                "E18",
                lo,
                hi,
                "问："
                + start[2]
                + "\n答："
                + t[start[0] : start[1]]
                + t[start[1] : end[0]]
                + "问："
                + end[2]
                + "\n答："
                + t[end[0] : end[1]],
                ids,
            )
    put("E17", x, x, "资料索引 · " + str(t[:x].count("\n\n") + 1) + "\n\n", proven=True)
    return job, results


def marker_candidates(t, job, frozen=()):
    # Bounded research-only insertions. Byte replay and literal source recovery are required.
    out = []
    for u in job["choices"][:3]:
        x, _y = u["block_span"]
        if frozen or any(x == r["at"] for r in out):
            continue
        label = "◇\n\n"
        patch = delta(t, x, x, label)
        v = t[:x] + label + t[x:]
        audit = verify(
            t,
            v,
            source_sha256=job["version"],
            queries=job["queries"][:2],
            patches=[patch],
        )
        if audit["status"] == "PASS" and v[:x] + v[x + len(label) :] == t:
            out.append(
                {
                    "at": x,
                    "text": v,
                    "cost": len(label),
                    "proof": "REVERSIBLE_MARKER",
                    "authorized_for_save": False,
                }
            )
    return out
