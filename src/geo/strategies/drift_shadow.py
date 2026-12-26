"""Exploratory drift suggestions on paired, ordered losses for a single scope."""

from collections import deque
from dataclasses import dataclass
from math import isfinite, sqrt


@dataclass(frozen=True)
class DriftSignal:
    status: str
    observed: int
    algorithms: tuple[str, ...]
    first_alert_index: int | None
    recovered: bool


def assess_drift(loss: list[float | None], control: list[float | None]) -> DriftSignal:
    """Positive residuals mean degradation. Scope and pairing are caller-owned."""
    if len(loss) != len(control):
        raise ValueError("Paired series must have identical observation windows.")
    pairs = [
        (idx, x - y)
        for idx, (x, y) in enumerate(zip(loss, control, strict=True))
        if x is not None
        and y is not None
        and isfinite(x)
        and isfinite(y)
        and isfinite(x - y)
    ]
    if len(pairs) < 20 or len(pairs) * 2 < len(loss):
        return DriftSignal("INSUFFICIENT_EVIDENCE", len(pairs), (), None, False)
    signals = set()
    recent: deque[float] = deque(maxlen=12)
    cusum = ewma = average = ph = 0.0
    first = None
    quiet = 0
    recovered = False
    previous = -1
    for n, (index, u) in enumerate(pairs, 1):
        if index != previous + 1:
            quiet = 0
        previous = index
        recent.append(u)
        cusum = max(0.0, cusum + u - 0.4)
        ewma = 0.8 * ewma + 0.2 * u
        average += (u - average) / n
        ph = max(0.0, ph + u - average - 0.15)
        methods = {
            name
            for name, flag in (
                ("CUSUM", cusum >= 5),
                ("EWMA", ewma >= 1),
                ("PAGE_HINKLEY", ph >= 8),
                (
                    "PAIRED_WINDOW",
                    len(recent) >= 6 and sum(recent) / sqrt(len(recent)) >= 3,
                ),
            )
            if flag
        }
        if methods:
            signals.update(methods)
            if first is None:
                first = index
        if first is not None:
            quiet = quiet + 1 if u < 0.5 else 0
            recovered = quiet >= 5
            if quiet == 5:
                cusum = ewma = ph = 0.0
                recent.clear()
    return DriftSignal(
        "REVIEW_SUGGESTED" if signals else "NO_ALERT",
        len(pairs),
        tuple(sorted(signals)),
        first,
        recovered and previous == len(loss) - 1,
    )
