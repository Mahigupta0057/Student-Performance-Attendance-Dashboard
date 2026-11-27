"""Pytest configuration and custom PASS/FAIL summary table printer."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Ensure python/ directory is importable in tests
PYTHON_DIR = Path(__file__).resolve().parent.parent / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

_RESULTS: list[tuple[str, str]] = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call":
        status = "PASS" if rep.passed else ("SKIP" if rep.skipped else "FAIL")
        _RESULTS.append((item.name, status))


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if not _RESULTS:
        return
    terminalreporter.write_sep("=", "TEST PASS / FAIL SUMMARY TABLE")
    terminalreporter.write_line(f"{'Test Case':<62} | {'Status':<6}")
    terminalreporter.write_line("-" * 71)
    for name, status in _RESULTS:
        terminalreporter.write_line(f"{name:<62} | {status:<6}")
    passed = sum(1 for _, s in _RESULTS if s == "PASS")
    failed = sum(1 for _, s in _RESULTS if s == "FAIL")
    terminalreporter.write_line("-" * 71)
    terminalreporter.write_line(f"TOTAL: {len(_RESULTS)} | PASSED: {passed} | FAILED: {failed}")
