"""Departures with two ordered terminals, an assigned craft and class-based fares."""

from dataclasses import replace

from support import ledger, policy, ranges, terms, timetable
from support.dialogue import Frame
from support.evidence import date_label, day, number, one, qty, reply, require, text
from support.language import as_number, normalize
from support.matching import Index
from support.relevance import unbound

_PORT = ("port_code", "terminal_code", "airport_code", "stop_code", "station_code")
_PORT_NAME = ("port_name", "terminal_name", "airport_name", "stop_name", "station_name")
_FROM = (
    "origin_port",
    "origin_port_code",
    "origin_terminal",
    "origin_airport",
    "origin_station",
    "origin_code",
    "from_port",
    "from_terminal",
    "from_station",
)
_TO = (
    "destination_port",
    "destination_port_code",
    "destination_terminal",
    "destination_airport",
    "destination_station",
    "destination_code",
    "to_port",
    "to_terminal",
    "to_station",
)
_VEHICLE = ("vessel_class", "ship_class", "boat_class", "aircraft_class", "vessel_type", "aircraft_type")
_FOR = (
    "vessel_class_applies",
    "applicable_vessel_class",
    "aircraft_class_applies",
    "applicable_aircraft_class",
    "applies_to_class",
    *_VEHICLE,
)
_CLASS = ("class_label", "fare_class_name", "class_name", "fare_label", "ticket_class_name")
_FARE = ("effective_fare", "net_fare", "final_fare", "fare_per_person", "fare_per_passenger")
_ROUTE = ("route_code", "route_id")
_NUMBER = (
    "sailing_code",
    "sailing_id",
    "flight_code",
    "flight_no",
    "trip_code",
    "departure_code",
    "trip_id",
    "journey_id",
    "voyage_code",
)
_MIN = ("min_passengers", "minimum_passengers")
_DIRECTION = ("direction_label", "travel_direction", "direction")
_SEATS = ("seats_sold", "tickets_sold", "sold_seats")
_COUNT = ("passenger_count", "num_passengers", "number_of_passengers")
_RATE = ("fare_per_passenger", "price_per_passenger", "fare_per_passenger_inr")
_WORDS = """
departure depart leave sail set off depart arrival arrive reach landing station ferry port journey sailing
flight sail boat vessel aircraft ship plane route trip go travel board would passenger active ticket fare class rate
scheduled schedule distance shortest longest length minimum require requirement passenger time total today tomorrow yesterday
planned actual actually taken was did does sold total available assigned run identity named called hop carry operate
those donon dono milakar mila kar jod add it them that same which how much only also uske liye us kitna hai
from to tak ke liye chalta jayega jaati nikalti kab jaana km kilometre kilometer
""".split()


def supported(data):
    kinds = {s.kind for s in data.shapes.values()}
    return {"terminal", "craft", "trip"} <= kinds and any(
        s.kind == "offer" and s.fields.keys() & set(_FROM) and s.fields.keys() & set(_TO)
        for s in data.shapes.values()
    )


def _positive(raw):
    n = number(raw)
    require(n == int(n) and n >= 0)
    return n


def _sold(row):
    return f"{text(row.pick(*_NUMBER))} has {qty(_positive(row.pick(*_SEATS)))} seats sold"


