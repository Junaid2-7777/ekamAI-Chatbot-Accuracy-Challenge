"""Venue layout, included equipment and add-on applicability.

A hall can have several seating capacities and some layouts have their own
setup and equipment terms. An included item is distinct from one offered
separately. Historical charges come from the booking.
"""

import re
from dataclasses import replace

from support import ledger, policy, relevance, terms, thresholds, time_math
from support.dialogue import Frame
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.matching import Index
from support.ranges import bounds, pack, unpack, within

_RENT = ledger.money_fields("base_rent_numeric base_rent base_rental hall_rent base_rental_fee")
_HALL = ("hall_id", "hall_code", "venue_id", "venue_code")
_LAYOUT = ("layout_name", "arrangement_name", "seating_style")
_ADDON = ("addon_name", "add_on_name", "extra_name")
_APPLIES = ("applicable_halls", "eligible_halls", "available_at_halls", "applicable_venues")
_LOCATION = ("branch_location", "area", "locality", "venue_location")
_CHAIR = ledger.money_fields("extra_chair_charge extra_chair_fee additional_chair_price")
_STYLE = {
    "theatre": ("max_guests_theatre", "max_guests_theater", "theatre_capacity", "theater_capacity"),
    "banquet": ("max_guests_banquet", "banquet_capacity"),
    "classroom": ("max_guests_classroom", "classroom_capacity"),
    "boardroom": ("max_guests_boardroom", "boardroom_capacity"),
}
_ALLOW = {
    noun(t)
    for t in """
hall place venue branch location area style seating layout size arrangements accommodate fit seat guests people
banquet theatre theater classroom boardroom extra additional chair capacity max ac air conditioned conditioning furnished
included include includes furnished linen available projector stage parking space slot setup set up hour time
rent rental base square foot feet sq ft sqft room cover hai bhi mila milega nahi na diya gaya hai usme
active add addon on decor event work works available offered gst tax laga lagega uspe final option
cheaper total each per counter unit price kitna un dono me s merko for that yes ho jaye saath
""".split()
}


def _hall(s):
    return s.kind == "site" and s.fields.keys() & set(_RENT) and s.fields.keys() & set(_HALL)


def supported(data):
    return any(_hall(s) for s in data.shapes.values())


def _data(data):
    halls = [r for r in data.rows("site") if _hall(r.shape)]
    layouts = [r for r in data.rows("site", "offer") if r.has(*_LAYOUT) and r.has(*_HALL)]
    extras = [r for r in data.rows("offer") if r.has(*_ADDON) and r.has(*_APPLIES)]
    ix = Index()
    for i, h in enumerate(halls):
        ix.add(i, "hall", h.get("name"))
        ix.add(i, "hall", h.pick(*_HALL), exact=True)
        locality = str(h.pick(*_LOCATION) or "")
        if locality:
            ix.add(i, "area", locality, exact=True)
            for loc in re.split(r"[(),]", locality):
                if loc.strip():
                    ix.add(i, "area", loc.strip(), exact=True)
        ix.add(i, "area", h.get("city"), exact=True)
    for i, layout in enumerate(layouts):
        ix.add(i, "arrangement", layout.pick(*_LAYOUT), exact=True)
        ix.add(i, "arrangement", layout.pick("layout_id", "layout_code"), exact=True)
    for i, r in enumerate(extras):
        ix.add(i, "addon", r.pick(*_ADDON))
        ix.add(i, "addon", r.get("code"), exact=True)
        ix.add(i, "group", r.get("category"), exact=True)
    return ix, halls, layouts, extras


def _title(h):
    name = text(h.get("name"))
    if area := h.pick(*_LOCATION):
        name += f" ({text(area)})"
    return name


def _flag(r, key):
    value = r.pick(*key.split())
    require(isinstance(value, bool))
    return value


def _match(rows, hits, roles):
    return [
        r
        for i, r in enumerate(rows)
        if all(i in hits[k].values for k in hits.keys() & set(roles.split()))
    ]


