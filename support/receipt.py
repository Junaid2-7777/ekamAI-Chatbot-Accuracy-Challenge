"""Counts, priced extras and assigned seats for a single, scoped purchase."""

import re

from support import ledger, order_items
from support.evidence import number, one, qty, reply, require, text
from support.language import tokens
from support.market import offerings

_ITEM = r"items?|units?|pieces?|products?|articles?|lines?"
_COUNT = r"kitna|how many|number of|qty|quantity|count|kitna saaman"
_ADDONS = r"kits?|add ons?|extras?|accessories|addons?"


def contents_requested(req):
    if req.has(
        r"return|refund\w*|eligible|exchange|if i|can i|would|could i|which items? (?:can|will)|how many|how much|warranty|damaged|loyalty|points|cashback"
    ):
        return False
    return req.has(
        r"(?:which|what) (?:products?|items?|articles?|goods|lines?)(?: and (?:quantities|amounts|prices))? (?:were|did|are|had|does|came|in|on|listed|included)"
        r"|what (?:did|does) (?:the |my |this |that )?(?:order|purchase|booking|it)\b.*\b(?:contain|include|consist of|have)"
        r"|(?:show|list|give|tell)(?: me)? (?:the |my |all )?(?:contents|items|products) (?:of|in|on|for)"
        r"|(?:items?|products?) and (?:quantities|prices?|costs?|status)|(?:kya )?kya (?:kharida|liya|mangwaya|order kiya|mangaya)"
        r"|what (?:i (?:bought|buy|got|ordered)|bought|ordered)|what exactly was in"
        r"|(?:isme|usme|usmein|ismein|mein|me) kya kya (?:tha|hai|the)|which (?:items?|products?) (?:the|hai|hain)"
        r"|mujhe kya mila$"
        r"|(?:me|mein|isme|usme) kya (?:items?|products?) (?:hai|hain|the|tha)"
        r"|(?:uske |iske |order ke )?andar kya (?:hai|tha|the)"
        r"|(?:items?|products?|contents?) (?:and|aur) (?:what )?(?:amounts|quantities|status)"
        r"|(?:status|amounts) (?:and|aur) (?:what )?(?:items?|contents?|what inside)"
        r"|(?:what|which) (?:all )?(?:is|was|were) (?:included )?(?:inside|in) (?:it|this|that|my order|the order)"
        r"|what (?:all )?(?:was|is) included (?:on|with|in)"
        r"|(?:what inside|bought what)$"
        r"|what (?:was bought|all did i (?:order|buy|get)|did i (?:order|buy|get))(?: and| on| in|$)"
        r"|what (?:is|s) inside(?: it| my order|$)|what variant did i buy|what is inside it"
    )


def counted_product(req):
    """Capture the modifier, so 'how many garden tools' is never all lines."""
    if not (req.codes or req.prior.get("ref")):
        return None
    match = re.search(
        r"\b(?:kitna|how many) (.{1,85}?) (?:cans?|bottles?|rolls?|packets?|packs?|boxes|pieces?|units?) (?:the|hai|hain|tha|were ordered|did i (?:order|buy))$",
        req.q,
    )
    if match and match[1] not in {"total", "different", "distinct", "individual", "separate", "overall"}:
        return match[1]
    return None


def item_count_requested(req):
    return (
        req.has(_ITEM)
        and req.has(_COUNT)
        and not req.has(
            "unit rate|unit price|unit charge|how much|how much did|why|fees?|freight|price per|discount|which product|amount"
        )
    )


def _integer(v):
    n = number(v)
    require(0 <= n and int(n) == n)
    return n


def _dispatch(row):
    ordered = _integer(row.get("quantity"))
    key = one(
        row.fields.keys()
        & {
            "quantity_shipped",
            "shipped_quantity",
            "qty_shipped",
            "shipped_qty",
            "units_shipped",
            "shipped_units",
            "quantity_dispatched",
            "dispatched_qty",
        }
    )
    sent = _integer(row.fields[key])
    require(sent <= ordered)
    state = (
        str(row.pick("line_status", "line_state", "fulfilment_status") or "").lower().replace("_", " ")
    )
    if state in {"partial", "partly shipped", "partially shipped"}:
        require(0 < sent < ordered)
    if state in {"unshipped", "not shipped", "not dispatched"}:
        require(sent == 0)
    return sent


