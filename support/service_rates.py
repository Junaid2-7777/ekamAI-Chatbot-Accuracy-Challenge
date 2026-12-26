"""Metered services, standard or express turnaround, and serviced localities.

Billing units and zone charges have different grains. A historical charge
is decided by its receipt, even if the published rate later changed.
"""

import re
from decimal import ROUND_CEILING

from support import ledger, order_items, policy, relevance, units
from support.evidence import clock, money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import Offer, add_sites, site_label
from support.matching import Index
from support.ranges import bounds, within

_SPEED = ("express_surcharge", "express_fee", "rush_surcharge", "priority_surcharge")
_NORMAL = ("standard_turnaround_hours", "turnaround_hours", "regular_turnaround_hours")
_FAST = ("express_turnaround_hours", "rush_turnaround_hours", "priority_turnaround_hours")
_CUTOFF = ("express_cutoff", "express_cutoff_time", "rush_cutoff", "express_cut_off")
_AREA = ("locality", "locality_name", "zone_name", "neighbourhood", "area_name")
_WINDOW = ("delivery_window_hours", "delivery_hours", "estimated_delivery_hours")
_SLOT = ("pickup_slot", "pickup_window", "pickup_time_window")
_ZONE_FEE = ("zone_surcharge", "locality_surcharge", "area_surcharge", "zone_fee")
_OFFERED = ("is_serviced", "is_serviceable", "is_covered", "is_supported", "is_active")


def _rated(s):
    return (
        s.kind == "offer"
        and s.candidates("basis")
        and s.candidates("price")
        and s.fields.keys() & set(_NORMAL + _SPEED)
    )


def _zone(s):
    return (
        s.kind in {"site", "offer"}
        and s.fields.keys() & set(_AREA)
        and s.fields.keys() & set(_ZONE_FEE)
        and s.fields.keys() & set(_SLOT + _WINDOW)
    )


def supports(data):
    return any(_rated(s) or _zone(s) for s in data.shapes.values())


def _cutoff(data, req):
    if not req.has(r"express|rush") or not req.has("cut ?off|last pickup|latest time|time limit"):
        return None
    sites = data.rows("site")
    if not any(site.has(*_CUTOFF) for site in sites):
        return None
    require(not req.has(r"\d|sunday|today|tomorrow|weekend|yesterday|before|after|am|pm|still|can i"))
    ix = Index()
    add_sites(ix, sites)
    hits, frame = ix.search(req, req.frame("catalog", "hours"))
    require(hits.keys() & {"city", "place"})
    require(
        not list(
            relevance.unbound(
                data,
                req,
                hits,
                {
                    "time",
                    "cutoff",
                    "cut",
                    "off",
                    "express",
                    "rush",
                    "last",
                    "pickup",
                    "latest",
                    "limit",
                    "s",
                },
            )
        )
    )
    r = one(
        r
        for i, r in enumerate(sites)
        if all(i in hits[k].values for k in hits.keys() & {"city", "place"})
    )
    require(r.active())
    return reply(f"The express cutoff at {site_label(r)} is {clock(r.pick(*_CUTOFF))}"), frame.switch(
        "catalog", "hours"
    )


def _aliases(ix, offers):
    for i, o in enumerate(offers):
        for title in (o.get("name"), o.pick("short_name", "short_label"), o.get("code")):
            if not title:
                continue
            # A billing unit carries no service identity ("and per kg?").
            title = re.sub(
                r"\s+per (?:pieces?|kg|kilograms?|items?|units?|pair|garments?)\b",
                "",
                str(title),
                flags=re.I,
            )
            ix.add(i, "service", title)
            if "&" in str(title):
                ix.add(i, "service", str(title).replace("&", " and "))
        # The short and full form may differ only by '&' and the rate unit.
        short = tokens(str(o.pick("short_name", "short_label") or ""))
        name = str(o.get("name") or "")
        if "&" in name and len(short) == 2 and all(w in tokens(name) for w in short):
            ix.add(i, "service", " and ".join(short), exact=True)
        for v in (o.get("name"), o.pick("short_name")):
            if v and (m := re.fullmatch(r"(.+) (wash|clean|polish)(?: per .*)?", str(v), re.I)):
                ix.add(i, "service", f"{m[2]} {m[1]}")


