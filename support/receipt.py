"""Counts, priced extras and assigned seats for a single, scoped purchase."""

from support import ledger
from support.evidence import number, one, qty, reply, require, text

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
        r"|what (?:was bought|all did i (?:order|buy|get)|did i (?:order|buy|get))(?: and| on| in|$)"
        r"|what (?:is|s) inside(?: it| my order|$)|what variant did i buy|what is inside it"
    )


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


def _count(purchase):
    header, req = purchase.header, purchase.req
    require(
        not req.has(
            "returned|damaged|cancelled|delivered|pending|unpaid|free|extra|remaining|refunded|including|except|excluding|only|apart from"
        )
    )
    rows = purchase.lines()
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
    if item_count_requested(req):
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