def _shipped(purchase, rows):
    require(rows and len({r.oid for r in rows}) == 1)
    amounts = []
    for row in rows:
        ordered = _integer(row.get("quantity"))
        sent = _dispatch(row)
        amounts.append((ordered, sent))
    n = sum(1 for _, sent in amounts if sent)
    shipped = sum(sent for _, sent in amounts)
    ordered = sum(v for v, _ in amounts)
    return reply(
        f"{purchase.title}. {n} line item{'s' if n != 1 else ''} with shipments. "
        f"{qty(shipped)} unit{'s' if shipped != 1 else ''} shipped out of {qty(ordered)} ordered"
    )


def _whole_count(purchase):
    """An unbound modifier may restrict the lines, time or destination."""
    req = purchase.req
    literal = " ".join(tokens(purchase.frame.get("ref"), language=True))
    remainder = re.sub(r"\b" + re.escape(literal) + r"\b", " ", req.q)
    allowed = set(
        (
            "a an the i me my this that in from on at for of there to with it all and "
            "tell show give check could can you please what is are was were has have did how many bought ordered "
            "order purchase receipt booking invoice placed get include includes contain contains had got "
            "item items unit units line lines product products piece pieces article articles quantity qty count "
            "number total overall individual separate actual actually so far yet already shipped ship dispatched dispatch "
            "aur meri mera mere us usme isme mein me par pe kitna kharida liya hue hua kiye thi the tha hai hain "
            "ka ki ke abhi tak ho gaye gaya gayi batao bata do ji"
        ).split()
    )
    if not req.has("ship|shipped|dispatch|dispatched"):
        allowed.update({"unique", "distinct", "different", "types", "type"})
    return set(remainder.split()) <= allowed


def _count(purchase):
    header, req = purchase.header, purchase.req
    require(
        not req.has(
            "returned|damaged|cancelled|delivered|pending|unpaid|free|extra|remaining|refunded|including|except|excluding|only|apart from"
        )
    )
    phrase = counted_product(req)
    require(phrase or _whole_count(purchase))
    rows = purchase.lines()
    if req.has("ship|shipped|dispatch|dispatched"):
        require(
            not req.has(
                "yet to|not|nahi|still|waiting|left|fully|only|each|per|partly|partial|partially|when|date|tracking|yesterday"
            )
        )
        require(not phrase)
        return _shipped(purchase, rows)
    if phrase:
        rows = order_items.select_lines(purchase, rows, phrase)
        names = sorted({purchase.line_offer(row).describe() for row in rows})
        total = sum(_integer(row.get("quantity")) for row in rows)
        return reply(
            f"{purchase.title} includes {qty(total)} unit{'s' if total != 1 else ''} of "
            + ", ".join(names)
        )
    distinct = req.has("distinct|different|unique|types?")
    if distinct:
        require(rows)
        ids = [r.pick("sku", "product_id", "product_code", "item_id", "item_code") for r in rows]
        require(None not in ids)
        return reply(f"{purchase.title} includes {len(set(ids))} distinct products")
    counts = []
    if header.has(
        "item_count",
        "items_count",
        "total_items",
        "number_of_items",
        "num_items",
        "units_ordered",
        "total_qty",
        "quantity_total",
    ):
        reported = _integer(
            header.pick(
                "item_count",
                "items_count",
                "total_items",
                "number_of_items",
                "num_items",
                "units_ordered",
                "total_qty",
                "quantity_total",
            )
        )
        counts.append(f"The recorded item count is {qty(reported)}")
    else:
        reported = None
    if rows:
        require(len({r.oid for r in rows}) == 1)
        require(
            not ledger.names(rows[0]) & {"charge", "fee", "addon", "kit", "extra", "surcharge", "tax"}
        )
        units = sum(_integer(r.get("quantity")) for r in rows)
        if reported != units or req.has("lines?|units?|quantity|qty"):
            counts.append(
                f"{len(rows)} line item{'s' if len(rows) != 1 else ''} total {qty(units)} units"
            )
    require(counts)
    return reply(purchase.title + ". " + ". ".join(counts))