def _details(data, req, h, layout, style, capacity):
    title = _title(h)
    facts = []
    if req.has("rent|rental|price|base fee|cost") and not req.has("chair|parking|equipment"):
        facts.append(f"Base rent {ledger.price_of(h, data, _RENT)}")
    if req.has("area|square feet|sq ft|sqft"):
        facts.append(f"Area {qty(number(h.pick('total_area_sqft', 'area_sqft')))} sq ft")
    if req.has("ac|air conditioned|air conditioning"):
        facts.append(
            "AC furnished" if _flag(h, "ac_furnished has_ac air_conditioned") else "Not AC furnished"
        )
    if req.has("projector"):
        facts.append(
            "A projector is included"
            if _flag(h, "projector_included includes_projector")
            else "A projector is not included"
        )
    if req.has("stage"):
        facts.append(
            "A stage is available" if _flag(h, "stage_available has_stage") else "No stage is available"
        )
    if req.has("parking"):
        require(not req.has("charge|cost|extra|how much|free|fee"))
        facts.append(f"{qty(number(h.pick('parking_slots', 'parking_spaces')))} parking spaces")
    if capacity is not None:
        facts.append(f"{style.capitalize()} capacity {qty(capacity)}")
    if layout:
        title += " — " + text(layout.pick(*_LAYOUT))
        if req.has("linen"):
            facts.append(
                "Linen is included"
                if _flag(layout, "linen_included includes_linen")
                else "Linen is not included"
            )
        if req.has("chair|chairs"):
            charge = ledger.price_of(layout, data, _CHAIR)
            facts.append(f"{charge} per extra chair")
        if req.has("setup|set up"):
            facts.append(f"Setup takes {qty(number(layout.pick('setup_hours')))} hours")
        if req.has("capacity|maximum|seat|fit|people|guests") or not facts:
            n = number(layout.pick("max_capacity", "capacity", "seat_capacity"))
            require(capacity is None or capacity == n)
            facts.append(f"Layout capacity {qty(n)}")
    elif req.has("linen|chairs?|setup|set up"):
        raise Missing()
    require(facts or req.has("list|name|names|where|which|location|active"))
    return title + (". " + ". ".join(facts) if facts else "")


def _rooms(data, req, halls, layouts, ix, present):
    previous = req.prior.topic == "hall"
    frame = Frame("hall") if "hall" in present else req.frame("hall", "list")
    hits, frame = ix.search(req, frame)
    require(not list(relevance.unbound(data, req, hits, _ALLOW)))
    require(
        not req.has(
            "next|month|tomorrow|today|after|before|sunday|weekend|peak|not available|which.*without|book|including tax|gst|discount|price after|most|cheapest|first"
        )
    )
    candidates = _match(halls, hits, "hall area")
    styles = [k for k in _STYLE if req.has(k) or (k == "theatre" and req.has("theater"))]
    mode = one(styles) if styles else frame.get("style")
    frame = frame.edit(style=mode)
    spans = bounds(req.q, "guests?|people|participants?|persons?|pax|seat", equal=True)
    if spans:
        if req.has("fit|seat|accommodate|can .*hold|for") and not req.has("exactly|equal to"):
            spans = tuple(
                replace(s, limit=replace(s.limit, op="ge")) if s.limit.op == "eq" else s for s in spans
            )
        require(mode or "arrangement" in hits)
        frame = frame.edit(cap=pack(spans))
    else:
        require(not req.has(r"\d+") or "hall" in hits or "arrangement" in hits)
    constraints = unpack(frame.get("cap", ""))
    if not (hits or mode or req.has("hall|halls|venues?|layout")) and not previous:
        return None
    single = len(candidates) == 1 and "hall" in hits
    if single and not one(candidates).active():
        return reply(f"{_title(one(candidates))} is inactive"), frame
    result = []
    for hall in candidates:
        if not hall.active():
            continue
        if (
            req.has("ac|air conditioned|air conditioning")
            and not single
            and not _flag(hall, "ac_furnished air_conditioned has_ac")
        ):
            continue
        if (
            req.has("projector")
            and not single
            and not _flag(hall, "projector_included includes_projector")
        ):
            continue
        if req.has("stage") and not single and not _flag(hall, "stage_available has_stage"):
            continue
        capacity = None
        if mode and "arrangement" not in hits:
            capacity = number(hall.pick(*_STYLE[mode]))
            require(capacity >= 0 and capacity == int(capacity))
            if not within(capacity, constraints):
                if single:
                    return reply(f"No. {_title(hall)} has a {mode} capacity of {qty(capacity)}"), frame
                continue
        options = [None]
        if "arrangement" in hits or req.has("linen|chairs?|setup|set up|layout"):
            options = [
                r
                for r in _match(layouts, hits, "arrangement")
                if r.active() and one(data.related(r, "site")) is hall
            ]
            if mode and "arrangement" not in hits:
                options = [r for r in options if mode in str(r.pick(*_LAYOUT)).casefold()]
            if constraints:
                options = [
                    r for r in options if within(number(r.pick("max_capacity", "capacity")), constraints)
                ]
        result.extend(_details(data, req, hall, r, mode, capacity) for r in options)
    require(result)
    return reply(". ".join(sorted(result))), frame


