"""Preserved real-sample scenarios; deselect until provenance is resolved.

These tests intentionally contain no path access or biometric processing. They
must be excluded with ``-m "not unresolved_provenance"`` and must not be
reported as passed, skipped, or xfailed.
"""

import pytest


@pytest.mark.unresolved_provenance
def test_blocked_real_sample_verify_empty_database_scenario():
    pytest.fail("BLOCKED: unresolved provenance and consent")


@pytest.mark.unresolved_provenance
def test_blocked_real_sample_verify_response_contract_scenario():
    pytest.fail("BLOCKED: unresolved provenance and consent")


@pytest.mark.unresolved_provenance
def test_blocked_real_sample_duplicate_enrollment_scenario():
    pytest.fail("BLOCKED: unresolved provenance and consent")
