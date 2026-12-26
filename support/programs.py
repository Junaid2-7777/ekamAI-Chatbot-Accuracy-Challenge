"""Join a public class or activity to its dated calendar.

A definition's maximum group size is distinct from available seats. A second
meeting of a course does not double its length when comparing courses.
"""

import re
from dataclasses import dataclass
from datetime import datetime, time

from support import ledger, policy, relevance, timetable
from support.dialogue import Frame
from support.evidence import Missing, date_label, day, money, number, one, qty, reply, require, text
from support.language import noun
from support.matching import Index
from support.ranges import bounds, within
from support.reader import Row
from support.structure import label

_TITLES = (
    "class_name",
    "course_name",
    "activity_name",
    "lesson_name",
    "program_name",
    "experience_name",
    "class_title",
    "activity_title",
    "course_title",
)
_DURATION = (
    "duration_minutes",
    "duration_min",
    "duration_mins",
    "class_duration_minutes",
    "length_minutes",
    "session_minutes",
)
_CAP = (
    "max_participants",
    "maximum_participants",
    "max_capacity",
    "class_capacity",
    "class_size",
    "seat_limit",
    "capacity",
)
_MIN = ("minimum_participants", "min_participants", "min_group_size", "minimum_group_size")
_ADVANCE = (
    "requires_advance_booking",
    "advance_booking_required",
    "requires_reservation",
    "reservation_required",
    "prebooking_required",
    "pre_booking_required",
)
_START = (
    "session_start",
    "session_start_at",
    "event_start",
    "event_start_at",
    "planned_start",
    "scheduled_start",
    "start_at",
    "starts_at",
)
_DAY = ("session_date", "event_date", "session_day", "scheduled_date", "start_date")
_TIME = ("planned_start_time", "scheduled_start_time", "start_time", "session_time")
_ROOM = ("room_label", "room_number", "room_name", "venue_name", "studio_name", "room", "venue")
_OCCUPIED = (
    "seats_booked",
    "booked_seats",
    "taken_seats",
    "enrolled_count",
    "confirmed_seats",
    "booked_count",
)
_LIMIT = ("seat_capacity", "total_seats", "max_capacity", "seats_total", "capacity")
_STATE = ("session_state", "session_status", "event_status", "event_state", "status", "state")
_FREE = ("seats_available", "available_seats", "remaining_seats", "seats_left")
_FEE = ledger.money_fields(
    "fee_per_person price_per_person fee_per_participant base_fee class_fee price fee"
)
_WORDS = {
    noun(t)
    for t in """
activity activities participant advance booking require required groups without before
person people logon log logo saath ja session event scheduled schedule join still held
planned canceled cancelled happening running held start beginning begin meet end venue inactive
cancelled sab un dono teeno chuki hui does shortest longest smallest chhoti duration minutes
max min combined add together up total milake workout lu aa na agle ago jo jinka jinki
haiin dono baki left khali seats seats slot free sold space taking available remaining spots closed
abhi tak nahi full base lead teach teaches guide instructor length teacher teach duration
kar karna karni team hum ham humari agar extra lagega le karta logon bina karu ho rahi raha hi
fit go actually did accommodated accommodate their planned actual launch wait waiting classroom next at o clock pm am early late fees
tomorrow yesterday happening run capacity will todays date hoga those sum across training koi sakti bhi kaun abhi aaj kap hu who long uske
""".split()
}
_WORDS.update(timetable._MONTHS)


def links(data):
    for edge in data.edges:
        parent, child = data.shapes[edge.parent], data.shapes[edge.child]
        if (
            parent.kind == "offer"
            and child.kind == "calendar"
            and parent.fields.keys() & set(_TITLES)
            and child.fields.keys() & set(_DAY + _START)
            and child.fields.keys() & set(_STATE)
        ):
            yield edge


def supported(data):
    return any(links(data))


def _count(value):
    v = number(value)
    require(v >= 0 and int(v) == v)
    return int(v)


def _title(row):
    return text(row.pick(*_TITLES))


def _open(row):
    if row.has("is_open", "open_for_booking", "accepting_bookings"):
        state = row.pick("is_open", "open_for_booking", "accepting_bookings")
        require(isinstance(state, bool))
        return state and row.active()
    require(row.field("enabled", "disabled") or row.has("status", "class_status", "availability_status"))
    return row.active()


