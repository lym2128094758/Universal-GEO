from geo.build_planning.retention_policy import Comparison, retain


def test_high_proxy_cannot_rescue_safety_or_measurement_regression():
    original = Comparison("base", "version", "PASS", True, True, (0.4, 0.8), 0)
    unsafe = Comparison("unsafe", "version", "BLOCKED", True, False, (1.0, 1.0), 1)
    trade = Comparison("trade", "version", "PASS", True, False, (0.7, 0.7), 2)
    unresolved = Comparison(
        "pending", "version", "REVIEW_REQUIRED", True, False, (1.0, 1.0), 2
    )
    quality = Comparison("quality", "version", "PASS", True, False, (0.4, 0.8), 2, 0.1)
    good = Comparison("good", "version", "PASS", True, False, (0.5, 0.8), 2)
    cheap = Comparison("cheap", "version", "PASS", True, False, (0.5, 0.8), 1)
    held = retain(original, [unsafe, trade, unresolved, quality, good, cheap])
    assert held["recommended"] == "cheap"
    assert held["review_only"] == ["pending", "quality"]
    assert held["dispositions"]["trade"] == "OBSERVED_REGRESSION"
    assert held["dispositions"]["unsafe"] == "SAFETY_OR_AUTHORIZATION"
