"""Reconcile item lines, header fees and activity charges without joining siblings.

An advance is a cash movement. A ticket that includes a benefit does not
create a second charge. An enrolment has a single recorded fee, even when it
covers more than one attendee.
"""

from support import ledger, order_items, relevance
from support.evidence import clock, date_label, number, one, qty, reply, require, text
from support.language import noun, tokens
from support.structure import label

_FREIGHT = ledger.money_fields("delivery_fee delivery_charge shipping_fee shipping_charge freight")
_ADVANCE = ledger.money_fields("advance_paid advance_amount_paid deposit_paid")
_EXTRA = ledger.money_fields("enrollment_fee enrolment_fee registration_fee")
_FOR_VISIT = ("visit_date", "admission_date", "date_of_visit")
_SLOT = ("slot_time", "visit_time", "time_slot")
_WORDS = {
    noun(t)
    for t in """
 booking reservation received receipt item status order item admission itemised ticket line including
 enrolled enrollment enrolment separate separately alag session event activity admission ticket
 included delivery shipping discount was were before after minus fee plus excluding without everything charges
 breakdown delivery liye actual amount visited visit paid pay advance tha the earlier remember i
 cancelled it process payment processed refund total hua kiya baad together
""".split()
}


def _has_lines(data):
    return any(
        s.kind == "line" and s.fields.keys() & set(order_items._DISCOUNTS) for s in data.shapes.values()
    )


def _visit(data, header):
    return (
        header.has(*_FOR_VISIT)
        and header.has(*_ADVANCE)
        and any(
            s.kind == "line" and s.fields.keys() & set(ledger.money_fields("line_unit_price unit_price"))
            for s in data.shapes.values()
        )
    )


def _freight(header, req):
    return (
        header.has(*_FREIGHT)
        and req.has("delivery|shipping|freight")
        and req.has("total|subtotal|cost|amount|sum|how much")
        and req.has("incl|including|included|plus|with|after|without|excluding|excl|before")
    )


def requested(data, header, req):
    if header.kind != "order":
        return False
    if _visit(data, header):
        return (
            req.has(r"admissions?|enroll?ments?|included|breakdown")
            or (req.has("advance") and req.has("paid|pay|status|how much|kitna"))
            or (req.has("cancelled|canceled|kya tha|what was my booking") and req.has("paid|pay|refund"))
        ) and not req.has("when can|will|could|policy|rule|how long|eligible|if|can i|agar")
    return _has_lines(data) and _freight(header, req)


def _visit_facts(purchase):
    header = purchase.header
    state = text(header.get("state")).replace("_", " ")
    info = [f"{purchase.title} · {state}", "visit " + date_label(header.pick(*_FOR_VISIT))]
    if header.has(*_SLOT):
        info.append(clock(header.pick(*_SLOT)))
    for keys, name in [
        (("adult_count", "num_adults"), "adult"),
        (("child_count", "num_children"), "child"),
    ]:
        if header.has(*keys):
            count = number(header.pick(*keys))
            require(count >= 0 and int(count) == count)
            info.append(
                f"{qty(count)} {name}" + ("" if count == 1 else "ren" if name == "child" else "s")
            )
    return ", ".join(info)


def _advance(purchase, events):
    header, data, req = purchase.header, purchase.data, purchase.req
    deposit = ledger.price_of(header, data, _ADVANCE)
    rows = ledger.payments(events)
    parts = [f"Advance paid {deposit}"]
    if req.has("refund"):
        # An authorization void is not a settled refund. We can say exactly
        # what the scoped records show only in this unambiguous zero case.
        require(deposit.value == 0 and rows and all(r in rows for r in events))
        require(
            not any(
                ledger.amount(data, r, "refund") or r.has("refund_status", "refunded_at")
                for r in [header, *rows]
            )
        )
        require(
            all(
                ledger.payment_state(r) in {"void", "voided"} and ledger.paid_value(data, r).value == 0
                for r in rows
            )
        )
        parts.append("Payment voided. No processed refund is shown")
    elif rows:
        settled = [r for r in rows if ledger.is_settled(r)]
        if not settled:
            require(deposit.value == 0 and all(ledger.paid_value(data, r).value == 0 for r in rows))
            parts.append("Payment " + ledger.payment_status(header, rows))
        else:
            received = ledger.sum_of(ledger.paid_value(data, r) for r in settled)
            require(received.currency == deposit.currency and received.value >= deposit.value)
            parts.append(f"Received in settled payments {received}")
            if len(settled) == 1:
                row = one(settled)
                method = row.pick("payment_mode", "payment_method", "method")
                if method and label(method) in {
                    "upi",
                    "card",
                    "netbanking",
                    "net_banking",
                    "cash",
                    "credit_card",
                    "debit_card",
                    "wallet",
                    "transfer",
                    "bank_transfer",
                }:
                    parts[-1] += " by " + text(method).replace("_", " ")
                if row.get("paid_time"):
                    parts[-1] += " on " + ledger.render_date(data, row.get("paid_time"))
    elif not req.has("advance"):
        require(False)
    return ". ".join(parts)