def _moment(data, event):
    raw = event.pick(*_START)
    if raw is not None:
        stamp = datetime.fromisoformat(str(raw))
        if stamp.tzinfo:
            zone = policy.timezone(data)
            require(zone)
            stamp = stamp.astimezone(zone)
        if event.pick(*_DAY):
            require(day(event.pick(*_DAY)) == stamp.date())
        return stamp.replace(tzinfo=None)
    when = event.pick(*_TIME)
    require(when)
    return datetime.combine(day(event.pick(*_DAY)), time.fromisoformat(str(when)))


def _remaining(row):
    values = []
    if row.has(*_FREE):
        values.append(_count(row.pick(*_FREE)))
    if row.has(*_LIMIT) and row.has(*_OCCUPIED):
        left = _count(row.pick(*_LIMIT)) - _count(row.pick(*_OCCUPIED))
        if row.has("held_seats", "seats_held", "active_holds"):
            left -= _count(row.pick("held_seats", "seats_held", "active_holds"))
        require(left >= 0)
        values.append(left)
    if not values:
        return None
    return one(set(values))


def _party(req):
    m = re.search(r"\b(\d+) (?:logon|participants?|people|persons?|of us|guests?)\b", req.q)
    return _count(m[1]) if m else None


def _staff(req, *rows):
    if not req.has(r"guide|instructor|teacher|trainer|teaches|conduct|who|facilitator"):
        return ""
    # Use explicit public attribution only. Never use a private personnel name.
    values = {
        v
        for r in rows
        if (
            v := r.pick(
                "public_instructor",
                "public_instructor_name",
                "public_guide",
                "public_guide_name",
                "public_facilitator",
            )
        )
    }
    return " · led by " + text(one(values))


@dataclass(frozen=True)
class Meeting:
    item: Row
    event: Row
    when: datetime
    status: str
    free: int | None

    @classmethod
    def read(cls, data, item, event):
        state = label(text(event.pick(*_STATE)))
        require(
            state
            in {
                "scheduled",
                "confirmed",
                "active",
                "running",
                "open",
                "available",
                "cancelled",
                "canceled",
                "closed",
                "full",
                "sold_out",
                "postponed",
                "completed",
                "held",
            }
        )
        state = {"canceled": "cancelled", "sold_out": "full"}.get(state, state)
        if state in {"cancelled", "completed", "postponed", "closed", "held"}:
            return cls(item, event, _moment(data, event), state, None)
        free = _remaining(event)
        if state == "full":
            require(free in (None, 0))
            free = 0
        if free == 0:
            state = "full"
        return cls(item, event, _moment(data, event), state, free)

    def describe(self, req):
        info = [
            _title(self.item),
            date_label(self.when) + " at " + self.when.strftime("%H:%M"),
            self.status,
        ]
        if value := self.event.pick(*_ROOM):
            info.append(text(value))
        elif req.has("room|where|venue"):
            raise Missing()
        if req.has("actual|actually|really|delay|late|started|did .*start"):
            actual = self.event.pick("actual_start_time", "actual_time", "started_at")
            require(actual and len(str(actual)) <= 12)
            info.append("actual start " + time.fromisoformat(str(actual)).strftime("%H:%M"))
        if self.free is not None:
            info.append(f"{self.free} seats available")
        return " · ".join(info) + _staff(req, self.event, self.item)


