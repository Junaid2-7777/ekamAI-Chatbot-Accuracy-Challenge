"""Itemized services, paid advances and refund amounts on existing receipts."""

import re

from support import ledger, policy
from support.evidence import Missing, number, one, qty, reply, require, text
from support.language import Request
from support.reader import Data

_COSTS = {
    "planned": ("planned_cost", "estimated_cost", "quoted_cost", "estimated_price", "planned_amount"),
    "actual": ("actual_cost", "actual_price", "actual_charge", "actual_amount", "final_cost"),
}
_AMOUNT = (
    "refund_amount",
    "refunded_amount",
    "amount_refunded",
    "refund_amount_inr",
    "refund_amount_paise",
)
_FLAG = ("is_refundable", "refundable", "can_be_refunded")
_ADVANCE = ("is_advance", "is_advance_payment", "is_deposit", "is_prepayment")
_POSTED = ("refund_processed_at", "refunded_at", "refunded_on", "refund_date", "refund_processed_on")


def work(data: Data, req: Request):
    return (
        req.has("actual|planned|quoted|estimated|services?|work done|repairs?")
        and req.has("costs?|price|amount|charge|total|which|what|performed|done|hui|kitna|list")
        and not req.has(
            "policy|rules?|warranty|how long|when|duration|time|start|finish|refund|delay|status|coverage|cancel|hours?|difference"
        )
        and any(
            s.kind == "line" and s.fields.keys() & set(_COSTS["actual"]) for s in data.shapes.values()
        )
    )


def _work(purchase, lines, events):
    data, req = purchase.data, purchase.req
    require(lines and len({r.oid for r in lines}) == 1)
    if req.has("done|hui|performed|completed|finished"):
        require(
            str(purchase.header.get("state")).casefold()
            in {"completed", "complete", "finished", "done", "fulfilled"}
        )
    require(
        not req.has(
            "cheapest|costliest|excluding|only|discounted|minus|after|particular|last|unpaid|pending|tax|gst|including"
        )
    )
    planned = req.has("planned|estimated|quoted|estimate")
    bases = ["planned"] if planned else []
    if not planned or req.has("actual|final"):
        bases.append("actual")
    facts = []
    paid = None
    need_paid = req.has("paid|pay|payment|settled|bhara")
    for basis in bases:
        details = []
        amounts = []
        multi = False
        for line in lines:
            n = number(line.get("quantity") if line.field("quantity") else 1)
            require(n >= 1 and int(n) == n)
            name = line.pick("service_name", "item_name", "product_name")
            title = text(name) if name else purchase.line_offer(line).describe()
            field = one(k for k in _COSTS[basis] if k in line.fields)
            value = number(line.fields[field])
            require(value >= 0)
            amount = ledger.Amount(value, ledger.currency_of(data, line, field))
            details.append(f"{title} (quantity {qty(n)}, {basis} cost {amount})")
            amounts.append(ledger.Amount(n * value, amount.currency))
            multi |= n > 1
        facts.append(", ".join(sorted(details)))
        total = ledger.sum_of(amounts)
        if multi:
            # A generic 'actual_cost' might already include quantity.
            # Only report the multiplication when it reconciles independently.
            if basis == "actual" and (need_paid or req.has("total|sum|altogether")):
                paid, _ = ledger.paid(data, purchase.header, events, req, "paid")
                if total == paid:
                    for amount, line in zip(amounts, lines, strict=True):
                        n = number(line.get("quantity"))
                        if n > 1:
                            facts.append(
                                f"{qty(n)} × {ledger.Amount(amount.value / n, amount.currency)} = {amount}"
                            )
                    facts.append(
                        f"Multiplying by quantity gives {total}, matching the recorded payment total"
                    )
                elif not need_paid:
                    raise Missing()
            else:
                require(not req.has("total|sum|altogether"))
        else:
            facts.append(f"The {basis} service total is {total}")
    if need_paid:
        if paid is None:
            paid, _ = ledger.paid(data, purchase.header, events, req, "paid")
        facts.append(f"The amount paid is {paid}")
    return reply(". ".join([purchase.title, *facts]))


