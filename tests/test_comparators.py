"""Budget and lead-time signs must survive both token and phrase processing."""

from decimal import Decimal

import pytest

from support.dialogue import EMPTY
from support.language import boundary, parse
from support.ranges import bounds


@pytest.mark.parametrize(
    ("form", "below", "equal", "above"),
    [
        ("{n} ke neeche", True, False, False),
        ("{n} se kam", True, False, False),
        ("{n} ke under", True, False, False),
        ("{n} से कम", True, False, False),
        ("₹{n} के नीचे", True, False, False),
        ("{n} se kam ya barabar", True, True, False),
        ("{n} se zyada nahi", True, True, False),
        ("{n} से ज्यादा नहीं", True, True, False),
        ("{n} se kam nahi", False, True, True),
        ("{n} se zyada ya barabar", False, True, True),
        ("{n} se zyada", False, False, True),
        ("{n} ke upar", False, False, True),
        ("INR {n} se zyada", False, False, True),
        ("{n} rupees se kam", True, False, False),
        ("INR {n} per sheet se kam", True, False, False),
    ],
)
def test_same_price_limit_in_both_catalogue_paths(form, below, equal, above):
    for token in ("50", "50.75", "12,345", "2,34,567.90", "७५०"):
        amount = Decimal(token.replace(",", ""))
        req = parse("Price " + form.format(n=token), EMPTY)
        (criterion,) = bounds(req.q, bare=True)
        simple = boundary(req.q)
        assert simple == criterion.limit
        assert simple.amount == amount
        assert tuple(simple.accepts(amount + Decimal(d)) for d in ("-0.01", "0", "0.01")) == (
            below,
            equal,
            above,
        )


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("departure se do ghante pehle cancel", "2 hour before departure"),
        ("class se १२ घंटे पहले cancel", "12 hour before class"),
        ("cancel 18 hours pehle show se", "18 hour before show"),
        ("visit se 9 din se zyada pehle cancel", "more than 9 day before visit"),
        ("departure se 2 hours baad cancel", "2 hour after departure"),
        ("10 min pehle cancel", "10 min before"),
        ("cancel booking 12 hours se kam nahi pehle", "at least 12 hour before"),
    ],
)
def test_lead_time_refers_to_the_same_event(q, expected):
    assert expected in parse(q, EMPTY).q
