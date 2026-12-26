"""Local-day departures, ordered route endpoints, seat checks, fares and ties."""

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from support.dialogue import Frame
from support.evidence import Missing, clock, date_label, money, number, one, qty, reply, require, text
from support.language import Request, as_number, digits, tokens
from support.policy import reference, timezone
from support.reader import Data, Row

_MONTHS = {
    name: month
    for month in range(1, 13)
    for name in (
        date(2024, month, 1).strftime("%B").lower(),
        date(2024, month, 1).strftime("%b").lower(),
    )
}


def date_expression(req: Request):
    """Keep the customer's expression, never a date resolved from a database clock."""
    if m := re.search(r"\b\d{4}-\d{2}-\d{2}\b", digits(req.raw)):
        return date.fromisoformat(m[0]).isoformat()
    if m := re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? (" + "|".join(_MONTHS) + r")(?: (\d{4}))?\b", req.q):
        if m[3]:
            return date(int(m[3]), _MONTHS[m[2]], int(m[1])).isoformat()
        return f"md:{_MONTHS[m[2]]}-{int(m[1])}"
    if m := re.search(r"\b(" + "|".join(_MONTHS) + r") (\d{1,2})(?:st|nd|rd|th)?(?: (\d{4}))?\b", req.q):
        if m[3]:
            return date(int(m[3]), _MONTHS[m[1]], int(m[2])).isoformat()
        return f"md:{_MONTHS[m[1]]}-{int(m[2])}"
    if req.has(r"today|tomorrow|yesterday|kal|tonight"):
        past = req.has("yesterday|tha|thi|thee|was|were|did")
        future = req.has("tomorrow|hoga|hogi|will|aayega")
        if req.has("kal"):
            require(past != future)
        delta = 0 if req.has("today|tonight") else int(future) - int(past)
        return f"relative:{delta}"
    return None


def requested_date(req: Request, frame: Frame, data: Data) -> date | None:
    expression = date_expression(req) or frame.get("date")
    if not expression:
        return None
    if ":" not in expression:
        return date.fromisoformat(expression)
    anchor = reference(data)
    require(anchor)
    if isinstance(anchor, datetime):
        if anchor.tzinfo:
            zone = timezone(data)
            require(zone)
            anchor = anchor.astimezone(zone)
        anchor = anchor.date()
    basis, value = expression.split(":")
    if basis == "relative":
        return anchor + timedelta(days=int(value))
    require(basis == "md")
    month, day = map(int, value.split("-"))
    return date(anchor.year, month, day)


def requested_times(req: Request) -> tuple[time, ...]:
    m = re.search(r"\b(\d{1,2}):(\d\d)\s*([ap]\.?m\.?)?", digits(req.raw.lower()))
    if m:
        h, minute, half = int(m[1]), int(m[2]), m[3]
        exact = m[1].startswith("0")
    elif m := re.search(r"\b(sava|sawa|paune|pone|saadhe|sadhe)\s+(\w+)", req.q):
        value = as_number(m[2])
        require(value and 1 <= value <= 12 and int(value) == value)
        h, minute, half, exact = int(value), 15, None, False
        if m[1] in {"paune", "pone"}:
            h, minute = h - 1, 45
        elif m[1] in {"sadhe", "saadhe"}:
            minute = 30
    elif m := re.search(r"\b(\d{1,2})\s*([ap]m)\b", req.q):
        h, minute, half, exact = int(m[1]), 0, m[2], False
    else:
        return ()
    require(0 <= h <= 23 and 0 <= minute <= 59)
    evening = req.has(r"shaam|sham|evening|night|raat|afternoon|pm") or bool(half and half[0] == "p")
    morning = req.has("subah|morning|am") or bool(half and half[0] == "a")
    require(not (morning and evening))
    if morning or evening:
        require(1 <= h <= 12)
        return (time(h % 12 + 12 * int(evening), minute),)
    if 1 <= h <= 12 and not exact:
        return time(h % 12, minute), time(h % 12 + 12, minute)
    return (time(h, minute),)


