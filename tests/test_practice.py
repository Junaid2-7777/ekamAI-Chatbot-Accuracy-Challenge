"""No organizer questions, expected text, names or facts are embedded in this test."""

import httpx
import pytest

from evaluation.replay import check, passed

pytestmark = [pytest.mark.postgres, pytest.mark.practice]


def test_official_sessions(live, practice):
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as client:
        report = check(client, *practice)
        assert passed(report), report


def test_aggregate_report_omits_transcripts(live, practice):
    db, examples = practice
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as client:
        report = check(client, db, examples[:1])
    assert set(report) == {"connect_ms", "runs", "identical_replies"}
    assert len(report["runs"]) == 2 and report["identical_replies"]
    assert all(
        set(r)
        == {
            "seed",
            "workers",
            "turns",
            "sessions",
            "wire_errors",
            "checks_missed",
            "p50_ms",
            "p95_ms",
            "max_ms",
        }
        for r in report["runs"]
    )
