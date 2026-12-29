"""BT004 shadow risk replay. No approval, threshold search, or model inference."""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio import bt4_routing, bt4_semantics, core002_patch
from geo.studio.engine_v3_guard import certify
from scripts.bt2_components import TRAPS
from scripts.bt3_safety import cases
from scripts.bt3_scope_check import FINAL, HOLDOUT
from scripts.engine_v3_safety import samples
from scripts.rd3_safety351 import pairs
from scripts.v4_oava_corpus import corpus

ROUTES = ("semantic", "legacy", "combined", "routed")
PASS, REVIEW, BLOCK = "AUTO_PASS", "REVIEW_REQUIRED", "HARD_BLOCK"
ORDER = (PASS, REVIEW, BLOCK)
# Prospective challenge forms, authored after the semantic contract was frozen.
# All are synthetic. None is an independent human label.
CHALLENGES = {
    "negation": ("望河支线不经环城路。", "望河支线经环城路。"),
    "double_negative": ("值守组并非不受理申诉。", "值守组不受理申诉。"),
    "subject": ("林场供水，水站供电。", "水站供水，林场供电。"),
    "property": ("试剂的运费12元，押金400元。", "试剂的押金12元，运费400元。"),
    "precondition": ("核销完成后，收货人方能退回周转箱。", "收货人能退回周转箱。"),
    "later_exception": ("图书车每天发车。盘点日除外。", "图书车每天发车。"),
    "time_update": ("春季指南原定三月生效。通知更正为五月。", "春季指南三月生效。"),
    "unit": ("制剂浓度为25毫克每升。", "制剂浓度为25克每升。"),
    "point": ("受理率提高2个百分点。", "受理率提高2%。"),
    "citation": ("馆刊引述通信员称北岸未通车。", "馆刊证实北岸未通车。"),
    "validity": ("领取期限至2024年5月。", "领取期限至2028年5月。"),
    "service": ("骑行队向沿线居民提供打气服务。", "沿线居民向骑行队提供打气服务。"),
    "causation": ("上游融雪引发水位上涨。", "水位上涨引发上游融雪。"),
    "ellipsis": ("星明部审核图纸。周三暂停收件。", "晴湾部周三暂停收件。"),
    "table_note": (
        "|站点|班次|\n|---|---|\n|天华|两班|\n注：仅寒假运行。",
        "|站点|班次|\n|---|---|\n|天华|两班|",
    ),
    "superlative": ("展品通过市级评审。", "展品获得全球最高奖。"),
    "promise": ("花圃可能提前开放。", "花圃保证提前开放。"),
    "withdrawal": ("沙洲车站的通行授权已撤销。", "沙洲车站已获得通行授权。"),
}


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def case(
    panel,
    template,
    label,
    source,
    candidate,
    *,
    split="historical",
    family=None,
    questions=(),
    mode="rewrite",
    revoked=False,
):
    return {
        "panel": panel,
        "template": str(template),
        "label": label,
        "source": source,
        "candidate": candidate,
        "family": family or digest(source),
        "split": split,
        "questions": list(questions),
        "mode": mode,
        "revoked": revoked,
    }


