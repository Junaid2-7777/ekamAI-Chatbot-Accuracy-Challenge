"""Fulfilment windows and the difference between a new quote and a shipment receipt."""

import re
from dataclasses import replace

from support import ledger, order_items, policy, relevance, terms, thresholds, timetable, units
from support.dialogue import Frame
from support.evidence import clock, date_label, day, money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.market import Search, add_sites, site_label
from support.matching import Index

_DATE = ("slot_date", "delivery_date", "window_date", "service_date")
_START = ("window_start", "slot_start", "from_time", "start_time")
_END = ("window_end", "slot_end", "to_time", "end_time")
_CAP = ("capacity_orders", "max_orders", "order_capacity", "slot_capacity")
_USED = ("booked_orders", "orders_booked", "booked_count", "reserved_orders")
_OPEN = ("is_open", "is_bookable", "bookings_open")
_FEE = ledger.money_fields("slot_fee slot_charge delivery_charge")
_SHIP = ledger.money_fields("delivery_fee_charged delivery_charge shipping_fee delivery_fee")
_ALLOWED = {
    noun(t)
    for t in """
delivery window slot time schedule fee availability open close closed active today tomorrow yesterday new taking accepting capacity booked
full available day booking right now around morning afternoon evening orders order hub slot opening how many left delivery pickup
kaunse kab hoga milega me hai kya day ka time pe dena
""".split()
}


def _window(s):
    return s.kind in {"offer", "calendar"} and all(
        s.fields.keys() & set(t) for t in (_DATE, _START, _END, _CAP, _USED, _OPEN)
    )


def supported(data):
    return any(_window(s) for s in data.shapes.values())


def _times(data, req):
    accepting = req.has("taking new orders|accepting (?:new )?orders|accept new orders")
    if not (
        accepting or req.has("slots?|delivery windows?") or (req.prior.topic == "window" and req.short)
    ):
        return None
    if req.has(
        "book|booked my|reserve|cancel|pay|my order|refund|rule|why|policy|when will|after|before|earliest|latest|exact|except|cheapest|every|usually|closed on|opening hours|closing time"
    ):
        return None
    sites = data.rows("site")
    windows = [r for r in data.rows("offer", "calendar") if _window(r.shape)]
    ix = Index()
    add_sites(ix, sites)
    for i, r in enumerate(windows):
        ix.add(i, "window", r.pick("slot_code", "slot_id"), exact=True)
    current, _ = ix.search(req, Frame())
    if (
        req.prior.topic == "window"
        and not current
        and not req.has(
            "slots?|windows?|tomorrow|today|then|what time|how many|fee|when|open|full|capacity"
        )
    ):
        return None
    frame = Frame("window", "list") if "window" in current else req.frame("window", "list")
    if current.keys() & {"city", "place"}:
        frame = frame.edit(match_window=None)
    hits, frame = ix.search(req, frame)
    require(not list(relevance.unbound(data, req, hits, _ALLOWED | set(timetable._MONTHS))))
    require(not req.has("or|next|all day|last|not|night|tonight|weekend|usual|yesterday|was|am|pm"))
    if not hits and not req.has("all|which|where|slots|windows"):
        return None
    sites = [
        s
        for i, s in enumerate(sites)
        if all(i in hits[k].values for k in hits.keys() & {"place", "city"})
    ]
    require(sites)
    if len(sites) == 1 and not sites[0].active():
        return reply(f"No. {site_label(one(sites))} is currently inactive"), frame
    require(not accepting or any(w.has(*_OPEN) for w in windows))
    expression = timetable.date_expression(req)
    date = timetable.requested_date(req, frame, data)
    if not expression and "window" in hits:
        date = None
    if date is None and "window" not in hits and not req.has("all|any day"):
        anchor = terms.reference(data)
        if anchor:
            date = day(anchor)
    if req.has("all dates|all days|any day"):
        date = None
    if not expression and "window" not in hits:
        require(not req.has(r"\d+"))
    frame = frame.edit(date=expression or frame.get("date"))
    choices = []
    for i, w in enumerate(windows):
        if "window" in hits and i not in hits["window"].values:
            continue
        site = one(data.related(w, "site"))
        if site not in sites or not site.active():
            continue
        on = day(w.pick(*_DATE))
        if date and date != on:
            continue
        start, end = clock(w.pick(*_START)), clock(w.pick(*_END))
        cap, used = number(w.pick(*_CAP)), number(w.pick(*_USED))
        active = w.pick(*_OPEN)
        require(0 <= used <= cap and used == int(used) and cap == int(cap) and isinstance(active, bool))
        require(not req.has("morning|afternoon|evening") and end > start)
        label = "open" if active and cap > used and w.active() else "closed"
        if cap == used:
            label += " and full"
        line = f"{site_label(site)} is active. The {date_label(on)} slot {start}–{end} is {label} ({qty(used)} of {qty(cap)} orders booked, {qty(cap - used)} unfilled)"
        if w.has(*_FEE):
            line += f". Slot fee {ledger.price_of(w, data, _FEE)}"
        else:
            require(not req.has("fee|charge|cost|how much|price"))
        choices.append((on, start, line))
    require(choices)
    return reply(". ".join(part for _, _, part in sorted(choices))), frame


