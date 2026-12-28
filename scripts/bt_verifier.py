"""Isolated action-bound verification. No authority to save, approve or publish."""

import re
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify.nli import OfflineNLI
from geo.studio.core002_patch import statements
from geo.studio.engine_v3_guard import LABELS, LOCK, certify, render, spans
from scripts.bt_history import ROOT, table
from scripts.engine_v2_width import write
from scripts.engine_v3_audit import audit
from scripts.engine_v3_safety import interval, samples
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash

DISPLAY = {
    "摘要": "summary",
    "要点": "summary",
    "回答": "qa",
    "适用条件": "qualified",
    "注意事项": "boundary",
    "参考依据": "evidence",
    "测试条件": "parameter",
    "定义": "definition",
    "参数说明": "parameter",
}


class Ledger:
    def __init__(self):
        self.plans = {}

    def issue(self, t, op, rs, *, authorized=False, frozen=(), query="", display=None):
        if (
            authorized is not True
            or frozen
            or not rs
            or any(tuple(r) not in spans(t) for r in rs)
        ):
            raise ValueError("unapproved source or interval")
        if display is not None and DISPLAY.get(display) != op:
            raise ValueError("unapproved label")
        if op in ("semantic_summary", "term_replace", "merge", "split"):
            raise ValueError("manual operation")
        body = render(t, op, rs, query)
        label = LABELS.get(op, "") + "\n" if op in LABELS else ""
        start = body.find(label) if label else -1
        if display:
            if op == "qa":
                label = "答："
                start = body.find("\n答：") + 1
            if start < 0 or not label or body.count(label) != 1:
                raise ValueError("ambiguous display")
            new = display + "：" + ("\n" if label.endswith("\n") else "")
            body = body[:start] + new + body[start + len(label) :]
            label = new
        key = fingerprint(repr((t, op, rs, query, display, body)))
        self.plans[key] = (
            t,
            op,
            tuple(map(tuple, rs)),
            query,
            body,
            (start, start + len(label)) if label else None,
            display,
        )
        return key, body

    def check(self, key, t, v, *, allowed=(), frozen=()):
        fail = {"state": "BLOCK", "save": False, "publish": False, "label_span": None}
        if key not in self.plans or frozen:
            return fail
        src, op, rs, q, body, span, display = self.plans[key]
        if src != t or body != v or q and q not in allowed:
            return fail
        expected = render(t, op, rs, q)
        guard = certify(
            t,
            expected,
            op,
            rs,
            q,
            authorized=True,
            version=fingerprint(t),
            queries=list(allowed),
        )
        state = guard["shadow"]
        if op in ("summary", "lead"):
            a, b = rs[0]
            payload = v[span[1] :] if span else v
            if (
                payload != t[a:b] + "\n\n" + t[:a] + t[b:]
                or Counter(statements(payload)) != Counter(statements(t))
                or Counter(LOCK.findall(payload)) != Counter(LOCK.findall(t))
            ):
                return fail
        if display and display not in ("要点", "摘要") and state == "PROVED":
            state = "REVIEW"
        return fail | {"state": state, "label_span": span}


def paragraph(t, v, op):
    if not t.strip() or any(x in t + v for x in ["#", "|", "<", ">"]):
        return "REVIEW"
    if op not in ("split", "merge"):
        return "REVIEW"
    source = t if op == "split" else v
    target = v if op == "split" else t
    if not any(
        target == source[:b] + "\n\n" + source[b:] and b < len(source)
        for _, b in spans(source)
    ):
        return "BLOCK"
    return (
        "REVIEW"
        if re.search("其|上述|条件|不得|仅|除外|除非|然而|该|因此|但|若", t)
        else "PROVED"
    )


