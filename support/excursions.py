"""Distinguish destinations, public itineraries, age bands and dated departures."""

import re

from support import faq, policy, ranges, terms, timetable
from support.dialogue import Frame
from support.evidence import clock, date_label, day, money, number, one, qty, reply, require, text
from support.language import Request, normalize
from support.matching import Index
from support.reader import Data, Row
from support.relevance import unbound


def group_question(req):
    return req.has("private (?:groups?|charters?|departures?|tours?)") or (
        req.prior.topic == "private_group" and req.has("what if|people|persons?|travel+ers?")
    )


def groups(data, req):
    """A public group rule permits a request, not a booking or a waiver of the size cap."""
    require(
        not req.has(
            "my booking|their|names?|address|confirm it|details?|members?|payment|history|cancel|weather|refund"
        )
    )
    rule = one(
        policy.clause_text(r)
        for r in data.rows("rule")
        if r.get("body")
        and faq.allowed(r)
        and policy.current_rule(data, r)
        and re.search(r"\bprivate (?:groups?|charters?|departures?|tours?)\b", str(r.get("body")), re.I)
    )
    sizes = re.findall(r"\b(\d+) (?:people|persons?|members?|travel+ers?|participants?)\b", req.q)
    require(len(sizes) <= 1)
    numbers = re.findall(r"\b\d+\b", req.q)
    require(numbers == sizes)
    size = number(sizes[0]) if sizes else None
    require(size is None or size > 0)
    limits = terms.values(data, "group_limit")
    if limits:
        cap = number(one(limits))
        require(cap > 0)
        if size is not None and size > cap:
            rule = (
                f"{qty(size)} exceeds the listed maximum group size of {qty(cap)}. The general private group rule says "
                + re.sub(r"^yes,\s*", "", rule, flags=re.I)
            )
        else:
            rule = rule.rstrip(".") + f". Maximum group size is {qty(cap)}."
    if size is not None:
        minimum = re.search(
            r"\b(?:groups? of |at least |minimum (?:of )?)(\d+)(?= (?:people|persons?|travel+ers?|participants?|or more)\b)",
            rule,
            re.I,
        )
        if minimum and size < number(minimum[1]):
            rule = f"{qty(size)} is below the {minimum[1]}-person minimum. " + re.sub(
                r"^yes,\s*", "", rule, flags=re.I
            )
    return reply(rule), Frame("private_group", "policy")


_LINK = ("tour_id", "excursion_id", "trek_id", "itinerary_id", "tour_code", "activity_id", "package_id")
_START = ("departure_date", "departs_on", "start_date")
_BOOKED = ("seats_booked", "booked_seats", "booked_count", "spots_booked", "booked")
_TOTAL = ("seats_total", "total_seats", "capacity", "max_seats", "seat_capacity")
_FARES = (
    "price_per_person",
    "per_person_fee",
    "per_person_rate",
    "rate_per_person",
    "fare_per_person",
    "cost_per_person",
)
_MIN = ("min_age", "minimum_age", "age_min", "age_from")
_MAX = ("max_age", "maximum_age", "age_max", "age_to")


def supported(data: Data):
    return any(
        s.kind == "trip" and s.fields.keys() & set(_LINK) and s.fields.keys() & set(_START)
        for s in data.shapes.values()
    )


def _name(row: Row):
    return text(row.get("name") or row.pick("tour_title", "tour_name", "title", "description"))


def _code(row):
    return text(row.pick("departure_code", "departure_id", "trip_code", "trip_id") or row.get("code"))


def _age(row, age):
    lo, hi = number(row.pick(*_MIN)), number(row.pick(*_MAX))
    require(0 <= lo <= hi)
    return lo <= age <= hi


def _price(data, rows, req):
    """Keep one eligible band per itinerary. Quote base prices only without a specific date."""
    require(
        not req.has(
            "weekends?|saturday|sunday|total|group|include|additional|tax|fees?|available|tomorrow"
        )
    )
    m = one(re.findall(r"\b(?:(\d+) years? old|(?:aged?|age of) (\d+))\b", req.q))
    age = number(m[0] or m[1])
    limits = ranges.bounds(req.q, bare=True)
    prices = []
    for tour in rows:
        if tour.has(*_MIN) and not _age(tour, age):
            continue
        fees = [
            f
            for f in data.related(tour, "offer", parents=False)
            if f.has(*_FARES) and f.active() and _age(f, age)
        ]
        fee = one(fees)
        value = number(fee.pick(*_FARES))
        require(value >= 0)
        prices.append((value, tour, fee))
    currency = one({data.currency(t, f) for _, t, f in prices})
    require(not req.has("inr|rs|rupee") or currency == "INR")
    require(not req.has("usd|dollar") or currency == "USD")
    choices = [(v, t, f) for v, t, f in prices if ranges.within(v, limits)]
    if not choices:
        return reply(f"No eligible listed per-person base price meets that budget at age {qty(age)}")
    if req.operation in {"minimum", "maximum"}:
        best = (min if req.operation == "minimum" else max)(v for v, _, _ in choices)
        choices = [p for p in choices if p[0] == best]
    lines = []
    for v, t, f in sorted(choices, key=lambda x: (x[0], _name(x[1]))):
        line = f"{_name(t)} is {money(v, currency)} per person at age {qty(age)}"
        if f.pick("weekend_surcharge_pct", "weekend_surcharge_percent") is not None:
            extra = number(f.pick("weekend_surcharge_pct", "weekend_surcharge_percent"))
            if extra:
                line += f" before the {qty(extra)}% weekend surcharge"
        lines.append(line)
    return reply(". ".join(lines))