def _zones(data, req, offers):
    rows = [r for r in data.rows("site", "offer") if _zone(r.shape)]
    if not rows:
        return None
    if req.prior.topic != "zones" and not req.has(
        "zone|zones|surcharge|locality|serviceable|serviced|delivery window|pickup slot|pick up slot"
    ):
        return None
    ix = Index()
    for i, r in enumerate(rows):
        ix.add(i, "zone", r.pick(*_AREA))
        ix.add(i, "zone", r.get("code"))
    _aliases(ix, offers)
    hits, frame = ix.search(req, req.frame("zones", "list"))
    if not hits.get("zone") and not req.has("zones|localities|which areas|where|kaunse"):
        return None
    if "service" in hits:
        require(all(offers[i].active() for i in hits["service"].values))
    allowed = set(
        "delivery window time zone localities area served serviceable serviced pickup slot morning afternoon evening night surcharge jahan mile batao kaunse charge s express".split()
    )
    require(not list(relevance.unbound(data, req, hits, allowed)))
    require(
        not req.has(
            r"tomorrow|aaj|today|late|before|after|express|weekend|exact time|book|from|until|earliest|cheapest|except|without|not|nahi"
        )
    )
    period = next((p for p in ("morning", "afternoon", "evening", "night") if req.has(p)), None)
    if period is None and "zone" not in hits:
        period = frame.get("period")
    scope = [r for i, r in enumerate(rows) if "zone" not in hits or i in hits["zone"].values]
    require(scope)
    result = []
    for row in scope:
        enabled = row.pick(*_OFFERED)
        require(isinstance(enabled, bool))
        title = text(row.pick(*_AREA))
        sites = data.related(row, "site")
        if not enabled or (sites and not one(sites).active()):
            if len(scope) == 1:
                return reply(f"{title} is not currently serviced"), frame
            continue
        slot = text(row.pick(*_SLOT)) if row.has(*_SLOT) else None
        if period:
            require(slot and re.search(r"\b(morning|afternoon|evening|night)\b", slot, re.I))
            if not re.search(rf"\b{period}\b", slot, re.I):
                continue
        if req.has("pickup|slot"):
            require(slot)
        line = title + (" has pickup " + slot if slot else " is serviced")
        if row.has(*_WINDOW):
            hours = number(row.pick(*_WINDOW))
            require(hours >= 0)
            line += f", a {qty(hours)}-hour delivery window"
        else:
            require(not req.has("window|delivery"))
        fee = money(number(row.pick(*_ZONE_FEE)), data.currency(row))
        result.append(line + f" and a {fee} zone surcharge")
    require(result)
    return reply(". ".join(sorted(result))), frame.edit(period=period)


def _rules(data, o):
    ids = {str(o.get("code") or "").casefold(), str(o.get("name") or "").casefold()}
    basis = units.basis(o)
    if basis:
        ids.update({basis, basis + " billing", "per " + basis})
    for r in data.rows("rule"):
        if not policy.current_rule(data, r) or not r.get("body"):
            continue
        scope = str(r.pick("applies_to", "offering_code", "service_code") or "all").strip().casefold()
        if scope in {"all", "any", "general", "*", "global"} or scope in ids:
            yield text(r.get("body"), 500)


