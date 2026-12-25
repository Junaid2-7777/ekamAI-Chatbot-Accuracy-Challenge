"""Resolve a property, a type of room and its sibling amenities at their own grains."""

import re

from support import attributes, faq, policy, relevance
from support.dialogue import Frame
from support.evidence import clock, money, number, one, qty, reply, require, text
from support.language import Limit, Request, as_number, noun, tokens
from support.market import Offer, Search, add_sites, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within
from support.reader import Data

_NIGHT = (
    "base_nightly_rate",
    "rate_per_night",
    "nightly_rate",
    "base_rate_per_night",
    "nightly_price",
    "price_per_night",
    "nightly_rate_inr",
    "base_nightly_rate_inr",
)
_CAP = (
    "max_guests",
    "guest_capacity",
    "max_occupancy",
    "max_people",
    "maximum_occupancy",
    "max_persons",
)
_EXTRA = (
    "extra_charge",
    "additional_fee",
    "extra_cost",
    "amenity_fee",
    "additional_charge",
    "fee_inr",
    "price",
)
_WEEKEND = (
    "weekend_surcharge_percent",
    "weekend_surcharge_pct",
    "weekend_markup_percent",
    "weekend_premium_pct",
)
_FREE = ("is_complimentary", "complimentary", "is_free", "free_of_charge")
_RATING = ("rating_avg", "average_rating", "avg_rating", "star_rating", "rating")
_TOTAL = ("total_units", "unit_count", "total_rooms", "room_count", "number_of_rooms")
_IN = ("check_in_time", "checkin_time", "standard_checkin", "check_in_from")
_OUT = ("check_out_time", "checkout_time", "standard_checkout", "check_out_by")
_AMENITY = r"amenit\w*|facilit\w*|complimentary|operational|working"
_FREE_WORDS = set(
    map(
        noun,
        """
 hotel property resort lodge accommodation lodging unit cottage suite apartment stay booking reservation right
 check checkin checkout in out located location average avg rating city state total time count book reserve
 open active inactive closed operational working fee amenity facility free paid cost extra complimentary
 available unavailable currently charge available name per add on night nightly weekday weekend base
 rate surcharge tax taxes ons before evening each including only apply applies bring hold extra bed maximum occupancy
 sleep sleeping accommodate accommodates guest capacity person people over above least most holds fits fit many
 with both do not have without includes include offer there now currently provide us they time where how
 nahi paid extra hai lagta lagti koi kuch saath karu kar sakta sakti agar unka ke hain chahe fir kaun si
 can any property or between before right will total cost option duration days free include fees
""".split(),
    )
)


def supported(data):
    return any(
        data.shapes[e.child].kind == "offer"
        and data.shapes[e.parent].kind == "site"
        and data.shapes[e.child].fields.keys() & set(_NIGHT)
        and data.shapes[e.child].fields.keys() & set(_CAP)
        for e in data.edges
    )


def _rate(data, r):
    key = one(k for k in _NIGHT if k in r.fields)
    unit = data.currency(r)
    if key.endswith("_inr"):
        require(unit in {"INR", None})
        unit = "INR"
    cost = number(r.fields[key])
    require(cost >= 0)
    return cost, unit


def _capacity(r):
    n = number(r.pick(*_CAP))
    require(n > 0 and n == int(n))
    return n


def _label(r):
    return text(
        r.get("name")
        or r.pick(
            "unit_label",
            "room_label",
            "unit_name",
            "room_name",
            "room_type",
            "amenity_name",
            "facility_name",
        )
    )


