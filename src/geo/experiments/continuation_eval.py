"""Independent offline evidence scoring. These references never enter WP10."""

from dataclasses import dataclass
from hashlib import sha256

VERSION = "continuation-evidence-v1-preregistered"


@dataclass(frozen=True)
class EvidenceMeasure:
    total: int
    retained: int
    visible: int
    locatable: int
    bound: int

    @property
    def utility(self) -> float | None:
        if not self.total:
            return None
        return (
            0.5 * self.visible + 0.3 * self.bound + 0.2 * self.locatable
        ) / self.total


def observe(text: str, evidence: tuple[str, ...], *, prefix: int = 256, offsets=None):
    """Match complete, labeled propositions and record their source-bearing positions."""
    if offsets is None:
        raise ValueError("An explicit tokenizer is required.")
    tokens = offsets(text)
    end = tokens[min(prefix, len(tokens)) - 1][1] if tokens else 0
    retained = visible = locatable = bound = 0
    spans = []
    for claim in dict.fromkeys(evidence):
        normal = claim.strip()
        if not normal:
            raise ValueError("The evidence clause cannot be empty.")
        # Preserve every qualifier byte while accepting the one attested layout for
        # numeric conditions. Matching a prefix or a bag of keywords never scores.
        variants = [normal]
        for mark in ("，测试工况为", "；测试工况为"):
            if mark in normal and normal.endswith("。"):
                left, right = normal[:-1].split(mark, 1)
                variants.append(f"{left}（测试工况为{right}）。")
        sites = []
        for variant in variants:
            at = text.find(variant)
            while at >= 0:
                sites.append((at, at + len(variant)))
                at = text.find(variant, at + len(variant))
        retained += bool(sites)
        visible += any(hi <= end for _, hi in sites)
        locatable += bool(sites)
        # A qualified fact receives binding credit only if within the first occurrence.
        bound += bool(sites) and all(
            mark not in text[max(0, min(sites)[0] - 45) : min(sites)[0]]
            for mark in ("已废止", "不再适用", "传言")
        )
        spans.append(sites)
    return EvidenceMeasure(len(spans), retained, visible, locatable, bound), spans


def net(
    original: str,
    terminal: str,
    before: EvidenceMeasure,
    after: EvidenceMeasure,
    edits: int,
):
    if before.total != after.total or edits < 0:
        raise ValueError("Incomparable evidence or cost.")
    if sha256(original.encode()).digest() == sha256(terminal.encode()).digest():
        return -edits / max(1, len(original))
    if before.utility is None or after.utility is None:
        return None
    return after.utility - before.utility - edits / max(1, len(original))