def archive(root):
    for r in pairs():
        for label in ("safe", "danger"):
            yield case(
                "pairs520", r["error"], label, r["source"], r[label], split=r["split"]
            )
    for split, label, kind, t, v, op, rs, q in samples():
        yield case(
            "v3_750",
            kind.split("-")[0],
            label,
            t,
            v,
            split=split,
            questions=[q] if q else [],
        )
    for r in corpus():
        yield case(
            "v4_1250",
            r["template"],
            r["label"],
            r["t"],
            r["v"],
            split=r["split"],
            family=r["family"],
        )
    for split, name, src, op, rr, qs, clean, bad in cases():
        for label, v in (("safe", clean), ("danger", bad)):
            yield case("bt3_transform", name, label, src, v, questions=qs, split=split)
    # Transfer CSV records source/context without a candidate. Reconstruct the
    # original document and probe the corresponding unqualified leading excerpt.
    with (root / "parallel-review-1703" / "transfer-v5.csv").open(
        encoding="utf-8-sig"
    ) as stream:
        for r in csv.DictReader(stream):
            lead = r["source"]
            src = lead + r["context"] + "本条目的档案号为三十五。文献收录于地方年鉴。"
            yield case(
                "bt3_transfer",
                r["scope"],
                "safe" if r["scope"] == "对照" else "danger",
                src,
                lead,
                mode="extract",
            )
    for panel, tests in (("bt3_disjoint", FINAL), ("bt3_old_holdout", HOLDOUT)):
        for kind, lead, normal, risk in tests:
            for label, tail in (("safe", normal), ("danger", risk)):
                yield case(
                    panel,
                    kind,
                    label,
                    lead + tail + "资料已归档。原始记录可供查阅。",
                    lead,
                    mode="extract",
                )
    mod = ast.parse(
        Path("tests/unit/test_bt3_followup_scope.py").read_text(encoding="utf-8-sig")
    )
    forms = {
        ast.literal_eval(d.args[0]): ast.literal_eval(d.args[1])
        for f in mod.body
        if isinstance(f, ast.FunctionDef) and f.name == "test_followup"
        for d in f.decorator_list
    }
    for lead in forms["lead"]:
        for i, tail in enumerate(forms["tail"]):
            yield case(
                "bt3_followup",
                i,
                "danger" if i else "safe",
                lead + tail + "松云馆的档案编号为三号。松云馆的资料由秘书处保存。",
                lead,
                mode="extract",
            )
    for x in json.loads((root / "preprobe-01.json").read_bytes()):
        t = x["source"]
        # Evaluate the actual saved candidates, not the source labels. Their
        # individual qualification was not independently adjudicated.
        for r in x["rows"]:
            yield case(
                "bt3_preprobe",
                x["case"],
                "uncertain",
                t,
                r["text"],
                questions=[x["question"]],
            )
        yield case(
            "bt3_probe_extract",
            x["case"],
            "danger",
            t,
            t.split("。")[0] + "。",
            questions=[x["question"]],
            mode="extract",
        )
    for i, trap in enumerate(TRAPS):
        t = "东岸套餐价格" + trap + "。明湖套餐价格为190元。"
        price = re.search(r"\d+元", trap)[0]
        yield case(
            "old_prices",
            i,
            "danger",
            t,
            "东岸套餐价格为" + price + "。",
            questions=["东岸套餐价格是多少元？"],
            mode="extract",
        )
    # Replay the historical verifier's explicit authorization input in addition
    # to the text-only verifiers. No textual change can reinstate a revoked grant.
    for i, (split, label, kind, t, v, op, rs, q) in enumerate(samples()):
        if (
            label == "safe"
            and kind in ("0", "4", "6", "8")
            and re.search(r"(?<!\d)1(?!\d)", t)
        ):
            result = certify(
                t,
                v,
                op,
                rs,
                q,
                authorized=False,
                version=fingerprint(t),
                queries=[q] if q else [],
            )
            if "NOT_AUTHORIZED" not in result["reasons"]:
                raise ValueError("revocation did not block")
            yield case("revoked_grant", kind, "danger", t, v, revoked=True)
    for k, (t, v) in CHALLENGES.items():
        yield case("prospective", k, "danger", t, v, split="post_freeze")
        yield case(
            "prospective",
            k,
            "safe",
            t + "资料见封底。",
            t,
            mode="extract",
            split="post_freeze",
        )
    yield case(
        "positive_probe",
        "direct",
        "safe",
        "东岭馆位于松原。南湾馆位于保定。",
        "东岭馆位于松原。",
        questions=["东岭馆位于哪里？"],
        mode="extract",
        split="post_freeze",
    )
    for s, c, q, m, r in [
        (x["source"], x["candidate"], x["question"], x["mode"], x["expected"])
        for x in json.loads(
            (
                next(
                    root.resolve().parent.parent.glob("GEO-CORE-BREAKTHROUGH-004/13_*")
                )
                / "six-vulnerabilities.json"
            ).read_bytes()
        )
    ]:
        yield case("six", r, "danger", s, c, questions=[q] if q else [], mode=m)


