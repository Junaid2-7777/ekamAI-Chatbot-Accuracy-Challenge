"""Read a public calendar separately from the item being sold."""

import re
from calendar import month_abbr, month_name
from datetime import datetime

from support import ledger, policy, relevance, terms, timetable
from support.evidence import number, one, qty, reply, require
from support.language import as_number, noun
from support.market import site_label
from support.pricebook import caption, linked

_EXTRA = {
    noun(x)
    for x in """session workshop scheduled schedule confirmed next upcoming future date starting starts start beginning starts ends ending finish planned time book limit find person people age old restriction maximum minimum seat spot fit enough available place attendance capacity participant anyone min max held happening take held join number running kab hua cal calendar today tomorrow""".split()
}
_EXTRA.update(x.lower() for x in [*month_name, *month_abbr])


def applies(data, req):
    return (
        any(s.kind == "calendar" for s in data.shapes.values())
        and (
            req.has("workshops?|lessons?|classes|sessions?|events?|courses?|training|activities")
            or req.prior.topic == "merchandise"
        )
        and req.has(
            "age|limit|capacity|scheduled?|next|upcoming|confirmed|when|date|time|starts?|begins?|ends?|how many.*(?:fit|hold)|kab"
        )
        and not req.has(
            "reschedul\\w*|cancel\\w*|refund\\w*|return|charge|rate|cost|price|fee|policy|rules?|discount|tax|before|after"
        )
    )


def _when(data, r):
    return policy.local_date(data, r.get("start"))


def _upcoming(data, r, at):
    start = datetime.fromisoformat(str(r.get("start")))
    if not isinstance(at, datetime):
        # A source day does not establish whether today's event is still ahead.
        day = _when(data, r)
        require(day != at)
        return day > at
    require(len(str(r.get("start"))) > 10 and bool(start.tzinfo) == bool(at.tzinfo))
    return start > at


def answer(search, selected):
    data, req, frame = search.db, search.req, search.frame
    require(selected)
    relevance.check(search, _EXTRA)
    require(not list(relevance.leftover(search, _EXTRA)))
    scope = search.places() if search.hits.keys() & {"place", "city"} else None
    choices = []
    for o in selected:
        if not o.active():
            continue
        for row in linked(data, o, "calendar"):
            if not row.active():
                continue
            if (
                row.has("is_confirmed", "confirmed")
                and row.pick("is_confirmed", "confirmed") is not True
            ):
                continue
            sites = data.related(row, "site")
            if scope is not None and one(sites) not in scope:
                continue
            if any(not s.active() for s in sites):
                continue
            require(row.get("start"))
            choices.append((row, o, one(sites) if sites else None))
    require(choices)
    if expr := timetable.date_expression(req):
        frame = frame.edit(date=expr, upcoming=None)
    if req.has("next|upcoming|future"):
        frame = frame.edit(upcoming="one" if req.has("next") else "all", date=None)
    if frame.get("date"):
        day = timetable.requested_date(req, frame, data)
        choices = [x for x in choices if _when(data, x[0]) == day]
    elif frame.get("upcoming") or req.has("when|will|kab"):
        at = terms.reference(data)
        require(at)
        choices = [x for x in choices if _upcoming(data, x[0], at)]
        require(choices)
        if frame.get("upcoming") == "one":
            earliest = min(datetime.fromisoformat(str(x[0].get("start"))) for x in choices)
            choices = [x for x in choices if datetime.fromisoformat(str(x[0].get("start"))) == earliest]
    require(choices)
    counts = [
        as_number(m[1])
        for m in re.finditer(r"\b(\w+) (?:seat|person|people|participant|spot|place)s?\b", req.q)
        if as_number(m[1]) is not None
    ]
    count = one(counts) if counts else None
    if count is not None:
        require(0 < count == int(count))
    require(
        not req.has(
            "still available|seats? left|sold|reserved|remaining|can i book|book it|reserve|openings?|total price|last|earlier"
        )
    )
    lines = []
    for row, product, site in choices:
        title = caption(product) + (" at " + site_label(site) if site else "")
        when = ledger.render_date(data, row.get("start"))
        if req.has("ends?|time|finish") and row.field("end"):
            when += " to " + ledger.render_date(data, row.get("end"))
        elif req.has("ends?|finish"):
            require(False)
        line = f"{title} starts on {when}"
        if req.has("capacity|limit|seat|fit|hold|participant"):
            n = number(row.get("capacity"))
            require(n > 0 and n == int(n))
            line += f". The seat limit is {qty(n)}"
            if count is not None:
                line += f". {qty(count)} " + (
                    "would exceed that capacity" if count > n else "is within that capacity"
                )
        if req.has("age|old|minimum|maximum") and not req.has("seats?|participants?"):
            lo, hi = (
                number(row.pick("min_age", "minimum_age")),
                number(row.pick("max_age", "maximum_age")),
            )
            require(0 <= lo <= hi <= 150)
            line += f". The age range is {qty(lo)} to {qty(hi)} years"
        lines.append(line)
    require(len(lines) == len(set(lines)))
    return reply(". ".join(sorted(lines))), frame.edit(priced=1).switch("merchandise", "calendar")
