"""Time-based rates, equipment charges and once-per-reservation deposits."""

import re

from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import Request, as_number, boundary, normalize
from support.reader import Data
from support.structure import label, parts


def supports(data: Data):
    return any(
        {
            "rate_per_hour",
            "price_per_hour",
            "hourly_rate",
            "hourly_price",
            "daily_rate",
            "rate_per_day",
            "rent_per_day",
            "price_per_day",
            "rental_per_day",
            "day_rate",
            "rate_per_night",
            "nightly_rate",
        }
        & s.fields.keys()
        for s in data.shapes.values()
    )


def _name(row):
    return text(row.get("name") or row.get("code"))


def _rate(row):
    for unit, names in [
        ("hour", ("rate_per_hour", "price_per_hour", "hourly_rate", "hourly_price")),
        (
            "day",
            (
                "rate_per_day",
                "rent_per_day",
                "daily_rate",
                "price_per_day",
                "rental_per_day",
                "day_rate",
            ),
        ),
        ("night", ("rate_per_night", "nightly_rate")),
    ]:
        if row.has(*names):
            return number(row.pick(*names)), unit
    raise Missing()


def _amount(q: str, pattern: str):
    m = re.search(r"\b(\w+(?:\.\d+)?) (?:" + pattern + r")\b", q)
    if not m:
        return None
    count = number(2) if m[1] == "do" else as_number(m[1])
    if count is not None:
        require(0 < count <= 10000)
    return count


