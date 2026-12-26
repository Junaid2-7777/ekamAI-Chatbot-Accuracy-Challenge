"""Read public hourly and quantity rates without inferring a tariff from past customers."""

import re
from itertools import pairwise

from support import ranges, relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.matching import Index
from support.thresholds import currency_check

_HOUR = ("base_rate_per_hour", "price_per_hour", "hourly_rate")
_BAND = {"min_qty", "max_qty", "unit_rate"}
_LOCATION = ("city_area", "zone_name", "area_name", "location_name")
_CHARGE = ("travel_surcharge", "additional_fee", "base_charge")
_NAMES = ("session_type_name", "type_name", "name", "title", "label")
_RANK_LOW = "cheapest|least expensive|lowest|sabse sasta|most affordable"
_RANK_HIGH = "costliest|most expensive|highest|sabse mehnga|sabse mehenga"


def supported(data):
    for s in data.shapes.values():
        if s.kind == "tariff" and _BAND <= s.fields.keys():
            return True
        if s.kind == "site" and s.fields.keys() & set(_LOCATION) and s.fields.keys() & set(_CHARGE):
            return True
        if s.kind == "offer" and (
            (s.fields.keys() & set(_HOUR) and "session" in s.relation.name.lower())
            or {"visits_per_month", "plan_name"} <= s.fields.keys()
        ):
            return True
    return False


def _guard(data, req, hits, extra):
    require(
        not req.has(
            "instead of|except|without|ignore|excluding|tomorrow|yesterday|last|tax|gst|discount|coupon|refund|cancel|after|before|other than|or|ya|not|per person|each person|people|km|weekend|actual|invoice|was|paid|estimated"
        )
    )
    require(not list(relevance.unbound(data, req, hits, {noun(w) for w in extra.split()})))
    require(not re.search(r"[%₹$€£]", req.raw))
    return [
        v
        for i, w in enumerate(req.parts)
        if not any(i in h.positions for h in hits.values()) and (v := as_number(w)) is not None
    ]


def _amount(data, req, value, *rows):
    v = number(value)
    require(v >= 0)
    cur = data.currency(*rows)
    currency_check(req, cur)
    return money(v, cur)


def _by_name(rows, req, role, names, frame):
    ix = Index()
    for i, r in enumerate(rows):
        ix.add(i, role, r.pick(*names))
    hits, frame = ix.search(req, frame)
    return hits, frame, [rows[i] for i in hits[role].values] if role in hits else []


def _active(r):
    return r.active() and (not r.has("is_available") or r.pick("is_available") is True)


def _sites(data, req, sites):
    if not sites or not req.has(
        "zone|zones|city|surcharge|location fee|delivery|same day|additional fee"
    ):
        return None
    hits, frame, selected = _by_name(sites, req, "place", _LOCATION, Frame("zones"))
    if not selected and not req.has("zones|highest|lowest|cheapest"):
        return None
    same = req.has("same day")
    fee = req.has("fee|surcharge|charges?|cheaper|cheapest|sasta|expensive|highest|lowest")
    if not (fee or same or req.has("active|delivery|city")):
        return None
    require(
        not _guard(
            data,
            req,
            hits,
            "location area zone which city travel same day allowed allow booking delivery extra additional fee surcharge charge active highest lowest cheapest kis aata kaun sirf naam batao sakti current abhi",
        )
    )
    require(
        not req.has(
            "under|over|less|more|above|below|free|within|nahi|inactive|time|when|how long|duration|total"
        )
    )

    def name(r):
        return text(r.pick(*_LOCATION))

    if same:
        require(not fee)
        if selected:
            r = one(selected)
            require(r.active() and type(r.pick("same_day_allowed")) is bool)
            return reply(
                f"Same-day booking is {'allowed' if r.pick('same_day_allowed') else 'not allowed'} in {name(r)}"
            ), frame
        require(all(type(r.pick("same_day_allowed")) is bool for r in sites if r.active()))
        names = sorted(name(r) for r in sites if r.active() and r.pick("same_day_allowed"))
        require(names)
        return reply("Same-day booking is allowed in " + ", ".join(names)), frame
    if not fee:
        if selected:
            r = one(selected)
            if req.has("city"):
                return reply(f"{name(r)} is in {text(r.pick('city_name', 'city'))}"), frame
            require(r.has("is_active") and req.has("delivery|active"))
            return reply(f"{name(r)} is {'active' if r.active() else 'inactive'} for delivery"), frame
        require(req.has("active") and all(r.has("is_active") for r in sites))
        names = sorted(name(r) for r in sites if r.active())
        require(names)
        return reply("Active zones include " + ", ".join(names)), frame
    rows = selected or [r for r in sites if r.active()]
    require(rows and all(r.active() for r in rows))
    key = one({k for r in rows for k in _CHARGE if r.has(k)})
    label = {
        "travel_surcharge": "travel surcharge",
        "additional_fee": "additional location fee",
        "base_charge": "base charge",
    }[key]
    if req.has("delivery"):
        require(key == "base_charge")
    if req.has("travel"):
        require(key == "travel_surcharge")
    if req.has("surcharge"):
        require(key != "base_charge")
    data.currency(*rows)
    if req.has(_RANK_HIGH + "|" + _RANK_LOW + "|sasta|cheaper"):
        require(len(rows) > 1)
        fn = max if req.has(_RANK_HIGH) else min
        edge = fn(number(r.pick(key)) for r in rows)
        rows = [r for r in rows if number(r.pick(key)) == edge]
    else:
        require(len(rows) == 1)
    return reply(
        ". ".join(
            sorted(f"{name(r)}. The {label} is {_amount(data, req, r.pick(key), r)}" for r in rows)
        )
    ), frame