def _line_amount(data, r):
    amount = ledger.amount(data, r, "line")
    unit = ledger.amount(data, r, "unit")
    if unit:
        n = _integer(r.get("quantity"))
        require(amount is None or (amount.currency == unit.currency and unit.value * n == amount.value))
        if not amount:
            amount = ledger.Amount(unit.value * n, unit.currency)
    require(amount)
    return amount


def supplement_lines(data, header, *, kind="kit"):
    names = {"kit"} if kind == "kit" else {"extra", "addon", "add", "option", "accessory"}
    rows = [
        r
        for r in data.related(header, "line", parents=False)
        if ledger.names(r) & names
        or (
            r.has("kit_code", "kit_id")
            if kind == "kit"
            else r.has("extra_id", "addon_id", "add_on_id", "option_id")
        )
    ]
    require(rows and len({r.oid for r in rows}) == 1)
    return rows


def supplement_amount(data, header, kind="kit"):
    return ledger.sum_of(_line_amount(data, r) for r in supplement_lines(data, header, kind=kind))


def _supplements(purchase):
    req, header, data = purchase.req, purchase.header, purchase.data
    kind = "kit" if req.has("kits?") else "extra"
    rows = supplement_lines(data, header, kind=kind)
    parts = []
    if not req.has("total|how much|amount|cost|sum|pay|charged|price|rate") or req.has(
        "details|which|what kits?|list|include"
    ):
        for r in rows:
            selected = [
                p
                for p in data.related(r, "offer")
                if ledger.names(p) & {"kit", "extra", "addon", "add", "option", "accessory"}
            ]
            item = one(selected)
            n = _integer(r.get("quantity"))
            require(n > 0)
            parts.append(f"{qty(n)} × {text(item.get('name'))}")
    if req.has("total|how much|amount|cost|sum|pay|charged|price|rate"):
        parts.append(f"The {kind} line total is {supplement_amount(data, header, kind)}")
    require(parts)
    return reply(purchase.title + ". " + ". ".join(sorted(parts)))


def _travel(purchase):
    header, req = purchase.header, purchase.req
    fields = []
    if req.has("trip|journey|trip id|departure code|flight number"):
        fields.append(
            "Trip "
            + text(
                header.pick(
                    "trip_id", "trip_code", "journey_ref", "departure_code", "flight_number", "trip_no"
                )
            )
        )
    if req.has("seat"):
        fields.append(
            "seat "
            + text(
                header.pick(
                    "seat_number", "seat_no", "assigned_seat", "seat_label", "seat_code", "seat_numbers"
                )
            )
        )
    if req.has("status|state"):
        fields.append("status " + text(header.get("state")))
    require(
        fields
        and not req.has(
            "how much|fee|amount|change|price|cost|time|when|carriage|window|aisle|near|type|class|extra|total|can i|available|why|book another|shift"
        )
    )
    return reply(purchase.title + ". " + ", ".join(fields))


async def details(conn, purchase):
    req = purchase.req
    if (item_count_requested(req) or counted_product(req)) and not contents_requested(req):
        await purchase.data.children(conn, [purchase.header], "line")
        return _count(purchase)
    if (
        req.has(_ADDONS)
        and not req.has(
            "including|with|after|overall|plus|included in|charge for booking|charged for booking"
        )
        and (req.has("kits?|details|which|what was|list|amount for|cost of|price of|total for|paid for"))
    ):
        await purchase.data.children(conn, [purchase.header], "line")
        return _supplements(purchase)
    if req.has(
        "what trip|which trip|trip number|trip id|which seat|what seat|seat number|and seat|seat and|seat assigned|seat no"
    ):
        return _travel(purchase)
    return None


