"""Public routes, their scheduled runs and the actual vehicles assigned to them."""

import re
from datetime import datetime
from decimal import Decimal

from support import ledger, timetable
from support.dialogue import Frame
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import Limit, boundary, tokens

_FEATURES = {
    "wifi": (r"wi ?fi|wireless internet", ("has_wifi", "wifi", "wifi_available", "has_wi_fi")),
    "charging": (
        r"charging|chargers?|charging ports?",
        ("has_charging", "charging", "has_charger", "charging_available", "has_charging_ports"),
    ),
    "water": (r"water|drinking water", ("has_water", "water", "water_available", "drinking_water")),
    "AC": (
        r"ac|air condition(?:ed|ing)",
        ("has_ac", "is_ac", "air_conditioned", "has_air_conditioning"),
    ),
    "toilet": (
        r"toilets?|washrooms?|restrooms?",
        ("has_toilet", "toilet", "has_washroom", "has_restroom"),
    ),
}


def _matches(r, code):
    return str(r).casefold() == code.casefold()


def _vehicle(r):
    return r.pick("bus_id", "vehicle_id", "bus_code", "vehicle_code", "fleet_code")


def _describe(r):
    vehicle_type = r.pick("bus_type", "vehicle_type", "coach_type", "vehicle_class")
    return f"{text(_vehicle(r))} ({text(vehicle_type)})"


def _flag(r, key):
    _, fields = _FEATURES[key]
    if r.has(*fields):
        value = r.pick(*fields)
        require(isinstance(value, bool))
        return value
    if key == "AC":
        s = " ".join(tokens(str(r.pick("bus_type", "vehicle_type", "coach_type") or "")))
        if re.search(r"\bnon ac\b", s):
            return False
        if re.search(r"\bac\b", s):
            return True
    raise Missing()


def _features(req):
    result = {}
    for k, (pattern, _) in _FEATURES.items():
        if m := re.search(r"\b(?:" + pattern + r")\b", req.q):
            result[k] = not re.search(r"\b(?:non|not|no|without|excluding) $", req.q[: m.start()])
    return result


def _vehicle_search(data, req, fleet, frame):
    require(
        not req.has(
            r"or|either|available seats?|left|open seats?|free|remaining|empty|fare|rate|price|cheap\w*|who|owner|driver|wheelchair|breakfast|meal|luggage|today|tomorrow|disability|premium|booking"
        )
    )
    allowed = set(
        "which bus buses vehicles vehicle fleet coach under over above below seats seat capacity has have had is are it does did that this those these any there how many total seats please list show me their at least most less more minimum maximum than and also with for on a the an only of what about do type run runs such ones one not without no non but excluding trip departure hi in same model has wifi wi fi wireless internet charging charger chargers port ports water drinking ac air conditioned conditioning toilet toilets washroom washrooms restroom restrooms".split()
    )
    code = frame.get("vehicle")
    if code:
        fleet = [r for r in fleet if _matches(_vehicle(r), code)]
        require(len(fleet) == 1)
    allowed.update(tokens(code or ""))
    require(not any(word not in allowed and not word.isdigit() for word in req.parts))
    if req.has("that one|that bus|it|those|these|of them"):
        require(code or frame.get("features") or frame.get("count"))
    subset = fleet
    if threshold := boundary(req.q):
        require(req.has("seat|capacity"))
        frame = frame.edit(count=threshold.amount, op=threshold.op)
    if frame.get("count"):
        threshold = Limit(frame.get("op"), number(frame.get("count")))
        subset = [r for r in fleet if threshold.accepts(r.get("capacity"))]
    previous = {k[1:]: k[0] == "+" for k in frame.get("features", "").split("|") if k}
    if req.has("that|it|those|these|of them|also|and"):
        subset = [r for r in subset if all(_flag(r, k) == v for k, v in previous.items())]
    else:
        previous = {}
    requested = _features(req)
    if req.has("does it|is it|does that|has it"):
        require(len(subset) == 1)
    if code or (len(subset) == 1 and req.has("that one|that bus|it") and not req.has("which|list")):
        r = one(subset)
        details = []
        for feature in requested:
            details.append(
                ("WiFi" if feature == "wifi" else feature) + " " + ("yes" if _flag(r, feature) else "no")
            )
        if req.has("seat|capacity"):
            details.append(qty(r.get("capacity")) + " seats")
        if not details:
            require(req.has("type|model"))
        return reply(_describe(r) + (". " + ", ".join(details) if details else "")), frame
    require(requested or frame.get("count") or req.has("all|list|types"))
    for k, v in requested.items():
        if k != "AC":
            subset = [r for r in subset if _flag(r, k) == v]
    if "AC" in requested:
        subset = [r for r in subset if _flag(r, "AC") == requested["AC"]]
    previous.update(requested)
    frame = frame.edit(features="|".join(("+" if want else "-") + k for k, want in previous.items()))
    if not subset:
        return reply("No listed vehicle meets those conditions"), frame
    attrs = ", ".join(
        ("with " if want else "without ") + ("WiFi" if k == "wifi" else k)
        for k, want in previous.items()
    )
    lines = [
        f"{_describe(r)} has {qty(r.get('capacity'))} seats" + (f", {attrs}" if attrs else "")
        for r in subset
    ]
    return reply(". ".join(sorted(lines))), frame


