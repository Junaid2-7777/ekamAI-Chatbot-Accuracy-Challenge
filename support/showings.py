"""Scheduled performances with independent title, room and audience-group facts."""

import re
from calendar import month_abbr, month_name
from dataclasses import dataclass
from datetime import date, time

from support import relevance, timetable
from support.dialogue import Frame
from support.evidence import clock, date_label, day, money, number, one, qty, reply, require, text
from support.language import Request, as_number, noun
from support.market import Search, site_label
from support.matching import Index
from support.reader import Data, Row

_DAY = ("show_date", "screening_date", "performance_date", "session_date")
_TIME = ("show_time", "screening_time", "performance_time", "curtain_time", "start_time")
_ROOM = ("screen_number", "screen_no", "auditorium_number", "hall_number", "hall_name")
_GROUP = ("group_label", "seat_class", "section_name", "tier_name", "class_name", "seat_category")
_LEFT = ("remaining_seats", "seats_remaining", "seats_left", "available_seats", "seats_available")
_THREE = ("is_3d", "is_in_3d", "in_3d")
_EXTRA = {
    noun(x)
    for x in """
    bhai film movie 3d 2d still remain enough picture play playing played show showing shows performance screening timing screen
    theatre theater auditorium hall cinema title scheduled feature theatre schedule slot time start starts
    theatre which when was were before after earlier later previous next upcoming then tonight tomorrow yesterday
    am pm tomorrow week watch running run runtime duration long length min last capacity seating hold format
    type recliner minute base booking group section rows row tier still tickets booked playing language genre
    at kitna ki actual remaining ticket get available till ka showtime cost how sold out code let left space
    accommodate fits fit seat total people for together yes actually number provide listed listings status
    tomorrow afternoon evening morning date date time of any charges reserve open volume per total s
""".split()
} | {s.lower() for s in [*month_name, *month_abbr] if s}


@dataclass(frozen=True, slots=True, repr=False)
class Show:
    entry: Row
    work: Row
    room: Row
    venue: Row
    date: date
    start: time

    @property
    def status(self):
        return text(
            self.entry.pick("show_status", "screening_status", "performance_status", "status")
            or "listed"
        ).casefold()

    def label(self):
        return (
            f"{text(self.work.get('name'))} at {_screen(self.room, self.venue)}, "
            f"{date_label(self.date)} at {clock(self.start)} ({self.status})"
        )


def _screen(room, venue):
    fmt = room.pick("screen_format", "projection_type", "hall_type")
    name = f"Screen {text(room.pick(*_ROOM))}"
    if fmt:
        name += f" ({text(fmt)})"
    return name + ", " + site_label(venue)


def _room_info(req, rooms):
    lines = []
    for room, venue in rooms:
        desc = _screen(room, venue)
        if req.has("recliner|reclining"):
            v = room.pick("is_recliner", "has_recliners", "recliner", "has_recliner_seating")
            require(isinstance(v, bool))
            desc = (
                ("Yes. " if v else "No. ")
                + desc
                + (" has recliner seating" if v else " does not have recliner seating")
            )
        if req.has("capacity|how many|hold|fit|seat count|total seat"):
            if room.has("seat_rows", "number_of_rows", "num_rows") and room.has("seats_per_row"):
                rows = number(room.pick("seat_rows", "number_of_rows", "num_rows"))
                seats = number(room.pick("seats_per_row"))
                require(all(x == int(x) and x > 0 for x in (rows, seats)))
                capacity = rows * seats
                if room.field("capacity"):
                    require(number(room.get("capacity")) == capacity)
                desc += f". {qty(rows)} rows × {qty(seats)} seats give a capacity of {qty(capacity)}"
            else:
                capacity = number(room.get("capacity"))
                require(capacity >= 0)
                desc += f" has a capacity of {qty(capacity)}"
        lines.append(desc)
    require(lines)
    return reply(". ".join(sorted(lines)))


