"""Frozen visible-only shadow measures. Qualification and approval are separate."""

import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

from geo.application.unified_competition import replay, score_candidates
from geo.studio.bt5_gateway import fingerprint

VERSION = "GEO006-GE02-1"
BUDGET = 256
# Attach qualifications conservatively. Do not learn this lexicon from outcomes.
DEPENDENT = re.compile(
    r"^(?:仅|限于|只限|仅供|须|需|应当|必须|若|如果|除|但|不过|然而|否则|当|另|据|来源|有效期|"
    r"不|未|无|禁止|否认|例外|其|这|该|此|前者|后者|同年|其中|上述|它|他|她|截至|适用|条件|注[：:])"
)
SCOPED = re.compile(
    r"仅限|限于|只限|方可|才可|不得|有效至|适用于|适用范围|来源[：:]|例外|除外|不含"
)
QUESTION_WORDS = re.compile(
    r"为什么|什么时候|什么|多少|如何|为何|怎么|哪里|哪些|哪位|哪年|哪个|是否|可以|请问|谁|哪儿|几时"
)
SENTENCE = re.compile(r"[^。！？!?\n]+[。！？!?]*")
HEADING = re.compile(
    r"^(?:#{1,6}\s|【[^】]+】|第.{1,10}[章节]|[一二三四五六七八九十]+、)"
)


def _normalize(s):
    return re.sub(r"[\W_]", "", s).casefold()


@lru_cache(maxsize=256)
def _grams(s):
    return frozenset(pairwise(_normalize(s)))


def visible_rivals(context, panel):
    """Freeze two rival originals per visible query. Never consume their questions."""
    if len(context.questions) != 2:
        raise ValueError("exactly two visible questions required")
    docs = {row["id"]: row["text"] for row in panel}
    if len(docs) != len(panel) or context.source not in docs.values():
        raise ValueError("invalid visible panel")
    # Deduplicate exact bodies before choosing, with a stable family tie break.
    unique = {
        docs[k]: k for k in sorted(docs, reverse=True) if docs[k] != context.source
    }
    if len(unique) < 2:
        raise ValueError("missing distinct rivals")
    return tuple(
        tuple(
            sorted(
                unique,
                key=lambda body, q=q: (-len(_grams(q) & _grams(body)), unique[body]),
            )[:2]
        )
        for q in context.questions
    )


@dataclass(frozen=True)
class Binding:
    text: str
    anchor: str
    size: int


def _sentences(body):
    return [
        (
            m.start() + len(m[0]) - len(m[0].lstrip()),
            m.end() - len(m[0]) + len(m[0].rstrip()),
            m[0].strip(),
        )
        for m in SENTENCE.finditer(body)
        if m[0].strip()
    ]


def _heading(s):
    return bool(HEADING.search(s) or s.endswith(("：", ":")))


def _bind(source, question):
    """Bind the unique strongest complete source sentence, before seeing the edit."""
    sentences = _sentences(source)
    terms = set()
    for part in QUESTION_WORDS.split(question):
        terms.update(_grams(part))
    matches = []
    for i, (_, _, text) in enumerate(sentences):
        if _heading(text) or not text.endswith(("。", "！", "!")):
            continue
        overlap = len(terms & _grams(text))
        if overlap >= 2:
            matches.append((overlap, i))
    matches.sort(reverse=True)
    if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0]):
        return None
    i = matches[0][1]
    left = right = i
    while left and (
        DEPENDENT.search(sentences[left][2]) or _heading(sentences[left - 1][2])
    ):
        left -= 1
    if DEPENDENT.search(sentences[left][2]) and left == 0:
        return None
    while right + 1 < len(sentences) and (
        DEPENDENT.search(sentences[right + 1][2])
        or SCOPED.search(sentences[right + 1][2])
    ):
        right += 1
    start = sentences[left][0]
    segment = source[start : sentences[right][1]]
    anchor = sentences[i][2]
    if source.count(anchor) != 1:
        return None
    return Binding(segment, anchor, right - left + 1)


def _measure(body, question, rivals, binding):
    from scripts.bt5_env import pack_ge02_context, tokenizer_units

    u = tokenizer_units()
    pack = pack_ge02_context(
        body,
        question,
        rivals,
        budget=BUDGET,
        chunker="paragraph",
        order="ranked",
        units=u,
    )
    blocks = {
        f"T{i}": s
        for i, s in enumerate(u.chunks(body, BUDGET, "paragraph"))
        if s.strip()
    }
    parts = {k: v for k, v in pack["parts"].items() if k in blocks}
    evidence = [k for k in pack["ranking"] if k in blocks and binding.text in blocks[k]]
    rank = pack["ranking"].index(evidence[0]) + 1 if evidence else None
    offset = body.find(binding.text)
    return {
        "rank": rank,
        "intact": int(bool(evidence)),
        "visible": int(any(binding.text in p for p in parts.values())),
        "anchor_visible": int(any(binding.anchor in p for p in parts.values())),
        "truncated": int(
            any(
                k in parts and parts[k] != blocks[k] and binding.text not in parts[k]
                for k in evidence
            )
        ),
        "target_truncated": int(any(p != blocks[k] for k, p in parts.items())),
        "split": int(offset >= 0 and not evidence),
        "source_intact": int(offset >= 0),
        "anchor_rank": next(
            (
                i
                for i, k in enumerate(pack["ranking"], 1)
                if k in blocks and binding.anchor in blocks[k]
            ),
            None,
        ),
        "copies": body.count(binding.anchor),
        "block_count": len(blocks),
        "target_retrieved": int(bool(parts)),
        "offset": offset if offset >= 0 else None,
        "used": pack["used"],
    }