def _catalog(data, req, rows, frame):
    if not rows:
        require(req.has("any|active|available|bookable") and not req.has("why|when|cost|price|charge"))
        return reply("No active bookable tours are listed for that selection"), frame
    if req.has("year old|years old|aged|age of") or (req.has("age") and req.has(r"age \d+")):
        return _price(data, rows, req), frame
    if req.has("min|minimum|maximum|max|age|how old"):
        tour = one(rows)
        lo = number(tour.pick(*_MIN))
        hi = number(tour.pick(*_MAX))
        require(0 <= lo <= hi)
        return reply(
            f"{_name(tour)} has a minimum age of {qty(lo)} and a maximum age of {qty(hi)}"
        ), frame
    if req.has(
        "base camp|basecamp|elevation|altitude|how high|difficulty|duration|how long|season|participants"
    ):
        tour = one(rows)
        dest = (
            one(data.related(tour, "offer"))
            if not tour.has("elevation_meters", "base_camp", "base_camp_or_office")
            and req.has("base camp|basecamp|elevation|altitude|how high")
            else tour
        )
        details = []
        if req.has("base camp|basecamp"):
            details.append(
                "base camp or office at "
                + text(dest.pick("base_camp_or_office", "base_camp", "basecamp", "basecamp_name"))
            )
        if req.has("elevation|altitude|how high"):
            details.append(
                "elevation "
                + qty(dest.pick("elevation_meters", "elevation_m", "altitude_meters", "altitude_m"))
                + " meters"
            )
        if req.has("difficulty"):
            details.append(text(tour.pick("difficulty_level", "difficulty")))
        if req.has("duration|how long"):
            details.append(qty(tour.pick("duration_days", "num_days")) + " days")
        if req.has("season"):
            from calendar import month_name

            a, b = number(tour.pick("season_start_month")), number(tour.pick("season_end_month"))
            require(1 <= a <= 12 and 1 <= b <= 12 and int(a) == a and int(b) == b)
            details.append(month_name[int(a)] + " through " + month_name[int(b)])
        if req.has("participants"):
            details.append(
                "maximum " + qty(tour.pick("max_participants", "max_group_size")) + " participants"
            )
        return reply(f"{_name(dest)} — " + ", ".join(details)), frame
    require(req.has("list|show|active|bookable|any|which|available"))
    require(not req.has("price|cost|charge|availability|fee|duration|stock|time|when|where"))
    return reply("Active listings — " + ", ".join(sorted({_name(t) for t in rows}))), frame


def _seats(d):
    booked = number(d.pick(*_BOOKED))
    total = number(d.pick(*_TOTAL))
    require(0 <= booked <= total and int(booked) == booked and int(total) == total)
    return booked, total


def _departures(data, req, departures, frame):
    require(not req.has("cancelled|canceled|refund|money|price|cost|charge|most recent|return time"))
    require(not (req.has("pickup|pick up|meeting") and req.has("booked|booking|seat|availability")))
    when = timetable.requested_date(req, frame, data)
    if when:
        departures = [d for d in departures if day(d.pick(*_START)) == when]
        frame = frame.edit(date=timetable.date_expression(req) or frame.get("date"))
    status = one(
        {w for w in req.parts if w in {"confirmed", "tentative", "cancelled", "scheduled"}}
        or {frame.get("status")}
    )
    if status:
        departures = [
            d
            for d in departures
            if normalize(text(d.get("status") or d.pick("status", "departure_status", "state")))
            == status
        ]
        frame = frame.edit(status=status)
    limits = ranges.bounds(req.q, "seat|seats|places|spots|bookings")
    if limits:
        metric = "left" if req.has("available|left|remaining|free") else "booked"
        require(metric == "left" or req.has("booked|bookings"))
        frame = frame.edit(criterion=metric, limit=ranges.pack(limits))
    elif frame.get("limit"):
        limits = ranges.unpack(frame.get("limit"))

    def measure(row, metric):
        b, c = _seats(row)
        return b if metric == "booked" else c - b

    if limits:
        departures = [d for d in departures if ranges.within(measure(d, frame.get("criterion")), limits)]
    require(departures)
    require(len({_code(d) for d in departures}) == len(departures))
    if req.has("fewer|fewest|most|least|highest|lowest"):
        metric = "booked" if req.has("bookings?|booked") else "left"
        best = (min if req.has("fewer|fewest|least|lowest") else max)(
            measure(d, metric) for d in departures
        )
        departures = [d for d in departures if measure(d, metric) == best]
    if req.has("pickup|pick up|meeting|where|return date|when"):
        d = one(departures)
        parts = [_code(d) + " on " + date_label(d.pick(*_START))]
        if req.has("pickup|pick up|meeting|where"):
            if req.has("time|when") or not req.has("point|location|where"):
                parts.append("pickup at " + clock(d.pick("pickup_time", "meeting_time", "pick_up_time")))
            if req.has("point|location|where") or not req.has("time|when"):
                parts.append(
                    "pickup point "
                    + text(d.pick("pickup_point", "meeting_point", "pickup_location", "pick_up_point"))
                )
        if req.has("return date"):
            parts.append("returns " + date_label(d.pick("return_date", "end_date")))
        return reply(", ".join(parts)), frame
    if req.has("total|combined|together|sum") and req.has("booked|bookings?|left|available|remaining"):
        metric = "booked" if req.has("booked|bookings?") else "left"
        values = [measure(d, metric) for d in departures]
        return reply(
            f"{qty(sum(values))} seats {metric} in total ("
            + ", ".join(
                f"{_code(d)} {qty(v)}"
                for d, v in sorted(zip(departures, values, strict=True), key=lambda x: _code(x[0]))
            )
            + ")"
        ), frame
    lines = []
    for d in sorted(departures, key=lambda d: (day(d.pick(*_START)), _code(d))):
        booked, total = _seats(d)
        lines.append(
            f"{_code(d)} on {date_label(d.pick(*_START))} has {qty(booked)} booked and {qty(total - booked)} seats left"
        )
    return reply(". ".join(lines)), frame


