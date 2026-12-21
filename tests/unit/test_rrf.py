from uuid import uuid4

import pytest

from geo.application.hybrid_retrieval import rrf


def test_rrf_matches_manual_computation():
    a, b, c = uuid4(), uuid4(), uuid4()
    assert rrf([[a, b], [b, c]], 60) == pytest.approx(
        {
            a: 1 / 61,
            b: 1 / 61 + 1 / 62,
            c: 1 / 62,
        }
    )