def _site(site, req):
    parts = [site_label(site)]
    if not site.active():
        parts.append("This property is inactive and unavailable for bookings")
    elif req.has("open|active|available for bookings|can i book|booking ke liye"):
        require(site.field("enabled") or site.field("state"))
        parts.append("The property is active. Specific dates would need confirmation")
    if req.has("check ?in"):
        parts.append("Check-in is at " + clock(site.pick(*_IN)))
    if req.has("check ?out"):
        parts.append("Check-out is at " + clock(site.pick(*_OUT)))
    if req.has("total units?|total rooms?|how many (?:rooms|units)|number of (?:rooms|units)"):
        n = number(site.pick(*_TOTAL))
        require(n >= 0 and n == int(n))
        parts.append(
            f"The property has {qty(n)} {'rooms' if site.has('total_rooms', 'room_count', 'number_of_rooms') else 'units'} in total"
        )
    if req.has("rating|rated|stars?"):
        value = number(site.pick(*_RATING))
        require(value >= 0)
        parts.append(f"The property rating is {qty(value)}")
    if req.has("where|location|located|state|city"):
        city = site.get("city")
        state = site.pick("location_state", "state", "province", "region")
        require(city and (state or not req.has("state")))
        parts[0] = f"{site_label(site, city=False)} in {text(city)}" + (
            f", {text(state)}" if state and city != state else ""
        )
    require(len(parts) > 1 or req.has("location|where|located|city|state|which properties"))
    return ". ".join(parts)


def _amenities(search, extras, sites):
    req = search.req
    singular = "extra" in search.hits
    only_free = req.has("free|complimentary") and not req.has(
        "any of them|are any|paid|or|both|also|and are|which ones"
    )
    only_paid = req.has("paid|cost extra|not free|not complimentary") and not req.has(
        "and free|free and|both free|or free"
    )
    if req.has("not|nahi|no|without"):
        require(
            req.has("not free|not complimentary|not operational|koi paid|any paid|any free|no extra")
        )
    names = []
    for i, (row, site) in enumerate(extras):
        if site not in sites or (singular and i not in search.hits["extra"].values):
            continue
        op = row.pick("is_operational", "operational", "in_service", "is_working")
        if row.has("is_operational", "operational", "in_service", "is_working"):
            require(isinstance(op, bool))
        else:
            require(row.field("enabled") or row.field("state"))
            op = row.active()
        if not singular:
            if not site.active() and (
                req.has("active|available|free|complimentary") or not req.has("operational")
            ):
                continue
            if op == req.has("not operational|not working"):
                continue
        free = row.pick(*_FREE)
        cost = number(row.pick(*_EXTRA))
        require(isinstance(free, bool) and (cost == 0 if free else cost > 0))
        if not singular and ((only_paid and free) or (only_free and not free)):
            continue
        state = "operational" if op else "not operational"
        price = (
            "complimentary (free, no extra charge)"
            if free
            else "an extra " + money(cost, search.db.currency(row))
        )
        status = "" if site.active() else " The property is inactive."
        names.append(f"{_label(row)} at {site_label(site)} is {state}, {price}.{status}")
    require(names)
    return reply(" ".join(sorted(names)))


def _guest_limit(q):
    # '5 or more guests' is one lower bound. The other number in a
    # phrase like '7 guests in a room that holds 5' is an asserted capacity.
    m = re.search(
        r"\b(?:(at least|more than|over|above|exactly|at most|up to|under|fewer than) )?(\w+)( or more| or fewer)? (?:guests?|people|persons?|adults?)\b",
        q,
    )
    if not m or (n := as_number(m[2])) is None:
        return None
    require(0 < n <= 1000 and n == int(n))
    op = {
        "more than": "gt",
        "over": "gt",
        "above": "gt",
        "exactly": "eq",
        "at most": "le",
        "up to": "le",
        "under": "lt",
        "fewer than": "lt",
    }.get(m[1], "le" if m[3] == " or fewer" else "ge")
    return op, n


def _duration(req, frame):
    times = []
    for m in re.finditer(r"\b(\w+) (?:(?:weekend|weekday) )?nights?\b", req.q):
        if (n := as_number(m[1])) is not None:
            require(1 <= n <= 1000 and int(n) == n)
            times.append(n)
    if times:
        frame = frame.edit(nights=one(times))
    if req.has("weekends?|weekdays?|base nightly|base rate"):
        require(not (req.has("weekends?") and req.has("weekdays?")))
        frame = frame.edit(weekend="yes" if req.has("weekends?") else "no")
    return frame


