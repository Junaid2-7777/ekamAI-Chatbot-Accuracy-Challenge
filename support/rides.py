"""Timed vehicle hire. Separate models, physical units, tariffs and booking lines."""

import re
from collections import defaultdict

from support import ledger, policy, relevance, time_math
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import add_sites, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within

_PLAN = ("plan_label", "plan_name", "rate_name")
_MODEL = ("model_id", "vehicle_model_id")
_TAG = ("fleet_tag", "vehicle_code", "bike_code", "cycle_code", "unit_tag")
_BAND = ("battery_band", "battery_level", "charge_band", "battery_status")
_GEAR = ("gear_type", "gearing", "transmission", "transmission_type")
_FIRST = ("planned_start", "planned_start_at", "scheduled_start")
_END = ("planned_end", "planned_end_at", "scheduled_end")
_STARTED = ("actual_start", "actual_start_at", "ride_started_at")
_ENDED = ("actual_end", "actual_end_at", "ride_ended_at")
_PRICE = ledger.money_fields("effective_fee effective_rate effective_price")
_BASE = ledger.money_fields("base_fee base_rate base_price rate fee price")
_OFF = ledger.money_fields("discount discount_amount")
_KIND = ("charge_kind", "charge_type", "line_kind", "charge_category")
_WAIVED = ("is_waived", "waived")
_NOUNS = set(
    noun(t)
    for t in """
vehicle rent rental hire ride plan rides first second full day half hours minutes min base
effective model listed offered active hub rentable battery band level gear any at with hub stock similar s add on helmet
kaunse unka wo where milega do need old be minimum age year deposit grace period late ho toh agar kitna charge
""".split()
)


def _rate(s):
    return (
        s.kind in {"tariff", "offer"}
        and s.fields.keys() & set(_PLAN)
        and s.fields.keys() & set(_MODEL)
        and s.fields.keys() & set(_BASE + _PRICE)
    )


def _unit(s):
    return (
        s.kind in {"site", "stock", "offer", "fleet"}
        and s.fields.keys() & set(_TAG)
        and s.fields.keys() & set(_MODEL)
        and s.fields.keys() & {"is_rentable", "rentable", "available_for_hire"}
    )


def supported(data):
    return any(_unit(s) for s in data.shapes.values()) and any(_rate(s) for s in data.shapes.values())


def _policy_rows(data, heading):
    return [
        r
        for r in data.rows("rule")
        if r.get("body")
        and policy.current_rule(data, r)
        and (not r.has("is_enforced") or r.pick("is_enforced") is True)
        and re.search(heading, str(r.get("heading") or ""), re.I)
    ]


def _word(s):
    value = as_number(s)
    if value is not None:
        return value
    names = "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    if s in names:
        return number(names.index(s) + 13)
    require(s in tens)
    return number((tens.index(s) + 2) * 10)


def _late(data, req):
    periods = re.findall(r"\b(\w+) min (?:late|overdue)\b", req.q)
    require(
        len(periods) == 1
        and not req.has("more|less|about|over|nearly|at least|earlier|before|other|scooter|bike")
    )
    mins = _word(periods[0])
    rules = [one(_policy_rows(data, k)) for k in ("grace", "overdue|late fee")]
    for r in rules:
        require(
            str(r.pick("applies_to") or "all").casefold() in {"all", "all_models", "any", "general", "*"}
        )
    grace, billing = (policy.clause_text(r) for r in rules)
    free = re.fullmatch(
        r"A (\w+)[ -]minute grace (?:window|period) after the planned end time is not charged[.]?",
        grace,
        re.I,
    )
    fee = re.fullmatch(
        r"Rides returned after the planned end time are billed in whole (\w+)[ -]minute blocks at (\w+) rupees per block[.]?",
        billing,
        re.I,
    )
    require(free and fee)
    window, unit, rate = (_word(w.casefold()) for w in (free[1], fee[1], fee[2]))
    require(window >= 0 and unit > 0 and rate > 0 and data.currency() in {"INR", None})
    if mins <= window:
        line = f"No late fee for {qty(mins)} minutes. {grace}"
    else:
        rest = mins - window
        n, part = divmod(rest, unit)
        line = f"The delay exceeds the {qty(window)}-minute grace window by {time_math.interval(rest)}. The rate is {money(rate, 'INR')} per whole {qty(unit)}-minute block"
        if part:
            line += f". That gives {qty(n)} complete blocks ({money(n * rate, 'INR')}) and {time_math.interval(part)} left over. The rule doesn’t say whether to round up"
        else:
            line += f". {qty(n)} full blocks cost {money(n * rate, 'INR')}"
    return reply(line), Frame("ride_policy", "late")