def resolve(data: Data, req: Request):
    if req.has(
        "children|child|guardian|weather|policy|rules?|advance|accept|equipment|hotel|miss|insurance|cancel|private|refund"
    ):
        if found := faq.candidate(data, req):
            return found, Frame("policy", req.operation)
        return None
    trips = [r for r in data.rows("trip") if r.has(*_LINK) and r.has(*_START)]
    if not trips:
        return None
    require(
        not req.has(
            "not|except|neither|without|either|including|yesterday|last|next|status of my|my booking|guide|name of|discount|instead of|past"
        )
    )
    tours = [
        r
        for r in data.rows("offer")
        if r.has(*_LINK)
        and r.has(
            "tour_title",
            "tour_name",
            "difficulty_level",
            "tour_type",
            "season_start_month",
            "excursion_name",
            "itinerary_name",
            "trek_name",
        )
    ]
    if not tours:
        return None
    index = Index()
    for i, tour in enumerate(tours):
        index.add(i, "subject", _name(tour))
        index.add(i, "code", tour.get("code") or tour.pick(*_LINK))
        for row in [tour, *data.related(tour, "offer")]:
            if row is not tour:
                index.add(i, "subject", row.get("name"))
            for k in ("state", "region", "destination_city", "city"):
                index.add(i, "city", row.pick(k))
            for k in ("tour_type", "trek_type", "difficulty_level", "difficulty"):
                value = row.pick(k)
                index.add(i, "category", value)
                if value and normalize(str(value)) == "trek":
                    index.add(i, "category", "trekking")
    for i, r in enumerate(trips):
        index.add(i, "departure", _code(r), exact=True)
    frame = req.prior.switch("excursion")
    hits, frame = index.search(req, frame)
    fresh = any(h.positions for h in hits.values())
    if fresh and not req.has("those|these|its|of them|same|in that|also|aur|and on|about"):
        hits, frame = index.search(req, Frame("excursion"))
    extra = "tour trek excursion age old year aged base camp basecamp elevation altitude high right pickup pick up departure confirmed tentative scheduled cancelled booked booking fewer fewest point meeting difficulty duration long season participant return date when free".split()
    if timetable.date_expression(req):
        extra += list(timetable._MONTHS)
    require(not list(unbound(data, req, hits, extra)))
    require(
        not req.has(
            "phone|email|name of|address|with my|week|complaint|payment|contact|why|review|rating"
        )
    )
    if req.has("trek|trekking"):
        require("category" in hits or "subject" in hits)
    require(hits or req.has("departures?|tours?|excursions?") or frame.operation)
    selected = [
        t for i, t in enumerate(tours) if all(i in h.values for k, h in hits.items() if k != "departure")
    ]
    require(selected)
    selected = [t for t in selected if t.active() and all(p.active() for p in data.related(t, "offer"))]
    if (
        req.has("departure|departures|pickup|pick up|meeting|booked|bookings|seat|return date")
        or "departure" in hits
        or frame.operation == "departures"
    ):
        departures = [
            r for i, r in enumerate(trips) if "departure" not in hits or i in hits["departure"].values
        ]
        related = [d for d in departures if one(data.related(d, "offer")) in selected and d.active()]
        if "departure" in hits:
            require(len(related) == len(departures))
        return _departures(data, req, related, frame.switch("excursion", "departures"))
    return _catalog(data, req, selected, frame.switch("excursion", "catalog"))