def _cost(r, base, unit, frame):
    n = number(frame.get("nights", 1))
    subtotal = n * base
    parts = []
    if frame.get("nights"):
        parts.append(f"{qty(n)} × {money(base, unit)} = {money(subtotal, unit)} before extras")
    if frame.get("weekend") == "yes":
        if r.has("weekend_rate", "weekend_nightly_rate"):
            rate = number(r.pick("weekend_rate", "weekend_nightly_rate"))
            require(not r.has(*_WEEKEND))
            parts.append(
                f"Weekend rate {money(rate, unit)} per night, {money(n * rate, unit)} for the stay"
            )
        else:
            rate = number(r.pick(*_WEEKEND))
            increase = subtotal * rate / 100
            require(rate >= 0 and increase == round(increase, 2))
            parts.append(
                f"Weekend surcharge {qty(rate)}% ({money(increase, unit)}) gives a room total of {money(subtotal + increase, unit)}"
            )
    return parts


def _beds(data, count, unit, req):
    clauses = [
        policy.clause_text(r)
        for r in data.rows("rule")
        if r.get("body")
        and re.search(r"\bextra beds?\b", str(r.get("body")), re.I)
        and faq.allowed(r)
        and policy.current_rule(data, r)
    ]
    if not clauses and not req.has("extra beds?"):
        return []
    body = one(clauses)
    q = " ".join(tokens(body.replace("₹", " INR "), language=True))
    m = re.search(r"\b(?:(?:rs|inr) (\d[\d,]*)|(\d[\d,]*) (?:inr|rs))\b", q)
    out = [body.rstrip(".")]
    if (
        count > 0
        and m
        and unit in {"INR", None}
        and "per bed" in q
        and "per night" in q
        and not re.search(
            r"\b(?:first|exception|limit|maximum|unless|only|below|under|above|children|child)\b", q
        )
    ):
        price = as_number(m[1] or m[2])
        require(price is not None and price >= 0)
        out.append(
            f"If using {qty(count)} extra bed{'s' if count != 1 else ''}, that would be {money(count * price, 'INR')} per night, subject to confirmation"
        )
    return out


def _filters(search, rooms):
    req, frame = search.req, search.frame
    features = attributes.available_flags([Offer((r,)) for r, _ in rooms])
    flags = {}
    extra = set(_FREE_WORDS)
    for form, available in features.items():
        if req.has(re.escape(form)):
            title = one(available)
            key = one(available[title])
            negative = bool(
                re.search(
                    r"\b(?:no|without|not|do not have|does not have|lacking)(?: a| any)? "
                    + re.escape(form)
                    + r"\b",
                    req.q,
                )
            )
            flags[form] = (title, key, negative)
            extra.update(form.split())
    require(not list(relevance.leftover(search, extra)))
    if req.has("do not|does not|without|no|not|nahi"):
        require(any(v[-1] for v in flags.values()))
    if flags:
        require(not req.has("or|ya|either") or len(flags) == 1)
        frame = frame.edit(room_features="|".join(("-" if v[-1] else "+") + k for k, v in flags.items()))
    elif spec := frame.get("room_features"):
        for item in spec.split("|"):
            form = item[1:]
            require(form in features)
            title = one(features[form])
            flags[form] = (title, one(features[form][title]), item[0] == "-")
    named = "subject" in search.hits
    selected = []
    for i, (r, site) in enumerate(rooms):
        if site not in search.places() or (named and i not in search.hits["subject"].values):
            continue
        if not site.active() or not r.active():
            if named:
                require(len(search.hits["subject"].values) == 1)
                return (
                    frame,
                    [],
                    f"{_label(r)} at {site_label(site)} is unavailable"
                    + (" because the property is inactive" if not site.active() else ""),
                )
            continue
        details = []
        include = True
        for title, key, negative in flags.values():
            v = r.pick(key)
            require(isinstance(v, bool))
            details.append(title if v else "no " + title)
            if not named and v == negative:
                include = False
        if include:
            selected.append((r, site, details))
    return frame, selected, None