def booked(purchase):
    req, header, data = purchase.req, purchase.header, purchase.data
    if not header.has(*_COUNT) or not header.has(*_NUMBER) or not header.has(*_RATE):
        return None
    trip = one(data.related(header, "trip"))
    if req.has("sold|bike|biki|bik gaye|bik gayi") and req.has("seats?|tickets?"):
        require(
            req.has("sailing|flight|trip|ferry|voyage")
            and not req.has("how much|by|who|when|left|unsold|before|after|last")
        )
        return reply(_sold(trip))
    if req.has(
        "refund|cancel|change|when|why|how long|booked at|tax|discount|method|channel|status of payment|payment status"
    ):
        return None
    if not req.has("passengers?|travell?ers?|how many seat|paid|did i pay|status|how many tickets"):
        return None
    require(
        not req.has(
            "where|why|remaining|late|others|other|tell me about|all|each of|names?|seat (?:no|allocation)|were sold"
        )
    )
    state = text(header.get("state"))
    n = _positive(header.pick(*_COUNT))
    require(n > 0)
    key = one(k for k in _RATE if header.has(k))
    rate = ledger.Amount(number(header.pick(key)), ledger.currency_of(data, header, key))
    paid = ledger.amount(data, header, "paid")
    require(paid and rate.value >= 0 and paid.currency == rate.currency)
    code = text(header.pick("class_code", "fare_code", "fare_class_code", "ticket_class"))
    when = trip.pick("service_date", "departure_date", "travel_date")
    leg = text(trip.pick(*_NUMBER)) + (f" on {date_label(when)}" if when else "")
    return reply(
        f"{purchase.title} is {state} for {leg}. {qty(n)} passenger{'s' if n != 1 else ''}, class {code} at {rate} each. Recorded amount paid {paid}"
    )


def _terminals(req, frame, ports):
    idx = Index()
    for i, r in enumerate(ports):
        idx.add(i, "place", r.pick(*_PORT), exact=True)
        idx.add(i, "place", r.pick(*_PORT_NAME))
    idx.exclude_place_fragments(
        "station airport road port stop pier jetty ghat terminal platform landing ferry boat harbour departure".split()
    )
    parts = req.parts
    between = [
        i
        for i, w in enumerate(parts)
        if w in {"from", "to", "se"} and (not i or parts[i - 1] not in {"up", "inme", "unme"})
    ]
    # Split on the second marker in "to X from Y" and "from X to Y".
    require(len(between) <= 2)
    selected = {}
    end = between[-1] if between else len(parts)
    for a, b in ((0, end), (end + 1, len(parts))):
        if b <= a:
            continue
        sub = replace(req, parts=parts[a:b], q=" ".join(parts[a:b]))
        found, _ = idx.search(sub, Frame())
        if found:
            hit = found["place"]
            selected[a] = replace(hit, positions=frozenset(a + i for i in hit.positions))
    fresh = {}
    for start, hit in selected.items():
        if start > 0:
            role = "origin" if parts[end] == "from" else "destination"
        else:
            require(end < len(parts))
            role = "destination" if parts[end] == "from" else "origin"
        fresh[role] = hit
    require(len(fresh) >= len(between))
    if between and parts[end] in {"to", "from"}:
        require(("destination" if parts[end] == "to" else "origin") in fresh)
    if fresh and len(fresh) == 1 and not req.has("instead|same|what about|how about|there"):
        frame = frame.edit(origin=None, destination=None)
    for role in ("origin", "destination"):
        if role in fresh:
            frame = frame.edit(**{role: fresh[role].utterance})
        elif name := frame.get(role):
            saved = replace(req, parts=tuple(name.split()), q=name)
            restored, _ = idx.search(saved, Frame())
            require("place" in restored)
            fresh[role] = replace(restored["place"], positions=frozenset())
    return {k: ports[one(h.values)] for k, h in fresh.items()}, fresh, frame


def _place(r):
    return f"{text(r.pick(*_PORT_NAME))} ({text(r.pick(*_PORT))})"


def _matches(route, ports):
    return all(
        route.pick(*(_FROM if role == "origin" else _TO)) == r.pick(*_PORT) for role, r in ports.items()
    )


def _route_label(data, route):
    endpoints = data.related(route, "terminal")
    a, b = (
        one(t for t in endpoints if t.pick(*_PORT) == route.pick(*fields)) for fields in (_FROM, _TO)
    )
    require(a is not b)
    return f"{text(route.pick(*_ROUTE))} {_place(a)} to {_place(b)}"


def _distance(row):
    km = number(row.pick("distance_km", "length_km", "route_length_km"))
    require(km > 0)
    return km