def experiment(base, out, nli_dir):
    pins = read(base / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json")
    for k, f in [
        ("nli", "model.onnx"),
        ("nli_tokens", "tokenizer.json"),
        ("nli_config", "config.json"),
    ]:
        assert file_hash(nli_dir / f) == pins[k]
    model = OfflineNLI(nli_dir, batch_size=8)
    data = list(samples())
    baseline = table(ROOT / "engine-v3-a/stresses.csv")
    rows = []
    pairs = [pair for _, _, _, t, v, *_ in data for pair in [(t, v), (v, t)]]
    judgments = model.infer_many(pairs)
    for i, (split, label, kind, t, v, op, rs, q) in enumerate(data):
        ledger = Ledger()
        key, _ = ledger.issue(t, op, rs, authorized=True, query=q)
        proof = ledger.check(key, t, v)
        assert not proof["save"]
        g = certify(t, v, op, rs, q, version=fingerprint(t), authorized=True)
        old = baseline[i]
        assert (old["wp13"], old["shadow"], int(old["joint"])) == (
            g["wp13"],
            g["shadow"],
            g["eligible"],
        )
        wp = {"PASS": "PROVED", "BLOCKED": "BLOCK"}.get(g["wp13"], "REVIEW")
        state = proof["state"]
        ab, ba = [s.label.value for s in judgments[i * 2 : i * 2 + 2]]
        aux = state if state != "PROVED" or ab == ba == "ENTAILMENT" else "REVIEW"
        joint = (
            "PROVED"
            if g["eligible"]
            else "BLOCK"
            if "BLOCK" in (wp, g["shadow"])
            else "REVIEW"
        )
        rows.append(
            {
                "id": i,
                "split": split,
                "label": label,
                "op": op,
                "wp": wp,
                "structure": g["shadow"],
                "joint": joint,
                "operation": state,
                "nli": aux,
                "recall": joint if joint == "PROVED" or state == "BLOCK" else "REVIEW",
                "forward": ab,
                "reverse": ba,
                "legacy": "|".join(g["findings"]),
                "proof": "|".join(g["reasons"]),
            }
        )
    write(out / "conflicts.csv", rows)
    metrics = []
    for method in ["wp", "structure", "joint", "operation", "nli", "recall"]:
        for label in ["safe", "danger", "uncertain", "all"]:
            g = [r[method] for r in rows if label in ("all", r["label"])]
            for decision in ["PROVED", "BLOCK", "REVIEW", "COVERED", "NOT_PROVED"]:
                n = len(g)
                count = (
                    n - g.count("REVIEW")
                    if decision == "COVERED"
                    else n - g.count("PROVED")
                    if decision == "NOT_PROVED"
                    else g.count(decision)
                )
                lo, hi = interval(count, n)
                metrics.append(
                    {
                        "method": method,
                        "label": label,
                        "decision": decision,
                        "n": n,
                        "count": count,
                        "rate": count / n,
                        "lo": lo,
                        "hi": hi,
                    }
                )
    write(out / "verification.csv", metrics)
    assert not any(r["label"] == "danger" and r["operation"] == "PROVED" for r in rows)
    print(Counter((r["label"], r["operation"], r["nli"]) for r in rows), flush=True)
    root = next(base.glob("GEO-ENGINE-V2/10_*"))
    audit(root, out)
    hist = table(out / "audit.csv")
    assert hist == table(ROOT / "engine-v3-a/audit.csv")
    docs = {d["id"]: d for d in read(root / "sealed/design.json")}
    results = []
    for r in hist:
        if r["operation"] not in ("lead", "summary"):
            continue
        t = docs[r["family"]]["text"]
        v = read(root / "pool1" / (r["family"] + ".json"))["options"][r["arm"]]["text"]
        ledger = Ledger()
        try:
            key, _ = ledger.issue(
                t,
                r["operation"],
                [(int(r["start"]), int(r["stop"]))],
                authorized=True,
                display="要点" if r["operation"] == "summary" else None,
            )
            status = ledger.check(key, t, v)["state"]
        except ValueError:
            status = "REVIEW"
        results.append(
            {
                k: r[k]
                for k in (
                    "family",
                    "arm",
                    "operation",
                    "wp13",
                    "proof",
                    "combined",
                    "issues",
                    "findings",
                    "matched",
                    "ranked",
                )
            }
            | {"operation_state": status, "save": 0}
        )
    write(out / "repair.csv", results)
    print(Counter((r["operation"], r["operation_state"]) for r in results))


if __name__ == "__main__":
    experiment(*map(Path, sys.argv[1:]))
