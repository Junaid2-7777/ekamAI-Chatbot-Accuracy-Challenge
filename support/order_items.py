"""Answer an itemised, already scoped order from historical line values."""

import re
from dataclasses import dataclass, replace

from support import ledger, menu
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import PAST_EXCHANGE
from support.market import add_offers
from support.matching import Index
from support.structure import label

_COST = re.compile(
    r"(?:how much did|what did) (?:those |the |my )?(.+?) (?:come to|cost|add up to|total|amount to)(?: (?:together|in total|altogether))?"
    r"|(?:price|total|subtotal|amount|cost) (?:of|for) (?:the |my )?(.+?) (?:on (?:that|this) order|together|in total)"
)
_DELIVERY = re.compile(
    r"(?:aur )?(.+?) (?:wala|wali|wale) (?:kab (?:tak )?(?:aayega|aayegi|milega|ayega|aa jayega|aa jayegi)|deliver hua)"
    r"|when (?:was|will) (?:the |my )?(.+?) (?:be delivered|delivered|arrive)"
)
_DISCOUNTS = (
    "line_discount",
    "line_discount_amount",
    "line_discount_inr",
    "line_discount_paise",
    "item_discount_amount",
    "line_discount_usd",
    "line_discount_cents",
    "line_discount_eur",
    "line_discount_gbp",
    "line_discount_paisa",
    "line_discount_amount_paise",
    "line_discount_amount_cents",
)


def historical(req):
    return bool(
        PAST_EXCHANGE.fullmatch(req.q)
        or (_COST.fullmatch(req.q) and req.has("did|on that order|on this order"))
    )


def requested(req):
    if req.prior.topic != "record" or not req.prior.get("ref"):
        return False
    if PAST_EXCHANGE.fullmatch(req.q):
        return True
    if m := _COST.fullmatch(req.q) or _DELIVERY.fullmatch(req.q):
        phrase = one([v for v in m.groups() if v])
        if re.fullmatch(
            r"(?:(?:this|that|my|the|our) )?(?:whole |entire )?(?:order|booking|reservation|rental|appointment|subscription|delivery|ticket|shipment|purchase|transaction)",
            phrase,
        ):
            return False
        return phrase not in {
            "it",
            "this",
            "that",
            "those",
            "parcel",
            "shipment",
            "package",
            "them",
            "they",
            "everything",
            "all",
            "items",
        }
    return req.has(r"(?:item|product|line) (?:subtotal|total)|total kitna hua")


def _price(data, line):
    unit = ledger.amount(data, line, "unit")
    if unit is not None:
        return unit
    # Only a historical line, never a current rate on its linked SKU.
    candidates = line.fields.keys() & {
        "effective_price",
        "applied_price",
        "price_paid",
        "historic_price",
    }
    if not candidates:
        return None
    key = one(candidates)
    amount = number(line.fields[key])
    require(amount >= 0)
    return ledger.Amount(amount, ledger.currency_of(data, line, key))


def _discount(data, line):
    candidates = line.fields.keys() & set(_DISCOUNTS)
    if not candidates:
        return None
    key = one(candidates)
    amount = number(line.fields[key])
    require(amount >= 0)
    if key.endswith(("_paise", "_paisa", "_cents")):
        amount /= 100
    return ledger.Amount(amount, ledger.currency_of(data, line, key))


def _name(purchase, line):
    direct = line.pick("item_name", "product_name", "service_name")
    if direct:
        return text(direct)
    offer = purchase.line_offer(line)
    # An included experience is a separate product. Only the ticket itself was invoiced.
    if offer.rows[0].has("included_activity_id", "included_activity_code", "includes_activity"):
        return text(offer.rows[0].pick("product_name", "ticket_type", "pass_name", "plan_name", "title"))
    if menu.item(offer.rows[0]):
        return menu.label(offer.rows[0])
    if offer.pick("full_name") or offer.rows[0].has(
        "roast_level", "roast_type", "grind_type", "grind_size", "bean_type"
    ):
        from support.retail import describe

        return describe(offer.rows[0])
    name = text(offer.pick("full_title") or offer.describe())
    if lang := offer.pick("edition_language", "language", "language_name"):
        if str(lang).lower() not in name.lower():
            name += f" ({text(lang)})"
    return name