def _routes(data, req, routes, hits, ports, frame):
    selected = [
        r
        for i, r in enumerate(routes)
        if all(i in h.values for k, h in hits.items() if k in {"leg", "direction"})
        and _matches(r, ports)
    ]
    if req.has("scheduled") or frame.get("scheduled"):
        frame = frame.edit(scheduled=1)
        require(all(type(r.pick("is_scheduled", "scheduled")) is bool for r in selected))
        selected = [r for r in selected if r.pick("is_scheduled", "scheduled")]
    if req.has("minimum|at least|min") and req.has("passenger|passengers"):
        bounds = ranges.bounds(req.q, r"passengers?", bare=True)
        require(
            bounds
            and req.has("minimum passengers?|minimum (?:number|count) of passengers?|min passengers?")
        )
        frame = frame.edit(minimum=ranges.pack(bounds))
    if frame.get("minimum"):
        bounds = ranges.unpack(frame.get("minimum"))
        selected = [r for r in selected if ranges.within(_positive(r.pick(*_MIN)), bounds)]
    if req.has("shortest|longest"):
        frame = frame.edit(by_distance="short" if req.has("shortest") else "long")
    require(selected)
    if order := frame.get("by_distance"):
        limit = (min if order == "short" else max)(_distance(r) for r in selected)
        selected = [r for r in selected if _distance(r) == limit]
    return selected, frame


def _route_info(data, req, selected):
    lines = []
    for route in selected:
        title = _route_label(data, route)
        if route.has(*_DIRECTION):
            title += ", " + text(route.pick(*_DIRECTION))
        if route.has(*_MIN):
            title += f", minimum {qty(_positive(route.pick(*_MIN)))} passengers"
        if req.has("scheduled"):
            title += ", scheduled"
        lines.append(f"{title}, {qty(_distance(route))} km")
    return reply(". ".join(sorted(lines)))


def _trips(data, req, frame, selected, hits):
    date = timetable.requested_date(req, frame, data)
    if expression := timetable.date_expression(req):
        frame = frame.edit(date=expression)
    trips = []
    for i, t in enumerate(data.rows("trip")):
        if "service" in hits and i not in hits["service"].values:
            continue
        if one(data.related(t, "offer")) not in selected:
            continue
        when = t.pick("service_date", "travel_date", "departure_date")
        if date and day(when) != date:
            continue
        if when is not None:
            require(day(when) == policy.local_date(data, t.get("start")))
        trips.append(t)
    require(trips)
    return trips, frame


def _craft(data, t):
    return one(data.related(t, "craft"))


def _trip_state(row):
    return text(row.pick("sailing_status", "flight_status", "trip_status", "service_status", "status"))


def _schedule(data, req, frame, trips):
    if req.has("sold|bike|biki") and req.has("seat|tickets?"):
        return reply(_sold(one(trips))), frame
    if req.has("vessel|boat|ship|aircraft|plane|craft"):
        t = one(trips)
        vessel = _craft(data, t)
        name = text(vessel.pick("vessel_name", "aircraft_name", "boat_name", "ship_name"))
        return reply(f"{text(t.pick(*_NUMBER))} uses {name} ({text(vessel.pick(*_VEHICLE))})"), frame
    require(
        req.has("depart|departure|leave|time|sailing|arrival|arrive|reach|kab|schedule|flight|status")
        or frame.operation == "schedule"
    )
    require(
        not req.has(
            "under|over|duration|how long|delay|earliest|first|latest|last|available|capacity|how many|night|seat|bookable|cheap|before|after"
        )
    )
    arrival = req.has("arrival|arrive|reach")
    actual = req.has("actual|actually|did|was")
    lines = []
    for t in trips:
        actual_time = (
            t.pick("actual_arrival", "actual_arrival_at")
            if arrival
            else t.pick("actual_departure", "actual_departure_at")
        )
        planned = (
            t.pick("planned_arrival", "planned_arrival_at", "scheduled_arrival")
            if arrival
            else t.get("start")
        )
        require(not actual or actual_time)
        title = text(t.pick(*_NUMBER)) + f" ({_trip_state(t)})"
        event = "arrival" if arrival else "departure"
        line = f"{title}. Planned {event} {ledger.render_date(data, planned)}"
        if actual_time:
            line += f", actual {ledger.render_date(data, actual_time)}"
        lines.append(line)
    return reply(". ".join(sorted(lines))), frame.switch("crossings", "schedule")


