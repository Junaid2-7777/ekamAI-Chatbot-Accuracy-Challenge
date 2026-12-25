"""Score two disjoint session schedules, then mutate the underlying evidence in place."""

import httpx
import pytest

from evaluation import development
from evaluation.http import chat, connect
from evaluation.scoring import schedule, summary

pytestmark = pytest.mark.postgres


@pytest.mark.parametrize("business", development.SCHEMAS)
def test_development_and_changed_facts(live, pg, business):
    db = development.load(pg, business)
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as c:
        h = connect(c, db)
        cases = development.turns(business)
        runs = [schedule(c, h, cases, prefix=f"{i}:", seed=i, workers=5) for i in (13, 51)]
        assert [r.body for r in runs[0]] == [r.body for r in runs[1]]
        assert not any(r.fault for r in runs[0])
        assert summary(runs[0])["misses"] == []

        def ask(message):
            return chat(c, h, "dynamic", message)

        def change(query):
            with db.owner() as conn:
                conn.execute(query)

        if business == "learning":
            q = "How many seats remain available in Clay Basics?"
            change("UPDATE calendar_settings SET as_of='2027-01-08T10:30:00Z'")
            assert "6 seats" in ask(q)["answer"]
            change("UPDATE enrolments SET status='pending-review' WHERE enrolment_id=2")
            assert ask(q)["handoff"]
            change("UPDATE enrolments SET status='confirmed', seats=7 WHERE enrolment_id=2")
            assert ask(q)["handoff"]
        if business == "rental":
            q = "Total due now including deposit for two River Mixers for 3 days?"
            change("UPDATE equipment SET deposit_per_contract=225 WHERE asset_code='M01'")
            assert "₹975" in ask(q)["answer"]
            change("UPDATE equipment SET deposit_per_contract=NULL WHERE asset_code='M01'")
            assert ask(q)["handoff"]
        if business == "library":
            q = "English Wind Atlas copies available at Pond?"
            change("UPDATE copies SET status='on loan' WHERE copy_no='K2'")
            assert "0 copies" in ask(q)["answer"]
            change("UPDATE copies SET status=NULL WHERE copy_no='K2'")
            assert ask(q)["handoff"]
        if business == "parcel":
            q = "Was my shipment TR-6 delivered on time?"
            change("UPDATE consignments SET received_at='2027-01-03' WHERE tracking_number='TR-6'")
            assert "on time" in ask(q)["answer"]
            change("UPDATE consignments SET status='pending' WHERE tracking_number='TR-6'")
            assert ask(q)["handoff"]
