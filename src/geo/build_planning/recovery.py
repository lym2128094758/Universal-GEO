"""Apply one external success or failure receipt to a shadow snapshot, then re-plan."""

from .state import Problem, World


def resume(payload: dict, operation: str, *, accepted: bool, charged: int, revoked=()):
    """Only allow effects from the checked proposal. Never restore sunk costs.

    This is a simulator for already classified receipts. It grants no WP11/12
    execution rights. The caller supplies actual costs, not estimated costs.
    """
    problem = Problem.model_validate(payload)
    world = World(problem)
    root = world.root
    action = world.actions.get(operation)
    if (
        type(accepted) != bool
        or type(charged) != int
        or not 0 <= charged <= root.state.left
        or action is None
    ):
        raise ValueError("invalid receipt")
    child = world.advance(root, action)
    if not child:
        raise ValueError("receipt for ineligible action")
    result = problem.model_dump(mode="json")
    snap = (
        next(
            (
                s
                for s in reversed(problem.checkpoints)
                if s.used_evidence <= root.state.auth
            ),
            None,
        )
        if world.recovered
        else problem
    )
    before = snap.model_dump(
        mode="json",
        include={
            "article",
            "history",
            "used_evidence",
            "features",
            "blocks",
            "versions",
        },
    )
    result.update(before)
    result["steps"] -= 1
    result["spent"] += charged
    result["authorized"] = sorted(root.state.auth - set(revoked))
    result["revocations"] = {
        i - 1: list(v) for i, v in problem.revocations.items() if i
    }
    if accepted:
        result["checkpoints"].append(before)
        result["article"] = (
            action.version or f"shadow-{problem.steps}-{len(snap.history)}"
        )
        result["history"] = [*before["history"], operation]
        for k in ("used", "features", "blocks", "versions"):
            result["used_evidence" if k == "used" else k] = sorted(
                getattr(child.state, k)
            )
        result["risk_budget"] = child.state.risk
    else:
        result["failures"].append(operation)
    return Problem.model_validate(result).model_dump(mode="json")