def _facts(req, works):
    require(works)
    lines = []
    for work in works:
        facts = []
        if req.has("runtime|running time|run time|duration|how long|kitna min|how many min"):
            duration = number(
                work.pick(
                    "duration_minutes",
                    "duration_min",
                    "running_time_minutes",
                    "runtime_min",
                    "runtime_minutes",
                    "length_minutes",
                )
            )
            require(duration > 0)
            facts.append(f"runs for {qty(duration)} minutes")
        if req.has("what language|which language|language of"):
            facts.append("is in " + text(work.get("language") or work.pick("language", "language_name")))
        if req.has("genre"):
            facts.append("is listed under " + text(work.pick("genre", "genre_name")))
        if req.has("3d|2d"):
            flag = work.pick(*_THREE)
            require(isinstance(flag, bool))
            facts.append("is a 3D film" if flag else "is not a 3D film")
        require(facts)
        lines.append(text(work.get("name")) + " " + " and ".join(facts))
    return reply(". ".join(sorted(lines)))


def _index(works, rooms, entries, groups, venues):
    index = Index()
    for r in works:
        index.add(id(r), "title", r.get("name"))
        index.add(id(r), "language", r.pick("language", "language_name"))
        index.add(id(r), "genre", r.pick("genre", "genre_name"))
    for r in rooms:
        index.add(id(r), "room", "screen " + text(r.pick(*_ROOM)))
        index.add(id(r), "format", r.pick("screen_format", "projection_type", "hall_type"))
    for r in venues:
        index.add(id(r), "place", r.get("name"))
        index.add(id(r), "city", r.get("city"))
    for r in groups:
        index.add(id(r), "group", r.pick(*_GROUP))
    for r in [*works, *rooms, *entries, *groups, *venues]:
        code = r.get("code")
        if code and not str(code).isdigit():
            index.add(id(r), "code", code)
        if r.has(*_ROOM):
            index.add(id(r), "code", r.pick("screen_code", "screen_id", "room_code"))
    return index


def _tickets(db, req, show, groups):
    require(groups)
    require(
        not req.has(
            "booked|taken|sold|reserved|occupied|total capacity|booking fee|base price|seat capacity|what row"
        )
    )
    require(show.status in {"scheduled", "listed", "open", "showing", "on sale", "active", "available"})
    count = None
    for i, p in enumerate(req.parts[:-1]):
        if (v := as_number(p)) is not None and req.parts[i + 1] in {"tickets", "ticket", "seat"}:
            count = v
    if not count:
        if m := re.search(r"\bfor (\w+) (?:\w+ ){1,2}(?:tickets?|seat)\b", req.q):
            count = as_number(m[1])
    price = req.has("price|charge|charges|pay|costs?|how much|rate|fare")
    if count is not None:
        require(count == int(count) and 1 <= count <= 1000)
    remaining = 0
    summary = []
    for r in groups:
        left = number(r.pick(*_LEFT))
        require(left >= 0 and int(left) == left)
        if r.has("is_available", "available", "can_book"):
            flag = r.pick("is_available", "available", "can_book")
            require(isinstance(flag, bool))
            require(flag or left == 0)
        remaining += left
        label = text(r.pick(*_GROUP))
        if row_range := r.pick("row_range", "rows_label"):
            label += f" (rows {text(row_range)})"
        item = f"{label} has {qty(left)} seats left"
        if r.has("seat_count", "total_seats", "seats_total"):
            n = number(r.pick("seat_count", "total_seats", "seats_total"))
            require(left <= n and int(n) == n)
            item += f" of {qty(n)}"
        if price:
            each = r.amount()
            unit = db.currency(r)
            item += f" at {money(each, unit)} each"
            if count and count <= left:
                item += f". {qty(count)} tickets cost {money(each * count, unit)}"
        summary.append(item)
    if count:
        require(len(groups) == 1)
    prefix = ""
    if count and count > remaining:
        prefix = f"No. There are too few seats for {qty(count)}. "
    elif not remaining:
        prefix = "No seats are available. "
    if req.has("total|altogether|how many|number of") and len(groups) > 1 and not price:
        summary = [f"{qty(remaining)} seats are available across {len(groups)} listed groups"]
    return reply(prefix + show.label() + ". " + ". ".join(sorted(summary)))


def _shows(db, entries, works, rooms):
    for row in entries:
        parents = db.related(row, "offer")
        work = one(r for r in parents if r in works)
        room = one(r for r in parents if r in rooms)
        venue = one(db.related(room, "site"))
        if room.active() and venue.active() and work.active() and row.active():
            yield Show(
                row, work, room, venue, day(row.pick(*_DAY)), time.fromisoformat(clock(row.pick(*_TIME)))
            )