def _hours(data, req, items, sites):
    ix = Index()
    for i, r in enumerate(items):
        ix.add(i, "subject", r.pick(*_NAMES))
    for i, r in enumerate(sites):
        ix.add(i, "place", r.pick(*_LOCATION))
    prev = req.prior.switch("hourly")
    fresh, _ = ix.search(req, Frame())
    if not (
        "subject" in fresh
        or req.has("session type|session types")
        or (prev.slots and req.has("hour|total|kitna"))
    ):
        return None
    if req.has(
        "minimum|at least|maximum|include|copies|file|provide|how many|duration|policy|conditions"
    ):
        return None
    prior = Frame("hourly") if "subject" in fresh or req.has("session types") else prev
    hits, frame = ix.search(req, prior)
    counts = _guard(
        data,
        req,
        hits,
        "base rate price cost session type available availability booking list hourly hour per for book sasta mehnga mehenga first pehle which sabse karein agar total location fee saath current abhi right now",
    )
    require(
        not req.has(
            "under|over|less|more|above|below|higher|within|day|week|night|nahi|later|different|each|double|seats?|person|minute|plus|additional|only|extra"
        )
    )
    selected = [items[i] for i in hits["subject"].values] if "subject" in hits else items

    def title(r):
        return text(r.pick(*_NAMES))

    def rate(r):
        key = one(k for k in _HOUR if r.has(k))
        v = number(r.pick(key))
        require(v >= 0)
        return v

    if counts:
        require("subject" in hits and req.has("hour") and req.has("total|kitna|how much|cost|price"))
        h = one(counts)
        require(
            0 < h <= 10000
            and re.search(
                r"\b(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten) hour\b", req.q
            )
        )
        r = one(selected)
        require(_active(r) and not data.rows("tariff"))
        if r.has("minimum_hours", "min_hours"):
            require(h >= number(r.pick("minimum_hours", "min_hours")))
        subtotal = rate(r) * h
        line = f"{title(r)}. {qty(h)} hours × {_amount(data, req, rate(r), r)} = {_amount(data, req, subtotal, r)} base cost"
        if "place" in hits:
            site = sites[one(hits["place"].values)]
            require(site.active() and site.has("additional_fee"))
            extra = number(site.pick("additional_fee"))
            line += f". With the {_amount(data, req, extra, r, site)} additional fee for {text(site.pick(*_LOCATION))}, the total is {_amount(data, req, subtotal + extra, r, site)}"
        else:
            require(not req.has("location|surcharge|fee"))
        return reply(line), frame
    require(not req.has("total|all in|location fee|surcharge|how long|how soon"))
    if "subject" in hits and not any(_active(r) for r in selected):
        require(req.has("available|availability|booking") and not req.has("rate|price|cost"))
        return reply(f"{title(one(selected))} is currently unavailable"), frame
    rows = [r for r in selected if _active(r)]
    require(
        rows
        and ("subject" in hits or req.has("list|which|cheapest|highest|sasta|mehnga|mehenga|available"))
    )
    data.currency(*rows)
    high = req.has(_RANK_HIGH)
    ranked = high or req.has(_RANK_LOW)
    rows.sort(key=lambda r: (-rate(r) if high else rate(r), title(r)))
    if ranked and not req.has("first|pehle|list|all"):
        rows = [r for r in rows if rate(r) == rate(rows[0])]
    require("place" not in hits)
    return reply(
        ". ".join(f"{title(r)} is listed at {_amount(data, req, rate(r), r)} per hour" for r in rows)
    ), frame


