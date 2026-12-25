"""Rentable inventory, charged amounts, and the separate post-return records."""

from dataclasses import replace
from decimal import Decimal

from support import ledger, relevance
from support.evidence import day, money, number, one, qty, reply, require, text
from support.market import Search
from support.structure import label


def listing(search: Search):
    req = search.req
    if not search.subjects or not any(o.pick("is_rentable") is not None for o in search.offers):
        return None
    if not req.has(
        "rentable|available|availability|where|mileg[ia]|gear tag|tag|listed rate|which branch|which store"
    ) and not (search.limit and req.has("per day|daily")):
        return None
    if req.has("deposit|replacement|duration|weight"):
        return None
    require(
        not req.has(
            "stock|today|tomorrow|when|how many|units|payment|book|reserve|cheapest|total|next|now|extra|tax|plus|discount"
        )
    )
    unscoped = replace(search, hits={k: v for k, v in search.hits.items() if k not in {"city", "place"}})
    related = unscoped.select(eligible=False)
    if not related or not all(any(r.has("is_rentable") for r in o.rows) for o in related):
        return None
    require(all(len(search.at_sites(o)) == 1 for o in related))
    relevance.check(search, {"rentable", "gear", "tag", "rent", "rental", "listed", "daily", "kit"})
    matches = search.select()
    if search.limit:
        matches = search.ranked(matches) if matches else []
        require(matches)
    if req.has("tag"):
        require(len(matches) == 1)
        o = one(matches)
        key = o.pick("gear_tag", "asset_tag", "tag")
        return reply(f"The tag for {o.describe()} is {text(key)}")
    if not matches:
        require(not search.limit and all(isinstance(o.pick("is_rentable"), bool) for o in related))
        if len(related) == 1 and related[0].pick("is_rentable") is False:
            return reply(f"No. {related[0].describe()} is marked as not rentable")
        require(search.hits.keys() & {"place", "city"} and search.places())
        other = [search.describe(o) for o in related if o.active() and one(search.at_sites(o)).active()]
        ending = ". Other locations list " + ", ".join(sorted(other)) if other else ""
        return reply("No matching rentable items are listed at the requested location" + ending)
    lines = []
    for o in matches:
        require(o.pick("is_rentable") is True and one(search.at_sites(o)).active())
        line = search.describe(o)
        if req.has("price|listed rate|cost") or search.limit:
            require(o.pick("listed_rate") is not None)
            line += f" has a listed rate of {money(o.price(), o.currency(search.db))}"
        else:
            line += " is marked as rentable"
        lines.append(line)
    lead = "Yes. " if len(matches) == 1 and req.has("is (?:it|that|this)|rentable") else ""
    return reply(lead + ". ".join(sorted(lines)))


def _amount(r, data, *keys):
    key = one(k for k in keys if r.has(k))
    value = number(r.fields[key])
    require(value >= 0)
    if key.endswith(("_cents", "_paise")):
        value /= 100
    return ledger.Amount(value, ledger.currency_of(data, r, key))


def _inspection(data, rows, req):
    inspection = one(r for r in rows if r.has("condition_grade", "missing_parts", "damage_cost"))
    lines = []
    if req.has("inspection|grade|condition|missing|parts?"):
        grade = text(inspection.pick("condition_grade", "condition_rating", "condition"))
        n = number(inspection.pick("missing_parts", "missing_parts_count"))
        require(n >= 0 and int(n) == n)
        lines.append(
            f"The inspection recorded a {grade} condition and {qty(n)} missing part{'s' if n != 1 else ''}"
        )
        if req.has("when|date|time"):
            lines.append(
                "Inspected on "
                + ledger.render_date(data, inspection.pick("inspected_at", "inspection_date"))
            )
    if req.has("damage|damaged|repair cost"):
        require(not req.has("paid|charged|covered|deducted"))
        cost = _amount(inspection, data, "damage_cost", "damage_cost_inr", "damage_amount")
        lines.append(f"The recorded damage cost is {cost}")
    require(lines)
    return lines


def _deposit(data, rows, req):
    require(
        not req.has(
            "paid|pay|why|when will|when can|eligible|why not|deducted|deduction|damage|refund|reimburse|how soon|remaining days"
        )
    )
    marks = [r for r in rows if r.has("deposit_released", "is_deposit_released")]
    levels = [r for r in rows if r.has("held_amount", "released_amount")]
    require(marks or levels)
    lines = []
    if marks:
        v = one(marks).pick("deposit_released", "is_deposit_released")
        require(isinstance(v, bool))
        lines.append("Inspection marked the deposit as " + ("released" if v else "not released"))
    if levels:
        row = one(levels)
        held = _amount(row, data, "held_amount")
        released = _amount(row, data, "released_amount")
        left = held.add(released, -1)
        require(left.value >= 0)
        at = row.pick("released_on", "release_date", "released_at")
        if at and row.pick("held_on"):
            require(day(str(at)[:10]) >= day(str(row.pick("held_on"))[:10]))
        if req.has("when|date|time"):
            require(at and released.value > 0)
        when = f" on {ledger.render_date(data, at)}" if released.value and at else ""
        lines.append(
            f"The deposit ledger shows {held} held, {released} released{when} and {left} remaining"
        )
    else:
        require(not req.has("how much|held|when|date|amount|kitna"))
    return lines