def _access(data, req, matched):
    if req.has("age|how old|years? old|deposit"):
        require(
            not req.has(r"\d+|my|was|refunded|paid|how long|when|release|return|without|why|pay back")
        )
        rule = one(_policy_rows(data, "age" if not req.has("deposit") else "deposit"))
        body = policy.clause_text(rule)
        require(
            matched
            and all(
                noun(str(m.get("category")).casefold()) in {noun(t) for t in tokens(body)}
                for m in matched
            )
        )
        return reply(body), Frame("ride_policy", "access")
    if req.has("helmet|helmets"):
        rule = one(_policy_rows(data, "helmet"))
        body = policy.clause_text(rule)
        match = re.fullmatch(
            r"(?:a )?helmet add.on costs ([\w.]+) rupees per helmet per ride[.]?", body, re.I
        )
        require(
            match
            and data.currency() in {"INR", None}
            and not req.has("included|deposit|free|mandatory|each ride|rides|buy")
        )
        target = noun(str(rule.pick("applies_to") or "").casefold())
        require(matched and all(noun(str(m.get("category")).casefold()) == target for m in matched))
        rate = _word(match[1].casefold())
        require(rate == number(rule.pick("limit_value")) and rule.pick("limit_unit") == "INR")
        values = [v for w in req.parts if (v := as_number(w)) is not None]
        n = one(values) if values else 1
        require(0 < n <= 100 and n == int(n))
        return reply(
            f"For one {text(target)} ride, helmets cost {money(rate, 'INR')} each. {qty(n)} × {money(rate, 'INR')} = {money(n * rate, 'INR')}"
        ), Frame("ride_policy", "helmet")


def _duration(row):
    if row.has("duration_hours"):
        duration = number(row.pick("duration_hours")) * 60
    else:
        duration = number(row.pick("duration_minutes", "period_minutes"))
    require(duration > 0 and duration == int(duration))
    return duration


def _tariff(data, r):
    price = ledger.price_of(r, data, _PRICE) if r.has(*_PRICE) else None
    base = ledger.price_of(r, data, _BASE) if r.has(*_BASE) else None
    require(base or price)
    if r.has(*_OFF):
        discount = ledger.price_of(r, data, _OFF)
        require(base and base.value >= discount.value)
        effective = base.add(discount, -1)
        require(price is None or price == effective)
        price = effective
    return price or base, base


def _index(models, vehicles, sites, rates):
    ix = Index()
    add_sites(ix, sites)
    for i, m in enumerate(models):
        for v in (m.get("name"), m.pick("model_name"), m.pick("short_name"), m.get("code")):
            ix.add(i, "model", v)
        ix.add(i, "vehicle", m.get("category"))
        ix.add(i, "gear", m.pick(*_GEAR), exact=True)
    for i, u in enumerate(vehicles):
        ix.add(i, "tag", u.pick(*_TAG), exact=True)
        level = u.pick(*_BAND)
        if level and str(level).casefold() not in {"none", "unknown", "na", "n/a"}:
            ix.add(i, "battery", level, exact=True)
    for i, r in enumerate(rates):
        ix.add(i, "tariff", r.pick(*_PLAN), exact=True)
        mins = _duration(r)
        ix.add(i, "tariff", f"{mins} min", exact=True)
        if mins % 60 == 0:
            ix.add(i, "tariff", f"{int(mins // 60)} hour", exact=True)
            if mins == 60:
                ix.add(i, "tariff", "one hour", exact=True)
    return ix


def _site(data, row, sites):
    target = one(data.related(row, "site"))
    require(target in sites)
    return target


