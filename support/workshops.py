"""Course terms vs scheduled classes vs an individual registration.

Capacity limits do not establish current availability. Adjustments on one
registration are neither a public coupon nor a rule for another group.
"""

import re

from support import faq, ledger, policy, relevance, time_math, timetable
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.matching import Index
from support.ranges import bounds, pack, unpack, within

_COURSE = ("workshop_id", "course_id", "class_id", "programme_id")
_ID = ("session_id", "session_code", "class_code", "class_session_id")
_START = ("planned_start", "scheduled_start", "starts_at", "planned_start_at")
_ACTUAL = ("actual_start", "started_at", "actual_start_at")
_LEVEL = ("attendee_group", "difficulty_level", "skill_level", "level", "course_level")
_VENUE = ("venue_location", "venue_name", "venue", "classroom", "studio_name", "room_name")
_PRICE = ledger.money_fields("base_fee course_fee workshop_fee standard_fee fee")
_COUNT = (
    "headcount",
    "participants",
    "participant_count",
    "group_size",
    "number_of_people",
    "num_seats",
    "seats_booked",
)
_DEDUCTION = ledger.money_fields("amount_deducted discount_amount deduction_amount")
_WORDS = set(
    noun(t)
    for t in """
held meant for beginner intermediate advanced active inactive per person people book fee base charge rate open
booking still running run classes class course workshop studio session start started schedule planned actually begin
late earlier delayed time right now kab was venue location venue group log logon logo karun shuru hisaab se pe tha s agar bina
discount without uska ya time koi option capacity fit participants seat available today tomorrow yesterday
how many spot real level arrive material tools confirmed place left currently amount payment exception
""".split()
)


def _course(s):
    return (
        s.kind == "offer"
        and s.fields.keys() & set(_COURSE)
        and s.candidates("name")
        and s.fields.keys() & set(_PRICE)
        and s.candidates("capacity")
    )


def _session(s):
    return s.kind in {"offer", "calendar"} and all(
        s.fields.keys() & set(k) for k in (_COURSE, _ID, _START, _VENUE)
    )


def supported(data):
    return any(_session(s) for s in data.shapes.values()) and any(
        _course(s) for s in data.shapes.values()
    )


def public_code(req):
    return (
        req.has("session|workshop|course|class")
        and not req.has(
            "paid|my booking|registration|booking|reservation|enroll?ment|discount|refund|payment|charge|booked|invoice|my session|total paid"
        )
        and (req.prior.topic != "record" or req.codes)
    )


def _name(row):
    title = text(row.get("name"))
    code = row.pick("short_code", "course_code", "workshop_code")
    return title + (f" ({text(code)})" if code else "")


def _format(data, row, actual=False):
    key = text(row.pick(*_ID))
    place = text(row.pick(*_VENUE))
    level = row.pick(*_LEVEL)
    start = row.pick(*_START)
    line = f"Session {key} at {place}"
    if level:
        line += f" ({text(level)})"
    line += " was scheduled for " + ledger.render_date(data, start)
    if actual:
        raw = row.pick(*_ACTUAL)
        if raw is not None:
            line += (
                f". Actual start {ledger.render_date(data, raw)} ({time_math.punctuality(start, raw)})"
            )
        else:
            line += ". No actual start is recorded for this session"
    return line


def _sessions(data):
    return [r for r in data.rows("offer", "calendar") if _session(r.shape)]


def _index(offers, sessions):
    ix = Index()
    for i, m in enumerate(offers):
        ix.add(i, "workshop", m.get("name"))
        ix.add(i, "workshop", m.get("code"), exact=True)
        ix.add(i, "workshop", m.pick(*_COURSE), exact=True)
    for i, s in enumerate(sessions):
        ix.add(i, "slot", s.pick(*_ID), exact=True)
        ix.add(i, "hall", s.pick(*_VENUE))
        ix.add(i, "level", s.pick(*_LEVEL))
    return ix


def _capacity(course):
    cap = number(course.get("capacity"))
    require(0 <= cap == int(cap))
    return cap


def _criteria(req, frame):
    q = req.q
    # Remove the seat comparison before parsing money. “Capacity 10 or
    # more” and “under ₹2,000” apply to different columns.
    q = re.sub(
        r"\b(capacity (?:of |is )?(?:(?:at least|at most|exactly|above|below|less than|greater than|more than|under|over) )?\d+)\b",
        r"\1 capacityunit",
        q,
    )
    spans = bounds(q, "capacityunit", equal=True) or bounds(
        q, "people|seats?|places?|participants?|spots?"
    )
    if spans:
        frame = frame.edit(cap=pack(spans))
        for s in reversed(spans):
            q = q[: s.start] + " " + q[s.end :]
    if limits := bounds(q, bare=True):
        require(not req.has("capacity") or req.has("cost|fee|price|budget|rs|inr|rate"))
        frame = frame.edit(budget=pack(limits))
    frame = frame.edit(date=timetable.date_expression(req) or frame.get("date"))
    if req.has("cheapest|lowest|least expensive"):
        frame = frame.edit(sort="min")
    if req.has("costliest|most expensive|highest fee"):
        frame = frame.edit(sort="max")
    return frame