def _adjacent(initial, all_shows, steps):
    show = one(initial)
    for _ in range(abs(steps)):
        candidates = [
            s
            for s in all_shows
            if s.room is show.room
            and s.date == show.date
            and ((s.start < show.start) if steps < 0 else (s.start > show.start))
        ]
        if not candidates:
            return None
        target = (max if steps < 0 else min)(s.start for s in candidates)
        show = one(s for s in candidates if s.start == target)
    return show


def resolve(db: Data, req: Request):
    if not any(
        s.kind == "offer" and set(_DAY) & s.fields.keys() and set(_TIME) & s.fields.keys()
        for s in db.shapes.values()
    ):
        return None
    if req.has(
        "policy|refund|reschedul.*|rules?|discount|fee|cancellation|late entry|maximum tickets?|payment|total screens|screen count|how many screens"
    ):
        return None
    offers = db.rows("offer")
    entries = [r for r in offers if r.has(*_DAY) and r.has(*_TIME)]
    rooms = [r for r in offers if r.has(*_ROOM)]
    entry_set = set(entries)
    works = [
        r
        for r in offers
        if r.has("title", "movie_title", "film_title", "movie_name", "film_name", "performance_name")
        and r not in entry_set
    ]
    groups = [r for r in offers if r.has(*_GROUP) and r.has(*_LEFT)]
    if req.has("locations|cinemas|venues|theatres") and not req.has(
        "movie|showing|playing|film|screening|showtimes?"
    ):
        return None
    if not (rooms and works):
        return None
    index = _index(works, rooms, entries, groups, db.rows("site"))
    current, _ = index.search(req, Frame())
    previous = req.prior if req.prior.topic == "screen" else Frame("screen")
    continuation = req.has(
        "that|its|it|same|those|these|earlier|previous|later|instead|there|what about|how about|before that"
    )
    if not (
        current.keys() - {"city", "place"}
        or req.has(
            "films?|screen|movies?|screening|playing|played|shows?|showtimes?|tickets?|seat|halls?"
        )
        or (previous.slots and continuation)
    ):
        return None
    if (
        not previous.slots
        and not current
        and not req.has("films?|movies?|screening|playing|shows|showtimes?")
    ):
        return None
    if (
        req.has("that show|that screening|same show|that movie")
        and not previous.slots
        and not (current.keys() & {"title", "code"})
    ):
        require(False)
    if "code" in current or (
        current.keys() & {"title", "room", "place", "format", "language"} and not continuation
    ):
        previous = Frame("screen")
    if previous.slots and not continuation and not req.short and "group" not in current:
        previous = Frame("screen")
    hits, frame = index.search(req, previous)
    scope = Search(db, req, [], [], hits, frame, None, 1)
    relevance.check(scope, _EXTRA)
    is_room = (
        req.has("screen|auditorium|hall")
        and req.has("capacity|fit|how many.*hold|seating|recliner|reclining|what format|which format")
        and not req.has("show|showing|film|movie|tickets?|remaining|left")
    )
    expr = timetable.date_expression(req)
    times = timetable.requested_times(req)
    film_attribute = req.has(
        "runtime|kitna min|duration|length|how long|run time|running time|how many min|what language|which language|language of|genre|is (?:it|this|that|the film) (?:show |movie |film )?(?:in )?3d"
    )
    three = req.has("3d") and not is_room and any(w.has(*_THREE) for w in works)
    if expr:
        frame = frame.edit(date=expr, moment=None, offset=None)
    if times:
        frame = frame.edit(
            moment="|".join(t.isoformat() for t in times), offset=None, schedule_status=None
        )
    if three:
        hits.pop("format", None)
        frame = frame.edit(three="yes", match_format=None, offset=None)
    if "group" in hits and is_room and req.has("recliner"):
        hits.pop("group")
        frame = frame.edit(match_group=None)

    def matched(*rows, omit=()):
        return all(any(id(r) in hit.values for r in rows) for k, hit in hits.items() if k not in omit)

    if is_room and not frame.get("date") and not frame.get("moment"):
        options = [
            (room, venue)
            for room in rooms
            for venue in db.related(room, "site")
            if matched(room, venue) and room.active() and venue.active()
        ]
        require("room" in hits or "format" in hits or "code" in hits or "place" in hits)
        return _room_info(req, options), frame
    if (
        film_attribute
        and not frame.get("date")
        and not frame.get("moment")
        and (hits.keys() & {"title", "code", "language", "genre"})
    ):
        selected = [w for w in works if matched(w) and w.active()]
        if selected:
            return _facts(req, selected), frame

    date_filter = timetable.requested_date(req, frame, db)
    time_filter = frame.get("moment", "").split("|") if frame.get("moment") else []
    if times:
        require(not req.has("before|after|earlier|later"))
    if req.has("morning|evening|afternoon|tonight|week"):
        require(times)
    if req.has("scheduled|completed|cancelled|canceled"):
        status = one(t for t in ("scheduled", "completed", "cancelled", "canceled") if req.has(t))
        frame = frame.edit(schedule_status=status)

    def tiers(entry):
        return [r for r in db.related(entry, "offer", parents=False) if r in group_set]

    group_set = set(groups)
    all_shows = list(_shows(db, entries, set(works), set(rooms)))
    pool = []
    for s in all_shows:
        if (date_filter and date_filter != s.date) or (
            time_filter and s.start.isoformat() not in time_filter
        ):
            continue
        if frame.get("schedule_status") and frame.get("schedule_status") != s.status:
            continue
        if frame.get("three"):
            require(isinstance(s.work.pick(*_THREE), bool))
            if not s.work.pick(*_THREE):
                continue
        children = tiers(s.entry)
        if not matched(s.work, s.room, s.entry, s.venue, *children, omit={"group"}):
            continue
        pool.append(s)
    require(frame.get("schedule_status") not in {"cancelled", "canceled"})
    if pool:
        pool = _listed(pool)
    if not pool:
        require(
            not req.has("price|rate|pay|cost|seat|how much|what time|left|duration")
            and date_filter
            and not hits.keys() & {"code", "group"}
            and entries
        )
        return reply(f"No matching showing is listed for {date_label(date_filter)}"), frame

    step = -1 if req.has("before|earlier|previous") else 1 if req.has("after|later|next") else 0
    offset = int(frame.get("offset", 0)) + step
    if step or offset:
        require(continuation and previous.slots)
        alt = _adjacent(pool, _listed(all_shows), offset)
        if alt is None:
            return reply(
                f"No {'earlier' if step < 0 else 'later'} show is listed on that screen on {date_label(one(pool).date)}"
            ), previous
        frame = frame.edit(offset=offset)
        pool = [alt]
    if film_attribute and not req.has("seat|tickets?|price|available"):
        return _facts(req, set(s.work for s in pool)), frame
    if is_room:
        return _room_info(req, set((s.room, s.venue) for s in pool)), frame

    price = req.has("prices?|rates?|charges?|pay|costs?|how much|fare")
    need_groups = (
        "group" in hits
        or req.has("seat|remaining|left|available|availability")
        or ("code" in hits and any(id(g) in hits["code"].values for g in groups))
    )
    if need_groups and not req.has("base price|base ticket price"):
        s = one(pool)
        selected = [r for r in tiers(s.entry) if matched(s.work, s.entry, s.venue, s.room, r)]
        return _tickets(db, req, s, selected), frame
    require(
        not req.has(
            "actual|upcoming|end|ends|ending|finish|finishes|earliest|latest|cheapest|expensive|how many|which row"
        )
    )
    lines = []
    for s in sorted(pool, key=lambda s: (s.date, s.start, s.label())):
        line = s.label()
        if price:
            if not req.has("base") and tiers(s.entry):
                prices = {r.amount() for r in tiers(s.entry)}
                require(prices == {s.entry.amount()})
            line += f". Base price {money(s.entry.amount(), db.currency(s.entry))}"
        lines.append(line)
    return reply(". ".join(lines)), frame


def _listed(shows):
    return [
        s
        for s in shows
        if s.status not in {"cancelled", "canceled", "withdrawn", "disabled", "inactive", "draft"}
    ]
