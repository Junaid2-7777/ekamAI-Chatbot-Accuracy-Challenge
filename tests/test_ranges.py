from decimal import Decimal

import pytest

from support.evidence import Missing
from support.language import tokens
from support.ranges import bounds, within


@pytest.mark.parametrize(
    ("prompt", "unit", "ranges", "accept", "reject"),
    [
        ("above 12 months", "months?", [("gt", 12)], 13, 12),
        ("no more than 20 minutes", "min", [("le", 20)], 20, 21),
        ("not above 20 minutes", "min", [("le", 20)], 20, 21),
        ("at or below 2,000 INR", "", [("le", 2000)], 2000, 2001),
        ("more than 60 but under 90 minutes", "min", [("gt", 60), ("lt", 90)], 85, 60),
        ("13 mahine se zyada nahi", "month", [("le", 13)], 13, 14),
        ("13 months se kam nahi", "months?", [("ge", 13)], 13, 12),
        ("10 min se zyada lekin 15 se kam", "min", [("gt", 10), ("lt", 15)], 13, 15),
        ("no less than 3000 rupees", "", [("ge", 3000)], 3200, 2900),
        ("INR 12,000 or more", "", [("ge", 12000)], 12000, 11000),
        ("under 1,50,000 rupees", "", [("lt", 150000)], 149999, 150000),
        ("45 min tak", "min", [("le", 45)], 45, 46),
        ("maximum of 5 people", "people", [("le", 5)], 5, 6),
    ],
)
def test_conjunction(prompt, unit, ranges, accept, reject):
    q = " ".join(tokens(prompt, language=True))
    found = bounds(q, unit, bare=True)
    assert [(s.limit.op, s.limit.amount) for s in found] == ranges
    assert within(Decimal(accept), found)
    assert not within(Decimal(reject), found)


def test_keep_units_separate():
    q = "at least 2 kg and below 1300 rs"
    assert [(x.limit.op, x.limit.amount) for x in bounds(q, "kg")] == [("ge", 2)]
    assert [(x.limit.op, x.limit.amount) for x in bounds(q)] == [("lt", 1300)]
    with pytest.raises(Missing):
        bounds("over 1 kg or below 10 kg", "kg")
    with pytest.raises(Missing):
        bounds("not under 300 rs")
    assert bounds("two months", "months?") == ()
    assert bounds("two months", "months?", equal=True)[0].limit.amount == 2
