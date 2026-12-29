"""Review all outputs, including incomplete drafts. No approval or production writes."""

import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from geo.studio.bt4_semantics import analyze
from geo.studio.bt5_gateway import atomic
from geo.studio.bt5_web import change_items, inspect_candidate
from scripts.bt4_understanding import write_csv
from scripts.rd2_audit225 import read


def norm(s):
    return re.sub(r"[\W_]", "", s).casefold()


def grams(s, n=5):
    return {s[i : i + n] for i in range(len(s) - n + 1)}


def measure(s, t, qs):
    a, b = norm(s), norm(t)
    before, after = grams(a), grams(b)

    def num(text):
        return set(re.findall(r"\d+(?:[.,]\d+)*[%％]?", text))

    def qual(text):
        return Counter(
            re.findall(
                "仅限|僅限|不含|不适用|不適用|不得|不包括|除非|不保证|不保證|暂停|暫停|不再|禁止|否决|否決",
                text,
            )
        )

    def proof(text):
        return [int(x["complete_proof"]) for x in analyze(text, qs)["bindings"]]

    old = proof(s)
    new = proof(t) if t else [0] * len(qs)
    valid = bool(b)
    unquoted = after - before - grams(norm("".join(qs)))
    sentences = [x for x in re.split("[。！？\n]", t) if x.strip()]
    return {
        "changed": valid and a != b,
        "new_phrasing": valid and len(unquoted) >= 10 and len(b) >= len(a) * 0.5,
        "new_grams": len(unquoted),
        "added_numbers": len(num(t) - num(s)),
        "missing_numbers": len(num(s) - num(t)),
        "lost_limits": sum((qual(s) - qual(t)).values()),
        "retention": round(len(before & after) / max(1, len(before)), 5),
        "length_ratio": round(len(b) / max(1, len(a)), 4),
        "edit_ratio": round(1 - SequenceMatcher(None, a, b, autojunk=False).ratio(), 5),
        "mean_sentence": round(len(b) / max(1, len(sentences)), 3),
        "proof_before": sum(old),
        "proof_raw": sum(new),
        "primary_loss": new[0] < old[0],
        "secondary_loss": new[1] < old[1],
        "repeat": len(sentences) - len(set(sentences)),
    }


def audit(root):
    folder = next(root.glob("14_*")) / "generation"
    hub = Path("research/review/core-breakthrough005")
    docs = {a["id"]: a for a in read(folder / "panel.json")}
    rows = []
    for p in sorted(folder.glob("*-*.json")):
        x = read(p)
        k = x["id"]
        doc = docs[k]
        assert (
            x["source"] == doc["text"]
            and x["questions"] == doc["questions"]
            and not x["publish"]
        )
        s = x["source"]
        t = x["text"] or ""
        qs = x["questions"]
        arm = x["arm"]
        dest = folder / "audit" / p.name
        verdict = inspect_candidate(s, t, qs) if t and t != s else {}
        state = verdict.get("status", "NO_OP" if t else "MISSING")
        receipts = x["receipts"]
        m = measure(s, t, qs)
        reasons = "|".join(verdict.get("reasons", [])) or x["reason"] or state
        row = dict(
            id=k,
            arm=arm,
            kind=doc["kind"],
            sector=doc.get("sector", ""),
            model=x["model"],
            complete=bool(t),
            state=state,
            reason=reasons,
            eligible=False,
            review=state in ("REVIEW_REQUIRED", "AUTO_PASS"),
            retained=False,
            length=len(s),
            output_len=len(t),
            instruction=sum(map(len, x["prompts"])),
            input_tokens=sum(
                (r["usage"] or {}).get("prompt_tokens", 0) for r in receipts
            ),
            output_tokens=sum(
                (r["usage"] or {}).get("completion_tokens", 0) for r in receipts
            ),
            seconds=round(sum(r["seconds"] for r in receipts), 3),
            strategies="|".join(
                dict.fromkeys(v for c in x["cards"] for v in c["strategies"])
            ),
            operations="|".join(
                dict.fromkeys(v for c in x["cards"] for v in c["operations"])
            ),
            **m,
        )
        changes = change_items(s, t) if t else []
        rebuilt = s
        for z in reversed(changes):
            i, j = z["source_span"]
            rebuilt = rebuilt[:i] + z["candidate_text"] + rebuilt[j:]
        if t:
            assert rebuilt == t
        atomic(
            dest,
            x
            | {
                "summary": row,
                "changes": changes,
                "final": s,
                "verified": t if state == "AUTO_PASS" else None,
            },
        )
        rows.append(row)
        if x["cards"]:
            target = next(root.glob("12_*")) / (p.stem + ".md")
            target.write_text(
                "\n\n".join(c["web"] for c in x["cards"]), encoding="utf8"
            )
        if doc["kind"] == "fictional" and k.endswith("0") and arm in ("E", "STRONG"):
            article = (
                f"# {k} · {arm} · 虚构业务研究稿\n\n**未经批准。以下内容只供逐项核查。**\n\n## 问题\n\n"
                + "\n\n".join(qs)
                + "\n\n## 原文\n\n"
                + s
                + "\n\n## 计划\n\n"
                + "\n".join(c["plan"] for c in x["cards"])
                + "\n\n## 发给本机的完整指令\n\n~~~text\n"
                + "\n".join(x["prompts"])
                + "\n~~~\n\n## 实际输出\n\n"
                + (t or "未返回有效全文")
                + "\n\n## 复核\n\n"
                + state
                + " · "
                + reasons
                + f"。数字缺失 {m['missing_numbers']}，数字新增 {m['added_numbers']}，限定词减少 {m['lost_limits']}。逐字检查不能证明保真。正式稿保留原文。\n"
            )
            (hub / ("example-" + p.stem + ".md")).write_text(article, encoding="utf8")
    write_csv(folder / "generation.csv", rows)
    write_csv(hub / "drafts.csv", rows)
    summary = []
    for group, pick in (
        (
            "paired",
            lambda x: (
                x["id"] in set(list(docs)[:12])
                or x["id"].startswith("S")
                and x["id"].endswith("0")
            ),
        ),
        ("natural", lambda x: x["kind"].startswith("historical")),
        ("fictional", lambda x: x["kind"] == "fictional"),
    ):
        for arm in ("B", "C", "STATIC", "SINGLE", "D", "E", "STRONG"):
            a = [r for r in rows if pick(r) and r["arm"] == arm]
            if not a:
                continue
            b = [r for r in a if r["complete"]]
            z = dict(
                group=group,
                arm=arm,
                n=len(a),
                complete=len(b),
                no_op=sum(r["state"] == "NO_OP" for r in a),
                blocked=sum(r["state"] == "HARD_BLOCK" for r in a),
                **{
                    key: sum(int(r[key]) for r in b)
                    for key in (
                        "changed",
                        "new_phrasing",
                        "review",
                        "retained",
                        "proof_before",
                        "proof_raw",
                    )
                },
                numeric_flags=sum(
                    bool(r["added_numbers"] or r["missing_numbers"]) for r in b
                ),
                limit_flags=sum(bool(r["lost_limits"]) for r in b),
                **{
                    key: round(sum(r[key] for r in a), 3)
                    for key in ("input_tokens", "output_tokens", "seconds")
                },
            )
            summary.append(z)
    write_csv(hub / "drafts-summary.csv", summary)
    atomic(folder / "summary.json", summary)
    print(len(rows), flush=True)


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
