"""Common-pool selection and ablation positions. Only run outcome oracle after scoring."""

from statistics import mean

from geo.studio.bt2_engine import choose
from geo.studio.bt2_rank import select as shadow_select


def policies(preview, family, *, path=None, digest=None):
    rows = [r for r in preview["candidates"] if r["rankable"]]
    if not rows or rows[0]["id"] != "noop":
        return {"NO_OP": "noop", "NEW": "noop", "COMMON_FIXED": "noop"}, {}
    base = rows[0]
    choice, diagnostics = shadow_select(
        preview | {"candidates": rows}, family_id=family, path=path, digest=digest
    )
    short = [r for r in rows if r["operation"] == "E06"]
    choice["COMMON_FIXED"] = choice["E06_FIRST"]
    choice["LOW_RISK_SHORT"] = min(
        short, key=lambda r: (-min(r["scores"]), r["cost"], r["id"]), default=base
    )["id"]
    choice["NEW"] = choose(preview)["id"]
    choice["FIXED_ORDER"] = next(
        (
            r["id"]
            for r in rows
            if r["substantive"] and min(r["scores"]) >= 0 and mean(r["scores"]) > 0
        ),
        "noop",
    )
    choice["MEAN"] = max(rows, key=lambda r: (mean(r["scores"]), -r["cost"]))["id"]
    choice["WORST"] = max(
        rows, key=lambda r: (min(r["scores"]), mean(r["scores"]), -r["cost"])
    )["id"]
    choice["MULTI"] = max(
        rows,
        key=lambda r: (
            min(r["scores"]) >= 0,
            mean(r["scores"]) + min(0.0, min(r["scores"])) - 0.02 * r["cost"],
            -r["cost"],
        ),
    )["id"]
    diagnostics["rankable"] = [r["id"] for r in rows]
    diagnostics["authorized_for_save"] = False
    return choice, diagnostics