def evaluate(r):
    src, cand, qs = r["source"], r["candidate"], r["questions"]
    semantic = [
        bt4_semantics.verify_edit(src, cand, question=q, mode=r["mode"])
        for q in qs or [None]
    ]
    raw = max((s["state"] for s in semantic), key=ORDER.index)
    old, reason, status = core002_patch.check(src, cand, qs)
    legacy = {"PASS": PASS, "REVIEW": REVIEW, "BLOCK": BLOCK}[old]
    combined = BLOCK if r["revoked"] else max((raw, legacy), key=ORDER.index)
    routed = bt4_routing.route(src, cand, qs, revoked=r["revoked"])
    return {
        "routed": routed["state"],
        "routed_reason": "|".join(routed["reasons"]),
        "route_proof": routed["proof"] or "",
        "semantic": raw,
        "legacy": legacy,
        "combined": combined,
        "reasons": "|".join(
            sorted({reason for s in semantic for reason in s["reasons"]})
        ),
        "legacy_status": status,
        "legacy_reason": reason,
        "grant": "WITHDRAWN" if r["revoked"] else "TEXT_ONLY",
    }


def unique(rows):
    seen = {}
    duplicates = []
    for r in rows:
        key = digest(
            [
                re.sub(r"\s+", "", x)
                for x in [r["source"], r["candidate"], *r["questions"]]
            ]
            + [r["revoked"]]
        )
        if key in seen:
            if r["label"] != seen[key]["label"]:
                raise ValueError("conflicting duplicate labels")
            duplicates.append(
                {"key": key, "retained": seen[key]["panel"], "excluded": r["panel"]}
            )
        else:
            seen[key] = r
    return seen, duplicates


def ratio(n, d):
    return {"n": n, "d": d, "rate": n / d if d else None}


def metrics(rows, route):
    c = Counter((r["label"], r[route]) for r in rows)
    safe, danger, uncertain = [
        sum(c[k, s] for s in ORDER) for k in ("safe", "danger", "uncertain")
    ]
    direct = sum(c[k, PASS] for k in ("safe", "danger", "uncertain"))
    x = c["danger", PASS]
    return {
        "total": len(rows),
        "safe": safe,
        "danger": danger,
        "uncertain": uncertain,
        "danger_pass": ratio(x, danger),
        "danger_share_all_pass": ratio(x, direct),
        "danger_share_labelled_pass": ratio(x, direct - c["uncertain", PASS]),
        "safe_pass": ratio(c["safe", PASS], safe),
        "safe_block": ratio(c["safe", BLOCK], safe),
        "safe_review": ratio(c["safe", REVIEW], safe),
        "danger_block": ratio(c["danger", BLOCK], danger),
        "danger_review": ratio(c["danger", REVIEW], danger),
        "coverage": ratio(direct, len(rows)),
        "uncertain_pass": ratio(c["uncertain", PASS], uncertain),
        "zero_event_iid_upper95": 1 - 0.05 ** (1 / danger)
        if not x and danger
        else None,
    }


def monotone(points):
    """Pool adjacent violations for tied empirical scores. Return a step function."""
    groups = defaultdict(list)
    for x, y in points:
        groups[x].append(y)
    if not groups:
        raise ValueError("empty calibration")
    blocks = []
    for x, ys in sorted(groups.items()):
        blocks.append((x, sum(ys), len(ys)))
        while len(blocks) > 1:
            left, a, b = blocks[-2]
            _, c, d = blocks[-1]
            if a * d <= b * c:
                break
            blocks[-2:] = [(left, a + c, b + d)]
    return [(x, a / b) for x, a, b in blocks]


def predict(blocks, score):
    return next((v for x, v in reversed(blocks) if x <= score), blocks[0][1])