def _schedule(data, req, lessons, edge, frame):
    date = timetable.requested_date(req, frame, data)
    times = timetable.requested_times(req)
    if times:
        frame = frame.edit(start_at=",".join(t.isoformat() for t in times))
    elif chosen := frame.get("start_at"):
        times = tuple(time.fromisoformat(t) for t in chosen.split(","))
    if req.has("today") and date:
        require(day(policy.reference(data)) == date)
    meetings = []
    for item in lessons:
        for row in data.related(item, "calendar", parents=False):
            if row.oid != edge.child:
                continue
            m = Meeting.read(data, item, row)
            if date and m.when.date() != date:
                continue
            if times and m.when.time() not in times:
                continue
            meetings.append(m)
    meetings.sort(key=lambda m: (m.when, _title(m.item)))
    if not meetings:
        require(edge.declared and date)
        subject = _title(one(lessons)) if len(lessons) == 1 else "these classes"
        suffix = " at that time" if times else ""
        return reply(f"No session is listed for {subject} on {date_label(date)}{suffix}"), frame
    if req.has("cancelled|canceled"):
        meetings = [m for m in meetings if m.status == "cancelled"]
        if not meetings:
            return reply("No listed meeting in that selection is marked cancelled"), frame
    elif req.has("available|open|join|left|remaining|space") and (
        len(meetings) > 1 or not frame.get("match_subject")
    ):
        meetings = [
            m
            for m in meetings
            if m.status not in {"cancelled", "closed", "completed", "held", "postponed", "full"}
        ]
        if all(m.item.has("is_open") for m in meetings):
            meetings = [m for m in meetings if _open(m.item)]
        if not meetings:
            return reply("There are no matching open sessions"), frame
        if req.has("available|remaining|seat|left|space"):
            require(all(m.free is not None for m in meetings))
    if req.has("remaining|seats?|left|space|spots?|places?") and not req.has("capacity"):
        require(all(m.free is not None or m.status in {"cancelled", "closed"} for m in meetings))
    spans = bounds(req.q, "seats?|places?|spots?|slots?", bare=False)
    if spans:
        meetings = [m for m in meetings if m.free is not None and within(m.free, spans)]
        if not meetings:
            return reply("No scheduled session meets that seat requirement"), frame
    if req.has("duration|combined|milake|capacity|minutes?|total|dono"):
        return _definitions(data, req, list(dict.fromkeys(m.item for m in meetings)), frame)
    prefix = ""
    if req.has("how many (?:sessions?|events?|activities|classes)"):
        total = len({m.item for m in meetings}) if req.has("activities|classes") else len(meetings)
        prefix = f"{total} listed. "
    if party := _party(req):
        count = one(meetings).free
        require(count is not None)
        prefix = "Yes. " if count >= party else "No. "
    return reply(prefix + ". ".join(m.describe(req) for m in meetings)), frame


def _definitions(data, req, items, frame):
    duration = req.has("duration|min|minutes?|long|shortest|longest|chhoti|workout|length")
    capacity = req.has(
        "capacity|accommodate|fit|how many people|kitna (?:logon|people)|max participants?|maximum participants?|group size"
    )
    advance = req.has("advance booking|booking in advance|prebooking|reservation|pre booking")
    ask_fee = req.has(r"fee|cost|charge|rate|price|kitna lagega|how much|total") and not (
        capacity or duration
    )
    if capacity and req.has("fee|price|cost"):
        ask_fee = True
    minima = bounds(req.q, r"participants?|people")
    if advance:
        negative = req.has("without|bina|not required|do not require|don t require")
        require(all(isinstance(r.pick(*_ADVANCE), bool) for r in items))
        items = [r for r in items if r.pick(*_ADVANCE) != negative]
    if minima:
        require(req.has("min|minimum|at least"))
        items = [r for r in items if within(_count(r.pick(*_MIN)), minima)]
    if not items:
        return reply("No listed activity matches those requirements"), frame
    if req.has("longest|highest|largest|most|shortest|least|chhoti|smallest|lowest") and not minima:
        require(capacity != duration)
        role = _CAP if capacity else _DURATION

        def by(r):
            return _count(r.pick(*role))

        rank = min if req.has("shortest|least|chhoti|smallest|lowest") else max
        limit = rank(map(by, items))
        if not req.has("among|out of|unme"):
            items = [r for r in items if by(r) == limit]
    else:
        limit = None
    if req.has("how many (?:classes|activities|programs|courses|lessons)"):
        out = [f"{len(items)} listed"]
    else:
        out = []
    length = seats = 0
    for r in sorted(items, key=_title):
        desc = _title(r) + _staff(req, r)
        attrs = []
        if duration:
            n = _count(r.pick(*_DURATION))
            length += n
            attrs.append(f"{n} minutes")
        if capacity:
            n = _count(r.pick(*_CAP))
            seats += n
            attrs.append(f"capacity {n}")
        if advance:
            attrs.append(
                "advance booking required" if r.pick(*_ADVANCE) else "advance booking not required"
            )
        if minima:
            attrs.append("minimum " + qty(r.pick(*_MIN)) + " participants")
        if ask_fee:
            fee = ledger.price_of(r, data, _FEE)
            attrs.append(f"base fee {fee}")
            if party := _party(req):
                require(len(items) == 1 and party > 0)
                if r.has(*_CAP) and party > _count(r.pick(*_CAP)):
                    return reply(f"No. {desc} has a limit of {qty(r.pick(*_CAP))}"), frame
                if r.has(*_MIN) and party < _count(r.pick(*_MIN)):
                    return reply(f"No. {desc} requires at least {qty(r.pick(*_MIN))} people"), frame
                unit = r.pick("price_unit", "fee_unit", "billing_unit")
                if unit:
                    require(label(unit) in {"person", "participant", "per_person", "per_participant"})
                explicit = bool(
                    unit or r.has("fee_per_person", "fee_per_participant", "price_per_person")
                )
                suffix = "" if explicit else " if this fee applies per person"
                attrs.append(
                    f"{party} people would cost {money(fee.value * party, fee.currency)}{suffix}"
                )
        if limit is not None and by(r) == limit:
            attrs.append(
                ("shortest" if rank == min else "longest")
                if duration
                else ("smallest" if rank == min else "largest")
            )
        if r.has("is_open"):
            attrs.append("open" if _open(r) else "closed")
        out.append(desc + (" · " + ", ".join(attrs) if attrs else ""))
    if req.has("combined|milake|total|altogether|teeno|dono|sum") and len(items) > 1:
        if req.has("both|dono"):
            require(len(items) == 2)
        if req.has("teeno"):
            require(len(items) == 3)
        totals = ([f"{length} minutes"] if duration else []) + (
            [f"capacity {seats}"] if capacity else []
        )
        require(totals)
        out.append("Combined " + " and ".join(totals))
    return reply(". ".join(out)), frame