def _refund(data, req):
    if (
        not req.has("refund")
        or not req.has("class|start|session|workshop")
        or req.has("already|pending|payment|cancel it")
    ):
        return None
    if not (
        time := re.search(r"\b(\w+) hour before (?:the )?(?:class|start|session|workshop)\b", req.q)
    ):
        return None
    body = one(policy.rules(data, "cancel"))
    m = re.match(r"full refund if cancell?ed (\w+) hours? before (?:the )?start(?:[.]|$)", body, re.I)
    require(m and as_number(time[1]) and as_number(time[1]) == as_number(m[1].casefold()))
    require(not req.has("less|more|about|over|early|not|between|almost|before.*before|later|medical"))
    return reply("Yes. " + body), Frame("policy", "refund")


def _quantity(req):
    values = re.findall(r"\b(\w+) (?:seat|people|persons?|logon|log|logo|participants?|spots?)\b", req.q)
    groups = [n for w in values if (n := as_number(w)) is not None]
    if not groups:
        return None
    n = one(groups)
    require(n > 0 and n == int(n) and n < 10000)
    return n


def _maximum(data, count):
    for r in data.rows("rule"):
        if not (r.get("body") and policy.current_rule(data, r) and faq.allowed(r)):
            continue
        clause = policy.clause_text(r)
        m = re.search(
            r"maximum (?:of )?(\w+) (?:persons|people|participants|seats) per booking", clause, re.I
        )
        if m:
            maximum = as_number(m[1].casefold())
            require(maximum and maximum > 0)
            if count > maximum:
                return clause


def resolve(data, req):
    if result := _refund(data, req):
        return result
    if req.has(
        "max people|exceptions?|per booking|rules?|refund|cancel|arrival|arrive|clay and tools|material|glaze|include|includes|attendance|how late"
    ):
        return None
    sessions = _sessions(data)
    courses = [c for c in data.rows("offer") if _course(c.shape)]
    ix = _index(courses, sessions)
    current, _ = ix.search(req, Frame())
    if not current and req.prior.topic != "workshops" and not req.has("classes|workshops|courses"):
        return None
    frame = req.frame("workshops", "price")
    if current.keys() & {"workshop", "slot"} or req.has("all classes|all workshops|all courses"):
        frame = Frame("workshops")
    hits, frame = ix.search(req, frame)
    require(not list(relevance.unbound(data, req, hits, _WORDS | set(timetable._MONTHS))))
    require(
        not req.has("without|bina|discount")
        or req.has("without (?:a |any |the )?discount|bina discount")
    )
    require(
        not req.has(
            "next|last|other than|except|excluding|not|nahi|after|before|only time|sign up|register|book me|book it|you book|pay now|what did i pay|payment|charged|already paid|i paid"
        )
    )
    require(not req.has("free|actual fee|actual cost|including|instead of|similar|why"))
    frame = _criteria(req, frame)
    n = _quantity(req) if not frame.get("cap") else None
    if n:
        frame = frame.edit(count=n)
    if frame.get("count") and not req.has("per person|per seat|each"):
        n = number(frame.get("count"))
    require(not req.has("book") or req.has("cost|fee|total|how much|kitna|price|rate"))
    cap = unpack(frame.get("cap", ""))
    budget = unpack(frame.get("budget", ""))
    date = timetable.requested_date(req, frame, data)
    selection = [
        c for i, c in enumerate(courses) if "workshop" not in hits or i in hits["workshop"].values
    ]
    direct = bool("workshop" in hits and len(selection) == 1)
    if req.has("beginners?|advanced|intermediate"):
        require("level" in hits or "workshop" in hits)
    if "level" in hits:
        require(all(s.pick(*_LEVEL) for s in sessions))
    detail = req.has(
        "location|where|held|venue|when|kab|time|start|scheduled|actually|late|shuru|begin|started|session|schedule|level"
    )
    actual = req.has("actually|actual|late|did|tha|on time|started|delayed")
    inventory = req.has("seat|spot|left|remaining|available|how many places|open for booking") and not (
        n and req.has("price|total|kitna|cost|fee")
    )
    need_sessions = bool(hits.keys() & {"level", "slot", "hall"} or date or detail or inventory)
    linked = {}
    if need_sessions:
        for i, s in enumerate(sessions):
            if not s.active() or any(
                i not in hits[k].values for k in hits.keys() & {"level", "slot", "hall"}
            ):
                continue
            if date and policy.local_date(data, s.pick(*_START)) != date:
                continue
            course = one(c for c in data.related(s, "offer") if _course(c.shape))
            linked.setdefault(course, []).append(s)
    if direct and not one(selection).active():
        c = one(selection)
        require(not actual and not detail and not n)
        line = f"{_name(c)} is inactive and not open for booking"
        if req.has("fee|price|cost|kitna"):
            line += f". The listed base fee is {ledger.price_of(c, data, _PRICE)}"
        return reply(line), frame
    require(not req.has("inactive"))
    eligible = [
        c
        for c in selection
        if c.active() and (not need_sessions or c in linked) and within(_capacity(c), cap)
    ]
    require(eligible)

    def fee(c):
        return ledger.price_of(c, data, _PRICE)

    if budget or frame.get("sort"):
        require(len({fee(c).currency for c in eligible}) == 1)
        eligible = [c for c in eligible if within(fee(c).value, budget)]
        require(eligible)
    prefix = ""
    if req.has("koi cheapest|cheaper|any cheaper"):
        chosen = one(eligible)
        require(all(fee(c).currency == fee(chosen).currency for c in courses if c.active()))
        others = [c for c in courses if c.active() and fee(c).value < fee(chosen).value]
        if others:
            require(not (budget or cap or need_sessions))
            eligible = others
            frame = Frame("workshops", "price").edit(sort="min")
        else:
            prefix = "No active workshop has a lower base fee. "
    if frame.get("sort"):
        best = (min if frame.get("sort") == "min" else max)(fee(c).value for c in eligible)
        eligible = [c for c in eligible if fee(c).value == best]
    if n:
        require(len(eligible) == 1 and not inventory)
        if limit := _maximum(data, n):
            return reply(limit), frame
    lines = []
    for c in eligible:
        marked = c.field("enabled", "disabled") or c.has("status", "listing_status")
        require(marked or not req.has("active|running|open"))
        desc = _name(c) + (" is active" if marked else "") + f". The base fee is {fee(c)}"
        if cap or req.has("capacity|how many people"):
            desc += f" and capacity is {qty(_capacity(c))}"
        if n:
            require(n <= _capacity(c))
            desc += f". For {qty(n)} people at the base rate, {qty(n)} × {fee(c)} = {money(n * fee(c).value, fee(c).currency)}"
        entries = linked.get(c, [])
        if actual:
            require(entries and any(s.pick(*_ACTUAL) for s in entries))
        if need_sessions:
            for s in sorted(entries, key=lambda s: str(s.pick(*_START))):
                desc += ". " + _format(data, s, actual)
                if inventory:
                    seats = number(s.get("stock"))
                    require(0 <= seats <= _capacity(c))
                    desc += f". {qty(seats)} seats left"
        lines.append(desc)
    return reply(prefix + ". ".join(sorted(lines))), frame


