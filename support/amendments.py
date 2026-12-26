"""Public change deadlines, quoted sums and separate recorded changes."""

import re

from support import faq, ledger, policy
from support.dialogue import Frame
from support.evidence import date_label, day, money, number, one, qty, reply, require
from support.language import as_number

_FROM = ("old_date", "previous_date", "original_date", "from_date", "old_start", "original_start")
_TO = ("new_date", "revised_date", "rescheduled_date", "to_date", "new_start", "revised_start")
_FEE = (
    "reschedule_fee",
    "fee_charged",
    "amendment_fee",
    "change_fee",
    "modification_fee",
    "rescheduling_fee",
)
_CHANGE = r"reschedul\w*|date change|change (?:the |my )?date|change fee|modification fee|postpon\w*"


def question(req):
    return req.has(_CHANGE) and not req.has("cancel|refund|return|exchange")


async def recorded(conn, purchase):
    req, data, header = purchase.req, purchase.data, purchase.header
    if not question(req):
        return None
    events = [
        e
        for e in data.edges
        if e.parent == header.oid
        and data.shapes[e.child].kind == "event"
        and data.shapes[e.child].fields.keys() & set(_FROM)
        and data.shapes[e.child].fields.keys() & set(_TO)
    ]
    if not events:
        return None
    require(
        not req.has(
            "can i|how to|allow|would|if i|please|later|approve|did i pay|pay now|waive|can you|will|policy|rules?|request|date today|tomorrow|next|eligible|planned|paid|when did|new booking|status|payment"
        )
    )
    require(
        req.has("was|were|has|have|had|history|log|recorded|fee|cost|charge|rescheduled|rescheduling")
    )
    edge = one(events)
    await data.children(conn, [header], "event")
    rows = [r for r in data.related(header, "event", parents=False) if r.oid == edge.child]
    if not rows:
        require(edge.declared and edge.validated and not data.shapes[edge.child].relation.rls)
        return reply(f"No rescheduling is recorded for {purchase.title}")
    require(len(rows) == 1 or not req.has("latest|last|first|when|new date|what date"))
    lines = []
    amounts = []
    for row in rows:
        a, b = row.pick(*_FROM), row.pick(*_TO)
        require(day(a) != day(b))
        if row.get("state"):
            require(
                str(row.get("state")).casefold()
                in {
                    "confirmed",
                    "complete",
                    "completed",
                    "done",
                    "success",
                    "approved",
                    "processed",
                    "settled",
                }
            )
        line = f"Rescheduled from {date_label(a)} to {date_label(b)}"
        if row.has(*_FEE):
            key = one(k for k in _FEE if row.has(k))
            fee = ledger.Amount(number(row.pick(key)), ledger.currency_of(data, row, key))
            amounts.append(fee)
            line += f" with a fee of {fee}"
        else:
            require(not req.has("fee|cost|charge|total"))
        lines.append(line)
    if req.has("total") or (len(rows) > 1 and amounts):
        require(len(amounts) == len(rows) and req.has("fee|cost|charge"))
        lines.append("Total change fees " + str(ledger.sum_of(amounts)))
    return reply(f"{purchase.title}. " + ". ".join(lines))


def deadline(data, req):
    """Do not transfer deadlines between cancellations, changes and refunds."""
    if not req.has(
        "can i|could i|how late|deadline|allowed|how far|how long|policy|rules?|possible"
    ) or req.has("fee|price|how much|charge|paid|free|discount|why"):
        return None
    found = [
        r
        for r in data.rows("rule")
        if r.get("body")
        and faq.allowed(r)
        and policy.current_rule(data, r)
        and re.search(
            r"\b(?:reschedul\w*|postpon\w*|date changes?)\b",
            str(r.get("heading")) + " " + str(r.get("body")),
            re.I,
        )
    ]
    if not found:
        return None
    # Plans can have different rules for the same change. Retain the scope
    # on the answer and don't silently promote one plan to a global policy.
    if len(found) > 1:
        require(req.has("rules?|policy|generally|in general") and not req.codes)
        scopes = [
            r.pick("applies_to", "applicability", "applies_to_type", "applies_to_class") for r in found
        ]
        require(all(scopes) and len(set(scopes)) == len(scopes))
        return reply(" ".join(sorted(faq.Clause(r, set(), set(), 0).render(req) for r in found))), Frame(
            "policy", "reschedule"
        )
    rule = faq.Clause(one(found), set(), set(), 0).render(req)
    window = re.fullmatch(
        r"(?:date changes?|changes?|rescheduling|tickets?|bookings?) (?:are |is |can be )?(?:allowed|permitted|accepted|rescheduled) (?:only )?(?:up to|until|at least) (\d+) (hours?|days?) (?:before|prior to) (?:the )?(?:event|departure|show|class|session|trip)(?: start| time)?\.?",
        rule,
        re.I,
    )
    duration = re.search(r"\b(within|less than|exactly)? ?(\d+) (hour|day)s?\b", req.q)
    if (
        window
        and duration
        and not req.has(
            "after|later|ago|more than|under|over|unless|except|only if|between|at least|or|and"
        )
    ):
        hours = number(window[1]) * (24 if window[2].casefold().startswith("day") else 1)
        lead = number(duration[2]) * (24 if duration[3] == "day" else 1)
        if lead < hours:
            rule = f"No, that falls inside the {qty(hours)}-hour cutoff. " + rule
    return reply(rule), Frame("policy", "reschedule")


def quoted_fee(data, req):
    """A user can ask for arithmetic on explicitly supplied amounts. Never imply receipt."""
    if not (
        req.has("i paid|we paid")
        and req.has("total|in all|altogether|sum")
        and req.has("also|additional|plus|extra")
    ):
        return None
    require(
        not req.has(
            "refund|minus|tax|gst|variance|discount|order|id|booking|reference|why|included|includes|outstanding|pending|less|more|each|per|change my|can i|when|who|payment|balance"
        )
    )
    require(not re.search(r"[%−\-]", req.raw))
    first = one(re.findall(r"\b(?:i|we) paid (?:(?:inr|rs|usd|eur|gbp) )?(\d[\d,.]*)\b", req.q))
    second = one(
        re.findall(
            r"\b(\d[\d,.]*) (?:(?:inr|rs|usd|eur|gbp) )?(?:reschedul\w*|change|amendment|modification) (?:fee|charge)\b",
            req.q,
        )
    )
    clean = re.sub(r"\bon \d{1,2} (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\b", "", req.q)
    require(re.findall(r"\b\d[\d,.]*\b", clean) == [first, second])
    a, b = as_number(first), as_number(second)
    require(a is not None and a >= 0 and b is not None and b >= 0)
    units = set()
    for unit, symbol, terms in [
        ("INR", "₹", "inr|rupees?|rs"),
        ("USD", "$", "dollars?|usd"),
        ("EUR", "€", "euros?|eur"),
        ("GBP", "£", "gbp|pounds?"),
    ]:
        if symbol in req.raw or req.has(terms):
            units.add(unit)
    currency = one(units) if units else data.currency()
    return reply(
        f"Using only the amounts you gave, {money(a, currency)} + {money(b, currency)} = {money(a + b, currency)} in total"
    ), Frame("calculation", "total")
