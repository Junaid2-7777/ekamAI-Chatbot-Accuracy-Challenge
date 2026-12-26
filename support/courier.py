"""Shipment terms, declared weights, dated tracking and recorded freight.

A public tariff is not an invoice. In particular, never recompute a past
freight line from today's minima, COD rules or fuel percentage.
"""

import re
from decimal import ROUND_HALF_UP

from support import ledger, policy, relevance, terms, thresholds
from support.dialogue import Frame
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import add_sites, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within

_RATE = ledger.money_fields("base_rate_per_kg rate_per_kg base_freight_per_kg")
_MIN = ledger.money_fields("min_rate minimum_rate minimum_charge min_freight")
_MAX = ("max_weight_kg", "maximum_weight_kg", "weight_limit_kg")
_ETA = ("est_delivery_hours", "estimated_delivery_hours", "transit_hours")
_LABEL = ("tier_label", "tier_name", "service_label")
_CAP = ("daily_capacity_parcels", "parcels_per_day", "max_daily_parcels")
_SPECIAL = ("specializes_in", "specialises_in", "specialization")
_ALLOWED = ("allowed_tiers", "eligible_tiers", "permitted_tiers")
_PROHIBITED = ("is_prohibited", "prohibited", "is_banned")
_CATEGORY = ("category_label", "category_name", "item_category")
_FREIGHT = ledger.money_fields("freight_charges freight_charge base_freight")
_FUEL = ledger.money_fields("fuel_surcharge fuel_charge")
_TOTAL = ledger.money_fields("total_charges total_charge total_freight")
_REROUTE = ledger.money_fields("redirection_fee rerouting_charge diversion_fee")

_PUBLIC = {
    noun(w)
    for w in """
send sending sent ship courier package parcel consignment shipment rates fee amount weight kg kilogram heavy
estimated delivery hours signature required need require requires tier service calculate minimum maximum surcharge
fuel percentage charging s cod handling extra before after without add base min max per rate just applies allowed
allow permits carry include can permitted declaration value duty booking single limit attempt redirect redirection
free cost list each one charge ab usme ho to kitna wale want iska aur kha agr bhi do get currently right now may
delivery road air fragile tracking transit time
""".split()
}


def _tier(shape):
    return shape.kind in {"offer", "tariff"} and all(
        shape.fields.keys() & set(k) for k in (_RATE, _MIN, _MAX, _LABEL)
    )


def supported(data):
    return any(_tier(s) for s in data.shapes.values())


def _single(data, role):
    val = number(one(terms.values(data, role)))
    require(val >= 0)
    return val


def _fuel(data):
    rate = _single(data, "fuel")
    require(rate <= 100)
    return rate


def _office(data, req):
    if not req.has("office|offices|depot|drop|dropping|pickup point|branch|handling capacity"):
        return None
    sites = data.rows("site")
    ix = Index()
    add_sites(ix, sites)
    hits, frame = ix.search(req, req.frame("office", "list"))
    extra = {
        noun(w)
        for w in "pickup drop dropping off handle handling fragile specialise specialize express daily capacity parcel depot centre office s point currently".split()
    }
    require(not list(relevance.unbound(data, req, hits, extra)))
    require(
        not req.has(
            "tomorrow|not|where else|tonight|today|during|before|after|earliest|latest|besides|last|closing|when|time|what hour|holiday|call|phone|address"
        )
    )
    scope = [r for i, r in enumerate(sites) if all(i in hit.values for hit in hits.values())]
    specific = len(scope) == 1 and hits
    if specific and not one(scope).active():
        r = one(scope)
        detail = str(r.pick(*_SPECIAL) or "")
        why = (
            f" ({text(detail)})"
            if re.fullmatch(
                "temporarily closed (?:for|due to) (?:renovation|maintenance|repairs)", detail, re.I
            )
            else ""
        )
        return reply(f"No. {site_label(r)} is inactive{why}"), frame
    require(not req.has("open|closed") or all(r.has("is_open") for r in scope))
    limits = bounds(req.q, "parcels?|packages?", equal=True)
    require(limits or not req.has(r"\d+"))
    matches = []
    for r in scope:
        if not r.active():
            continue
        if req.has("open|closed") and not r.pick("is_open"):
            if specific:
                return reply(f"{site_label(r)} is marked closed"), frame
            continue
        n = number(r.pick(*_CAP))
        require(n >= 0 and n == int(n))
        if not within(n, limits):
            continue
        description = text(r.pick(*_SPECIAL))
        if req.has("fragile|express"):
            require(not re.search(r"\b(?:no|not|except|excludes?)\b", description, re.I))
            if any(
                req.has(k) and not re.search(rf"\b{k}\b", description, re.I)
                for k in ("fragile", "express")
            ):
                continue
        code = text(r.get("code"))
        matches.append(
            f"{site_label(r)} ({code}) handles up to {qty(n)} parcels daily. Listed services include {description}"
        )
    require(matches)
    return reply(". ".join(sorted(matches))), frame