_KINDS = {
    "base rental": (
        r"base (?:rental|rent|charge|fee)|daily rate|rate per day|per day rate|per day for",
        {"base_rental", "rent", "base_rent", "rental_fee", "base_charge"},
    ),
    "late fee": (
        r"late (?:fee|charge|penalty)s?|late return fee",
        {"late_fee", "late_charge", "late_penalty"},
    ),
    "tax": (r"tax|gst", {"tax", "gst", "tax_amount"}),
}


def _charges(order):
    data, req = order.data, order.req
    rows = [r for r in order.lines() if r.has("charge_kind", "charge_type")]
    require(
        rows
        and not req.has(
            "paid|refund|estimate|estimated|forecast|security|discount|due|including deposit|after tax|balance"
        )
    )
    daily = req.has("per day|daily rate")
    requested = [k for k, (pattern, _) in _KINDS.items() if req.has(pattern)]
    total = req.has("total|combined|sum|plus|altogether")
    # Do not silently drop one term of a requested combination.
    if req.has("plus|including|as well as|together|with") or "and" in req.parts[1:] or "+" in req.raw:
        require(len(requested) >= 2 and not daily)
    if not requested:
        require(total and req.has("charges?|fees?"))
        pairs = [
            (name, r)
            for r in rows
            for name, (_, keys) in _KINDS.items()
            if label(str(r.pick("charge_kind", "charge_type"))) in keys
        ]
        require(len(pairs) == len(rows))
    else:
        pairs = []
        for name in requested:
            keys = _KINDS[name][1]
            matches = [r for r in rows if label(str(r.pick("charge_kind", "charge_type"))) in keys]
            require(matches)
            pairs.extend((name, r) for r in matches)
    require(
        not req.has(
            "except|excluding|express|delivery|damage|shipping|extra|advance|convenience|cancel|compensation|plus any"
        )
    )
    charged = []
    lines = []
    for name, row in pairs:
        amt = _amount(row, data, "amount", "amount_inr", "amount_paise", "amount_cents", "charge_amount")
        waived = row.pick("is_waived", "waived") if row.has("is_waived", "waived") else False
        require(isinstance(waived, bool))
        if req.has("waived"):
            require(row.has("is_waived", "waived"))
        lines.append(
            f"{name.capitalize()} {amt}"
            + (" (waived)" if waived else " (not waived)" if req.has("waived") else "")
        )
        charged.append(ledger.Amount(Decimal(0), amt.currency) if waived else amt)
    cost = ledger.sum_of(charged)
    if daily:
        require(len(requested) == 1 and requested[0] == "base rental")
        n = number(order.header.pick("quoted_days", "rental_days_quoted", "days_quoted"))
        require(n > 0 and int(n) == n)
        per = cost.value / n
        require(per == per.quantize(Decimal("0.01")))
        lines.append(
            f"Over {qty(n)} quoted days, the base rental works out to {money(per, cost.currency)} per day"
        )
        linked = data.related(order.header, "offer")
        if linked and (item := one(linked)).has("listed_rate"):
            listed = _amount(item, data, "listed_rate")
            lines.append(f"The current listed rate for {text(item.get('name'))} is {listed}")
    elif len(lines) > 1 or any("(waived)" in line for line in lines):
        lines.append(f"Total after waivers {cost}")
    return lines


async def report(conn, order):
    data, header, req = order.data, order.header, order.req
    if header.kind != "order" or not header.has(
        "quoted_days", "rental_days_quoted", "days_quoted", "gear_tag", "rental_ref"
    ):
        return None
    if req.has("actual|actually|planned|scheduled") and req.has(
        "return|returned|drop off|pickup|pick up|start|end"
    ):
        pickup = req.has("pickup|pick up|start")
        require(not (pickup and req.has("return|returned|drop off|end")))
        kind = "actual" if req.has("actual|actually") else "planned"
        require(not req.has("late|delay|difference|duration|long|earlier|both"))
        field = kind + ("_from" if pickup else "_to")
        if header.has(field):
            stamp = ledger.render_date(data, header.pick(field))
            return reply(f"{order.title}. The {kind} {'pickup' if pickup else 'return'} was {stamp}")
    lines = []
    if req.has("deposit|released|inspection|condition|missing parts?|damage"):
        require(
            not req.has(
                "release my|release the|please release|give me|change|replace|dispute|confirm release|status of booking"
            )
        )
        await data.children(conn, [header], "event")
        rows = data.related(header, "event", parents=False)
        if req.has("deposit|released"):
            lines = _deposit(data, rows, req)
        else:
            lines = _inspection(data, rows, req)
    elif any(req.has(pattern) for pattern, _ in _KINDS.values()) or req.has(
        "total charges?|total fees?"
    ):
        relevant = any(
            e.parent == header.oid
            and data.shapes[e.child].kind == "line"
            and data.shapes[e.child].fields.keys() & {"charge_kind", "charge_type"}
            for e in data.edges
        )
        if not relevant:
            return None
        await data.children(conn, [header], "line")
        lines = _charges(order)
    if lines:
        return reply(order.title + ". " + ". ".join(lines))
    return None