def _fare(data, req):
    req_words = set(
        "what s fare fares cost how much from to inr route trip base peak rate price is the at on so and that for multiplier pricing regular normal can you tell me about please kitna ka hai se tak bus".split()
    )
    routes = [
        r
        for r in data.rows("offer")
        if r.get("origin")
        and r.get("destination")
        and r.has("base_fare", "base_fare_inr", "normal_fare")
    ]
    require(routes)
    frame = req.prior.switch("route", "base")
    rows, frame = timetable._endpoints(routes, [], req, frame)
    require(frame.get("origin") and frame.get("destination"))
    req_words.update(frame.get("origin").split() + frame.get("destination").split())
    require(set(req.parts) <= req_words)
    r = one(rows)
    require(r.active())
    title = f"{text(r.get('origin'))} to {text(r.get('destination'))}"
    op = "multiplier" if req.has("multiplier") else "peak" if req.has("peak") else "base"
    base = number(r.pick("base_fare", "base_fare_inr", "normal_fare"))
    unit = data.currency(r)
    amount = money(base, unit)
    if op == "base":
        return reply(f"The base fare from {title} is {amount}"), frame.switch("route", op)
    factor = number(r.pick("peak_multiplier", "peak_factor", "surge_multiplier"))
    require(factor > 0)
    if op == "multiplier":
        return reply(f"The peak multiplier for {title} is {qty(factor)}×"), frame.switch("route", op)
    return reply(
        f"The peak fare from {title} is {amount} × {qty(factor)} = {money(factor * base, unit)}"
    ), frame.switch("route", op)


def _stamp(r, kind, side):
    keys = (kind + "_" + side, kind + "_" + side + "_at", kind + "_" + side + "_time")
    if kind == "planned":
        keys += ("scheduled_" + side, "scheduled_" + side + "_at")
    return r.pick(*keys)


def _run(data, req, r, frame):
    trip = text(r.pick("trip_id", "trip_code", "journey_ref", "service_no"))
    require(
        not req.has(
            "why|reason|driver|stops?|duration|free|booked|seat|capacity|fare|cost|refund|gate|platform|yesterday|arrival date and|next|today|tomorrow|peak"
        )
    )
    if req.has("vehicle|bus|coach|type") and not req.has("late|delay|time|depart|arriv\\w*"):
        vehicle = one(data.related(r, "fleet"))
        require(not _features(req))
        return reply(f"Trip {trip} uses {_describe(vehicle)}"), frame
    sides = []
    if req.has("depart|departs|departure|departed|leave|start|left"):
        sides.append("departure")
    if req.has("arrive|arrives|arrival|arrived|reach|reached"):
        sides.append("arrival")
    if not sides:
        sides = frame.get("sides", "departure arrival").split()
    if req.has(r"late|delay\w*|early|how many min|on time"):
        op = "delay"
    elif req.has("planned|schedule|scheduled|expected"):
        op = "planned"
    elif req.has("actual|actually|did|arrived|departed"):
        op = "actual"
    else:
        op = frame.operation
    require(op in {"actual", "planned", "delay"})
    for k in ("planned", "actual"):
        a, b = (_stamp(r, k, side) for side in ("departure", "arrival"))
        if a and b:
            require(datetime.fromisoformat(a) <= datetime.fromisoformat(b))
    terms = []
    for side in sides:
        when = _stamp(r, "actual", side)
        if op == "delay":
            planned = _stamp(r, "planned", side)
            require(planned and when)
            minutes = (
                Decimal(
                    str((datetime.fromisoformat(when) - datetime.fromisoformat(planned)).total_seconds())
                )
                / 60
            )
            require(minutes == int(minutes))
            offset = (
                "on time"
                if not minutes
                else f"{qty(abs(minutes))} minute{'s' if abs(minutes) != 1 else ''} {'late' if minutes > 0 else 'early'}"
            )
            terms.append(f"{side} was {offset}")
        else:
            terms.append(f"{op} {side} was {ledger.render_date(data, _stamp(r, op, side))}")
    terms[0] = terms[0][0].upper() + terms[0][1:]
    return reply(f"Trip {trip}. " + " and ".join(terms)), frame.switch("run", op).edit(
        sides=" ".join(sides)
    )


def answer(data, req):
    trips = data.rows("run")
    fleet = data.rows("fleet")
    if not trips and not fleet:
        return None
    if req.has("refund|cancel\\w*|policy|rules?|terms?|compensation|complaint|booking|change|baggage"):
        return None
    if req.has("route|fare|multiplier") and not (req.codes or req.has("which route|what route")):
        return _fare(data, req)
    candidates = []
    for code in req.codes:
        candidates += [
            ("run", r, code)
            for r in trips
            if _matches(r.pick("trip_id", "trip_code", "journey_ref", "service_no"), code)
        ]
        candidates += [("vehicle", r, code) for r in fleet if _matches(_vehicle(r), code)]
    if candidates:
        mode, r, code = one(candidates)
        if mode == "run":
            frame = req.prior.switch("run").edit(run_id=code)
            return _run(data, req, r, frame)
        return _vehicle_search(data, req, fleet, Frame("vehicle", "list").edit(vehicle=code))
    if req.has("trip|bus|buses|fleet|vehicles?") and any(any(c.isalpha() for c in k) for k in req.codes):
        raise Missing()
    if req.has("buses|bus|fleet|vehicles?|coaches") or req.prior.topic == "vehicle":
        return _vehicle_search(data, req, fleet, req.prior.switch("vehicle", "list"))
    if req.prior.topic == "run" and req.has(r"depart\w*|arriv\w*|delay\w*|actual|planned|when|late"):
        require(not req.codes)
        r = one(
            r
            for r in trips
            if _matches(
                r.pick("trip_id", "trip_code", "journey_ref", "service_no"), req.prior.get("run_id")
            )
        )
        return _run(data, req, r, req.prior)
    return None
