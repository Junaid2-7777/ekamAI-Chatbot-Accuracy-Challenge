"""Public spend comparisons that don't require access to a customer record."""

import re

from support import terms
from support.dialogue import Frame
from support.evidence import money, number, one, reply, require
from support.language import as_number

_CURRENCIES = {
    "rs": "INR",
    "inr": "INR",
    "rupee": "INR",
    "rupees": "INR",
    "usd": "USD",
    "eur": "EUR",
    "gbp": "GBP",
    "aud": "AUD",
    "cad": "CAD",
    "sgd": "SGD",
    "nzd": "NZD",
    "zar": "ZAR",
    "jpy": "JPY",
    "aed": "AED",
    "pound": "GBP",
    "pounds": "GBP",
    "euro": "EUR",
    "euros": "EUR",
}
_LOWER = (
    "min_basket",
    "minimum_basket",
    "min_order_value",
    "min_cart_value",
    "min_order_amount",
    "minimum_order_value",
    "min_order_total",
    "min_purchase",
)
_UPPER = (
    "max_basket",
    "maximum_basket",
    "max_order_value",
    "max_cart_value",
    "max_order_amount",
    "maximum_order_value",
    "max_order_total",
    "max_purchase",
)
_FEES = (
    "ship_charge",
    "shipping_charge",
    "delivery_charge",
    "shipping_fee",
    "delivery_fee",
    "ship_fee",
    "delivery_cost",
    "shipping_cost",
)
_SCOPE = {
    "zone",
    "zone_id",
    "region",
    "city",
    "branch_id",
    "store_id",
    "site_id",
    "shop_id",
    "location_id",
    "membership_type",
    "member_tier",
    "shipping_method",
    "service_type",
    "method",
    "express",
    "is_express",
    "delivery_mode",
}
_GENERIC = set(
    """
    what's what if will i we get the my in is do for an a of order at on delivery cart basket value amount orders
    fee cost shipping charge charges fees cost price spend spent paying buy and about how much does it come to total over
    free same instead than this that kitna hai kya hoga ka ki ke pe fir aur kharcha lagta lagega me mein par
    inr rs rupee rupees usd eur gbp dollar dollars pounds euro
""".split()
)


def currency_check(req, unit):
    """A price in a different currency requires conversion facts we do not have."""
    expected = {_CURRENCIES[t] for t in req.parts if t in _CURRENCIES}
    for sym, cur in (("₹", "INR"), ("£", "GBP"), ("€", "EUR")):
        if sym in req.raw:
            expected.add(cur)
    if "$" in req.raw or req.has("dollars?"):
        require(unit in {"USD", "AUD", "CAD", "SGD", "NZD"})
    require(not expected or expected == {unit})


def _amount(req):
    values = [v for s in req.parts if (v := as_number(s)) is not None]
    require(not re.search(r"(?<!\w)-\s*\d", req.raw))
    return one(values)


def tier(data, req):
    continuing = req.prior.topic == "terms" and req.prior.operation == "shipping"
    if not (
        req.has("delivery|shipping") and req.has("cost|fees?|free|charges?|kitna|price|how much")
    ) and not (continuing and req.has("spend|and|about|instead|for|if|at|aur|pe|that|order")):
        return None
    rows = [
        r
        for r in data.rows("offer", "rule", "tariff")
        if r.has(*_LOWER) and r.has(*_UPPER) and r.has(*_FEES)
    ]
    if not rows or not req.has(r"\d+(?:[.,]\d+)*k?"):
        return None
    require(all(w in _GENERIC or as_number(w) is not None for w in req.parts))
    require(not req.has("over|less|under|more|than|from|above|below|spent|paid|already|history"))
    spend = _amount(req)
    candidates = []
    for r in rows:
        if not r.active():
            continue
        require(not r.fields.keys() & _SCOPE)
        low = number(r.pick(*_LOWER))
        high = r.pick(*_UPPER)
        require(low >= 0 and (high is None or low <= number(high)))
        if low <= spend and (high is None or spend <= number(high)):
            candidates.append(r)
    row = one(candidates)
    unit = data.currency(row)
    currency_check(req, unit)
    cost = number(row.pick(*_FEES))
    fee = f"costs {money(cost, unit)}" if cost else f"is free ({money(0, unit)})"
    return reply(f"On a basket of {money(spend, unit)}, shipping {fee}"), Frame("terms", "shipping")


def loyalty(data, req):
    if not terms.values(data, "loyalty"):
        return None
    threshold = number(one(terms.values(data, "loyalty")))
    unit = data.currency()
    currency_check(req, unit)
    if req.has("spend|spending|basket|purchase|cart") and re.search(r"\d", req.q):
        require(req.has(r"rs|inr|usd|gbp|eur|dollars?|rupees?") or any(t in req.raw for t in "$₹€£"))
        spent = _amount(req)
        relation = "above" if spent > threshold else "below" if spent < threshold else "equal to"
        return reply(
            f"{money(spent, unit)} is {relation} the listed loyalty threshold of {money(threshold, unit)}"
        )
    require(req.has("threshold|minimum|limit"))
    return reply(f"The loyalty threshold is {money(threshold, unit)}")