def _price(data, r):
    key = one(k for k in _FARE if r.has(k))
    value = number(r.pick(key))
    require(value >= 0)
    if r.has("discount_pct", "discount_percent") and r.has("base_fare"):
        pct = number(r.pick("discount_pct", "discount_percent"))
        require(0 <= pct <= 100 and value == number(r.pick("base_fare")) * (100 - pct) / 100)
    basis = terms.values(data, "basis")
    if basis:
        require(
            normalize(one(basis))
            in {"per passenger", "per person", "passenger", "per ticket", "per seat"}
        )
    else:
        require(key in {"fare_per_person", "fare_per_passenger"})
    return ledger.Amount(value, ledger.currency_of(data, r, key))


def _line(data, r, n):
    price = _price(data, r)
    total = ledger.Amount(n * price.value, price.currency)
    label = f"{text(r.pick(*_CLASS))} ({text(r.pick('class_code', 'fare_code'))}, {text(r.pick(*_FOR))})"
    s = label + f" at {price} per passenger"
    if n != 1:
        s += f" × {qty(n)} = {total}"
    return s, total


def _fares(data, req, index, fares, hits, frame, trips):
    require(
        not req.has(
            "base|original|discount|back|available|sold|adults?|children|return|round trip|reserve|refundable|inclusive|tax|fees?|tonight|also include|free"
        )
    )
    eligible = {i for i, r in enumerate(fares) if policy.current_rule(data, r)}
    for k in ("craft", "grade"):
        if k in hits:
            eligible.intersection_update(hits[k].values)
    if trips is not None:
        kinds = {
            _craft(data, t).pick(*_VEHICLE)
            for t in trips
            if _trip_state(t).casefold() not in {"cancelled", "canceled", "suspended", "withdrawn"}
        }
        require(kinds and None not in kinds)
        eligible = {i for i in eligible if fares[i].pick(*_FOR) in kinds}
    combining = req.has(r"both|together|combined|dono|donon|milakar|mila kar|add them")
    if combining:
        require(
            "grade" in hits
            and not hits["grade"].positions
            and frame.get("other")
            and frame.get("quantity")
            and not req.codes
        )
        other = frame.get("other")
        prev, _ = index.search(replace(req, parts=tuple(other.split()), q=other), Frame())
        require("grade" in prev and "craft" in hits and not hits["craft"].positions)
        older = one(
            i for i in prev["grade"].values & hits["craft"].values if policy.current_rule(data, fares[i])
        )
        first, x = _line(data, fares[older], number(frame.get("other_n")))
        second, y = _line(data, fares[one(eligible)], number(frame.get("quantity")))
        return reply(f"{first}. {second}. Combined total {x.add(y)}"), frame
    limits = ranges.bounds(req.q, bare=True)
    if limits:
        frame = frame.edit(budget=ranges.pack(limits))
    elif frame.get("budget"):
        limits = ranges.unpack(frame.get("budget"))
    eligible = {i for i in eligible if ranges.within(_price(data, fares[i]).value, limits)}
    require(eligible)
    if req.has("rs|inr|rupee"):
        require(all(_price(data, fares[i]).currency == "INR" for i in eligible))
    if req.has("lowest|cheapest|most expensive|highest"):
        require(len({_price(data, fares[i]).currency for i in eligible}) == 1)
        fn = min if req.has("cheapest|lowest") else max
        low = fn(_price(data, fares[i]).value for i in eligible)
        eligible = {i for i in eligible if _price(data, fares[i]).value == low}
    skip = {p for h in hits.values() for p in h.positions}
    nums = [as_number(w) for i, w in enumerate(req.parts) if i not in skip and as_number(w) is not None]
    if limits:
        require(not req.has("total|sum|combined"))
        require(not nums or sorted(nums) == sorted(b.limit.amount for b in limits))
        nums = []
    if nums:
        require(
            "grade" in hits and req.has("tickets?|passengers?|seat|take|need|want|and|total|aur|for")
        )
        n = one(nums)
        require(n == int(n) and 1 <= n <= 500)
    elif frame.get("quantity") and not ("grade" in hits and hits["grade"].positions):
        n = number(frame.get("quantity"))
    else:
        n = 1
    if n > 1 or req.has("total"):
        require(len(eligible) == 1)
    lines = [_line(data, fares[i], n)[0] for i in eligible]
    combo = (
        req.has("same|also|and|aur")
        and req.prior.get("match_grade")
        and "grade" in hits
        and hits["grade"].positions
        and "craft" in hits
        and hits["craft"].utterance == req.prior.get("match_craft")
        and req.prior.get("quantity")
        and not trips
    )
    frame = frame.edit(
        quantity=n if len(lines) == 1 else None,
        other=req.prior.get("match_grade") if combo else None,
        other_n=req.prior.get("quantity") if combo else None,
    )
    return reply(". ".join(sorted(lines))), frame.switch("crossings", "fare")