async def booking(conn, purchase):
    data, req, row = purchase.data, purchase.req, purchase.header
    if not supported(data) or not row.has(*_ID):
        return None
    if req.has(
        "cancel|refund|late fee|change|if|agar|where is my|why|pending since|difference|can you|would"
    ):
        return None
    if req.has("class|workshop|session|venue|actually|on time|what time|actual start|what course"):
        require(
            not req.has(
                "phone|name of the|teacher|instructor|registered by|duration|payment|paid|discount|total|fee|price|contact|next|another|capacity|left|seats"
            )
        )
        s = one(
            r for kind in ("offer", "calendar") for r in data.related(row, kind) if _session(r.shape)
        )
        c = one(r for r in data.related(s, "offer") if _course(r.shape))
        actual = req.has("actually|on time|actual start|did|started")
        if actual:
            require(s.pick(*_ACTUAL))
        return reply(f"{purchase.title} is for {_name(c)}. " + _format(data, s, actual))
    if not req.has("discount|deducted|adjustment|paid|did i pay|charged|total|pay in total"):
        return None
    require(
        not req.has(
            "when|date|which method|how did i pay|declined|failed|cash|card|invoice|proof|copy|amount due|balance|history"
        )
    )
    await data.children(conn, [row], "event")
    events = [r for r in data.related(row, "event", parents=False) if r.has(*_DEDUCTION)]
    amount = ledger.amount(data, row, "total")
    count = number(row.pick(*_COUNT))
    state = ledger.payment_state(row)
    require(state and amount and count > 0 and int(count) == count)
    line = f"{purchase.title} covers {qty(count)} {'person' if count == 1 else 'people'}. The recorded total is {amount}. Payment status is {state}"
    if req.has("discount|deducted|adjustment"):
        require(events)
        for e in events:
            applied = e.pick("is_applied", "applied")
            require(isinstance(applied, bool))
            rate = ledger.price_of(e, data, _DEDUCTION)
            require(rate.currency == amount.currency)
            label = text(e.pick("discount_type", "adjustment_type", "discount_name"))
            line += f". {label} of {rate} was " + ("applied" if applied else "not applied")
    return reply(line)