def resolve(data, req):
    if req.has("late|overdue") and req.has("min") and req.has("if|agar|charge|fee"):
        return _late(data, req)
    if req.has(
        "book|booking|reserve|my ride|paid|payment|refund|open|opening|closes?|closing|cancel|tomorrow|today|when|yesterday|next|last|start|how long can|policy|rule|rules|late|overdue|return|hold"
    ):
        return None
    vehicles = [r for r in data.rows("site", "stock", "offer", "fleet") if _unit(r.shape)]
    models = [
        m
        for m in data.rows("offer")
        if m.has(*_MODEL) and m.field("name") and not _rate(m.shape) and not _unit(m.shape)
    ]
    sites = [s for s in data.rows("site") if not _unit(s.shape)]
    rates = [r for r in data.rows("tariff", "offer") if _rate(r.shape)]
    if not (models and rates and sites):
        return None
    ix = _index(models, vehicles, sites, rates)
    current, _ = ix.search(req, Frame())
    if not (current.keys() - {"city", "place"} or req.prior.topic == "rides"):
        return None
    frame = req.frame("rides", "list")
    if current.keys() & {"model", "tag", "vehicle"} and not req.has(
        "same|there|instead|aur|uska|this|those|unme|isme|also"
    ):
        frame = Frame("rides")
    hits, frame = ix.search(req, frame)
    require(not list(relevance.unbound(data, req, hits, _NOUNS)))
    require(
        not req.has(
            "without|except|exclude|not|nahi|both|best|why|compare|more than one|including|before|after"
        )
    )

    def accepts(index, roles):
        return all(index in hits[k].values for k in hits.keys() & set(roles.split()))

    matched = [m for i, m in enumerate(models) if accepts(i, "model vehicle gear")]
    if access := _access(data, req, matched):
        return access
    require(hits.keys() & {"vehicle", "gear", "model", "tag", "battery", "tariff"})
    if req.has("battery"):
        require("battery" in hits)
    if req.has("gear"):
        require("gear" in hits or "model" in hits)
    if req.has("hour|day|min"):
        require("tariff" in hits and hits["tariff"].positions)
    if req.has("cheapest|lowest|most expensive|highest|costliest"):
        frame = frame.edit(sort="min" if req.has("cheapest|lowest") else "max")
    positions = {position for hit in hits.values() for position in hit.positions}
    numeric_limits = bounds(req.q, bare=True)
    for idx, w in enumerate(req.parts):
        if idx not in positions and w.isdecimal():
            require(any(as_number(w) == span.limit.amount for span in numeric_limits))
    if limits := numeric_limits:
        require(
            not req.has("battery.*below|less.*battery|under.*hour|over.*hour|above.*hour|below.*hour")
            or ("tariff" in hits and hits["tariff"].positions and req.has("price|cost|fee|rate"))
        )
        frame = frame.edit(budget=pack(limits))
    if req.has("base|effective|price|fee|rate|cost"):
        frame = frame.edit(base="yes" if req.has("base") else None)
    scope = [s for i, s in enumerate(sites) if accepts(i, "place city")]
    rows = defaultdict(list)
    for i, v in enumerate(vehicles):
        if (
            not accepts(i, "tag battery")
            or not v.active()
            or v.pick("is_rentable", "rentable", "available_for_hire") is not True
        ):
            continue
        hub = _site(data, v, sites)
        if not hub.active() or hub not in scope:
            continue
        m = one(data.related(v, "offer"))
        if m in matched and m.active():
            rows[m].append((v, hub))
    if req.has("available|rentable|where|stock"):
        frame = frame.edit(available="yes")
    need_unit = bool(hits.keys() & {"tag", "place", "city", "battery"} or frame.get("available"))
    selected = [m for m in matched if m.active() and (not need_unit or rows.get(m))]
    if not selected:
        if "model" in hits and len(matched) == 1 and not matched[0].active():
            return reply(f"No. {text(matched[0].get('name'))} is not listed for rent"), frame
        require(vehicles and need_unit and scope and (not req.has("where|why")))
        return reply("No listed, rentable units match those filters at the selected hubs"), frame
    by_rate = bool(
        frame.get("sort")
        or frame.get("budget")
        or "tariff" in hits
        or req.has("price|cost|fee|rate|per|how much|kitna")
    )
    choices = []
    if by_rate:
        for i, r in enumerate(rates):
            if not accepts(i, "tariff") or not r.active():
                continue
            m = one(data.related(r, "offer"))
            if m not in selected:
                continue
            price, base = _tariff(data, r)
            value = base if frame.get("base") else price
            require(value)
            plan = text(r.pick(*_PLAN))
            description = f"{plan} ({qty(_duration(r))} minutes) costs {price}"
            if base and (base != price or frame.get("base")):
                description += f" (base fee {base})"
            choices.append((m, value, description))
        if not choices:
            require("tariff" in hits and len(selected) == 1)
            return reply(f"No such plan is offered for {text(one(selected).get('name'))}"), frame
        if frame.get("budget") or frame.get("sort"):
            require(len({c.currency for _, c, _ in choices}) == 1)
        if frame.get("budget"):
            choices = [c for c in choices if within(c[1].value, unpack(frame.get("budget")))]
            if not choices:
                return reply("No matching rental plan is within that budget"), frame
        if frame.get("sort"):
            require("tariff" in hits or len({_duration(r) for r in rates}) == 1)
            target = (min if frame.get("sort") == "min" else max)(c.value for _, c, _ in choices)
            choices = [c for c in choices if c[1].value == target]
    else:
        choices = [(m, None, "") for m in selected]
    result = []
    for model, _, plan in choices:
        name = text(model.get("name"))
        if plan:
            name += " — " + plan
        if need_unit:
            found = []
            for v, s in rows[model]:
                entry = site_label(s)
                if "tag" in hits or "battery" in hits:
                    entry += f" ({text(v.pick(*_TAG))}"
                    if "battery" in hits:
                        entry += ", " + text(v.pick(*_BAND)) + " battery"
                    entry += ")"
                found.append(entry)
            name += " available at " + ", ".join(sorted(set(found)))
        result.append(name)
    return reply(". ".join(sorted(set(result)))), frame


