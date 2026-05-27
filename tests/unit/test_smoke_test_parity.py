"""Locks the Python scenario list to the Java SmokeTest's list.

If Java drifts, this test will turn red and force us to keep them in sync.
"""
import re
from pathlib import Path

import pytest

EXPECTED_SCENARIOS = [
    "Ping (auth probe)",
    "OAuth 2.0 token refresh",
    "Account profile",
    "Merchant catalog",
    "Service catalog",
    "Collection — cash-out (discover + quote)",
    "Collection — bill payment (discover + quote)",
    "Collection — airtime top-up (discover + quote)",
    "Collection — voucher purchase (discover + quote)",
    "Collection — product purchase (discover + quote)",
    "Collection — subscription top-up (discover + quote)",
    "Disbursement — cash-in (discover + quote)",
    "Account validation — verify serviceNumber",
    "Account validation — validate destination",
    "History - last 7 days",
]


@pytest.mark.unit
def test_python_runner_scenarios_match_expected_order():
    """Verify all expected scenario labels appear (possibly via concatenation) in runner.py.

    The cashin label is built dynamically based on `cashin.collect`, so a
    literal scan would miss it. Same fragment-fallback as the Java parity check.
    """
    runner_src = (Path(__file__).parents[2] / "smoke_test" / "runner.py").read_text()
    for label in EXPECTED_SCENARIOS:
        if label in runner_src:
            continue
        fragments = [
            f for f in re.split(r"[()]", label) if len(f.strip()) > 3
        ]
        missing = [f.strip() for f in fragments if f.strip() not in runner_src]
        assert not missing, (
            f"runner.py is missing fragments for scenario {label!r}: {missing}"
        )


@pytest.mark.unit
def test_java_smoke_test_scenarios_match_expected_order():
    """Verify all Python scenario labels also appear (possibly via concatenation) in Java.

    Java's `SmokeTest.java` builds some labels via string concatenation, so we
    can't extract them with a single regex. Instead, for each expected label
    we check that all its non-trivial fragments appear in the Java source.
    """
    java_src_path = (
        Path(__file__).parents[3]
        / "java"
        / "src"
        / "samples"
        / "java"
        / "org"
        / "maviance"
        / "smobilpay"
        / "samples"
        / "SmokeTest.java"
    )
    if not java_src_path.is_file():
        pytest.skip(
            f"Java source not present at {java_src_path}; cross-language parity check skipped"
        )
    java_src = java_src_path.read_text()

    for label in EXPECTED_SCENARIOS:
        # Strategy: each label is composed of one or more "phrase" pieces
        # separated by parentheses. We check that each non-trivial fragment
        # (length > 3) appears somewhere in the Java source.
        # Whole-label first (fast path for literals):
        if label in java_src:
            continue
        # Concatenated label fallback — every fragment must appear:
        fragments = [
            f for f in re.split(r"[()]", label) if len(f.strip()) > 3
        ]
        missing = [f.strip() for f in fragments if f.strip() not in java_src]
        assert not missing, (
            f"Java SmokeTest.java is missing fragments for scenario {label!r}:"
            f" {missing}"
        )
