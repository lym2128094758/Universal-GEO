"""No offline proxy is interpreted as an independent anti-manipulation pass."""


def outcome() -> dict:
    return {"status": "NOT_RUN", "suspicion_score": None, "required_for_release": True}
