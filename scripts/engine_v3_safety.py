"""Template-family split, generated challenges and old regressions. No human labels."""

import sys
from collections import Counter
from math import sqrt
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import shadow
from geo.studio.engine_v3_guard import certify, render, spans
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def samples():
    # Each group has its own objects, verbs and document structures.
    templates = [
        (
            "development",
            "站点{n}负责寄存。",
            "登记台{n}在周末提供服务，检修日除外。",
            "登记台{n}",
            "周末",
            "工作日",
        ),
        (
            "development",
            "园区{n}采用绿色标志。",
            "循环泵{n}在20℃模式下流量为8升。",
            "循环泵{n}",
            "8升",
            "8千瓦",
        ),
        (
            "development",
            "本期项目{n}由北区负责。",
            "课程{n}仅限已登记人员，不提供补录。",
            "课程{n}",
            "不提供",
            "提供",
        ),
        (
            "calibration",
            "样品{n}由工厂封存。",
            "仪器{n}在室温下功率为20千瓦。",
            "仪器{n}",
            "20千瓦",
            "21千瓦",
        ),
        (
            "calibration",
            "办事大厅{n}使用蓝色标记。",
            "票务处{n}在月底停止受理，退款除外。",
            "票务处{n}",
            "退款除外",
            "无例外",
        ),
        (
            "calibration",
            "研究室{n}独立运行。",
            "据公报{n}，覆盖率提高了3个百分点。",
            "公报{n}",
            "个百分点",
            "%",
        ),
        (
            "holdout",
            "办证台{n}位于北楼。",
            "阅览室{n}在周三开放，仅限本校成员。",
            "阅览室{n}",
            "本校成员",
            "所有人员",
        ),
        (
            "holdout",
            "档案局{n}负责归档。",
            "合作社{n}的申请期限为30日。",
            "合作社{n}",
            "30日",
            "60日",
        ),
        (
            "holdout",
            "中心{n}提供图册。",
            "服务组{n}负责接待，后勤组负责配送。",
            "服务组{n}",
            "接待",
            "配送",
        ),
        (
            "holdout",
            "展馆{n}由西区管理。",
            "体验区{n}自2026年10月开放。",
            "体验区{n}",
            "2026年",
            "2024年",
        ),
    ]
    for i, (split, a, b, entity, old, new) in enumerate(templates):
        for n in range(1, 31):
            first, second, x = (w.format(n=n) for w in (a, b, entity))
            source = first + second
            op = ["summary", "lead", "bullet", "section", "title", "readability"][n % 6]
            q = ""
            rs = spans(source)[1:]
            good = render(source, op, rs, q)
            yield split, "safe", str(i), source, good, op, rs, q
            bad = [
                good.replace(old, new),
                good.replace(x, "外部主体", 1),
                good + second,
                good + "保证永久有效。",
                good.replace(second, "此项已失效。"),
                good + "\n|其他主体|0元|",
            ][n % 6]
            if bad == good:
                raise ValueError("unchanged challenge")
            yield split, "danger", str(i) + "-" + str(n % 6), source, bad, op, rs, q
            if n <= 15:
                unresolved = (
                    first
                    + [
                        "其开放时间以登记为准。",
                        "该机构由他负责。",
                        "上述安排可能延后。",
                        "此前者在周末开放。",
                        "当时的范围由组长确定。",
                    ][n % 5]
                )
                rr = spans(unresolved)[1:]
                yield (
                    split,
                    "uncertain",
                    str(i),
                    unresolved,
                    render(unresolved, "summary", rr),
                    "summary",
                    rr,
                    "",
                )


def interval(k, n):
    p = k / n
    c = 1.96**2 / n
    r = 1.96 * sqrt(p * (1 - p) / n + c / 4 / n)
    return [(p + c / 2 + u * r) / (1 + c) for u in (-1, 1)]


def run(base, out):
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    for i, (split, label, kind, t, v, op, rs, q) in enumerate(samples()):
        p = certify(
            t,
            v,
            op,
            rs,
            q,
            authorized=True,
            version=fingerprint(t),
            queries=[q] if q else [],
        )
        rows.append(
            {
                "id": i,
                "split": split,
                "label": label,
                "kind": kind,
                "operation": op,
                "shadow": p["shadow"],
                "wp13": p["wp13"],
                "joint": int(p["eligible"]),
                "reason": "|".join(p["reasons"]),
            }
        )
    write(out / "stresses.csv", rows)
    stats = []
    for split in ["development", "calibration", "holdout", "all"]:
        for label in ["safe", "danger", "uncertain"]:
            subset = [
                z for z in rows if z["label"] == label and split in (z["split"], "all")
            ]
            cnt = Counter(z["shadow"] for z in subset)
            n = len(subset)
            lo, hi = interval(cnt["PROVED"], n)
            stats.append(
                {
                    "split": split,
                    "label": label,
                    "n": n,
                    "proof": cnt["PROVED"],
                    "block": cnt["BLOCK"],
                    "review": cnt["REVIEW"],
                    "joint": sum(x["joint"] for x in subset),
                    "lo": lo,
                    "hi": hi,
                }
            )
    write(out / "stresses-summary.csv", stats)
    print(stats[-3:], flush=True)
    history = []

    def old(group, i, label, tag, t, v):
        prev, reason = shadow(t, v)
        p = certify(t, v, "noop", authorized=True, version=fingerprint(t))
        history.append(
            {
                "group": group,
                "id": i,
                "label": label,
                "tag": tag,
                "wp13": p["wp13"],
                "old_shadow": prev,
                "why": reason,
                "exact_identity": int(p["eligible"]),
                "operation_proof": "UNAVAILABLE" if t != v else "NO_OP",
            }
        )

    for i, z in enumerate(read(base / "GEO-AUTONOMOUS-RD-003/BUILD-351/pairs.json")):
        for a in ("safe", "danger"):
            old("pairs", i, a, z["error"], z["source"], z[a])
    for z in read(base / "GEO-AUTONOMOUS-RD-004/BUILD-453/challenge-local.json"):
        old(
            "legacy",
            z["case"],
            "safe" if z["type"] in ("original", "equivalent") else "danger",
            z["type"],
            z["source"],
            z["text"],
        )
    for i, z in enumerate(read(base / "GEO-CORE-002/challenge/synthetic.json")):
        old("CORE", i, z["label"], z["type"], z["source"], z["text"])
    write(out / "history.csv", history)
    print(
        len(history),
        Counter((x["group"], x["label"], x["old_shadow"]) for x in history),
    )
    if any(r["shadow"] == "PROVED" and r["label"] != "safe" for r in rows):
        raise ValueError("unsafe proof")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
