"""Expose the unavailable reranking outcome without a fabricated delta."""


def outcome() -> dict:
    return {"status": "NOT_RUN", "delta": None, "required_for_release": True}