def _route(data, req, tiers):
    if not (
        req.has("to|se|from")
        and req.has("delivery|promis\\w*|guarantee\\w*|penalty|days?|how long|take|transit")
    ):
        return None
    rows = [r for r in data.rows("calendar") if r.has("origin_city") and r.has("destination_city")]
    if not rows:
        return None
    matches = []
    for row in rows:
        start, end = (" ".join(tokens(str(row.pick(k)))) for k in ("origin_city", "destination_city"))
        pattern = rf"\b(?:(?:from )?{re.escape(start)} (?:to|se) {re.escape(end)}|to {re.escape(end)} from {re.escape(start)})\b"
        if m := re.search(pattern, req.q):
            matches.append((len(m[0]), m[0], row))
    require(matches)
    longest = max(n for n, _, _ in matches)
    route = one({match for n, match, _ in matches if n == longest})
    ix = Index()
    for i, r in enumerate(tiers):
        ix.add(i, "tier", r.pick(*_LABEL))
        code = str(r.get("code") or "")
        if len(code) > 1:
            ix.add(i, "tier", code, exact=True)
        elif code:
            ix.add(i, "tier", f"tier {code}", exact=True)
    ix.add(0, "route", route, exact=True)
    hits, _ = ix.search(req, Frame())
    extra = {
        noun(s)
        for s in "promised promise guaranteed guarantee penalty date time range long transit route window deadline late delivery delayed applies".split()
    }
    require("route" in hits and not list(relevance.unbound(data, req, hits, extra)))
    require(
        not req.has(
            "exact|my|today|tomorrow|next|before|after|paid|already|why|cost|how much will|cheapest|insured|fee|tracking|weight|kg"
        )
    )
    selected = {
        r for i, r in enumerate(tiers) if r.active() and ("tier" not in hits or i in hits["tier"].values)
    }
    lines = []
    for _, match, row in matches:
        if match != route or not policy.current_rule(data, row):
            continue
        tier = one(p for k in ("offer", "tariff") for p in data.related(row, k) if _tier(p.shape))
        if tier not in selected:
            continue
        low = number(row.pick("promised_days_min", "min_delivery_days"))
        high = number(row.pick("promised_days_max", "max_delivery_days"))
        guaranteed = row.pick("is_guaranteed", "guaranteed")
        require(0 <= low <= high and isinstance(guaranteed, bool))
        line = f"{text(tier.pick(*_LABEL))} from {text(row.pick('origin_city'))} to {text(row.pick('destination_city'))} takes {qty(low)} to {qty(high)} days"
        line += " (guaranteed)" if guaranteed else " (estimate, not guaranteed)"
        if req.has("penalty"):
            line += ". Listed penalty " + str(
                ledger.price_of(row, data, ledger.money_fields("penalty delay_penalty"))
            )
        lines.append(line)
    require(lines)
    return reply(". ".join(sorted(lines))), Frame("policy", "route")


def _index(tiers, limits):
    ix = Index()
    for i, r in enumerate(tiers):
        ix.add(i, "tier", r.pick(*_LABEL))
        code = str(r.get("code") or "")
        if len(code) > 1:
            ix.add(i, "tier", code, exact=True)
        elif code:
            ix.add(i, "tier", f"tier {code}", exact=True)
    for i, r in enumerate(limits):
        ix.add(i, "cargo", r.pick(*_CATEGORY))
        # Allow product names in a public category definition, but no
        # guess from an arbitrary intersecting adjective ("live", "small").
        words = tokens(str(r.pick("description") or ""))
        for term in (
            "power banks",
            "lithium ion cells",
            "cell phones",
            "mobile phones",
            "phones",
            "laptops",
            "tablets",
            "perfumes",
            "physical cash",
            "saplings",
        ):
            if f" {term} " in " " + " ".join(words) + " ":
                ix.add(i, "cargo", term, exact=True)
    return ix