def _activities(data, events):
    enrolled = [r for r in events if r.has(*_EXTRA)]
    require(enrolled and len({r.oid for r in enrolled}) == 1)
    amounts = []
    parts = []
    for r in enrolled:
        state = text(r.pick("enrollment_status", "enrolment_status", "registration_status", "status"))
        require(label(state) in {"confirmed", "active", "completed", "attended", "registered"})
        require(
            not r.has(
                "fee_per_person", "per_person", "per_participant", "fee_unit", "fee_per_participant"
            )
        )
        amount = ledger.price_of(r, data, _EXTRA)
        meeting = one(data.related(r, "calendar"))
        activity = one(data.related(meeting, "offer"))
        name = text(
            activity.pick(
                "activity_name", "activity_title", "class_title", "class_name", "experience_name"
            )
        )
        count = number(r.pick("participant_count", "participants", "num_participants", "party_size"))
        require(count == int(count) and count > 0)
        amounts.append(amount)
        parts.append(f"{name} ({qty(count)} participants) {amount}")
    total = ledger.sum_of(amounts)
    return total, "Enrollment fees " + ", ".join(sorted(parts)) + f". Enrollment subtotal {total}"


def _check(purchase, rows):
    """Match every mentioned product within this order and check stated counts."""
    req = purchase.req
    key = tokens(purchase.frame.get("ref"), language=True)
    fields = set(_WORDS)
    fields.update(noun(x) for x in key)
    titles = []
    for r in rows:
        name = tuple(noun(t) for t in tokens(order_items._name(purchase, r), language=True))
        require(name)
        titles.append(name)
    parts = tuple(noun(w) for w in req.parts)
    claimed = set()
    quantities = set()
    for title, row in zip(titles, rows, strict=True):
        for i in range(len(parts) - len(title) + 1):
            if parts[i : i + len(title)] != title:
                continue
            fields.update(title)
            claimed.add(row)
            if i and parts[i - 1].isdigit():
                require(number(parts[i - 1]) == number(row.get("quantity")))
                quantities.add(i - 1)
    require(not claimed or claimed == set(rows))
    require(not claimed or len(quantities) <= len(rows))
    require(all(not w.isdigit() or w in key or i in quantities for i, w in enumerate(req.parts)))
    require(not list(relevance.unbound(purchase.data, req, {}, fields)))


def _items(purchase, rows):
    require(rows and len({row.oid for row in rows}) == 1)
    for row in rows:
        require(
            not row.has(
                "discount_per_unit",
                "discount_pct",
                "discount_percent",
                "tax_amount",
                "line_tax",
                "unit_discount",
            )
        )
        if row.has("line_status", "item_status", "line_state"):
            state = label(text(row.pick("line_status", "item_status", "line_state")))
            require(
                state
                in {
                    "confirmed",
                    "delivered",
                    "fulfilled",
                    "packed",
                    "dispatched",
                    "in_transit",
                    "shipped",
                    "out_for_delivery",
                    "completed",
                    "active",
                    "sold",
                    "paid",
                    "processed",
                    "ready",
                }
            )
    items = [order_items.describe(purchase, r, reconcile=True) for r in rows]
    require(all(i.extended and i.gross for i in items))
    total = ledger.sum_of(i.extended for i in items)
    if purchase.header.has(*ledger.money_fields("item_subtotal items_subtotal admission_total")):
        require(
            total
            == ledger.price_of(
                purchase.header,
                purchase.data,
                ledger.money_fields("item_subtotal items_subtotal admission_total"),
            )
        )
    return total, ", ".join(sorted(i.phrase for i in items))


async def report(conn, purchase):
    data, header, req = purchase.data, purchase.header, purchase.req
    if not requested(data, header, req):
        return None
    require(
        not req.has(
            "tax|gst|vat|return|reschedule|late|apply|make|change|balance|outstanding|before (?:any |the )?discounts?|why|reason|where|method|which day|when"
        )
    )
    visit = _visit(data, header)
    cash = visit and req.has("advance|paid|pay|refund|payment")
    lines = not visit or req.has(r"admissions?|enroll?ments?|included|breakdown")
    require(not (cash and req.has("refund") and lines))
    need_events = bool(
        cash or (visit and req.has(r"enroll?ments?|activity|activities|included|breakdown"))
    )
    kinds = (["line"] if lines else []) + (["event"] if need_events else [])
    require(kinds)
    await data.children(conn, [header], *kinds)
    events = data.related(header, "event", parents=False) if need_events else []
    rows = purchase.lines() if lines else []
    _check(purchase, rows)
    facts = [_visit_facts(purchase) if visit else purchase.title]
    if lines:
        total, details = _items(purchase, rows)
        facts.append(details)
        facts.append(("Admission" if visit else "Item") + f" subtotal {total}")
        if visit and req.has(r"enroll?ments?|activity|activities|included|breakdown"):
            extras, desc = _activities(data, events)
            facts.extend((desc, f"Admissions plus enrollments {total.add(extras)}"))
        elif not visit:
            postage = ledger.price_of(header, data, _FREIGHT)
            full = total.add(postage)
            facts.append(f"Delivery fee {postage}")
            require(
                not header.has(
                    *ledger.money_fields(
                        "discount discount_amount order_discount coupon_discount order_discount_amount delivery_discount surcharge packaging_fee service_fee"
                    )
                )
            )
            if header.field("total"):
                require(full == ledger.amount(data, header, "total"))
            if req.has("excluding|without|before|excl"):
                require(not req.has("excluding discounts?|without discounts?"))
                facts.append(f"Excluding delivery, {total}")
            else:
                facts.append(f"Items including delivery {full}")
    if cash:
        facts.append(_advance(purchase, events))
    elif visit and req.has("included|breakdown"):
        facts.append("Advance paid " + str(ledger.price_of(header, data, _ADVANCE)))
    return reply(". ".join(facts))