def _billing(o, clauses, n, unit, below):
    # Flat price per quantity, optionally rounded and then subject to an explicit floor.
    minimum = (
        o.pick("minimum_billable_kg", "minimum_weight_kg", "min_billable_kg") if unit == "kg" else None
    )
    minimum = number(minimum) if minimum is not None else None
    step = None
    for clause in clauses:
        c = clause.casefold()
        if unit != "kg":
            continue
        if re.search(r"\b(?:less than|under|below|minimum)\b", c) and re.search(
            r"bill|charg|kilogram|\bkg\b", c
        ):
            rule = re.search(
                r"(?:below|less than|under) ([\w.]+) (?:kilograms?|kg) (?:are |will be )?(?:billed|charged) at (?:the )?([\w.]+) (?:kilograms?|kg) rate\.?$",
                c,
            )
            require(rule)
            low = as_number(rule[1])
            require(low and low == as_number(rule[2]) and minimum in {None, low})
            minimum = low
        if re.search(r"round\w* (?:up|down|to)", c):
            rule = re.search(r"rounded up to (?:the )?nearest ([\w.]+) (?:grams?|g)\b", c)
            require(rule)
            g = number(100) if rule[1] == "hundred" else as_number(rule[1])
            require(g and g > 0 and step in {None, g / 1000})
            step = g / 1000
    if step:
        n = (n / step).to_integral_value(rounding=ROUND_CEILING) * step
    if below:
        require(minimum and n == minimum)
    return max(minimum or 0, n), minimum


def _describe(data, o, req, quantity, express, turnaround, below):
    title = o.describe()
    basis = units.basis(o)
    require(basis)
    clauses = list(_rules(data, o))
    if not o.active():
        return f"{title} is not currently offered"
    if express:
        excluded = [
            c
            for c in clauses
            if re.search(
                r"(?:not eligible for|not available for|excluded from|cannot use|do not qualify for) (?:the )?(?:express|rush)",
                c,
                re.I,
            )
        ]
        if excluded:
            return one(excluded)
    unit = o.currency(data)
    price = o.price()
    prefix = f"{title} costs {money(price, unit)} per {basis}"
    if o.for_role("original") and (original := o.for_role("original").amount("original")) > price:
        prefix += f" (list {money(original, unit)})"
    speed = "express" if express else "standard"
    duration = o.pick(*(_FAST if express else _NORMAL))
    if turnaround:
        require(duration is not None)
        return f"{title} has a {qty(number(duration))}-hour {speed} turnaround"
    if quantity is None and not express:
        return prefix
    amount = number(quantity or 1)
    require(0 < amount <= 100000 and (basis in {"kg", "g", "litre", "metre"} or amount == int(amount)))
    n, minimum = _billing(o, clauses, amount, basis, below)
    if minimum and (n != amount or below):
        prefix += f". The minimum billable quantity is {qty(minimum)} {basis}"
    elif n != amount:
        prefix += f". The billable quantity rounds up to {qty(n)} {basis}"
    prefix += f". {qty(n)} × {money(price, unit)} = {money(n * price, unit)}"
    if express:
        extra = number(o.pick(*_SPEED))
        require(
            duration is not None and extra >= 0 and not req.has("per piece surcharge|per kg surcharge")
        )
        prefix += f". With the {money(extra, unit)} express surcharge, the total is {money(n * price + extra, unit)} ({qty(number(duration))} hours)"
        for clause in clauses:
            if re.search(r"express.*(?:cut.?off|only if|only when|subject to)", clause, re.I):
                prefix += ". " + clause
    return prefix