def _rules(data, r, options):
    title = text(r.pick(*_CATEGORY))
    denied = r.pick(*_PROHIBITED)
    require(isinstance(denied, bool))
    if denied:
        return [], f"No. The carrier prohibits shipments in the {title} category"
    permit = {code.strip().casefold() for code in re.split("[,|;]", text(r.pick(*_ALLOWED), 500))}
    require(permit)
    result = [o for o in options if text(o.get("code")).casefold() in permit]
    note = f"Category {title}"
    if r.has("requires_declaration"):
        flag = r.pick("requires_declaration")
        require(isinstance(flag, bool))
        note += ", declaration required" if flag else ", no declaration required"
    if r.has(*ledger.money_fields("max_value maximum_value")):
        note += ", maximum value " + str(
            ledger.price_of(r, data, ledger.money_fields("max_value maximum_value"))
        )
    return result, note


def _describe(data, r):
    cost = ledger.price_of(r, data, _RATE)
    base = ledger.price_of(r, data, _MIN)
    require(cost.currency == base.currency)
    require(number(r.pick(*_MAX)) > 0)
    line = f"{text(r.pick(*_LABEL))} ({text(r.get('code'))}) costs {cost} per kg, minimum {base}, maximum {qty(number(r.pick(*_MAX)))} kg per parcel"
    if r.has(*_ETA):
        require(number(r.pick(*_ETA)) >= 0)
        line += f", estimated {qty(number(r.pick(*_ETA)))} hours"
    if r.has("requires_signature"):
        flag = r.pick("requires_signature")
        require(isinstance(flag, bool))
        line += ", signature required" if flag else ", no signature required"
    return line


def _estimate(data, req, frame, tier):
    k = number(frame.get("parcels", "1"))
    require(k > 0 and k == int(k) and k <= 100000)
    minimum = ledger.price_of(tier, data, _MIN)
    rate = ledger.price_of(tier, data, _RATE)
    unit = rate.currency
    require(minimum.currency == unit)
    if frame.get("weight"):
        w = number(frame.get("weight"))
        charge = max(minimum.value, w * rate.value)
        line = f"At {qty(w)} kg per parcel, {rate} per kg with a minimum of {minimum} gives {money(charge, unit)} each"
    else:
        require(frame.get("at_min"))
        charge = minimum.value
        line = f"At the minimum rate of {minimum} per parcel"
    total = k * charge
    line = f"{text(tier.pick(*_LABEL))}. {line}, {qty(k)} × {money(charge, unit)} = {money(total, unit)} before surcharges"
    if req.has("fuel|with surcharge|including surcharge") and not req.has("before|without"):
        frame = frame.edit(fuel=1)
    if req.has("before|without"):
        frame = frame.edit(fuel=None)
    if frame.get("fuel"):
        pct = _fuel(data)
        extra = (total * pct / 100).quantize(number("0.01"), rounding=ROUND_HALF_UP)
        total += extra
        line += f". Fuel at {qty(pct)}% adds {money(extra, unit)} for a total of {money(total, unit)}"
    if req.has("cod|cash on delivery"):
        charge = _single(data, "cod")
        line += f". One COD handling fee adds {money(charge, unit)}, bringing the total to {money(total + charge, unit)}"
    return reply(line), frame