def _endpoints(rows, sites, req: Request, frame: Frame):
    values = {v for r in rows for v in (r.get("origin"), r.get("destination")) if v}
    hits = {}
    for name in values:
        aliases = {str(name)}
        for site in sites:
            if site.get("name") == name:
                aliases.update(
                    str(value)
                    for field, value in site.fields.items()
                    if field.endswith("_name") and value
                )
        for alias in aliases:
            if match := re.search(r"(?<!\S)" + re.escape(" ".join(tokens(alias))) + r"(?!\S)", req.q):
                hits[(match.start(), match[0])] = name
    if req.has(r"(?:from|to) (?!book|travel|reach|leave|reserve)\w+|से|se .*tak"):
        # Unbound place names must not collapse into an all-destinations search.
        require(hits)
        if req.has(r"\w+ to \w+|from \w+(?: \w+)* to"):
            require(
                len(hits) == 2
                or req.has(
                    r"^(?:fare|price|cost|first|last|cheapest|trip|tickets?|buses?|trains?) to \w+"
                )
            )
    if len(hits) == 2:
        first, second = sorted(hits)
        reverse = bool(
            re.search(r"\bto\s*$", req.q[: first[0]]) and re.search(r"\bfrom\s*$", req.q[: second[0]])
        )
        a, b = (second, first) if reverse else (first, second)
        frame = frame.edit(origin=a[1], destination=b[1])
    elif hits:
        require(len(hits) == 1)
        i, value = next(iter(hits))
        if re.search(r"\bto\s*$", req.q[:i]):
            frame = frame.edit(destination=value)
        elif re.search(r"\bfrom\s*$", req.q[:i]):
            frame = frame.edit(origin=value)
        else:
            raise Missing()

    def matches(raw, v):
        if not raw:
            return True
        aliases = [v]
        for site in sites:
            if site.get("name") == v:
                aliases.extend(
                    value for field, value in site.fields.items() if field.endswith("_name") and value
                )
        return any(raw == " ".join(tokens(str(a))) for a in aliases)

    return [
        r for r in rows if all(matches(frame.get(k), r.get(k)) for k in ("origin", "destination"))
    ], frame


@dataclass(slots=True)
class Departure:
    row: Row
    day: date
    start: time
    settings: list[Row]

    def seats(self):
        value = self.row.get("stock")
        if value is None and not self.row.field("stock"):
            value = self.row.pick("seats", "slots", "places")
        seats = number(value)
        if self.row.field("taken"):
            seats -= number(self.row.get("taken"))
        require(0 <= seats == int(seats))
        return seats

    def fare(self):
        return self.row.amount()

    def per_person(self):
        key = self.row.field("price") or ""
        if key.endswith(("per_person", "per_passenger", "per_seat", "per_ticket")):
            return True
        bases = {
            str(s.get("basis")).casefold().strip() for s in [self.row, *self.settings] if s.get("basis")
        }
        return len(bases) == 1 and next(iter(bases)) in {
            "per person",
            "per ticket",
            "per passenger",
            "per seat",
            "each",
            "passenger",
            "person",
        }


def _departure(row: Row, data: Data):
    settings = [
        s for s in data.rows("setting") if not s.has("route") or s.pick("route") == row.pick("route")
    ]
    raw = str(row.get("start"))
    if len(raw) > 10 and raw[4] == "-":
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo:
            from zoneinfo import ZoneInfo

            zones = {r.get("timezone") for r in [row, *settings] if r.get("timezone")}
            zone = ZoneInfo(one(zones)) if zones else timezone(data)
            require(zone)
            dt = dt.astimezone(zone)
        d, t = dt.date(), dt.time()
    else:
        d = date.fromisoformat(
            str(
                row.pick(
                    "depart_date",
                    "departure_date",
                    "service_date",
                    "travel_date",
                    "trip_date",
                    "date",
                    "travel_day",
                )
            )
        )
        t = time.fromisoformat(raw)
    return Departure(row, d, t, settings)