def hire(data: Data, req: Request):
    rows = data.rows("offer")
    frame = req.prior.switch("hire")
    if req.has("package\\w*|weekend") or (frame.operation == "packages" and boundary(req.q)):
        options = [r for r in rows if "package" in parts(label(r.shape.relation.name)) and r.active()]
        require(options)
        lim = boundary(req.q)
        options = sorted(
            [r for r in options if not lim or lim.accepts(r.amount())], key=lambda r: r.amount()
        )
        require(options)
        return reply(
            ", ".join(f"{_name(r)} at {money(r.amount(), data.currency(r))}" for r in options)
        ), frame.switch("hire", "packages")
    items = []
    for r in rows:
        try:
            _rate(r)
        except Missing:
            continue
        if r.active():
            items.append(r)
    require(items)
    aliases = {}
    for r in items:
        for name in (_name(r), r.pick("local_name", "hindi_name", "name_local"), r.get("code")):
            if name:
                aliases.setdefault(normalize(name), []).append(r)
    query = normalize(req.q)
    if req.has("who|whose|customer|rented|borrowed"):
        raise Missing()
    categories = {normalize(r.get("category")) for r in items if r.get("category")}
    matching_categories = [
        c for c in categories if re.search(r"(?<!\S)" + re.escape(c) + r"(?!\S)", query)
    ]
    hits = [
        (match.start(), match[0])
        for k in aliases
        if (match := re.search(r"(?<!\S)" + re.escape(k) + r"(?!\S)", query))
    ]
    require(
        req.has(
            r"rent\w*|cost\w*|price\w*|fees?|deposit|due|charges?|per (?:day|hour|night)|cheapest|rate|daily|hourly|total|pay|kiraya|kitna|how much"
        )
        or ((hits or req.prior.topic == "hire") and _amount(req.q, r"hour|min|day|night|nights"))
        or (req.prior.topic == "hire" and req.short)
    )
    if req.prior.topic != "hire" and not hits and not matching_categories:
        require(
            not req.has(r"and|its|it|that one|the other|uska|iska|also|aur")
            or req.has("rooms?|studios?|halls?|equipment|packages?")
        )
    if hits:
        require(len(hits) == 1)
        frame = frame.edit(item=hits[0][1])
    equipment = req.has(
        r"mic\w*|microphone\w*|equipment charge|just equipment|only equipment"
    ) and not req.has("no equipment|without equipment")
    if equipment or (frame.operation == "extra" and not req.has(r"rent|room|booking\w*|total")):
        op = "extra"
    elif req.has(r"total|due now|including deposit|pay now|abhi|pay today|upfront"):
        op = "due"
    elif req.has("deposit"):
        op = "deposit"
    elif req.has("cheapest|lowest|minimum|least expensive"):
        op = "cheapest"
    elif req.has("rent|only|hourly|daily|rate|per hour"):
        op = "rent"
    else:
        op = frame.operation or "rent"
    frame = frame.switch("hire", op)
    primary_cue = req.has(r"room\w*|studio\w*|venue\w*|hall\w*")
    if primary_cue:
        frame = frame.edit(room="1")
    if n := _amount(req.q, r"people|persons?|guests?|adults?"):
        frame = frame.edit(people=n)
    if op == "extra":
        candidates = [
            r for r in items if parts(label(r.shape.relation.name)) & {"equipment", "addon", "extra"}
        ]
        if req.has(r"mic\w*"):
            candidates = [r for r in candidates if re.search(r"\bmic", _name(r), re.I)]
        if n := _amount(req.q, "mic\\w*|equipments?"):
            frame = frame.edit(extras=n)
    elif name := frame.get("item"):
        candidates = aliases.get(name, [])
    else:
        candidates = [
            r
            for r in items
            if not frame.get("room")
            or parts(label(r.shape.relation.name)) & {"room", "studio", "hall", "venue", "space"}
        ]
    if matching_categories:
        category = one(matching_categories)
        candidates = [r for r in candidates if normalize(r.get("category")) == category]
    if lim := boundary(req.q):
        candidates = [r for r in candidates if lim.accepts(_rate(r)[0])]
    if people := frame.get("people"):
        candidates = [r for r in candidates if number(r.get("capacity")) >= number(people)]
    require(candidates)
    if op == "cheapest":
        require(len({(_rate(r)[1], data.currency(r)) for r in candidates}) == 1)
        low = min(_rate(r)[0] for r in candidates)
        candidates = [r for r in candidates if _rate(r)[0] == low]
    duration = None
    if length := _amount(req.q, "hour"):
        duration = length
        unit = "hour"
    elif length := _amount(req.q, "min"):
        duration = length / 60
        unit = "hour"
    elif length := _amount(req.q, "day"):
        duration = length
        unit = "day"
    elif length := _amount(req.q, "night|nights"):
        duration = length
        unit = "night"
    if duration:
        key = "extra_duration" if op == "extra" and req.has(r"mic\w*") else "duration"
        frame = frame.edit(**{key: duration}, unit=unit)
    if req.has(r"ek hi booking|one (?:reservation|booking|contract)"):
        frame = frame.edit(bookings=1)
    elif count := _amount(req.q, r"bookings?|reservations?|contracts?"):
        require(count == int(count))
        frame = frame.edit(bookings=count)
    elif not frame.get("bookings"):
        frame = frame.edit(bookings=1)
    if duration and req.has(r"alag alag|each booking|per booking|separate"):
        frame = frame.edit(duration=duration * number(frame.get("bookings")))
    if op != "extra":
        for item in aliases:
            if match := re.search(r"\b(\w+) " + re.escape(item) + r"s?\b", req.q):
                n = as_number(match[1])
                if n:
                    require(n == int(n))
                    frame = frame.edit(quantity=n)
        if m := re.search(r"\b(?:take|need|want|hire|rent|get) (\w+) (?:of them |units? )?for\b", req.q):
            n = as_number(m[1])
            if n:
                require(n == int(n))
                frame = frame.edit(quantity=n)
        if n := _amount(req.q, r"units?|pieces?|items?"):
            frame = frame.edit(quantity=n)
    results = []
    for item in sorted(candidates, key=_name):
        amount, unit = _rate(item)
        unit_currency = data.currency(item)
        length = number(
            (frame.get("extra_duration") if op == "extra" else None) or frame.get("duration", "1")
        )
        require(unit == frame.get("unit", unit))
        settings = [
            r
            for r in data.rows("setting")
            if r.has(
                "billing_minutes",
                "deposit_per_booking",
                "deposit_per_contract",
                "deposit_per_reservation",
            )
        ]
        if unit == "hour" and length != int(length):
            step = one({number(s.pick("billing_minutes")) for s in settings if s.has("billing_minutes")})
            require(step > 0 and length * 60 % step == 0)
        elif unit != "hour":
            require(length == int(length))
        quantity = number(frame.get("extras" if op == "extra" else "quantity", "1"))
        rental = amount * quantity * length
        title = _name(item)
        line = f"{title} costs {money(amount, unit_currency)} per {unit}"
        if length != 1 or quantity != 1:
            line = (
                f"{title} costs {money(rental, unit_currency)} for {qty(length)} {unit}{'s' if length != 1 else ''}"
                + (f" for {qty(quantity)} units" if quantity != 1 else "")
            )
        if op in {"due", "deposit"}:
            values = [
                r
                for r in [item, *settings]
                if r.has("deposit_per_booking", "deposit_per_contract", "deposit_per_reservation")
            ]
            source = one(values)
            deposit = number(
                source.pick("deposit_per_booking", "deposit_per_contract", "deposit_per_reservation")
            ) * number(frame.get("bookings"))
            adjective = (
                "refundable "
                if source.pick("is_refundable", "deposit_refundable", "refundable") is True
                else ""
            )
            details = f"{adjective}deposit of {money(deposit, unit_currency)}"
            if op == "deposit":
                line = f"{title} has a {details}"
            else:
                require(
                    source.pick("deposit_due_with_rent", "deposit_due_now", "deposit_upfront") is True
                )
                line = f"{title} is {money(rental + deposit, unit_currency)} due now, including {money(rental, unit_currency)} rent and a {details}"
        results.append(line)
    return reply(". ".join(results)), frame