def quote(data, req):
    if not supports(data):
        return None
    if result := _cutoff(data, req):
        return result
    offers = [Offer((r,)) for r in data.rows("offer") if _rated(r.shape)]
    if result := _zones(data, req, offers):
        return result
    if (
        req.has("express|rush")
        and req.has("can i get|eligible|do you offer")
        and not req.has("fee|cost|price|how much")
    ):
        return None
    if not offers or req.has(
        "refund|cancel|late pickup|policy|rules|deposit|when|where|pickup time|opening|closing|branch"
    ):
        return None
    ix = Index()
    _aliases(ix, offers)
    frame = req.frame("service_rate", "price")
    hits, frame = ix.search(req, frame)
    if "service" not in hits:
        return None
    require(
        not req.has(
            "except|excluding|not|nahi|book|order it|delivery|tomorrow|today|already paid|paid|invoice"
        )
    )
    options = [offers[i] for i in hits["service"].values]
    limits = bounds(req.q, bare=True)
    positions = {i for h in hits.values() for i in h.positions}
    n, unit = units._qty(req, positions)
    if unit == "g":
        if n is not None:
            n /= 1000
        unit = "kg"
    if unit:
        options = [o for o in options if units.basis(o) == unit]
    weights = re.findall(r"\b\d+(?:\.\d+)? (?:kg|g|kilograms?|grams?)\b", req.q)
    require(len(weights) <= 1)
    below = bool(weights and req.has("se kam|less than|below|under"))
    if weights and limits:
        require(below and len(limits) == 1)
    elif limits:
        require(len({o.currency(data) for o in options}) == 1)
        options = [o for o in options if o.active() and within(o.price(), limits)]
    require(options)
    words = set(
        "standard regular normal express rush turnover turnaround time effective list rate surcharge charges per kg kilogram gram gm g wash ironed ironing piece shirts shirt garment pair item weights weighs only pay currently dry cleaned cleaning billed kaunse karwaun lagega agar usme karun kam ho below ready service s m".split()
    )
    words = {noun(w) for w in words} | {"am", "add"}
    for name in ("shirt", "piece", "garment", "item"):
        if req.has(rf"\d+ {name}s?") and all(units.basis(o) == "piece" for o in options):
            n = one({as_number(w) for w in req.parts if as_number(w) is not None})
    require(not list(relevance.unbound(data, req, hits, words)))
    changed = hits["service"].positions
    express = req.has("express|rush") or (
        not changed and frame.get("speed") == "express" and not req.has("standard|regular|normal")
    )
    if n is None and not changed and not req.has("per|each"):
        n = frame.get("units")
    if below and n is None:
        require(weights[0].endswith((" kg", " kilogram", " kilograms")))
        n = number(weights[0].split()[0])
    if n is None and not limits and req.has(r"\d+"):
        require(all(i in positions or not w.isdecimal() for i, w in enumerate(req.parts)))
    turnaround = req.has("turnaround|how long|ready in") and not req.has("price|rate|how much|cost")
    if n is not None or express or turnaround:
        require(len(options) == 1)
    result = [_describe(data, o, req, n, express, turnaround, below) for o in options]
    return reply(". ".join(sorted(set(result)))), frame.edit(
        speed="express" if express else "standard", units=n
    )


async def receipt(conn, purchase):
    data, header, req = purchase.data, purchase.header, purchase.req
    if (
        not supports(data)
        or header.kind != "order"
        or not req.has(
            "itemi[zs]ed|breakdown|finally pay|total payable|is it settled|how much did i pay"
        )
    ):
        return None
    await data.children(conn, [header], "event", "line")
    records = [
        r
        for r in data.related(header, "event", parents=False)
        if r.has("is_settled") and r.has("total_payable")
    ]
    if not records:
        return None
    bill = one(records)
    settled = bill.pick("is_settled")
    require(isinstance(settled, bool))
    total = ledger.amount(data, bill, "payable")
    require(total)
    lines = []
    if req.has("itemi[zs]ed|breakdown"):
        items = [order_items.describe(purchase, r) for r in purchase.lines()]
        require(items and all(i.extended for i in items))
        lines.extend(sorted(i.phrase for i in items))
        subtotal = ledger.sum_of(i.extended for i in items)
        recorded = ledger.amount(data, bill, "base")
        require(subtotal == recorded and total.currency == subtotal.currency)
        calculated = subtotal.value
        lines.append(f"Subtotal {subtotal}")
        for key in ("zone_surcharge", "express_fee", "tax_amount", "discount_amount"):
            if bill.has(key):
                amount = number(bill.pick(key))
                if amount:
                    require(amount >= 0)
                    calculated += amount * (-1 if key == "discount_amount" else 1)
                    lines.append(
                        key.replace("_", " ").capitalize() + " " + money(amount, total.currency)
                    )
        require(calculated == total.value)
    if req.has("status|state"):
        lines.insert(0, f"{purchase.title} is {text(header.get('state')).replace('_', ' ')}")
    lines.append(
        f"The receipt total is {total}" + (" and is settled" if settled else " and is marked unsettled")
    )
    return reply(". ".join(lines))
