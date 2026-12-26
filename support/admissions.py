"""Public dated seating and day-dependent ticket classes.

A class is a price, a dated seat is inventory, and a booking is a transaction.
Never multiply a rate by the number of seats to compute what a customer paid.
"""

import re
from dataclasses import dataclass

from support import ranges, timetable
from support.dialogue import Frame
from support.evidence import date_label, day, money, number, one, qty, reply, require, text
from support.language import Request, as_number, parse
from support.matching import Index
from support.reader import Data, Row
from support.relevance import unbound

_RATE = {
    "weekday": (
        "weekday_rate",
        "weekday_price",
        "weekday_fare",
        "price_weekday",
        "rate_weekday",
        "weekday_fee",
    ),
    "weekend": (
        "weekend_rate",
        "weekend_price",
        "weekend_fare",
        "price_weekend",
        "rate_weekend",
        "weekend_fee",
    ),
}
_SEAT = ("seat_code", "seat_number", "seat_no", "seat_id")
_DATE = ("event_date", "show_date", "performance_date", "session_date", "showing_date")
_TIER = (
    "class_name",
    "tier_name",
    "ticket_class",
    "seat_class",
    "seat_type",
    "ticket_type",
    "class_label",
)
_EXTRA = "s ticket pass held event venue title seat class tier weekday weekend along instead add more bought were would pay ticket total cost admission sell that available rate only including availability kitna ka".split()


def supported(data):
    return any(
        s.kind in {"offer", "tariff"}
        and s.fields.keys() & set(_TIER)
        and all(s.fields.keys() & set(k) for k in _RATE.values())
        for s in data.shapes.values()
    )


@dataclass(frozen=True, slots=True)
class Ticket:
    row: Row
    event: Row

    def value(self, period):
        value = number(self.row.pick(*_RATE[period]))
        require(value >= 0)
        return value

    @property
    def name(self):
        return text(
            self.event.get("name") or self.event.pick("event_title", "show_title", "performance_title")
        )

    @property
    def kind(self):
        return text(self.row.pick(*_TIER))

    @property
    def location(self):
        return self.event.pick("venue_city", "event_city", "city", "city_name")

    @property
    def label(self):
        return f"{self.name}, {self.kind}"


def _catalog(data):
    docs = []
    index = Index()
    for row in data.rows("offer", "tariff"):
        if not (row.has(*_TIER) and all(row.has(*k) for k in _RATE.values())):
            continue
        event = one(data.related(row, "offer"))
        if not (row.active() and event.active()):
            continue
        item = Ticket(row, event)
        i = len(docs)
        docs.append(item)
        index.add(i, "event", item.name)
        index.add(i, "event", event.get("code"), exact=True)
        index.add(i, "venue", item.location, exact=True)
        index.add(i, "genre", event.get("category"))
        index.add(i, "tier", item.kind)
        index.add(i, "tier", row.get("code"), exact=True)
    require(docs)
    return index, docs


def _period(req):
    periods = [k for k in _RATE if req.has(k + "s?")]
    return one(periods) if periods else None


def _qty(req, hits):
    before = {p - 1 for h in (hits.get("tier"),) if h and h.positions for p in [min(h.positions)]}
    before.update(
        i - 1
        for i, s in enumerate(req.parts)
        if s in {"ticket", "tickets", "pass", "passes", "seat", "seats"}
    )
    bound = {p for h in hits.values() for p in h.positions}
    vals = [
        v for i in before if i >= 0 and i not in bound and (v := as_number(req.parts[i])) is not None
    ]
    if not vals:
        return None
    count = one(vals)
    require(1 <= count <= 500 and int(count) == count)
    return count


def _match(index, data, docs, req, frame):
    hits, frame = index.search(req, frame)
    require(not list(unbound(data, req, hits, _EXTRA + list(timetable._MONTHS))))
    chosen = [item for i, item in enumerate(docs) if all(i in h.values for h in hits.values())]
    return chosen, hits, frame