def score_pair(context, text, cost, *, competitors=((), ())):
    """Measure a text pair. Never invoke a generator or grant a candidate eligibility."""
    if (
        context.platform != "GE-02"
        or len(context.questions) != 2
        or len(competitors) != 2
        or len(set(context.questions)) != 2
        or any(not q.strip() for q in context.questions)
        or not isinstance(cost, int)
        or cost < 0
        or not context.source.strip()
        or not text.strip()
    ):
        raise ValueError("GE-02 pair contract")
    if any(
        not isinstance(r, (list, tuple))
        or len(r) not in (0, 2)
        or len(set(r)) != len(r)
        or context.source in r
        for r in competitors
    ):
        raise ValueError("invalid rivals")
    source = context.source
    result = {
        "S0": score_candidates(context, text, cost),
        "S1": None,
        "S2": None,
        "S3": None,
        "S4": None,
        "S5": -cost / len(source),
        "score": None,
        "reason": "UNKNOWN_BINDING",
        "questions": [],
        "cost": cost,
        "version": VERSION,
    }
    for ix, (question, rivals) in enumerate(
        zip(context.questions, competitors, strict=True), 1
    ):
        binding = _bind(source, question)
        row = {
            "index": ix,
            "status": "UNKNOWN",
            "before": None,
            "after": None,
            "sentences": None,
            "span": None,
            "delta": None,
            "rr_delta": None,
            "intact_delta": None,
        }
        result["questions"].append(row)
        if binding is None:
            continue
        before = _measure(source, question, rivals, binding)
        after = _measure(text, question, rivals, binding)

        def rr(obs):
            return 1 / obs["rank"] if obs["rank"] else 0

        row.update(
            status="BOUND",
            before=before,
            after=after,
            sentences=binding.size,
            span=len(binding.text),
            delta=after["visible"] - before["visible"],
            rr_delta=rr(after) - rr(before),
            intact_delta=after["intact"] - before["intact"],
        )
    rows = result["questions"]
    if any(x["status"] == "UNKNOWN" for x in rows):
        if source == text:
            result.update(score=0, reason="ORIGINAL")
        return result
    net = sum(x["delta"] for x in rows)
    worst = min(x["delta"] for x in rows)
    result.update(
        S1=sum(x["intact_delta"] for x in rows),
        S2=sum(x["rr_delta"] for x in rows),
        S3=net,
        S4=worst,
    )
    if source == text:
        result.update(score=0, reason="ORIGINAL")
        return result

    # Scores cannot compensate losses or claim a benefit from a repeated fact.
    def inventory(body):
        return Counter(s for _, _, s in _sentences(body))

    if any(x["after"]["copies"] > 1 for x in rows):
        reason = "DUPLICATED_ANCHOR"
    elif any(not x["after"]["source_intact"] for x in rows):
        reason = "BROKEN_EVIDENCE"
    elif inventory(source) != inventory(text):
        reason = "SENTENCE_DRIFT"
    elif any(
        (DEPENDENT.search(s) or SCOPED.search(s) or _heading(prev))
        and source.count(prev + s) > text.count(prev + s)
        for (_, _, prev), (_, _, s) in pairwise(_sentences(source))
    ):
        reason = "DETACHED_SCOPE"
    elif worst < 0 or any(
        x["intact_delta"] < 0
        or x["after"]["anchor_visible"] < x["before"]["anchor_visible"]
        for x in rows
    ):
        reason = "QUESTION_HARM"
    elif any(x["rr_delta"] < 0 for x in rows):
        reason = "RANK_LOSS"
    else:
        result.update(score=net, reason="VISIBLE_GAIN" if net > 0 else "NO_GAIN")
        return result
    result.update(score=-1, reason=reason)
    return result


def score(context, candidate, *, competitors=((), ())):
    """Only the linked source, two visible questions, frozen competitors and patch enter."""
    if candidate.query_cluster_id != fingerprint(context.questions):
        raise ValueError("query cluster mismatch")
    text = replay(context.source, candidate)
    if replay(text, candidate, True) != context.source:
        raise ValueError("non-reversible candidate")
    return score_pair(context, text, candidate.cost, competitors=competitors)