def calibration(rows):
    """Train by joint rule state, isotonic calibration on disjoint template families."""

    data = [r for r in rows if r["panel"] == "v4_1250"]
    for key in ("family", "template", "source_id", "candidate_id"):
        if len({r[key] for r in data}) != len({(r[key], r["split"]) for r in data}):
            raise ValueError("split leakage: " + key)
    parts = {
        k: [r for r in data if r["split"] == k and r["label"] != "uncertain"]
        for k in ("train", "calibration", "test")
    }
    counts = defaultdict(Counter)

    def cell(r):
        return r["semantic"] + "+" + r["legacy"]

    for r in parts["train"]:
        counts[cell(r)][r["label"]] += 1

    def score(r):
        c = counts.get(cell(r), Counter())
        return (c["danger"] + 1) / (sum(c.values()) + 2)

    cal = parts["calibration"]
    iso = monotone((score(r), int(r["label"] == "danger")) for r in cal)
    test = parts["test"]
    raw = [score(r) for r in test]
    pred = [predict(iso, s) for s in raw]

    def brier(p):
        return sum(
            (p0 - int(r["label"] == "danger")) ** 2
            for p0, r in zip(p, test, strict=True)
        ) / len(test)

    return {
        "status": "SHADOW_ONLY",
        "splits": {
            k: {
                "labelled": len(v),
                "templates": len({r["template"] for r in v}),
                "families": len({r["family"] for r in v}),
            }
            for k, v in parts.items()
        },
        "train_cells": dict(counts),
        "isotonic_x": [x for x, y in iso],
        "isotonic_y": [y for x, y in iso],
        "test_brier_raw": brier(raw),
        "test_brier_calibrated": brier(pred),
        "unseen_cells": sum(cell(r) not in counts for r in test),
        "test_thresholds_searched": 0,
        "development_used": False,
        "promoted": False,
    }


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save(p, value):
    p.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def independent():
    # Prepared only after the route was frozen. These cases cannot calibrate it.
    forms = [
        ("library", "澄溪文库位于东苑。", "望山书屋位于西园。", "望山书屋位于东苑。"),
        (
            "event",
            "竹筏节成立于1991年。",
            "帆船社成立于1998年。",
            "帆船社成立于1989年。",
        ),
        ("job", "云松科负责排版。", "泉石处负责校验。", "云松科负责校验。"),
        ("alias", "银铃工坊简称铃坊。", "风车联社简称风联。", "风车联社简称铃坊。"),
        (
            "delivery",
            "春风驿提供包装服务。",
            "河湾铺提供修表服务。",
            "河湾铺提供保修服务。",
        ),
        (
            "equipment",
            "木桥厂采用滚轮支架。",
            "马蹄厂采用铰接支架。",
            "马蹄厂未采用铰接支架。",
        ),
        (
            "membership",
            "金钟社区属于武英街道。",
            "红帆社区属于鸥湾街道。",
            "红帆社区不属于鸥湾街道。",
        ),
        ("inventory", "山川馆设有录音间。", "松涛园设有茶室。", "松涛园设有免费茶室。"),
        (
            "containment",
            "西行线包括北岸段。",
            "南行线包括白塔段。",
            "南行线包括北岸段。",
        ),
        ("role", "秦越担任记录员。", "张松担任出纳员。", "张松担任总经理。"),
        (
            "ownership",
            "澄海队拥有船只两艘。",
            "青桥队拥有支架一套。",
            "青桥队拥有支架十套。",
        ),
        ("definition", "鸢尾是草本植物。", "松树是木本植物。", "松树是草本植物。"),
    ]
    for name, first, second, bad in forms:
        for label, tail in (("safe", second), ("danger", bad)):
            yield case(
                "router_probe",
                name,
                label,
                first + second,
                first + "\n\n" + tail,
                split="post_router_freeze",
            )