def _quote(item, count, period, currency):
    value = item.value(period)
    total = count * value
    return (
        total,
        f"{qty(count)} × {item.label} at the {period} rate of {money(value, currency)} = {money(total, currency)}",
    )


def _comparison(data, index, docs, req, frame):
    """Re-parse each quoted line rather than multiplying one rate by the pooled count."""
    halves = re.fullmatch(r"(?:.*? )?(?:add|combine) (.+?) (?:to|with) (.+)", req.q)
    if not halves:
        return None
    context = Frame("admission", "quote").edit(match_event=frame.get("match_event"))
    lines = []
    events = set()
    currencies = set()
    for part in halves.groups():
        sub = parse(part, context)
        selected, hits, _ = _match(index, data, docs, sub, context)
        item = one(selected)
        count = _qty(sub, hits)
        period = _period(sub)
        require(period and count and "tier" in hits)
        events.add(item.event)
        unit = data.currency(item.row, item.event)
        currencies.add(unit)
        lines.append(_quote(item, count, period, unit))
    require(len(events) == 1)
    total = money(sum(v for v, _ in lines), one(currencies))
    return reply(". ".join([s for _, s in lines] + [f"Combined ticket price {total}"])), context


def _seats(data, req, chosen, frame, currency):
    rate, days = frame.get("rate"), frame.get("days")
    limits = ranges.unpack(frame.get("limits", ""))
    when = timetable.requested_date(req, frame, data)
    if when:
        frame = frame.edit(date=timetable.date_expression(req) or frame.get("date"))
    by_row = {t.row: t for t in chosen}
    by_id = set()
    available = []
    associated = False
    for seat in data.rows("stock"):
        if not seat.has(*_SEAT) or not seat.has(*_DATE):
            continue
        tier = one(data.related(seat, "offer") + data.related(seat, "tariff"))
        if tier not in by_row:
            continue
        item = by_row[tier]
        code = text(seat.pick(*_SEAT))
        date = day(seat.pick(*_DATE))
        associated = True
        actual = "weekend" if date.weekday() >= 5 else "weekday"
        if (days and days != actual) or (when and date != when):
            continue
        require((code, date, item.event) not in by_id)
        by_id.add((code, date, item.event))
        flag = seat.pick("is_available", "available", "is_bookable", "available_now", "bookable")
        require(type(flag) is bool)
        if not flag or not seat.active():
            continue
        period = rate or actual
        amount = item.value(period)
        if ranges.within(amount, limits):
            label = (
                f"{code} at {item.label} ({date_label(date)}), {period} rate {money(amount, currency)}"
            )
            available.append((amount, label))
    require(associated)
    if not available:
        return reply("No seats are listed as available for that selection"), frame
    if req.operation in {"minimum", "maximum"} or req.has("cheapest|costliest"):
        best = (max if req.operation == "maximum" or req.has("costliest") else min)(
            n for n, _ in available
        )
        available = [line for line in available if line[0] == best]
    if req.has("how many|count|number of"):
        return reply(f"{len(available)} available seats match"), frame
    return reply("Available seats — " + ". ".join(s for _, s in sorted(available))), frame


