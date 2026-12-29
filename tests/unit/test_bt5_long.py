import numpy as np
from tokenizers import Tokenizer, models, pre_tokenizers

from scripts.bt4_slices import Units
from scripts.bt5_long import HAN, METHODS, cases, evaluate, ordering
from scripts.fix001_mechanism import Cosine


def test_all_controlled_lengths_positions_and_dependencies():
    rows = list(cases())
    assert len(rows) == 36
    for length, position, _, query, lines, proof in rows:
        text = "\n".join(lines)
        assert len(HAN.findall(text)) >= length
        a, z = [text.index(p) for p in proof]
        assert a < z and not any(p in query for p in proof)
        assert (
            a / len(text) < 0.3
            if position == "front"
            else 0.3 < a / len(text) < 0.65
            if position == "middle"
            else a / len(text) > 0.65
        )


def test_retrieval_never_uses_gold_and_does_not_score_partial_as_complete():
    tok = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    _, _, _, q, lines, proof = next(cases())
    blocks = {f"T{i}": s for i, s in enumerate(lines)}
    index = Cosine({s: np.array([1.0, 0.0]) for s in [q, *lines]})
    order = ordering(q, blocks, index)
    assert set(order) == set(METHODS)
    assert all(len(v) == len(set(v)) for v in order.values())
    result = list(evaluate(Units(tok), lines, order, (proof[0], "unavailable")))
    assert len(result) == 24
    assert all(r["used"] <= r["budget"] and not r["complete"] for r in result)