def _policy(data, req, halls, hits):
    if not req.has("cancel|cancellation|penalty") or not req.has("day before"):
        return None
    lead = number(one(re.findall(r"\b(\d+) day before\b", req.q)))
    require(not req.has("less than|more than|next|after|within|pending|charged|was|already"))
    selected = one(_match(halls, hits, "hall area")) if "hall" in hits else None
    matches = []
    reductions = []
    for r in data.rows("rule"):
        if not (policy.current_rule(data, r) and r.get("body")):
            continue
        heading = str(r.get("heading") or "")
        body = policy.clause_text(r)
        if not re.search(r"cancell?ation", heading or body, re.I):
            continue
        scope = str(r.pick("applies_to") or "all").casefold()
        if scope in {"all", "all halls", "all venues", "*", "general"}:
            if m := re.fullmatch(
                r"cancellations made (\d+) to (\d+) days before the event date incur a (\d+(?:\.\d+)?) (?:percent|%) penalty on the total payable amount[.]?",
                body,
                re.I,
            ):
                if number(m[1]) <= lead <= number(m[2]):
                    matches.append((body, number(m[3])))
            elif m := re.fullmatch(
                r"cancellations made (more than|within) (\d+) days (?:before|of) the event date .+",
                body,
                re.I,
            ):
                if (lead > number(m[2])) == (m[1].casefold() == "more than"):
                    matches.append((body, None))
            else:
                raise Missing()
        else:
            require(selected)
            key = text(selected.pick(*_HALL)).casefold()
            if key not in re.split(r"[\s;,|]+", scope):
                require(
                    any(text(h.pick(*_HALL)).casefold() in re.split(r"[\s;,|]+", scope) for h in halls)
                )
                continue
            m = re.fullmatch(
                r"(?:exception. )?for bookings in (.+?), the penalty is reduced by (\d+(?:\.\d+)?) percentage points if the venue can be re.rented for the same date[.]?",
                body,
                re.I,
            )
            require(m and key in m[1].casefold())
            reductions.append(number(m[2]))
    body, pct = one(matches)
    if reductions and pct is not None:
        reduction = one(reductions)
        require(0 <= reduction <= pct <= 100)
        body += f" For {text(selected.get('name'))}, re-renting the same date reduces this by {qty(reduction)} percentage points, to {qty(pct - reduction)}% of the total payable"
    return reply(body), Frame("policy", "cancel")