def _advance(purchase, rows):
    require(all(isinstance(r.pick(*_ADVANCE), bool) for r in rows))
    paid = [r for r in rows if r.pick(*_ADVANCE) and ledger.is_settled(r)]
    require(paid)
    amount = ledger.sum_of(ledger.paid_value(purchase.data, r) for r in paid)
    result = f"The advance paid on {purchase.title} was {amount}"
    if len(paid) == 1 and paid[0].get("paid_time"):
        result += " on " + ledger.render_date(purchase.data, paid[0].get("paid_time"))
    elif purchase.req.has("when|date|kab"):
        raise Missing()
    return reply(result)


def _refund(purchase, rows):
    req, data = purchase.req, purchase.data
    if req.has("refundable|possible|eligib\\w*|can i get|qualify|available|refund allowed"):
        if not any(r.has(*_FLAG) for r in rows):
            return None
        require(all(ledger.is_settled(r) for r in rows))
        eligible = one({r.pick(*_FLAG) for r in rows})
        require(isinstance(eligible, bool))
        return reply(
            f"The payment for {purchase.title} is marked "
            + ("refundable" if eligible else "non-refundable")
        )
    if not any(r.has(*_AMOUNT) for r in rows) or not req.has(
        r"amount|kitna|how much|kab|when|hua|mila|aaya|mili|refunded|recorded|received|was there|any refund|did i|did my|did you|refund date"
    ):
        return None
    require(
        not req.has(
            "how long|how soon|can|will|would|could|if|should|must|request|want|denied|rejected|approved|eligible|full|due|credited|transaction id|not received|timing|how many|late|nahi|pending|missing|not yet|expect"
        )
    )
    facts = [purchase.title]
    amounts = []
    for r in rows:
        require(r.has(*_AMOUNT))
        require(
            not r.has(
                "refund_status", "refund_state", "request_status", "requested_amount", "approved_amount"
            )
        )
        if r.pick(*_AMOUNT) is None:
            require(r.pick(*_POSTED) is None)
            require(ledger.is_settled(r))
        else:
            require(ledger.payment_state(r) not in {"failed", "rejected", "declined", "void", "unpaid"})
            value = ledger.amount(data, r, "refund")
            require(value)
            amounts.append(value)
            if r.pick(*_POSTED):
                require(value.value > 0)
                facts.append(
                    f"Refund of {value} recorded on {ledger.render_date(data, r.pick(*_POSTED))}"
                )
    if not amounts:
        facts.append("There is no refund amount recorded on the payment history")
    elif not any(r.pick(*_POSTED) for r in rows) or len(amounts) > 1:
        facts.append(f"The recorded refund amount is {ledger.sum_of(amounts)}")
    if (
        amounts
        and req.has("kab|when|date|time")
        and not all(r.pick(*_POSTED) for r in rows if r.pick(*_AMOUNT) is not None)
    ):
        facts.append(
            "No refund date is shown for every amount" if len(amounts) > 1 else "No refund date is shown"
        )
        for rule in policy.rules(data, "refund", context=(purchase.header, *rows), required=False):
            if re.search(r"\b(business|working|days?|hours?)\b", rule, re.I):
                facts.append("General policy — " + rule.rstrip("."))
    return reply(". ".join(facts))


async def details(conn, purchase):
    data, req, header = purchase.data, purchase.req, purchase.header
    if header.kind != "order":
        return None
    if work(data, req):
        await data.children(conn, [header], "event", "line")
        if any(r.has(*_COSTS["actual"]) for r in purchase.lines()):
            return _work(purchase, purchase.lines(), data.related(header, "event", parents=False))
    advance = req.has("advance|prepayment") and req.has("pay|paid|amount|how much|kitna|when|date")
    refund = req.has(r"refund\w*|money back")
    if not (refund or advance) or req.has("payment instrument|method|policy|rule|penalty|fee|deducted"):
        return None
    keys = set((*_AMOUNT, *_FLAG, *_ADVANCE))
    if not any(s.kind == "event" and keys & s.fields.keys() for s in data.shapes.values()):
        return None
    await data.children(conn, [header], "event")
    events = data.related(header, "event", parents=False)
    if any(ledger.names(r) & {"refund", "reversal", "return"} for r in events):
        return None
    rows = ledger.payments(events)
    if not rows:
        return None
    if refund:
        return _refund(purchase, rows)
    if advance and any(r.has(*_ADVANCE) for r in rows):
        return _advance(purchase, rows)
    return None