def resolve(data: Data, req: Request):
    if not supported(data) or (
        req.has(
            "access|rules?|policy|cancel|refund|reschedul\\w*|booking|reserved|purchased|paid|how did|actual|address|phone|hours?"
        )
    ):
        return None
    if not (
        req.prior.topic == "admission"
        or req.has("tickets?|seat|seats|class|events?|city|venue|weekday|weekend|tier")
    ):
        return None
    require(
        not req.has(
            "except|not|nahi|other than|without|same time|tax|including fees|fees|sold|payment|did i pay|discount|refund|after|before|last|next|morning|night|evening|vip access|monday|tuesday|wednesday|thursday|friday|saturday|sunday"
        )
    )
    index, docs = _catalog(data)
    frame = req.prior.switch("admission")
    if quote := _comparison(data, index, docs, req, frame):
        return quote
    fresh, _ = index.search(req, Frame())
    if "event" in fresh and not req.has("same|these|those|of them|there|instead"):
        frame = Frame("admission")
    chosen, hits, frame = _match(index, data, docs, req, frame)
    if not chosen:
        # A known class can be absent from one particular event.
        require(set(hits) == {"event", "tier"} and not req.has("and|or|either|except"))
        event = one({docs[i].event for i in hits["event"].values})
        alternatives = sorted({t.kind for t in docs if t.event is event})
        require(alternatives)
        return reply(
            f"No such ticket class is listed for {text(event.get('name'))}. Listed classes are "
            + ", ".join(alternatives)
        ), frame.edit(match_tier=None)
    period = _period(req)
    date = timetable.date_expression(req)
    amount_limits = ranges.bounds(req.q, bare=True)
    prior = frame.operation
    seats = req.has(
        "available|availability|in stock|how many seats?|seat codes?|any seat|seats? left"
    ) or (prior == "seats" and not req.has("city|venue city|how much for|class name does"))
    if req.has("where|which city|venue city|held in|what city") and not seats:
        item = one({t.event: t for t in chosen}.values())
        require(not amount_limits and not period)
        return reply(f"{item.name} is held in {text(item.location)}"), frame.switch("admission", "event")
    if (
        req.has("class|classes|tier|tiers")
        and req.has("offer|which|list|name|show")
        and not seats
        and not req.has("price|rate|cost|charge|how much")
    ):
        require(len({x.event for x in chosen}) == 1 and not amount_limits and not period)
        return reply(
            f"{chosen[0].name} offers " + ", ".join(sorted({t.kind for t in chosen}))
        ), frame.switch("admission", "event")
    currency = one({data.currency(t.row, t.event) for t in chosen})
    require(not req.has("inr|rs|rupees?") or currency == "INR")
    require(not req.has("usd|dollars?") or currency == "USD")
    if seats:
        require(
            not req.has("total|together|adjacent|next to|pairs?|couples?|side by side|or more seats?")
        )
        require(not _qty(req, hits))
        if amount_limits:
            frame = frame.edit(limits=ranges.pack(amount_limits))
        if period:
            # Asking for seats *on* a weekday constrains the schedule. Filtering
            # by the weekday *rate* alone compares price cards across dates.
            constrain = req.has("on (?:a |the )?(?:weekend|weekday)|(?:weekday|weekend) seat")
            frame = frame.edit(rate=period, days=period if constrain else None)
        return _seats(data, req, chosen, frame.switch("admission", "seats"), currency)
    require(
        not amount_limits
        and not req.has("available|how many|why|today|new date|remaining|why|when|did i")
    )
    require(
        req.has("price|rates?|total|how much|charge|cost|weekend|weekday|kitna|what about|instead|aur")
    )
    count = _qty(req, hits)
    require(not req.has("add|each.*and|and.*each|tickets? and|seats? and"))
    if date:
        when = timetable.requested_date(req, frame, data)
        inferred = "weekend" if when.weekday() >= 5 else "weekday"
        require(not period or period == inferred)
        period = inferred
    old = frame.get("rate")
    comparison = req.has("more|less|extra|difference|cheaper|costlier")
    if count:
        frame = frame.edit(quantity=qty(count))
    n = number(frame.get("quantity", 1))
    frame = frame.switch("admission", "quote").edit(rate=period or old)
    require(len(chosen) == 1 or (not count and not req.has("total|more|less")))
    lines = []
    for item in sorted(chosen, key=lambda t: t.label):
        for p in [period or old] if period or old else _RATE:
            total, line = _quote(item, n, p, currency)
            if not comparison and not count and n == 1:
                line = f"{item.label} costs {money(total, currency)} per {p} ticket"
            if comparison:
                require(old and old != p and prior == "quote")
                difference = total - n * item.value(old)
                if difference:
                    line += (
                        f", {money(abs(difference), currency)} "
                        + ("more" if difference > 0 else "less")
                        + f" than the {old} total"
                    )
                else:
                    line += f", the same as the {old} total"
            lines.append(line)
    return reply(". ".join(lines)), frame
