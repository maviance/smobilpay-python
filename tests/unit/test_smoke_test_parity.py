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
    runner_src = (Path(__file__).parents[2] / "smoke_test" / "runner.py").read_text()
    labels = re.findall(r"self\._run\(\s*\"([^\"]+)\"", runner_src)
    assert labels == EXPECTED_SCENARIOS


@pytest.mark.unit
def test_java_smoke_test_scenarios_match_expected_order():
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
        pytest.skip(f"Java source not present at {java_src_path}; cross-language parity check skipped")
    java_src = java_src_path.read_text()
    labels = re.findall(r"run\(\s*\"([^\"]+)\"", java_src)
    assert labels == EXPECTED_SCENARIOS
