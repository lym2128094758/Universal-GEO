"""Synthetic Pilot001-A materials and query-level retrieval metrics."""

from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from math import log2

from geo.benchmark.query_challenge import challenge
from geo.experiments.assignment import CELLS


@dataclass(frozen=True)
class Version:
    arm: str
    title: str
    chunks: tuple[tuple[str, str], ...]
    boundary: str

    @property
    def text(self) -> str:
        if self.arm == "G10":
            spacer = "\n\n"
        elif self.arm == "G01":
            spacer = "\r\n\r\n"
        else:
            spacer = "\n\n"
        value = f"# {self.title}\n\n" + spacer.join(body for _, body in self.chunks)
        return value + self.boundary


def _chunks(parts: list[str], arm: str) -> tuple[tuple[str, str], ...]:
    values = []
    for i, paragraph in enumerate(parts, 1):
        cut = (i == 1 and arm in {"G10", "G11"}) or (i == 2 and arm in {"G01", "G11"})
        left, mark, right = paragraph.partition("。")
        if cut and mark and right:
            values.extend(((str(i), left + mark), (str(i), right)))
        else:
            values.append((str(i), paragraph))
    return tuple(values)


def fixtures() -> list[dict]:
    _, rows = challenge()
    output = []
    kinds = (3, 5, 6, 7, 8, 4, 2, 1)
    for n in range(0, len(rows), 10):
        group = rows[n : n + 10]
        first = group[0]
        if len(group) != 10:
            raise ValueError(
                "Pilot source families must retain their ten authored questions."
            )
        use = (first, group[kinds[(n // 10) % len(kinds)]])
        source = [p["text"] for p in first["sources"]]
        versions = {}
        for cell in CELLS:
            version = Version(
                cell,
                first["entity"],
                _chunks(source[:3], cell),
                # Distinguish the artifact even when the target was one sentence.
                {"G00": "\n", "G10": "\n\n", "G01": "\r\n", "G11": "\n\n\n"}[cell],
            )
            assert [c for c in "".join(body for _, body in version.chunks)] == list(
                "".join(source[:3])
            )
            versions[cell] = {
                "content": version.text,
                "chunks": [list(pair) for pair in version.chunks],
                "provenance": "SYNTHETIC_ORIGINAL"
                if cell == "G00"
                else "MANUAL_RESEARCH_PRESENTATION_PROXY",
                "sha256": sha256(version.text.encode()).hexdigest(),
            }
        output.append(
            {
                "family": first["article_family"],
                "industry": first["industry"],
                "title": first["entity"],
                "query_ids": [r["case_id"] for r in use],
                "competitor_paragraphs": source[3:],
                "queries": [
                    {
                        "id": r["case_id"],
                        "text": r["query"],
                        "gold": r["paragraph_grades"],
                        "kind": r["category"],
                        "annotation": r["annotation_source"],
                        "support": r["support"],
                    }
                    for r in use
                ],
                "versions": versions,
                "expected_evidence": "Predetermined paragraph grades and original source reference segments",
                "protected": "Preserve every non-layout character, qualifiers, subjects, numbers, polarity and time.",
                "edit_necessity": "RESEARCH_LAYOUT_INTERVENTION_PROXIES_NOT_FORMAL_STRATEGIES",
            }
        )
    return output


def ranking_summary(ids: Sequence[str], gold: dict[str, int]) -> dict:
    ranks = {value: i for i, value in enumerate(ids, 1)}
    if not gold:
        return {"state": "NO_ADJUDICATED_RELEVANT_TARGET", "target_rank": None}
    ordered = [gold.get(k, 0) for k in ids]
    result = {"state": "MEASURED"}
    for k in (1, 3, 5):
        matches = sum(bool(n) for n in ordered[:k])
        result[f"recall@{k}"] = matches / len(gold)
        result[f"hit@{k}"] = float(matches > 0)
    result["mrr"] = max((1 / ranks[key] for key in gold if key in ranks), default=0.0)
    normal = sum(
        (2**g - 1) / log2(i + 2)
        for i, g in enumerate(sorted(gold.values(), reverse=True)[:5])
    )
    result["ndcg@5"] = (
        sum((2**g - 1) / log2(i + 2) for i, g in enumerate(ordered[:5])) / normal
    )
    return result