def _threshold(data):
    # Only apply a public all-site policy with an explicit inclusive boundary.
    values = {number(v) for v in terms.values(data, "shipping")}
    rules = [
        r
        for r in data.rows("rule")
        if r.get("body")
        and policy.current_rule(data, r)
        and re.search(r"\b(?:delivery|shipping)\b", str(r.get("body")), re.I)
        and re.search(r"\b(?:fees?|charges?|free)\b", str(r.get("body")), re.I)
    ]
    require(values or rules)
    for r in rules:
        require(
            str(r.pick("applies_to", "hub_code", "branch_code", "city") or "all").casefold()
            in {"all", "any", "*", "all_hubs", "all_stores", "global"}
        )
        body = policy.clause_text(r)
        m = re.fullmatch(
            r"orders below (?:inr|rs[.]?|₹) *([\d,.]+) (?:at a hub |at a store )?attract the (?:hub |store )?delivery fee,? (?:while|and) orders at or above (?:inr|rs[.]?|₹) *([\d,.]+) have no delivery fee[.]?",
            body,
            re.I,
        )
        require(m and data.currency() in {None, "INR"})
        values.update(as_number(v) for v in m.groups())
    if not rules:
        require(
            any(
                r.has("free_delivery_min", "free_delivery_minimum", "minimum_for_free_delivery")
                for r in data.rows("setting")
            )
        )
    threshold = one(values)
    require(threshold is not None and threshold > 0)
    return threshold


def _quote(data, req):
    if not req.has("delivery|shipping") or req.has(
        "charged|was|paid|did i|yesterday|waive|my last|why|how long|arrive|when|date|guarantee"
    ):
        return None
    exclude = req.has(r"(?:before|excluding|without) (?:the |any )?(?:delivery|shipping) (?:fee|charge)")
    if not exclude and not req.has("free|do i.*pay|will i.*pay|fee apply|charge apply"):
        return None
    currency = data.currency()
    thresholds.currency_check(req, currency)
    if exclude or (req.prior.topic == "catalog" and req.has("it|this|that|them|these|those")):
        search = Search.bind(data, replace(req, operation="price"))
        require(search.subjects)
        relevance.check(
            search,
            {
                "before",
                "excluding",
                "without",
                "free",
                "delivery",
                "shipping",
                "pack",
                "fee",
                "charge",
                "s",
                "l",
                "ml",
                "g",
                "kg",
            },
        )
        require(not req.has("include|including|or|tax|discount|cheapest|under|above|refund|buy now"))
        item = one(search.select())
        site = one(search.at_sites(item))
        require(site.active() and units.basis(item) not in {"kg", "g", "metre", "litre"})
        n = number(search.frame.get("quantity", "1"))
        require(n == int(n) and n > 0)
        currency = item.currency(data)
        amount = item.price() * n
        label = search.describe(item)
        if exclude:
            return reply(
                f"{label} before delivery fees, {qty(n)} × {money(item.price(), currency)} = {money(amount, currency)}"
            ), search.frame
        frame = search.frame
    else:
        words = {
            noun(w)
            for w in "my order orders total cost at just still over above below after under fee free delivery pay do i get if is on have for spend shipping charge apply does will the basket rs inr minimum exactly value a an of amount than more less qualify it".split()
        }
        require(all(noun(w) in words or as_number(w) is not None for w in req.parts))
        amount = one(as_number(w) for w in req.parts if as_number(w) is not None)
        frame = Frame("terms", "shipping")
    floor = _threshold(data)
    require(amount >= 0)
    over = req.has("over|above|more than")
    below = req.has("below|under|less than")
    require(not (over and below))
    if over:
        require(amount >= floor)
    if below:
        require(amount <= floor)
    free = amount >= floor and not below
    phrase = ("Over " if over else "Below " if below else "") + money(amount, currency)
    op = "meets" if free else "falls below"
    conclusion = "delivery is free" if free else "the delivery fee applies"
    return reply(
        f"{phrase} {op} the {money(floor, currency)} free-delivery minimum, so {conclusion}"
    ), frame


def public(data, req):
    return _times(data, req) or _quote(data, req)


async def receipt(conn, purchase):
    data, req, order = purchase.data, purchase.req, purchase.header
    if (
        not supported(data)
        or not order.has(*_SHIP)
        or order.field("total")
        or not req.has("total|sum|grand total|amount|how much did it cost")
    ):
        return None
    if req.has(
        "chargeback|refund|earned|points|paid|delivery fee only|before|without|after tax|discount|tax|why|difference|when|where|time"
    ):
        return None
    await data.children(conn, [order], "line")
    rows = purchase.lines()
    require(
        rows
        and all(
            str(r.pick("line_status") or "").casefold()
            not in {"void", "cancelled", "canceled", "rejected", "unsupported", "returned", "refunded"}
            for r in rows
        )
    )
    items = [order_items.describe(purchase, r) for r in rows]
    require(all(i.extended for i in items))
    subtotal = ledger.sum_of(i.extended for i in items)
    fee = ledger.price_of(order, data, _SHIP)
    status = text(order.get("state")).replace("_", " ")
    pieces = [f"{purchase.title} is {status}"]
    if req.has("items?|breakdown|lines?|itemized"):
        pieces.extend(sorted(item.phrase for item in items))
    pieces.append(
        f"Items total {subtotal}. Delivery fee charged {fee}. Items plus delivery total {subtotal.add(fee)}"
    )
    return reply(". ".join(pieces))
