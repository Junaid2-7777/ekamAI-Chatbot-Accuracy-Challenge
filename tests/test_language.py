import httpx
import pytest

from evaluation import language
from evaluation.http import chat, connect
from evaluation.scoring import schedule, summary

pytestmark = pytest.mark.postgres


@pytest.mark.parametrize("business", language.SCHEMAS)
def test_paired_meanings(live, pg, business):
    db = language.load(pg, business)
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as c:
        h = connect(c, db)
        cases = language.turns(business)
        runs = [schedule(c, h, cases, prefix=f"{i}:", seed=i, workers=4) for i in (5, 71)]
        assert all(runs[0][i].body == r.body for i, r in enumerate(runs[1]))
        assert all(not x.fault for x in runs[0])
        assert summary(runs[0])["misses"] == []
        results = {r.turn.key: r.body for r in runs[0]}
        if business == "B":
            assert all(t in results["B04a"]["answer"] for t in ("06:30", "18:30", "2 seats", "1 seat"))
            assert results["B05b"]["handoff"]
            assert "for 15" not in results["B05a-context"]["answer"]
            with db.owner() as conn:
                conn.execute("UPDATE timetable SET seats_left=2 WHERE trip=2")
            assert chat(c, h, "5:B08b", "teen seats")["handoff"]
        if business == "M":
            assert "₹299" in results["M04b"]["answer"]
            with db.owner() as conn:
                conn.execute("UPDATE rate_plans SET price_inr=629 WHERE code='P15'")
            assert "₹629" in chat(c, h, "5:M02b", "price?")["answer"]
        if business == "T":
            assert results["T05a"]["handoff"]
            with db.owner() as conn:
                conn.execute("UPDATE public_rules SET body=replace(body,'at least','more than')")
            assert "No" in chat(c, h, "5:T01a", "Am I eligible for a full refund?")["answer"]
            with db.owner() as conn:
                conn.execute(
                    "UPDATE tickets SET curtain_at=curtain_at + interval '1 min' WHERE ticket_no='T7'"
                )
            assert "Yes" in chat(c, h, "5:T01a", "Am I eligible for a full refund?")["answer"]
            with db.owner() as conn:
                conn.execute("DELETE FROM venue_clock")
            assert chat(c, h, "5:T01a", "Am I eligible for a full refund?")["handoff"]