def _extras(data, req, ix, halls, extras, present):
    frame = req.frame("venue_extra", "list")
    if "group" in present:
        frame = Frame("venue_extra", req.operation)
    elif "addon" in present:
        before, _ = ix.search(replace(req, parts=(), q=""), frame)
        prior_filters = before.keys() & {"addon", "group"}
        if prior_filters and not any(
            all(i in before[k].values for k in prior_filters) for i in present["addon"].values
        ):
            frame = Frame("venue_extra", req.operation)
        elif "addon" in before and not req.has(
            "uspe|those|that one|final|gst|tax|then|toh|instead|same"
        ):
            frame = Frame("venue_extra", req.operation)
    compare = req.has("of (?:those|the two)|un dono|dono me|among them")
    # A question about one add-on should not overwrite the filters used to
    # produce the comparison set. Re-evaluate both against the current rows.
    if compare:
        frame = frame.edit(focus=None)
    elif (focus := frame.get("focus")) and "addon" not in present and req.short:
        frame = frame.edit(match_addon=focus)
    hits, next_frame = ix.search(req, frame)
    require(not list(relevance.unbound(data, req, hits, _ALLOW)))
    require(
        not req.has(
            "other than|except|excluding|without|extra fee|next|tomorrow|date|month|charge me|book it|only at|discount"
        )
    )
    spans = bounds(req.q, bare=True)
    if spans:
        next_frame = next_frame.edit(budget=pack(spans))
    budget = unpack(next_frame.get("budget", ""))
    options = _match(extras, hits, "addon group")
    named = "addon" in hits and len(options) == 1
    if "hall" in hits or "area" in hits:
        selected = _match(halls, hits, "hall area")
        require(selected and all(h.active() for h in selected))
        together = len(selected) > 1 and req.has("both|and") and not req.has("or")
    else:
        selected = []
        together = False
    n = None
    if "addon" in present:
        at = min(hits["addon"].positions)
        if at and (v := as_number(req.parts[at - 1])) is not None and not spans:
            require(named and v == int(v) and 0 < v <= 10000)
            n = v
            next_frame = next_frame.edit(count=v)
    if n is None and not compare and next_frame.get("count"):
        n = number(next_frame.get("count"))
    if req.has("gst|tax"):
        next_frame = next_frame.edit(tax="conditional")
    if n is not None or next_frame.get("tax"):
        require(named)
    matches = []
    for item in options:
        title = text(item.pick(*_ADDON))
        if not item.active():
            if named:
                return reply(f"{title} is currently inactive and unavailable"), next_frame
            continue
        price = ledger.price_of(item, data, ledger.money_fields("unit_price price_per_unit rate"))
        thresholds.currency_check(req, price.currency)
        if not within(price.value, budget):
            continue
        if quoted := re.search(r"\b([\d,.]+) (?:each|per)", req.q):
            require(as_number(quoted[1]) == price.value)
        units = text(item.pick("unit_measure", "unit", "billing_unit")).replace("_", " ")
        body = f"{title} is active at {price} {units}"
        if selected:
            scope = text(item.pick(*_APPLIES)).casefold()
            codes = set(re.split(r"[\s;,|]+", scope))
            applicable = [
                h
                for h in selected
                if text(h.pick(*_HALL)).casefold() in codes or scope in {"all", "all halls", "*"}
            ]
            if not applicable or (together and len(applicable) != len(selected)):
                if named and len(selected) == 1:
                    require(any(text(h.pick(*_HALL)).casefold() in codes for h in halls))
                    return reply(
                        f"{title} is not listed for {text(one(selected).get('name'))}"
                    ), next_frame
                continue
            body += ". Available at " + ", ".join(text(h.get("name")) for h in applicable)
        if n is not None:
            body += (
                f". For {qty(n)} charges, {qty(n)} × {price} = {money(n * price.value, price.currency)}"
            )
        if next_frame.get("tax"):
            rate = terms.tax_rate(data)
            total = price.value * (n or 1)
            tax = total * rate / 100
            require(tax == tax.quantize(number("0.01")))
            body += f". If the venue rate of {qty(rate)}% GST applies, that adds {money(tax, price.currency)} for a total of {money(total + tax, price.currency)}. Please confirm tax on add-ons with the venue"
        if n and n > 1 and units == "per event":
            body += ". Please confirm multiple units for one event with the venue"
        matches.append((price, body))
    require(matches and len({p.currency for p, _ in matches}) == 1)
    matches.sort(key=lambda x: x[0].value)
    if req.has("cheapest|cheaper|sasta|lowest"):
        if compare:
            require(len(matches) >= 2)
        low = matches[0][0].value
        result = "Lowest price. " + ". ".join(b for p, b in matches if p.value == low)
        if len(matches) == 2 and matches[1][0].value > low:
            result += ". " + matches[1][1]
    else:
        result = ". ".join(b for _, b in matches)
    if named and frame.get("match_group") and "addon" in present:
        next_frame = frame.edit(focus=present["addon"].utterance)
    return reply(result), next_frame