def fulfilment(data, row):
    remarks = []
    if state := row.pick("line_status", "line_state", "fulfilment_status", "fulfillment_status"):
        remarks.append(text(state).replace("_", " "))
    keys = ("fulfilled_on", "fulfilled_at", "fulfilment_date", "fulfillment_date")
    if row.has(*keys):
        when = row.pick(*keys)
        remarks.append(
            "fulfilled on " + ledger.render_date(data, when) if when else "no fulfilment date recorded"
        )
    return ", ".join(remarks)


@dataclass(frozen=True, slots=True)
class Item:
    phrase: str
    gross: ledger.Amount | None
    extended: ledger.Amount | None


def describe(purchase, row, *, reconcile=False):
    data = purchase.data
    count = number(row.get("quantity"))
    require(count > 0)
    unit = row.pick("qty_unit", "quantity_unit")
    name = _name(purchase, row)
    label = qty(count) + (f" {text(unit)}" if unit else "")
    phrase = f"{label} × {name}"
    gross = net = None
    if rate := _price(data, row):
        currency = rate.currency or data.currency(row, purchase.header)
        phrase += f" at {money(rate.value, currency)} each"
        gross = net = ledger.Amount(count * rate.value, currency)
    if discount := _discount(data, row):
        if net:
            net = net.add(discount, sign=-1)
            require(net.value >= 0)
        if discount.value:
            phrase += f" (line discount {discount})"
    if recorded := ledger.amount(data, row, "line"):
        phrase += f" (line total {recorded})"
        if net:
            require(recorded.currency == net.currency)
            if net.value != recorded.value:
                require(not reconcile)
                phrase += f", which differs from the calculated {net}"
        net = recorded
    elif net and gross != net:
        phrase += f" (after discount {net})"
    elif not net and row.pick("final_price") is not None:
        # A final price alone does not tell us if a quantity is already included.
        phrase += f" (recorded final price {money(number(row.pick('final_price')), data.currency(row, purchase.header))})"
    if state := fulfilment(data, row):
        phrase += f", {state}"
    return Item(phrase, gross, net)


def select_lines(purchase, rows, phrase):
    require(phrase and len(phrase.split()) <= 12)
    ix = Index()
    add_offers(ix, [purchase.line_offer(row) for row in rows])
    parts = tuple(phrase.split())
    query = replace(purchase.req, q=phrase, parts=parts)
    hits, _ = ix.search(query, Frame())
    require(hits and set(range(len(parts))) == {p for h in hits.values() for p in h.positions})
    matched = [row for i, row in enumerate(rows) if all(i in h.values for h in hits.values())]
    require(matched)
    return matched