def named_units(req, ref):
    """Only a fixed question with the complete reference after the public product."""
    if not req.has("how many"):
        return None
    literal = re.escape(" ".join(tokens(ref, language=True)))
    m = re.fullmatch(
        rf"how many (?:units|pieces|copies) of (?:the )?(.{{2,110}}?) (?:were |was |have been |have |had been )?(?:actually )?"
        rf"(ordered|shipped|dispatched|delivered) (?:on|for|from|in) (?:my |the )?(?:order |purchase |receipt )?{literal}",
        req.q,
    )
    if m:
        return m[2], m[1]
    if m := re.fullmatch(
        rf"how many (.{{1,85}}?) (?:were |was |have been |have |had been )?(shipped|dispatched|ordered|delivered) "
        rf"(?:on|for|from|in) (?:my |the )?(?:order |purchase |receipt )?{literal}",
        req.q,
    ):
        if not re.fullmatch(
            rf"(?:total |different |distinct |individual |line |overall |unique )?(?:{_ITEM})", m[1]
        ):
            return m[2], re.sub(r" (?:items|units|products)$", "", m[1])
    if m := re.fullmatch(
        rf"how many (?:units|pieces|copies) of (?:the )?(.{{2,110}}?) "
        rf"(?:did (?:the |my )?(?:order |purchase |receipt )?{literal} (?:contain|include|have)"
        rf"|(?:are|were) (?:there )?(?:in|on) (?:the |my )?(?:order |purchase |receipt )?{literal})",
        req.q,
    ):
        return "ordered", m[1]


def _titles(offer):
    return {" ".join(tokens(v, language=True)) for v in [*offer.names(), offer.describe()]}


def _describes(offer, phrase):
    category = offer.get("category")
    return phrase in _titles(offer) or bool(
        category and " ".join(tokens(text(category), language=True)) == phrase
    )


def public_product(data, phrase):
    return any(_describes(o, phrase) for o in offerings(data))


def _delivered(purchase, row):
    direct = row.pick("quantity_delivered", "delivered_quantity", "delivered_qty", "units_delivered")
    if direct is not None:
        delivered = _integer(direct)
        require(delivered <= _integer(row.get("quantity")))
        if row.has("quantity_shipped", "shipped_quantity", "qty_shipped", "shipped_qty"):
            require(delivered <= _dispatch(row))
        return delivered
    events = [
        e
        for e in purchase.data.related(row, "event", parents=False)
        if e.has(
            "shipment_status",
            "delivery_status",
            "dispatch_status",
            "actual_delivery_date",
            "delivered_at",
        )
    ]
    entry = one(events)
    parent = purchase.data.related(entry, "order")
    has_parent_key = any(
        k.startswith(("order_", "purchase_")) and k.endswith(("_id", "_ref", "_code", "_number"))
        for k in entry.fields
    )
    if has_parent_key or parent:
        require(parent == [purchase.header])
    state = str(entry.pick("shipment_status", "delivery_status", "dispatch_status") or "").casefold()
    # A shared tracking number does not mean the entire order arrived.
    require(state == "delivered")
    if entry.has("actual_delivery_date", "delivered_at", "actual_delivery_at"):
        require(entry.pick("actual_delivery_date", "delivered_at", "actual_delivery_at"))
    sent = _dispatch(row)
    if entry.has("quantity", "shipped_qty", "quantity_shipped", "units_shipped"):
        require(
            _integer(entry.pick("quantity", "shipped_qty", "quantity_shipped", "units_shipped")) == sent
        )
    return sent


async def quantity_for_product(conn, purchase, operation, phrase):
    data = purchase.data
    await data.children(conn, [purchase.header], "line")
    rows = [line for line in purchase.lines() if _describes(purchase.line_offer(line), phrase)]
    require(rows and len({r.oid for r in rows}) == 1)
    name = ", ".join(sorted({purchase.line_offer(line).describe() for line in rows}))
    if operation == "delivered":
        await data.children(conn, rows, "event")
        count = sum(_delivered(purchase, row) for row in rows)
    elif operation == "ordered":
        count = sum(_integer(row.get("quantity")) for row in rows)
    else:
        count = sum(_dispatch(row) for row in rows)
    # Preserve the user's record, never the database title.
    purchase.frame = purchase.frame.switch("record", "status").edit(measure=None)
    return reply(f"{purchase.title}. {qty(count)} unit{'s' if count != 1 else ''} of {name} {operation}")