def resolve(data, req):
    ix, halls, layouts, extras = _data(data)
    present, _ = ix.search(req, Frame())
    if result := _policy(data, req, halls, present):
        return result
    if req.has(
        r"polic\w*|cancel\w*|damage|exceed\w*|above the layout|overtime|penalty|additional parking|reschedule|caterers?|permitted|allow\w*"
    ):
        return None
    equipment = (
        req.has("included|include|linen|ac|stage|capacity|parking|rent|projector")
        and ("hall" in present or req.prior.topic == "hall")
        and not req.has("add ons?|addons?|separate|charge for projector|price|book")
    )
    if not equipment and (
        "addon" in present
        or req.has("add ons?|addons?")
        or (req.prior.topic == "venue_extra" and req.short and "hall" not in present)
    ):
        return _extras(data, req, ix, halls, extras, present)
    if (
        present.keys() & {"hall", "area", "arrangement"}
        or req.has("halls?|venues?|seating|layouts?")
        or (req.prior.topic == "hall" and req.short)
    ):
        return _rooms(data, req, halls, layouts, ix, present)
    return None


def booking(purchase):
    data, row, req = purchase.data, purchase.header, purchase.req
    if not (supported(data) and row.has("event_end") and row.has("actual_event_end")):
        return None
    if req.has("damage|deposit|refunded|refund|waive|cancel|how to|change|dispute"):
        raise Missing()
    details = []
    late = req.has("late|delay|delayed|early|on time|overrun|ran over")
    step = None
    if req.has("teardown|tear down|cleanup"):
        step = "teardown_end"
    elif req.has("setup|set up"):
        step = "setup_start"
    elif req.has("event (?:start|begin)|when did .*start"):
        step = "event_start"
    elif req.has("event (?:end|finish)|when did .*end"):
        step = "event_end"
    elif late:
        step = purchase.frame.get("milestone")
        require(step)
    if step:
        planned = row.pick(step)
        actual = row.pick("actual_" + step)
        label = step.replace("_", " ")
        if not req.has("actual") or late:
            details.append(f"Planned {label} {ledger.render_date(data, planned)}")
        if not req.has("scheduled|planned") or late or req.has("actual"):
            details.append(f"Actual {label} {ledger.render_date(data, actual)}")
        if late:
            details.append(time_math.punctuality(planned, actual))
        purchase.frame = purchase.frame.edit(milestone=step)
    if req.has("advance|down payment"):
        require(not req.has("how much.*(?:have to|need to)|percent|policy|when|date"))
        details.append(
            f"Advance paid {ledger.price_of(row, data, ledger.money_fields('advance_paid down_payment'))}"
        )
    if not details:
        return None
    if req.has("total|payable"):
        details.append(
            f"Total payable {ledger.price_of(row, data, ledger.money_fields('total_payable'))}"
        )
    if req.has("balance|outstanding"):
        details.append(f"Balance due {ledger.price_of(row, data, ledger.money_fields('balance_due'))}")
    return reply(". ".join(details))