async def follow_up(conn, purchase):
    data, req, header = purchase.data, purchase.req, purchase.header
    if header.kind != "order" or not requested(req) or purchase.frame.get("ref") != req.prior.get("ref"):
        return None
    if question := PAST_EXCHANGE.fullmatch(req.q):
        await data.children(conn, [header], "event", "line")
        line = one(select_lines(purchase, purchase.lines(), question[1]))
        original = purchase.line_offer(line).rows[0]
        candidates = []
        for event in data.related(header, "event", parents=False):
            if not event.has("exchange_id", "exchange_ref", "exchange_code"):
                continue
            # A requested replacement can also occur on the same receipt.
            # Only follow the original-item relationship on this order.
            edge = one(
                e
                for e in data.edges
                if e.child == event.oid
                and e.parent == original.oid
                and e.validated
                and e.declared
                and len(e.source) == 1
                and label(e.source[0]) in {"original_variant_id", "original_sku", "original_product_id"}
            )
            if event.key(edge.source) == original.key(edge.target):
                candidates.append(event)
        event = one(candidates)
        code = text(event.pick("exchange_id", "exchange_ref", "exchange_code"), 64)
        state = text(event.pick("exchange_status", "request_status", "status"))
        require(
            state.casefold()
            in {
                "approved",
                "accepted",
                "rejected",
                "denied",
                "pending",
                "cancelled",
                "canceled",
                "completed",
                "requested",
                "closed",
                "processed",
                "initiated",
            }
        )
        return reply(f"{purchase.title}. Exchange {code} for {_name(purchase, line)} is marked {state}")
    delivery = _DELIVERY.fullmatch(req.q)
    cost = _COST.fullmatch(req.q)
    if not (delivery or cost) and (
        header.field("total")
        or not re.fullmatch(
            r"(?:(?:what s|what is|and|aur|the) )*(?:(?:item|line|product) (?:total|subtotal)|total kitna hua)",
            req.q,
        )
    ):
        return None
    await data.children(conn, [header], "line")
    rows = purchase.lines()
    if not (cost or delivery) and (not rows or all(row.has("final_price") for row in rows)):
        # The separate final-price report can sum the recorded figures even
        # when the schema does not say whether they are per unit.
        return None
    require(rows and len({row.oid for row in rows}) == 1)
    if match := delivery or cost:
        rows = select_lines(purchase, rows, one([s for s in match.groups() if s]))
    if delivery:
        row = one(rows)
        state = fulfilment(data, row)
        require(state)
        message = f"{purchase.title}. {_name(purchase, row)}, {state}."
        if when := row.pick("delivered_on", "delivered_at"):
            message += " Delivered on " + ledger.render_date(data, when)
        else:
            message += " No separate delivery date is recorded for this item."
            if promised := header.get("promised"):
                message += " The order was promised for " + ledger.render_date(data, promised)
        return reply(message)
    items = [describe(purchase, row) for row in rows]
    require(all(i.extended for i in items))
    total = ledger.sum_of(i.extended for i in items)
    return reply(
        purchase.title
        + ". "
        + ". ".join(sorted(i.phrase for i in items))
        + f". The item subtotal is {total}"
    )


def contents(purchase):
    header, req, data = purchase.header, purchase.req, purchase.data
    rows = purchase.lines()
    require(rows)
    items = [describe(purchase, r) for r in rows]
    values = [i.extended for i in items if i.extended]
    subtotal = ledger.sum_of(values) if len(values) == len(items) else None
    require(len({a.currency for a in values}) <= 1)
    if req.has("price|total|how much|paid|cost|amounts|kitna ka|kitna ke"):
        require(subtotal)
    result = f"{purchase.title} includes " + ", ".join(sorted(i.phrase for i in items)) + "."
    if req.has("before discount|before any discounts|before the discount"):
        require(all(i.gross for i in items))
        result += f" The item subtotal before discounts is {ledger.sum_of(i.gross for i in items)}."
    if header.field("total") and header.get("total") is not None:
        total = header.amount("total")
        currency = data.currency(header, role="total")
        require(all(v.currency == currency for v in values))
        result += f" The recorded total is {money(total, currency)}."
    elif (
        subtotal
        and not req.has("before discount|before any discounts|before the discount")
        and (
            req.has("total|subtotal|cost|amounts|how much")
            or all(r.has("applied_price", "effective_price") for r in rows)
        )
    ):
        result += f" The item subtotal is {subtotal}."
    if header.has("subtotal", "sub_total") and subtotal:
        recorded = number(header.pick("subtotal", "sub_total"))
        if subtotal.value != recorded:
            result += f" Lines sum to {subtotal}, which differs from the recorded subtotal of {money(recorded, subtotal.currency)}."
    return result
