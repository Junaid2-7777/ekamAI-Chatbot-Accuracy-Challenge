"""Business calendars. Specific dates take precedence over recurring weekly hours."""

import re
from calendar import day_name
from datetime import datetime, time

from support.evidence import clock, date_label, day, one, reply, require, text
from support.language import tokens
from support.policy import reference, timezone
from support.structure import label, parts
from support.timetable import requested_date, requested_times

_WEEKDAYS = {
    k: i for i, name in enumerate(day_name) for k in (name[:3].lower(), name.lower(), name.lower() + "s")
}
_WEEKDAYS.update(
    dict(
        tues=1,
        thurs=3,
        thur=3,
        somvar=0,
        mangalvar=1,
        budhvar=2,
        guruvar=3,
        shukravar=4,
        shanivar=5,
        ravivar=6,
    )
)
_DAY = ("day_of_week", "day_name", "weekday", "week_day", "dow", "weekday_name", "day")
_DATE = (
    "holiday_date",
    "special_date",
    "closed_date",
    "exception_date",
    "holiday_on",
    "date",
    "on_date",
    "closed_on",
)


def _linked(data, site):
    bound = set()
    for e in data.edges:
        if e.parent == site.oid and data.shapes[e.child].kind == "hours":
            bound.add(e.child)
    specific = data.related(site, "hours", parents=False)
    for row in data.rows("hours"):
        if row.oid in bound:
            continue
        match = row.get("location") or row.pick("branch_code", "location_code")
        if match:
            if match in (site.get("name"), site.get("code"), site.get("location")):
                specific.append(row)
        else:
            # A disconnected calendar with a foreign location ID cannot be treated as global.
            require(
                not any(
                    n.endswith("_id")
                    and n not in ("holiday_id", "calendar_id", "schedule_id", "exception_id", "hour_id")
                    for n in row.fields
                )
            )
            specific.append(row)
    return specific


def _desk_day(row):
    value = row.pick(*_DAY)
    if value is not None:
        require(str(value).strip().casefold() in _WEEKDAYS)
        return _WEEKDAYS[str(value).strip().casefold()]
    return None


def _get(data, site, weekday, when):
    rows = _linked(data, site)
    dated = [r for r in rows if r.has(*_DATE) and r.pick(*_DATE)]
    if when:
        exceptional = [r for r in dated if day(r.pick(*_DATE)) == when]
        if exceptional:
            return one(exceptional), True
    weekly = [r for r in rows if r.has(*_DAY) and r not in dated]
    if weekly:
        if weekday is None:
            return sorted(weekly, key=_desk_day), False
        return one(r for r in weekly if _desk_day(r) == weekday), False
    regular = [
        r
        for r in rows
        if r not in dated
        and not r.has(*_DAY)
        and (r.field("open") or r.field("close") or r.has("open_24_hours", "is_24h", "open_all_day"))
    ]
    if regular:
        return one(regular), False
    return site, False


def _line(site, row, weekday, when, times, special):
    from support.market import site_label

    title = site_label(site)
    if when:
        title += f" on {date_label(when)}"
    elif weekday is not None:
        title += f" on {day_name[weekday]}"
    flag_names = ("is_closed", "closed", "all_day_closed", "closed_all_day")
    closed = row.pick(*flag_names)
    if row.has(*flag_names):
        require(isinstance(closed, bool))
    if (
        special
        and closed is None
        and parts(label(row.shape.relation.name)) & {"closure", "holiday"}
        and not row.field("open")
    ):
        closed = True
    weekend = row.pick(
        "is_weekend_open",
        "weekend_open",
        "open_on_weekends",
        "open_weekends",
        "open_weekend",
        "weekend_service",
    )
    if not special and weekend is False and weekday in {5, 6}:
        closed = True
    weekly_off = site.get("off")
    off = set()
    if weekly_off and str(weekly_off).casefold() not in {
        "none",
        "na",
        "n/a",
        "never",
        "-",
        "no",
        "open daily",
    }:
        values = tokens(str(weekly_off))
        off = {_WEEKDAYS[v] for v in values if v in _WEEKDAYS}
        if weekday is not None and not special:
            require(off)
            if weekday in off:
                require(closed is not False)
                closed = True
    if closed:
        return title + " is closed"
    opening = row.get("open") or row.pick("open_at", "start_time", "from_time")
    closing = row.get("close") or row.pick("close_at", "end_time", "until_time")
    if not opening and not closing and row.pick("open_24_hours", "is_24h", "open_all_day") is True:
        return title + " is open 24 hours"
    start, end = clock(opening), clock(closing)
    require(start != end)
    line = f"{title} opens at {start} and closes at {end}"
    if times:
        require(start < end)
        states = {time.fromisoformat(start) <= t < time.fromisoformat(end) for t in times}
        if len(states) == 1:
            line = ("Yes, " if one(states) else "No, ") + line
    if (
        weekly_off
        and weekday is None
        and str(weekly_off).casefold() not in {"none", "na", "n/a", "never", "-", "no", "open daily"}
    ):
        line += f", closed on {text(weekly_off)}"
    if weekend is False and weekday is None:
        line += ", closed on weekends"
    return line


def hours(search, places):
    req = search.req
    data = search.db
    weekdays = {_WEEKDAYS[v] for v in req.parts if v in _WEEKDAYS}
    when = requested_date(req, search.frame, data)
    times = requested_times(req)
    if req.has("now|right now|currently"):
        anchor = reference(data)
        require(isinstance(anchor, datetime))
        if anchor.tzinfo:
            zone = timezone(data)
            require(zone)
            anchor = anchor.astimezone(zone)
        when = anchor.date()
        times = (anchor.time(),)
    if when:
        require(not weekdays or weekdays == {when.weekday()})
        weekdays = {when.weekday()}
    elif req.has("tomorrow|yesterday|next|holiday|festival") or re.search(
        r"\d{1,2}[/-]\d{1,2}", req.raw
    ):
        require(weekdays)
    if req.has("weekend|weekends"):
        weekdays.update((5, 6))
    if not weekdays and req.has("weekday|weekdays"):
        weekdays.update(range(5))
    lines = []
    for site in places:
        for weekday in sorted(weekdays) or [None]:
            row, special = _get(data, site, weekday, when)
            if isinstance(row, list):
                days = [_desk_day(r) for r in row]
                require(len(set(days)) == len(days))
                lines.extend(_line(site, r, _desk_day(r), None, times, False) for r in row)
            else:
                lines.append(_line(site, row, weekday, when, times, special))
    require(lines)
    return reply(". ".join(lines))