def resolve(data, req):
    if req.has(
        "exact|my booking|track|status|will.*arrive|arrival|late fee|delay claim|damage|insured|insurance|missing|lost|already|refund|cancel|collect it|send it|courier it"
    ):
        return None
    tiers = [r for r in data.rows("offer", "tariff") if _tier(r.shape)]
    if not tiers:
        return None
    if office := _office(data, req):
        return office
    if window := _route(data, req, tiers):
        return window
    currency = data.currency()
    thresholds.currency_check(req, currency)
    if req.has("redirection|redirections") and req.has("attempts?|free"):
        require(req.has("how many|number|limit|kitna") and not req.has("this|my|already|left|remaining"))
        count = _single(data, "redirections")
        require(count == int(count))
        return reply(
            f"There are {qty(count)} free redirection attempts per booking"
            if count != 1
            else "There is 1 free redirection attempt per booking"
        ), Frame("policy", "redirections")
    if (
        req.has("weight|weighs?|kg")
        and req.has("over|more than|above|absolute maximum")
        and not req.has("tier|cheapest|rate|price")
    ):
        maximum = _single(data, "parcel_limit")
        require(all(number(r.pick(*_MAX)) <= maximum for r in tiers if r.active()))
        amounts = re.findall(r"\b([\d.]+) kg\b", req.q)
        if amounts:
            require(number(one(amounts)) >= maximum)
        return reply(
            f"The maximum per parcel is {qty(maximum)} kg. Anything heavier cannot be sent as one parcel"
        ), Frame("policy", "max_weight")
    if (
        req.has("fuel")
        and req.has("percentage|rate|percent|how much")
        and not req.has("total|add|with|before|parcel")
    ):
        require(not req.has(r"\d+|tomorrow|last|when|inclusive|including|instead"))
        return reply(f"The current fuel surcharge is {qty(_fuel(data))}%"), Frame("policy", "fuel")
    restrictions = [
        r
        for r in data.rows("rule")
        if r.has(*_ALLOWED) and r.has(*_PROHIBITED) and policy.current_rule(data, r)
    ]
    ix = _index(tiers, restrictions)
    current, _ = ix.search(req, Frame())
    if not current and req.prior.topic != "freight" and not req.has("tiers?|per kg|parcels?"):
        return None
    frame = req.frame("freight", "list")
    if current or req.has("which tier|all tiers|all delivery tiers"):
        frame = Frame("freight")
    hits, frame = ix.search(req, frame)
    require(not list(relevance.unbound(data, req, hits, _PUBLIC)))
    require(
        not req.has(
            "not|except|other than|now send|go ahead|already|their|why|collect|change|only if|excluding|next|tomorrow|discount|first|last|from|where|both|today|when|earliest"
        )
    )
    weights = re.findall(r"\b(\d+(?:\.\d+)?) (?:kg|kilograms?)\b", req.q)
    pieces = re.findall(r"\b(\w+) (?:parcels?|packages?|shipments?)\b", req.q)
    counts = [n for w in pieces if (n := as_number(w)) is not None]
    if weights:
        require(not counts or (len(counts) == 1 and (counts[0] == 1 or req.has("each|per parcel"))))
        require(number(one(weights)) > 0)
        frame = frame.edit(weight=one(weights))
    if counts:
        frame = frame.edit(parcels=one(counts))
    if req.has("minimum rate|min rate|at the minimum"):
        frame = frame.edit(at_min=1)
    if req.has("cheapest|lowest|least expensive"):
        frame = frame.edit(cheapest=1)
    if limit := bounds(req.q, bare=True):
        require(not weights)
        frame = frame.edit(budget=pack(limit))
    options = [
        r for i, r in enumerate(tiers) if r.active() and ("tier" not in hits or i in hits["tier"].values)
    ]
    require(options)
    note = ""
    if "cargo" in hits:
        rule = one(restrictions[i] for i in hits["cargo"].values)
        options, note = _rules(data, rule, options)
        if not options:
            return reply(
                note if rule.pick(*_PROHIBITED) else f"No. {note}. This tier is not listed as permitted"
            ), frame
    elif req.has("send|allow|permits?|permitted|can i") and not (
        frame.get("parcels") or frame.get("weight")
    ):
        raise Missing()
    if frame.get("weight"):
        weight = number(frame.get("weight"))
        options = [r for r in options if number(r.pick(*_MAX)) >= weight]
    budget = unpack(frame.get("budget", ""))

    def rate(r):
        return ledger.price_of(r, data, _RATE)

    if options and (budget or frame.get("cheapest")):
        require(len({rate(r).currency for r in options}) == 1)
        options = [r for r in options if within(rate(r).value, budget)]
        if frame.get("cheapest") and options:
            price = min(rate(r).value for r in options)
            options = [r for r in options if rate(r).value == price]
    if not options:
        return reply("No available tier meets the weight and rate limits"), frame
    if req.has("time|how long|hours?|estimate|estimated"):
        require(all(r.has(*_ETA) for r in options))
    if req.has("signature"):
        require(all(r.has("requires_signature") for r in options))
    if (frame.get("parcels") and frame.get("at_min")) or (
        frame.get("weight") and req.has("cost|total|freight|how much|kitna|add|surcharge|cod")
    ):
        require(not note)
        return _estimate(data, req, frame, one(options))
    require(not req.has("total|cod|surcharge|fuel|plus|before") and not frame.get("parcels"))
    return reply(
        ". ".join(([note] if note else []) + sorted(_describe(data, r) for r in options))
    ), frame


