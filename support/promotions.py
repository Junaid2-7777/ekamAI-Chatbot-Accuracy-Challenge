"""Posted promotions and individually recorded prices on a referenced receipt."""

import re

from support import faq, ledger, policy
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.structure import label, parts

_CODES = ("promo_code", "promotion_code", "coupon_code", "voucher_code", "code")
_PCT = ("discount_percentage", "discount_percent", "discount_pct", "percent_off", "percentage_off")
_MIN = (
    "min_spend",
    "minimum_spend",
    "minimum_order",
    "minimum_purchase",
    "min_order_value",
    "minimum_order_value",
)


def _typed(s):
    return (
        s.kind == "adjustment"
        and bool(
            parts(label(s.relation.name))
            & {"promo", "promotion", "voucher", "coupon", "discount", "offer"}
        )
        and bool(set(_CODES) & s.fields.keys())
    )


def _code(r):
    return text(r.pick(*_CODES), 50)


def _terms(data, row):
    pieces = []
    if row.has(*_PCT):
        n = number(row.pick(*_PCT))
        require(0 <= n <= 100)
        pieces.append(f"{qty(n)}% off")
    if row.has("discount_amount", "flat_discount"):
        amount = number(row.pick("discount_amount", "flat_discount"))
        require(amount >= 0)
        pieces.append(f"{money(amount, data.currency(row))} off")
    require(len(pieces) == 1)
    if row.has(*_MIN):
        minimum = number(row.pick(*_MIN))
        require(minimum >= 0)
        pieces.append("minimum spend " + money(minimum, data.currency(row)))
    return f"{_code(row)} lists " + ", ".join(pieces)


def _clearance(data):
    # A general exclusion cannot be replaced by an active flag on a coupon.
    rules = [
        r
        for r in data.rows("rule")
        if r.get("body")
        and faq.allowed(r)
        and policy.current_rule(data, r)
        and re.search(
            r"\b(?:promo\w*(?: codes?)?|vouchers?|coupons?|discount codes?)\b.*\b(?:clearance|sale items)\b",
            str(r.get("body")),
            re.I,
        )
    ]
    return policy.clause_text(one(rules))


async def public(conn, data, req):
    if not any(_typed(s) for s in data.shapes.values()) or not req.has(
        "clearance|sale items|promo code|coupon|voucher"
    ):
        return None
    if req.has(
        "my order|my booking|used|charged|pay|amount|total|apply now|apply to my|refund|last time|what did i|history|customer|who|applied to my"
    ):
        return None
    if not req.codes:
        return None
    if not req.has(
        "can i use|can we use|allowed|eligible|what is|how much|what discount|does it|will.*work"
    ):
        return None
    await data.public(conn)
    code = one(req.codes)
    row = one(r for r in data.rows("adjustment") if _typed(r.shape) and _code(r) == code)
    require(
        not req.has(
            "expired|when|stack|together|combine|first|today|now|online|offline|another|monthly|daily|only|under|above|member|in store"
        )
    )
    if not row.active():
        return reply(f"{code} is marked inactive"), Frame("policy", "promo")
    if req.has("clearance|sale items"):
        return reply(_clearance(data)), Frame("policy", "promo")
    require(req.has("discount|minimum|how much|what is") and not req.has("can i use|can we use"))
    return reply(_terms(data, row)), Frame("policy", "promo")


def requested(req):
    return req.has("promos?|promo codes?|promotions?|discount codes?|coupons?|vouchers?") and req.has(
        "applied|used?|which|what|discount|code|had|did|on it"
    )


async def purchase(conn, p):
    req = p.req
    if requested(req) and any(_typed(s) for s in p.data.shapes.values()):
        require(
            not req.has(
                r"how much.*(?:save|deduct|pay)|discount amount|per item|difference|other|why|combine|today|can i|still|expiry|expire\w*|next|valid|eligible|refund|apply it|amount paid"
            )
        )
        row = one(r for r in p.data.related(p.header, "adjustment") if _typed(r.shape))
        require(all(code in {p.frame.get("ref"), _code(row)} for code in req.codes))
        return reply(p.title + " records promotion " + _code(row) + ". " + _terms(p.data, row))
    if not (req.operation == "total" or req.has("total|add up to|sum of")):
        return None
    if p.header.field("total") or ledger.amount_field(p.header.shape, "total"):
        return None
    if req.has(
        "paid|payment|discount|charge|tax|shipping|delivery|fee|status|amount due|payable|items|number|pieces|before|excluding|saving|if i|per item|deposit|including|refund|billed|when|credits"
    ):
        return None
    children = [
        p.data.shapes[e.child]
        for e in p.data.edges
        if e.parent == p.header.oid and p.data.shapes[e.child].kind == "line"
    ]
    if not children or not all("final_price" in s.fields for s in children):
        return None
    await p.data.children(conn, [p.header], "line")
    values = []
    for row in p.lines():
        n = number(row.pick("final_price"))
        require(n >= 0)
        values.append(ledger.Amount(n, p.data.currency(row, p.header)))
    require(values)
    # No evidence of payment or of a unit basis. Report exactly the values summed.
    literal = " + ".join(sorted(str(v) for v in values))
    return reply(f"{p.title}. The recorded final prices sum to {ledger.sum_of(values)} ({literal})")