def resolve(data, req):
    if req.has(
        "rules?|policy|refund|cancel|baggage|luggage|service animal|pets?|how early|night|why|food|weather"
    ):
        return None
    routes = [r for r in data.rows("offer") if r.has(*_FROM) and r.has(*_TO)]
    fares = [
        r for r in data.rows("offer", "tariff") if r.has(*_FOR) and r.has(*_CLASS) and r.has(*_FARE)
    ]
    index = Index()
    for i, r in enumerate(fares):
        index.add(i, "grade", r.pick(*_CLASS))
        index.add(i, "grade", r.pick("class_code", "fare_code"), exact=True)
        index.add(i, "craft", r.pick(*_FOR), exact=True)
    index.exclude_fragments(
        "grade",
        "deck ticket seat passenger class fare flight sailing departure service trip journey vessel train booking".split(),
    )
    for i, r in enumerate(routes):
        index.add(i, "leg", r.pick(*_ROUTE), exact=True)
        index.add(i, "direction", r.pick(*_DIRECTION), exact=True)
    for i, r in enumerate(data.rows("trip")):
        index.add(i, "service", r.pick(*_NUMBER), exact=True)
    frame = req.prior.switch("crossings")
    if not req.short and not req.has(
        "how about|what about|uske|uska|then|same|there|also|inme se|unme se"
    ):
        frame = Frame("crossings")
    hits, frame = index.search(req, frame)
    ports, places, frame = _terminals(req, frame, data.rows("terminal"))
    hits.update(places)
    require(
        not req.has(
            "not|no|without|except|but|for me|buy|book now|discounted|near|only if|after|before|any other|when can"
        )
    )
    require(not list(unbound(data, req, hits, _WORDS)))
    selected, frame = _routes(data, req, routes, hits, ports, frame)
    price = bool(
        "grade" in hits or req.has("tickets?|fare|fares|price|cost|total|cheapest|passenger rate")
    )
    if (
        not price
        and req.has("route|routes|shortest|longest|distance|minimum passengers?")
        and not req.has(
            "time|depart|arrival|leave|sailing|flight|today|tomorrow|actual|scheduled departure"
        )
    ):
        return _route_info(data, req, selected), frame.switch("crossings", "route")
    trips = None
    if not price or ports or frame.get("by_distance") or hits.keys() & {"direction", "leg", "service"}:
        trips, frame = _trips(data, req, frame, selected, hits)
    if price:
        return _fares(data, req, index, fares, hits, frame, trips)
    return _schedule(data, req, frame, trips)