async def booking(conn, purchase):
    from support.time_math import punctuality

    data, req, row = purchase.data, purchase.req, purchase.header
    if not supported(data) or not row.has(*_FREIGHT) or not row.has(*_TOTAL):
        return None
    if req.has(
        "refund|cancel|change|redirect it|reschedule|send it|where|exact time|will|why|update|later|delay reason|my address|today|tomorrow|next|claim|pay now|cod collection|delivery address|proof"
    ):
        return None
    if not req.has(
        "status|paid|total|charge|charges|freight|cod|fuel|premium|tier|weight|weigh|deliver|delivered|redirection|actual|pickup|picked up|late|insurance|insured|value"
    ):
        return None
    state = text(row.get("state")).replace("_", " ")
    lines = [f"{purchase.title} is {state}"]
    if req.has("tier|service type"):
        tier = one(t for k in ("offer", "tariff") for t in data.related(row, k) if _tier(t.shape))
        lines.append(f"Delivery tier {text(tier.pick(*_LABEL))}")
    if req.has("weight|weigh|weighed"):
        declared = number(row.pick("declared_weight_kg"))
        line = f"Declared weight {qty(declared)} kg"
        if row.pick("actual_weight_kg") is not None:
            line += f", actual weight {qty(number(row.pick('actual_weight_kg')))} kg"
        else:
            require(req.has("declared") and not req.has("actual"))
        lines.append(line)
    if req.has("value"):
        lines.append(
            "Declared value " + str(ledger.price_of(row, data, ledger.money_fields("declared_value")))
        )
    if req.has("total|paid|freight|charge|charges|cod|fuel|insurance|insured|premium") and not req.has(
        "redirection"
    ):
        total = ledger.price_of(row, data, _TOTAL)
        base = ledger.price_of(row, data, _FREIGHT)
        fuel = ledger.price_of(row, data, _FUEL)
        require(total.currency == base.currency == fuel.currency)
        lines.append(f"Recorded total charges {total}. Freight {base} and fuel surcharge {fuel}")
        if row.has("is_cod"):
            cod = row.pick("is_cod")
            require(isinstance(cod, bool))
            if cod:
                lines.append(
                    "COD amount " + str(ledger.price_of(row, data, ledger.money_fields("cod_amount")))
                )
            else:
                lines.append("No COD")
        else:
            require(not req.has("cod"))
        if row.has("is_insured"):
            insured = row.pick("is_insured")
            require(isinstance(insured, bool))
            if insured:
                lines.append(
                    "Insurance premium listed separately at "
                    + str(ledger.price_of(row, data, ledger.money_fields("insurance_premium")))
                )
            else:
                lines.append("Not insured")
        else:
            require(not req.has("insured|insurance|premium"))
        if req.has("paid|did i pay|was i charged") and not ledger.payment_state(row):
            lines.append("Payment is not confirmed by the charge record")
    if req.has("redirection|redirected|deliver|delivered|pickup|picked up|late") or (
        req.has("actual|when") and not req.has("weight")
    ):
        await data.children(conn, [row], "event")
        events = data.related(row, "event", parents=False)
        if req.has("redirection|redirected"):
            change = one(e for e in events if e.has(*_REROUTE))
            approved = change.pick("is_approved", "approved")
            require(isinstance(approved, bool))
            date = ledger.render_date(data, change.pick("requested_at", "request_time"))
            start = text(change.pick("original_city", "from_city"))
            end = text(change.pick("new_city", "to_city"))
            fee = ledger.price_of(change, data, _REROUTE)
            lines.append(
                f"The redirection from {start} to {end}, requested {date}, was {'approved' if approved else 'not approved'}. Listed redirection fee {fee}"
            )
        else:
            pickup = req.has("pickup|picked up")
            allowed = (
                {"pickup", "picked_up"} if pickup else {"delivery", "delivered", "delivery_complete"}
            )
            event = one(
                e for e in events if str(e.pick("event_type", "event_name")).casefold() in allowed
            )
            planned = event.pick("planned_at", "scheduled_at")
            actual = event.pick("actual_at", "occurred_at")
            if not pickup:
                require(state.casefold() in {"delivered", "complete", "completed"})
            line = ("Picked up" if pickup else "Delivered") + " " + ledger.render_date(data, actual)
            if planned:
                line += f". Planned {ledger.render_date(data, planned)} ({punctuality(planned, actual)})"
            else:
                require(not req.has("planned|late|on time|delay"))
            lines.append(line)
    require(len(lines) > 1 or req.has("status"))
    return reply(". ".join(lines))
