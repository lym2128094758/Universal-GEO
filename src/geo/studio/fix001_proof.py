"""Rebuild the edit from server inputs. Verdict data supplied by the editor is ignored."""

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check
from geo.studio.engine_v4 import render_checked
from geo.studio.engine_v4_oava import ROUTES
from geo.studio.engine_v4_plan import prove_break
from geo.studio.engine_v4_scope import issue
from geo.studio.fix001_eligibility import evaluate

QA = {"E06", "conditional_qa", "joint", "qa", "faq", "long_qa", "coverage"}


def inspect(t, qs, op, ranges, targets, v, scope, *, anchors, seam=None, relation=None):
    errors = []
    rs = [tuple(r) for r in ranges]
    same = op == "noop" and t == v
    valid = all(
        len(r) == 2 and all(type(x) is int for x in r) and 0 <= r[0] < r[1] <= len(t)
        for r in rs
    )
    evidence = valid and bool(rs)
    proof = {"state": "HARD_BLOCK", "reasons": ["INVALID_OPERATION"], "route": None}
    if op == "seam":
        evidence = type(seam) is int and 0 < seam < len(t) and not rs and not targets
        if evidence and prove_break(t, v, seam):
            proof = {
                "state": "AUTO_PASS",
                "route": "N.seam",
                "position": seam,
                "reasons": [],
            }
    elif op == "rewrite":
        # Raw edits have lineage only, never operation proof.
        proof = {
            "state": "REVIEW_REQUIRED",
            "route": "P",
            "reasons": ["OPEN_SEMANTICS"],
        }
        evidence = bool(anchors and all(x and x in t for x in anchors))
    elif (op in ROUTES or op == "joint") and valid:
        try:
            n = 2 if op == "joint" else 1 if op in QA else 0
            if (
                len(targets) != n
                or any(q not in qs for q in targets)
                or (n and len(rs) != n)
                or (op == "noop" and rs)
            ):
                raise ValueError("unbound")
            expected, proof = render_checked(t, qs, op, rs, targets)
            if expected != v:
                proof = {
                    "state": "HARD_BLOCK",
                    "route": proof.get("route"),
                    "reasons": ["REPLAY_MISMATCH"],
                }
            elif op in QA:
                why = issue(t, {"operation": op, "ranges": rs, "targets": targets})
                if why:
                    errors.append(why)
                if not relation:
                    errors.append("UNRESOLVED_BINDING")
                else:
                    pairs = [
                        relation(t, a, b, q)
                        for (a, b), q in zip(rs, targets, strict=True)
                    ]
                    proof["binding"] = pairs
                    errors.extend(
                        z["status"] for z in pairs if z["status"] != "SUPPORTED"
                    )
        except (ValueError, KeyError, IndexError, TypeError):
            proof = {
                "state": "HARD_BLOCK",
                "route": None,
                "reasons": ["INVALID_OPERATION"],
            }
    raw_state = proof["state"]
    if errors and raw_state != "HARD_BLOCK":
        proof["state"] = "REVIEW_REQUIRED"
    proof.update(
        original_version=fingerprint(t),
        candidate_version=fingerprint(v),
        operation_id=op,
        proof_status=proof["state"],
        authorized_for_save=False,
        reasons=list(dict.fromkeys(proof["reasons"] + errors)),
    )
    gate, why, wp = check(t, v, qs)
    cost = (
        (sum(b - a for a, b in rs) + abs(len(t) - len(v))) / len(t)
        if valid
        else float("inf")
    )
    if op == "rewrite":
        cost = max(cost, 1.0)
    if t == v and not same:
        errors.append("NO_CHANGE")
    if len(v) > 60000:
        errors.append("SIZE")
    decision = evaluate(
        t,
        v,
        scope,
        evidence=bool(same or evidence),
        replayed=raw_state != "HARD_BLOCK",
        gate=gate,
        wp=wp == "PASS",
        proof=proof["state"],
        anchors=bool(
            same or (len(anchors) == len(qs) and all(x and x in t for x in anchors))
        ),
        cost=cost,
        issues=errors,
    )
    return {
        "proof": proof,
        "gate": gate,
        "gate_reason": why,
        "wp13": wp == "PASS",
        "cost": cost,
        "risk": gate if gate != "PASS" else proof["state"],
        "qualification": decision,
        "eligible": decision["recommend"],
        "authorized_for_save": False,
    }