def journey(data: Data, req: Request):
    rows = data.rows("trip")
    require(
        rows and not req.has(r"child\w*|bachhe|kids?|arrival|arrive|duration|refund|discount|book now")
    )
    frame = req.prior.switch("journey")
    if req.has("lowest|minimum|cheapest|cheaper|least expensive"):
        op = "lowest"
    elif req.has("first|earliest|last|latest|final"):
        op = "first" if req.has("first|earliest") else "last"
    elif req.has("left|remaining|available|availability|free seat|empty"):
        op = "seats"
    elif req.has(r"fare\w*|price|cost|kitna|how much|charge"):
        op = "fare"
    elif req.has(r"list|schedule|departure\w*|timetable|timings?"):
        op = "list"
    else:
        op = frame.operation or "list"
    if op in {"first", "last", "list"} and op != frame.operation:
        frame = frame.edit(people=None, time=None, exclude=None)
    frame = frame.switch("journey", op)
    rows, frame = _endpoints(rows, data.rows("site"), req, frame)
    if req.has(
        "operator|pets?|luggage|bag|baggage|free|today night|night|weather|nightly|refund|policy|food|why|rules?|terms?|allowed|review|amenities|facilities|bus type|cancelled|canceled|delay|wifi|ticket class|route status|cancellation|how early|how long before|suspended|holiday|weekend|tomorrow night"
    ):
        raise Missing()
    if any(r.has("route") for r in rows):
        route = frame.get("route")
        for r in rows:
            val = str(r.pick("route")).casefold()
            if re.search(r"\b(?:route|line) " + re.escape(val) + r"(?!\S)", req.q):
                route = val
                break
        if route:
            rows = [r for r in rows if str(r.pick("route")).casefold() == route]
            frame = frame.edit(route=route)
        else:
            require(len({r.pick("route") for r in rows}) <= 1)
    elif any(r.has("route_code", "route_id") for r in rows):
        require(not req.has("route|line"))
        require(len({r.pick("route_code", "route_id") for r in rows}) == 1)
    day = requested_date(req, frame, data)
    if expression := date_expression(req):
        frame = frame.edit(date=expression)
    times = requested_times(req)
    exclude = req.has("except|skip|exclude|chhod ke|other than|not at")
    if times:
        frame = frame.edit(time=",".join(t.isoformat() for t in times), exclude="1" if exclude else None)
    elif frame.get("time"):
        times = tuple(time.fromisoformat(s) for s in frame.get("time").split(","))
        exclude = bool(frame.get("exclude"))
    # A clock's minutes are never the number of passengers.
    quantities = " ".join(tokens(re.sub(r"\d{1,2}:\d\d", "clock", req.raw), language=True))
    if m := re.search(r"\b(\w+) (?:passengers?|persons?|people|tickets?|seat|ke kitna)\b", quantities):
        n = as_number(m[1])
        if n is not None:
            require(1 <= n <= 500 and n == int(n))
            frame = frame.edit(people=int(n))
    people = int(frame.get("people", 1))
    trips = [_departure(r, data) for r in rows if r.active()]
    if day is not None:
        trips = [t for t in trips if t.day == day]
    require(len({t.day for t in trips}) == 1)
    if times:
        trips = [t for t in trips if (t.start in times) != exclude]
    require(trips)
    if op == "lowest":
        trips = [t for t in trips if t.seats() >= people]
        require(trips)
        require(len({data.currency(t.row) for t in trips}) == 1)
        low = min(t.fare() for t in trips)
        trips = [t for t in trips if t.fare() == low]
    if op in {"first", "last"}:
        pick = (min if op == "first" else max)(t.start for t in trips)
        trips = [t for t in trips if t.start == pick]
    strings = []
    for trip in sorted(trips, key=lambda t: t.start):
        r = trip.row
        prefix = ""
        if r.get("origin") and r.get("destination"):
            prefix = f"{text(r.get('origin'))} to {text(r.get('destination'))} "
        line = f"{prefix}{clock(trip.start)}"
        if op == "seats":
            line += f" has {qty(trip.seats())} seat{'s' if trip.seats() != 1 else ''} left"
        if op in {"fare", "lowest"}:
            value = trip.fare()
            unit = data.currency(r)
            require(people == 1 or trip.per_person())
            line += f" costs {money(value, unit)}"
            if people > 1:
                line += f" per passenger, {money(value * people, unit)} for {people}"
        strings.append(line)
    return reply(f"On {date_label(trips[0].day)}, " + ". ".join(strings)), frame