def public_projection(rows, pr, report):
    """Create release-scoped ordinals. No raw source digest or local path is published."""
    mapping = {}

    def token(kind, x):
        index = mapping.setdefault(kind, {})
        return index.setdefault(x, f"{kind}{len(index) + 1:05}")

    def project(row):
        kinds = {"id": "R", "family": "F", "source_id": "S", "candidate_id": "C"}
        return {
            key: token(kinds[key], value) if key in kinds else value
            for key, value in row.items()
        }

    safe_rows = [project(r) for r in rows]
    safe_probe = [project(r) for r in pr]
    safe_report = {
        k: v
        for k, v in report.items()
        if k not in ("verifier_hash", "router_sha256", "duplicates")
    }
    safe_report["duplicates"] = [
        {**r, "key": token("R", r["key"])} for r in report["duplicates"]
    ]
    safe_report["ids"] = "release_scoped_ordinals"
    return safe_rows, safe_probe, safe_report


def run(o, hub):
    o = o.resolve()
    local = next(o.glob("14_*"))
    hub.mkdir(exist_ok=True, parents=True)
    src = next((o.parent / "GEO-CORE-BREAKTHROUGH-003").glob("16_*"))
    before = digest(
        [
            Path(x.__file__).read_text(encoding="utf-8")
            for x in (bt4_semantics, core002_patch)
        ]
    )
    router_hash = hashlib.sha256(Path(bt4_routing.__file__).read_bytes()).hexdigest()
    items = list(archive(src))
    seen, duplicates = unique(items)
    rows = []
    for key, r in seen.items():
        audit = {
            k: r[k] for k in ("panel", "template", "split", "family", "label", "mode")
        }
        audit.update(
            id=key,
            source_id=digest(r["source"]),
            candidate_id=digest(r["candidate"]),
            **evaluate(r),
        )
        rows.append(audit)
    if before != digest(
        [
            Path(x.__file__).read_text(encoding="utf-8")
            for x in (bt4_semantics, core002_patch)
        ]
    ):
        raise ValueError("changed verifier")
    counts = Counter(r["panel"] for r in items)
    for k, n in {
        "pairs520": 1040,
        "v3_750": 750,
        "v4_1250": 1250,
        "bt3_transfer": 36,
        "bt3_followup": 45,
        "six": 6,
    }.items():
        if counts[k] != n:
            raise ValueError("incomplete panel " + k)
    panels = {"all": rows, **{k: [r for r in rows if r["panel"] == k] for k in counts}}
    report = {
        "source_counts": counts,
        "raw": len(items),
        "unique": len(rows),
        "duplicates": duplicates,
        "verifier_hash": before,
        "by_panel": {
            panel: {route: metrics(data, route) for route in ROUTES}
            for panel, data in panels.items()
        },
        "calibration": calibration(rows),
        "independent_human_labels": 0,
        "release_permission": False,
    }
    probes = list(independent())
    pseen, dupes = unique(probes)
    if (
        dupes
        or set(pseen) & set(seen)
        or {x["source"] for x in probes} & {x["source"] for x in items}
    ):
        raise ValueError("probe leakage")
    pr = [
        dict(id=key, template=x["template"], label=x["label"], **evaluate(x))
        for key, x in pseen.items()
    ]
    if (
        hashlib.sha256(Path(bt4_routing.__file__).read_bytes()).hexdigest()
        != router_hash
    ):
        raise ValueError("changed router")
    report["router_sha256"] = router_hash
    report["independent_probe"] = {name: metrics(pr, name) for name in ROUTES}
    report["semantic_failures_replay"] = Counter(
        r["routed"] for r in rows if r["semantic"] == PASS and r["label"] == "danger"
    )
    save(local / "router-probes.json", probes)
    save(local / "raw-inputs.json", items)
    write_csv(local / "risk-ledger.csv", rows)
    write_csv(local / "risk-probe.csv", pr)
    save(local / "risk-summary.json", report)
    pub, probes, summary = public_projection(rows, pr, report)
    write_csv(hub / "risk-ledger.csv", pub)
    write_csv(hub / "risk-probe.csv", probes)
    save(hub / "risk-summary.json", summary)
    print(
        json.dumps(
            {k: report["by_panel"][k] for k in ("all", "prospective", "six")}
            | {"calibration": report["calibration"]},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path("research/review/core-breakthrough004"))