def _rooms(search, rooms):
    data, req = search.db, search.req
    frame, selected, message = _filters(search, rooms)
    if message:
        return reply(message), frame
    specific = "subject" in search.hits
    party = _guest_limit(req.q)
    if party:
        frame = frame.edit(cap_op=party[0], party=party[1])
    costs = bounds(req.q, bare=not party and not req.has("nights?"))
    if costs:
        require(all(v.unit in {"", "rs", "rupee", "inr"} for v in costs))
        frame = frame.edit(rate_limits=pack(costs))
    elif frame.get("rate_limits"):
        costs = unpack(frame.get("rate_limits"))
    if frame.get("party"):
        bound = Limit(frame.get("cap_op"), number(frame.get("party")))
        if not specific:
            selected = [x for x in selected if bound.accepts(_capacity(x[0]))]
    if costs:
        require(one({_rate(data, x[0])[1] for x in selected}) in {None, "INR"})
        selected = [x for x in selected if within(_rate(data, x[0])[0], costs)]
    if not selected:
        require(not specific and rooms and search.places())
        return reply("No currently available room type matches these conditions"), frame
    frame = _duration(req, frame)
    if req.has("most guests?|largest|maximum capacity|highest capacity|most people|biggest"):
        frame = frame.edit(room_rank="largest")
    elif req.has("cheapest|least expensive|lowest rate|lowest price|most expensive|costliest"):
        frame = frame.edit(room_rank="expensive" if req.has("most expensive|costliest") else "cheapest")
    if rank := frame.get("room_rank"):
        if rank == "largest":
            target = max(_capacity(x[0]) for x in selected)
            selected = [x for x in selected if _capacity(x[0]) == target]
        else:
            require(frame.get("weekend") != "yes")
            one({_rate(data, x[0])[1] for x in selected})
            target = (min if rank == "cheapest" else max)(_rate(data, x[0])[0] for x in selected)
            selected = [x for x in selected if _rate(data, x[0])[0] == target]
    require(
        not req.has(r"tax|taxes|add ons?|extras|inclu\w*")
        or (
            req.has("before|including the weekend|including weekend")
            and not req.has("including tax|including all|including breakfast")
        )
    )
    if req.has("extra beds?"):
        require(frame.get("party") and len(selected) == 1)
    lines = []
    if req.has("rating|rating average|check in|check out|where|located"):
        lines.append(_site(one({x[1] for x in selected}), req))
    count = number(frame.get("party", 0))
    if req.has("how many (?:room|unit)s? (?:are available|can)"):
        lines.append(f"{len(selected)} matching room types")
    for row, site, features in sorted(selected, key=lambda x: (_label(x[0]), site_label(x[1]))):
        base, unit = _rate(data, row)
        cap = _capacity(row)
        if m := re.search(r"\b(?:holds|sleeps|fits|capacity of|capacity is) (\d+)\b", req.q):
            require(number(m[1]) == cap)
        info = f"{_label(row)} at {site_label(site)} accommodates up to {qty(cap)} guest{'s' if cap != 1 else ''} at a base rate of {money(base, unit)} per night"
        if features:
            info += ", " + ", ".join(features)
        lines.append(info)
        lines.extend(_cost(row, base, unit, frame))
        if count > cap:
            require(frame.get("cap_op") == "ge")
            lines.append(f"A party of {qty(count)} exceeds the listed capacity by {qty(count - cap)}")
            lines.extend(_beds(data, count - cap, unit, req))
        elif req.has("extra beds?"):
            lines.extend(_beds(data, 0, unit, req))
    return reply(". ".join(lines)), frame