async def booking(conn, purchase):
    data, req, header = purchase.data, purchase.req, purchase.header
    if (
        not supported(data)
        or not header.has(*_TAG)
        or not req.has(
            "duration|how long|total|overdue|late|grace|helmet|fee|deposit|charge|charges|amount paid|cost|held|actual end|planned end|planned start"
        )
    ):
        return None
    require(
        not req.has(
            "proof|why|extra|dispute|incorrect|adjust|refund|when did i pay|apply for|change|waive it|policy|difference|discount|card|cash|which payment|failed"
        )
    )
    pieces = [f"{purchase.title} is {text(header.get('state'))}"]
    if req.has("planned start"):
        pieces.append("Planned start " + ledger.render_date(data, header.pick(*_FIRST)))
    if req.has("duration|how long|actual end|planned end|late|overdue"):
        if req.has("planned end"):
            pieces.append("Planned end " + ledger.render_date(data, header.pick(*_END)))
        if req.has("duration|how long|actual end"):
            start, end = header.pick(*_STARTED), header.pick(*_ENDED)
            minutes = time_math.minutes(start, end)
            require(minutes >= 0)
            pieces.append(
                f"The actual ride ran from {ledger.render_date(data, start)} to {ledger.render_date(data, end)} ({time_math.interval(minutes)})"
            )
        if req.has("how late|late by|how many min|was i late"):
            pieces.append(
                "The return was " + time_math.punctuality(header.pick(*_END), header.pick(*_ENDED))
            )
    if req.has("deposit|held"):
        pieces.append(
            f"The deposit held was {ledger.price_of(header, data, ledger.money_fields('deposit_held held_deposit'))}"
        )
    if req.has("total|fee|cost|charge|charges|paid|helmet|overdue|grace"):
        await data.children(conn, [header], "line")
        lines = data.related(header, "line", parents=False)
        require(lines and all(r.has(*_KIND) for r in lines))
        ledger_lines = []
        tags = set()
        for row in lines:
            kind = text(row.pick(*_KIND)).casefold().replace("_", " ")
            require(
                re.fullmatch(
                    r"(?:plan|helmet|overdue|cancellation|late return|late|ride|base|grace|damage|rental|insurance|service|tax|delivery|charging)(?: (?:minutes?|charge|fee|addon|add on|grace|cost|rate))?",
                    kind,
                )
            )
            value = ledger.amount(data, row, "line")
            require(value)
            waived = row.pick(*_WAIVED) if row.has(*_WAIVED) else False
            require(isinstance(waived, bool))
            tags.update(kind.split())
            if waived:
                pieces.append(kind.capitalize() + f" marked waived (line amount {value})")
                continue
            if row.has("quantity") and row.has(*ledger.money_fields("unit_amount unit_rate unit_price")):
                rate = ledger.price_of(
                    row, data, ledger.money_fields("unit_amount unit_rate unit_price")
                )
                n = number(row.pick("quantity"))
                require(n > 0 and n * rate.value == value.value and rate.currency == value.currency)
            ledger_lines.append(value)
            pieces.append(f"{kind.capitalize()} {value}")
        if req.has("grace|helmet|overdue"):
            require(all(k in tags for k in ("grace", "helmet", "overdue") if req.has(k)))
        require(ledger_lines)
        total = ledger.sum_of(ledger_lines)
        pieces.append(f"Total charges {total}")
        if req.has("paid"):
            state = ledger.payment_state(header)
            if not state:
                pieces.append("The charge lines don’t confirm how much was paid")
            else:
                pieces.append("Payment status " + text(state))
    require(len(pieces) > 1)
    return reply(". ".join(pieces))