def _plans(data, req, plans):
    if not req.has("cover|covers|covered|visits?|active|paused") or not req.has(
        "plan|plans|visits?|active|covered|cover"
    ):
        return None
    hits, frame, selected = _by_name(plans, req, "subject", ("plan_name",), Frame("entitlement"))
    if not selected and not req.has("plan|plans"):
        return None
    if req.has("price|rate|cheapest|cost|monthly fee|expensive|visit fee"):
        return None
    features = {
        key
        for r in plans
        for key, v in r.fields.items()
        if key.startswith("covers_") and type(v) is bool
    }
    matching = [
        k
        for k in features
        if re.search(r"\b" + re.escape(k[7:].replace("_", " ")) + r"(?:ing)?\b", req.q)
    ]
    if not (matching or req.has("visits?|currently active|paused")):
        return None
    extras = "covers cover covered active currently provide give per monthly month visit more than less most least paused"
    if matching:
        extras += " " + one(matching)[7:].replace("_", " ") + " cleaning"
    counts = _guard(data, req, hits, extras)
    require(
        not req.has(
            "nahi|except|excluding|inactive|remaining|used|hours?|available today|combine|combined"
        )
    )
    rows = selected or [r for r in plans if r.active()]

    def title(r):
        return text(r.pick("plan_name"))

    if matching:
        key = one(matching)
        require(not counts and not req.has("visits?"))
        label = key[7:].replace("_", " ")
        if label.endswith(" clean"):
            label += "ing"
        require(all(type(r.pick(key)) is bool and r.active() for r in rows))
        if selected:
            r = one(rows)
            return reply(f"{title(r)} {'covers' if r.pick(key) else 'does not cover'} {label}"), frame
        names = sorted(title(r) for r in rows if r.pick(key))
        require(names)
        return reply("Active plans covering " + label + " include " + ", ".join(names)), frame
    if req.has("visits?"):
        limits = ranges.bounds(req.q, "visits?", equal=True)
        require(len(limits) == len(counts) and not req.has("year|weekly"))
        lines = []
        for r in rows:
            n = number(r.pick("visits_per_month"))
            require(r.active() and n >= 0 and n == int(n))
            if ranges.within(n, limits):
                lines.append(f"{title(r)} includes {qty(n)} visits per month")
        require(lines)
        return reply(". ".join(sorted(lines))), frame
    r = one(selected)
    require(not counts and r.pick("plan_status") in ("active", "inactive", "paused"))
    return reply(f"{title(r)} is {r.pick('plan_status')}"), frame