def _validate_numbers(req, hits):
    # Never reduce an unknown room number to the text shared by its siblings.
    used = {j for h in hits.values() for j in h.positions}
    for i, w in enumerate(req.parts):
        if i in used or not any(c.isdigit() for c in w):
            continue
        require(as_number(w) is not None)
        before = " ".join(req.parts[max(0, i - 3) : i])
        after = " ".join(req.parts[i + 1 : i + 5])
        require(
            re.match(
                r"(?:(?:weekends?|weekdays?|or more|or fewer) )?(?:nights?|guests?|people|adults?|persons?|rs|rupee|inr)\b",
                after,
            )
            or re.search(
                r"\b(?:holds|fits|capacity of|sleeps|capacity is|inr|rs|rupee|under|over|below|above|at most|at least)$",
                before,
            )
        )


def answer(data: Data, req: Request):
    if not supported(data):
        return None
    sites = data.rows("site")
    rooms = []
    extras = []
    index = Index()
    add_sites(index, sites)
    for r in data.rows("offer"):
        if r.has(*_NIGHT) and r.has(*_CAP):
            index.add(len(rooms), "subject", _label(r))
            rooms.append((r, one(data.related(r, "site"))))
        elif r.has(*_FREE) and r.has(*_EXTRA):
            name = _label(r)
            index.add(len(extras), "extra", name, exact=True)
            for w in tokens(name):
                if (
                    len(w) > 3
                    and noun(w) not in _FREE_WORDS
                    and w not in {"access", "premium", "service", "hour", "name"}
                ):
                    index.add(len(extras), "extra", w)
            extras.append((r, one(data.related(r, "site"))))
    hits, frame = index.search(req, Frame("stays", "list"))
    prior = req.frame("stays", "list")
    if (
        not hits
        and prior.slots
        and (req.short or req.has("same|there|rate|how many|per night|property|that one|these|previous"))
    ):
        if req.has("across all|all properties") or (
            req.has("which amenities|which properties|all units|which units")
            and not req.has("there|that property|same|of them|these|of those")
        ):
            prior = Frame("stays", "list")
        if req.has(_AMENITY):
            prior = prior.edit(match_extra=None)
        hits, frame = index.search(req, prior)
    if (
        not hits
        and not frame.slots
        and not req.has(
            _AMENITY + "|units?|rooms?|guests?|propert(?:y|ies)|per night|nightly rate|accommodation"
        )
    ):
        return None
    require(
        not req.has(
            "tomorrow|tonight|next|past|confirmed|confirm|guarantee|reserve|book now|for me|left|remaining|today|yesterday|dates?|specific|policy|cancellation|cancelled|rules?|fees|discount|refund|last|stay on (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|between|change|pay|stock"
        )
    )
    require(not req.has("book") or req.has("can i|if i|could i|what if|how much"))
    _validate_numbers(req, hits)
    search = Search(data, req, [], sites, hits, frame, None, 1)
    places = search.places()
    require(places)
    if "extra" in hits or (req.has(_AMENITY) and not req.has("units?|room types?|extra beds?")):
        require(not list(relevance.leftover(search, _FREE_WORDS)))
        if "subject" in hits:
            places = list(
                {
                    site
                    for i, (_, site) in enumerate(rooms)
                    if i in hits["subject"].values and site in places
                }
            )
            require(places)
        return _amenities(search, extras, places), frame
    if "subject" not in hits and (
        req.has(
            "total (?:units|rooms)|check ?in|check ?out|how many (?:rooms|units) do|which properties"
        )
        or (
            req.has("open|booking|book|rating|where|city|state|active|location")
            and not req.has("guests?|night|units|rooms|extra beds?|property and nightly")
        )
    ):
        require(not list(relevance.leftover(search, _FREE_WORDS)))
        if not hits:
            require(req.has("which properties"))
            places = [p for p in places if p.active()]
        require(places)
        return reply(". ".join(sorted(_site(p, req) for p in places))), frame
    return _rooms(search, rooms)
