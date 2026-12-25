"""No organizer questions, expected text, names or facts are embedded in this test."""

import re

import httpx
import pytest

from evaluation.http import connect
from evaluation.scoring import make, schedule, summary

pytestmark = [pytest.mark.postgres, pytest.mark.practice]


def test_official_sessions(live, practice):
    db, examples = practice
    turns = []
    for example in examples:
        # A lower bound only. Verify the flag and all substantial amounts in the issued key.
        # A semantic review also needs names, scope, conditions, dates, exceptions and completeness.
        key = re.sub(r"(?<=\d),(?=\d)", "", example["expected_answer"])
        facts = [rf"\b{v}\b" for v in re.findall(r"\b\d{3,}\b", key)]
        turns.append(
            make(
                str(example["no"]),
                example["session_id"],
                example["message"],
                *facts,
                handoff=example["handoff"],
            )
        )
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as client:
        handle = connect(client, db)
        runs = [
            schedule(client, handle, turns, seed=seed, prefix=f"{seed}.", workers=workers)
            for seed, workers in ((370, 1), (502, 6))
        ]
        assert all(summary(r)["errors"] == 0 for r in runs)
        assert not summary(runs[0])["misses"]
        assert [r.body for r in runs[0]] == [r.body for r in runs[1]]