def _tiers(data, req, offers, sites):
    """Use the single band covering the quantity. Never extrapolate the last rate."""
    items = [r for r in offers if r.has("unit_of_measure", "sell_unit") and r.get("name")]
    ix = Index()
    for i, r in enumerate(items):
        ix.add(i, "subject", r.get("name"))
    for i, r in enumerate(sites):
        ix.add(i, "place", r.pick(*_LOCATION))
    fresh, _ = ix.search(req, Frame())
    prev = req.prior.switch("tier_price")
    if not ("subject" in fresh or (prev.slots and req.has("price|rate|cost|total|kitna"))):
        return None
    if not req.has("quantity|price|pricing|rate|cost|total|kitna|cheapest|unit|kis unit"):
        return None
    hits, frame = ix.search(req, Frame("tier_price") if "subject" in fresh else prev)
    require("subject" in hits)
    r = items[one(hits["subject"].values)]
    title = text(r.get("name"))
    unit = text(r.pick("unit_of_measure", "sell_unit"))
    counts = _guard(
        data,
        req,
        hits,
        "pricing band quantity range quantity shuru lagti lagega minimum bulk kitna ke se per unit sold sell bikta le lein hum only material delivery flat charge milakar surcharge alag order quantity range start starting quantity cheapest sasti option sasta "
        + unit.lower(),
    )
    require(
        not req.has(
            "under|over|more|less|at least|above|below|nahi|cheaper|compare|between|than|double|half|aadha|do order|kg|kilogram"
        )
    )
    if req.has("kis unit|unit of measure|what unit") and not counts:
        return reply(f"{title} is sold by the {unit.lower()}"), frame
    require(_active(r))
    bands = []
    for b in data.related(r, "tariff", parents=False):
        require(_BAND <= b.fields.keys() and not b.shape.relation.rls)
        if b.active():
            low, high, rate = (number(b.pick(k)) for k in ("min_qty", "max_qty", "unit_rate"))
            require(1 <= low <= high and low == int(low) and high == int(high) and rate >= 0)
            bands.append((low, high, rate, b))
    require(bands)
    bands.sort(key=lambda v: v[0])
    require(all(a[1] < b[0] for a, b in pairwise(bands)))
    data.currency(r, *(b[3] for b in bands))

    def line(band):
        low, high, rate, b = band
        return f"{title}. {_amount(data, req, rate, r, b)} per {unit.lower()} for quantities {qty(low)} to {qty(high)}"

    if req.has("cheapest|sasta|sasti|lowest|minimum|bulk"):
        require(not counts and "place" not in hits and not req.has("delivery"))
        if req.has("bulk|minimum"):
            require(
                len(bands) == 2
                and bands[0][0] == 1
                and bands[0][1] + 1 == bands[1][0]
                and bands[0][2] > bands[1][2]
            )
        best = min(b[2] for b in bands)
        return reply(". ".join(line(b) for b in bands if b[2] == best)), frame
    # "one bag costs how much for 20 bags" requests the marginal price and the order amount.
    if len(counts) == 2 and counts[0] == 1 and req.has("ek|per"):
        counts = counts[1:]
    n = one(counts)
    require(
        n >= 1
        and n == int(n)
        and re.search(
            r"\b(?:\d[\d,.]*|one|two|three|four|five) (?:" + re.escape(unit.lower()) + r"s?|units?)\b",
            req.q,
        )
    )
    chosen = one(b for b in bands if b[0] <= n <= b[1])
    subtotal = n * chosen[2]
    s = f"{line(chosen)}. {qty(n)} × {_amount(data, req, chosen[2], r, chosen[3])} = {_amount(data, req, subtotal, r, chosen[3])} material cost"
    if "place" in hits:
        site = sites[one(hits["place"].values)]
        require(
            site.active() and req.has("delivery") and not site.has("free_above_amount", "free_threshold")
        )
        fee = number(site.pick("base_charge"))
        require(not req.has("surcharge") or req.has("surcharge alag"))
        s += f". Base delivery to {text(site.pick(*_LOCATION))} is {_amount(data, req, fee, r, site)}. Total before surcharges is {_amount(data, req, subtotal + fee, r, site, chosen[3])}"
    else:
        require(not req.has("delivery|surcharge"))
    return reply(s), frame


def resolve(data, req):
    offers = data.rows("offer")
    sites = [r for r in data.rows("site") if r.has(*_LOCATION) and r.has(*_CHARGE)]
    if any(_BAND <= r.fields.keys() for r in data.rows("tariff")):
        if result := _tiers(data, req, offers, sites):
            return result
    hourly = [
        r
        for r in offers
        if "session" in r.shape.relation.name.lower()
        and r.has(*_HOUR)
        and r.has(*_NAMES)
        and r.has("is_available", "is_active")
    ]
    if hourly and (result := _hours(data, req, hourly, sites)):
        return result
    plans = [r for r in offers if r.has("visits_per_month", "plan_status") and r.has("plan_name")]
    if plans and (result := _plans(data, req, plans)):
        return result
    return _sites(data, req, sites)