def question(req):
    return not req.has(
        r"admissions?|passes|pass|refund\w*|polic\w*|discount\w*|rules?|guest\w*|members?|memberships?|waiv\w*|fees? for (?:cancelling|cancellation)|reschedul\w*|cancel|complain\w*|compensation|transfer|my booking|enrol\w*|booking window"
    )


def answer(data, req):
    if not question(req):
        return None
    edge = one(links(data))
    options = data.tables[edge.parent]
    index = Index()
    for i, r in enumerate(options):
        index.add(i, "subject", r.pick(*_TITLES))
        index.add(i, "code", r.get("code"))
    # Context consists of user-provided names, explicit scope and the date
    # expression. Re-read the same selectors before a combined total.
    prior = req.prior if req.prior.topic == "program" else Frame("program")
    follow = bool(
        prior.operation
        and req.has(
            "dono|both|teeno|combined|those|milake|unme|unke|its|that|there|them|it|that one|uska|usme|same|that class|what about|and how|and when|what time|kitni|and seats"
        )
    )
    hits, frame = index.search(req, prior if follow else Frame("program"))
    if (
        not hits
        and not follow
        and not req.has(
            "classes|events?|activities|sessions|programs|lessons|courses|open class|which class|class names|class which"
        )
    ):
        return None
    if req.has("milake|combined|both|dono|teeno|them|those|it") and not hits:
        require(follow)
    if (
        not hits
        and not follow
        and not req.has("which|list|all|how many|available|open|scheduled|cancelled|canceled")
    ):
        return None
    # Don't substitute one of the public classes for a new unknown subject.
    require(not list(relevance.unbound(data, req, hits, _WORDS)))
    require(
        not req.has(
            r"excluding|except|also on|address|pay|payment|bought|ticket|contact|website|telephone|tax|gst|before \d|after \d"
        )
    )
    lessons = [r for i, r in enumerate(options) if all(i in h.values for h in hits.values())]
    require(lessons)
    if hits and not req.has("list|all|which|both|teeno|dono|and|aur|combined"):
        require(len(lessons) == 1)
    negative = req.has("inactive|closed|not open|open nahi|available nahi|not available|no longer open")
    filter_open = negative or (req.has("open|active") and not req.has("seat|spot|space|still open in"))
    if filter_open:
        frame = frame.edit(only_open="no" if negative else "yes")
    if wanted := frame.get("only_open"):
        qualifying = [r for r in lessons if _open(r) == (wanted == "yes")]
        if not qualifying and hits:
            require(len(lessons) == 1)
            return reply(_title(one(lessons)) + (" is closed" if wanted == "yes" else " is open")), frame
        lessons = qualifying
        require(lessons)
    expression = timetable.date_expression(req)
    if set(req.parts) & set(timetable._MONTHS):
        require(expression)
    if expression:
        frame = frame.edit(date=expression, start_at=None)
    if frame.get("date") or req.has(
        "cancelled|canceled|scheduled|schedule|seats?|spots?|remaining|what time|room|still open in|actual|venue|when is"
    ):
        return _schedule(data, req, lessons, edge, frame.switch("program", "schedule"))
    require(
        hits
        or filter_open
        or req.has("advance booking|prebooking|booking in advance|duration|capacity|how many|all|list")
    )
    return _definitions(data, req, lessons, frame.switch("program", "list"))
