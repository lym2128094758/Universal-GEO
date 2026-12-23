"""Offline fixed-source E2 prompt manifest and imported citation parsing."""

import re
from collections.abc import Sequence
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from geo.experiments.design import Strict, Text
from geo.experiments.paper_adapters import citation_metrics
from geo.experiments.provenance import digest

MARKDOWN_URL = re.compile(r"\]\((https?://[^\s)]+)\)", re.IGNORECASE)
TRACKING = {"gclid", "fbclid"}


class Candidate(Strict):
    family_id: Text
    version_id: Text
    url: Text
    body: str


def canonical_url(raw: str) -> str:
    url = urlsplit(raw.strip())
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or url.username
        or url.password
    ):
        raise ValueError("An absolute HTTP(S) URL without credentials is required.")
    port = url.port
    host = url.hostname
    if ":" in host:
        host = f"[{host}]"
    if port and (url.scheme, port) not in {("http", 80), ("https", 443)}:
        host += f":{port}"
    query = [
        (key, value)
        for key, value in parse_qsl(url.query, keep_blank_values=True)
        if not key.casefold().startswith("utm_") and key.casefold() not in TRACKING
    ]
    return urlunsplit((url.scheme, host, url.path or "/", urlencode(query), ""))


def position_plan(
    query: str, sources: Sequence[Candidate], target_family: str, *, count: int
) -> list[dict]:
    if (
        count < 2
        or len(sources) != count
        or len({s.family_id for s in sources}) != count
        or len({s.version_id for s in sources}) != count
        or len({canonical_url(s.url) for s in sources}) != count
        or target_family not in {s.family_id for s in sources}
        or not query.strip()
    ):
        raise ValueError(
            "Expected a fixed, distinct source pool containing the target."
        )
    base = list(sources)
    result = []
    for block, items in (("latin", base), ("reverse_latin", base[::-1])):
        for i in range(count):
            ordered = items[i:] + items[:i]
            payload = [item.model_dump(mode="json") for item in ordered]
            prompt = {"query": query, "sources": payload}
            result.append(
                {
                    "schedule": block,
                    "repeat_index": i,
                    "query_hash": digest(query),
                    "target_position": next(
                        j
                        for j, s in enumerate(ordered, 1)
                        if s.family_id == target_family
                    ),
                    "source_order": [s.version_id for s in ordered],
                    "lengths": [len(s.body) for s in ordered],
                    "pool_hash": digest(
                        sorted(digest(s.model_dump()) for s in ordered)
                    ),
                    "prompt_hash": digest(prompt),
                    "prompt": prompt,
                }
            )
    return result


def import_fixture(
    answer: str | None,
    sources: Sequence[Candidate],
    target_family: str,
    target_url: str,
    aliases: Sequence[str] = (),
) -> dict:
    result = {"source": "SIMULATED", "answer_hash": digest(answer)}
    if answer is None or not answer.strip():
        return {**result, "state": "NO_ANSWER", "metrics": None}
    citations = citation_metrics(answer, len(sources))
    numbered = [sources[index - 1] for index in citations["citation_order"]]
    exact = canonical_url(target_url)
    cited_urls = {canonical_url(source.url) for source in numbered}
    for raw in MARKDOWN_URL.findall(answer):
        try:
            cited_urls.add(canonical_url(raw))
        except ValueError:
            continue
    family_urls = {
        canonical_url(s.url) for s in sources if s.family_id == target_family
    }
    return {
        **result,
        "state": "OBSERVED" if cited_urls else "NO_CITATION",
        "metrics": citations,
        "cited_urls": sorted(cited_urls),
        "target_url_cited": exact in cited_urls,
        "target_family_cited": bool(family_urls & cited_urls),
        "brand_mentioned": any(
            re.search(
                r"(?<![A-Za-z0-9_])" + re.escape(alias) + r"(?![A-Za-z0-9_])",
                answer,
                re.IGNORECASE,
            )
            for alias in aliases
            if alias.strip()
        ),
    }
