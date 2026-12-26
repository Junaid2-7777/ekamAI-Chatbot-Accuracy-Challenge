"""Screenings with separate title, format tariff, hall and start timestamp.

A listed surcharge is quoted separately. Bookings have their own historic
amounts. Never multiply today's price to determine a recorded charge.
"""

import re
from dataclasses import dataclass, replace

from support import faq, ledger, policy, relevance, time_math, timetable
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within
from support.reader import Row

_START = (
    "planned_start",
    "scheduled_start",
    "show_start",
    "scheduled_at",
    "show_datetime",
    "show_start_at",
)
_ACTUAL = ("actual_start", "actual_start_time", "actual_start_at", "started_at")
_TITLE = ("movie_id", "film_id", "movie_code", "film_code")
_FORMAT = ("format_id", "format_code", "screen_format_id")
_LENGTH = (
    "duration_minutes",
    "duration_min",
    "duration_mins",
    "running_time_minutes",
    "runtime_min",
    "runtime_minutes",
    "length_minutes",
)
_CATEGORY = ("genre", "genre_name", "movie_genre")
_KEY = ("show_id", "screening_id", "show_code", "screening_code")
_FEE = ("premium_surcharge", "format_surcharge", "premium_fee")
_FARE = ("base_price", "base_fare", "base_ticket_price")
_SEATS = ("total_seats", "seat_capacity", "capacity")
_TAKEN = ("seats_filled", "occupied_seats", "seats_sold", "booked_seats", "seats_booked")
_EXTRA = set(
    noun(t)
    for t in """
film movie showing playing play played schedule screened screening showtime cinema format
available called named genre runtime duration long min minute time start starts starting planned
scheduled actually begin began started did was when late delayed delay full sold out filled occupied
total how many open base premium surcharge rule right policy discunt discount percentage adult person
people get after before only take we come would want us our result among hai hoga tha aur hua kab
tell s tomorrow yesterday kal th st nd rd
""".split()
)


def _entry(shape):
    return shape.kind == "offer" and all(
        shape.fields.keys() & set(keys) for keys in (_TITLE, _FORMAT, _START)
    )


def supported(data):
    return any(_entry(s) for s in data.shapes.values())


@dataclass(frozen=True)
class Show:
    row: Row
    work: Row
    format: Row
    site: Row

    @classmethod
    def lookup(cls, data, row):
        parents = data.related(row, "offer")
        return cls(
            row,
            one(w for w in parents if w.has(*_TITLE) and w.field("name")),
            one(f for f in parents if f.has(*_FORMAT) and f.has(*_FARE)),
            one(data.related(row, "site")),
        )

    @property
    def label(self):
        return f"{text(self.work.get('name'))} in {text(self.format.get('name'))} at {site_label(self.site)}"

    def seats(self):
        total = number(self.row.pick(*_SEATS))
        used = number(self.row.pick(*_TAKEN))
        require(0 <= used <= total and total == int(total) and used == int(used))
        return total, used


def booking(purchase):
    data, header, req = purchase.data, purchase.header, purchase.req
    if (
        not supported(data)
        or not header.has(*_KEY)
        or not req.has(
            "details?|info|summary|movies?|title|film|format|which show|which hall|which cinema|how many tickets?"
        )
    ):
        return None
    require(
        not req.has(
            "paid|pay|cashback|refund|cancel it|when|why|postpone|discount|time|phone|change|amount due|pending payment"
        )
    )
    allowed = {
        noun(w)
        for w in tokens(
            "booking reservations check old summary info was which show hall cinema format ticket movie title film charge status details kya tha woh ref code id"
        )
    }
    allowed.update(noun(w) for w in tokens(purchase.frame.get("ref")))
    require(not list(relevance.unbound(data, req, {}, allowed)))
    show = Show.lookup(data, one(r for r in data.related(header, "offer") if _entry(r.shape)))
    key = text(show.row.pick(*_KEY))
    count = number(
        header.pick("ticket_count", "tickets_count", "num_tickets", "number_of_tickets", "seats_booked")
    )
    amount = ledger.amount(data, header, "total")
    require(amount and count > 0 and count == int(count))
    state = text(header.get("state"))
    return reply(
        f"{purchase.title} is {state}. Show {key} is {show.label}. {qty(count)} ticket{'s' if count != 1 else ''}, recorded charge {amount}"
    )


def _cancellation(data, req):
    if not req.has("refund|cancel|cancellation") or not req.has("show|screening|showtime|movie|ticket"):
        return None
    if not (m := re.search(r"\b(\w+) hour before (?:the )?(?:show|screening|showtime|movie)\b", req.q)):
        return None
    span = as_number(m[1])
    require(
        span is not None
        and span >= 0
        and not req.has(
            "less|more|almost|under|over|at least|at most|within|after|already|pending|was|weekend|special|late by|promo|instead"
        )
    )
    rules = policy.rules(data, "cancel")
    within_window = []
    ahead = []
    for rule in rules:
        if hit := re.fullmatch(
            r"(?:cancellations?|tickets? cancell?ed) within (\w+) hours? (?:are |is )?(?:eligible for |receive )?(\d+(?:\.\d+)?% credit only|non.refundable)[.]?",
            rule,
            re.I,
        ):
            within_window.append((as_number(hit[1]), hit[2], rule))
        elif hit := re.fullmatch(
            r"(?:reservations?|tickets?|bookings?) (?:can|may) be cancell?ed for (?:a )?full refund (?:up to|at least) (\w+) hours? before (?:the )?(?:showtime|show|screening)[.]?",
            rule,
            re.I,
        ):
            ahead.append((as_number(hit[1]), rule))
    require(len(rules) == 2)
    hours, _, inside = one(within_window)
    cutoff, early = one(ahead)
    require(hours and hours == cutoff)
    if span == hours:
        # Avoid choosing a side on an ambiguous inclusive boundary.
        return reply(
            f"{early.rstrip('.')}. {inside.rstrip('.')}. Please confirm the exact cutoff with support."
        )
    if span < hours:
        return reply(f"At {qty(span)} hours before the show a full refund does not apply. {inside}")
    return reply(f"At {qty(span)} hours before the show the full refund window still applies. {early}")


def _groups(data, required):
    rules = [
        r
        for r in data.rows("rule")
        if r.get("body")
        and policy.current_rule(data, r)
        and re.search(r"\bgroups?\b", str(r.get("heading") or "") + " " + str(r.get("body")), re.I)
        and re.search("discount|% off", str(r.get("heading") or "") + " " + str(r.get("body")), re.I)
    ]
    if not required and not rules:
        return None
    r = one(rules)
    require(faq.allowed(r) and r.pick("is_exception") is not True)
    clause = policy.clause_text(r)
    m = re.fullmatch(
        r"groups? of (\w+) or more (?:people |tickets? )?(?:get|receive|qualify for) (?:a )?(\d+(?:\.\d+)?)% discount on (?:the )?base (?:price|fare)[.]?",
        clause,
        re.I,
    )
    require(m)
    n, rate = as_number(m[1]), number(m[2])
    require(n and n > 0 and 0 < rate <= 100)
    return n, rate, clause


def _quote(data, fmt, count, group, base=False):
    currency = data.currency(fmt)
    price = number(fmt.pick(*_FARE))
    fee = number(fmt.pick(*_FEE)) if fmt.has(*_FEE) else 0
    label = text(fmt.get("name"))
    line = f"{label} has a base price of {money(price, currency)}"
    if fmt.has(*_FEE):
        line += f" and a listed premium surcharge of {money(fee, currency)}"
    if count is not None:
        require(count > 0 and count <= 10000 and count == int(count))
        line += f". {qty(count)} × {money(price, currency)} = {money(count * price, currency)}"
        if group:
            threshold, percentage, _ = group
            if count >= threshold:
                price *= 1 - percentage / 100
                line += f". With {qty(percentage)}% off the base price for groups of {qty(threshold)} or more, the base total is {money(count * price, currency)}"
            else:
                line += f". No group discount below {qty(threshold)} people"
    if fee and not base:
        line += f". Including that surcharge per ticket would bring the total to {money((count or 1) * (price + fee), currency)}"
    return line


def _count(req):
    values = re.findall(r"\b(\w+) (?:tickets?|people|adults?|persons?|seat)\b", req.q)
    numbers = [n for word in values if (n := as_number(word)) is not None]
    require(len(numbers) <= 1)
    return numbers[0] if numbers else None


def _filter(req, frame):
    times = bounds(req.q, r"min|minutes?", equal=True)
    q = req.q
    for span in reversed(times):
        q = q[: span.start] + " " + q[span.end :]
    prices = bounds(q, bare=True)
    require(not ((times or prices) and req.has("or|ya|except|without|no less than.*not")))
    return frame.edit(
        runtime=pack(times) or frame.get("runtime"),
        budget=pack(prices) or frame.get("budget"),
        base=("1" if req.has("base") else None) if prices else frame.get("base"),
        date=timetable.date_expression(req) or frame.get("date"),
    )


def _cost(fmt, base):
    price = number(fmt.pick(*_FARE))
    if not base and fmt.has(*_FEE):
        price += number(fmt.pick(*_FEE))
    require(price >= 0)
    return price


def _describe(data, req, show, frame, count, group):
    details = []
    if frame.get("runtime") or req.has("duration|runtime|long|min|minutes?"):
        duration = number(show.work.pick(*_LENGTH))
        require(duration > 0)
        details.append(f"{qty(duration)} minutes")
    if req.has("genre"):
        details.append("Genre is " + text(show.work.pick(*_CATEGORY)))
    if req.has(
        "start|started|time|schedule|showtime|when|kab|actual|planned|late|delay|delayed|began|begin|seat|filled|left"
    ) or frame.get("date"):
        details.append("Scheduled for " + ledger.render_date(data, show.row.pick(*_START)))
    if req.has("actual|actually|did|late|delay|delayed|began|started"):
        raw = show.row.pick(*_ACTUAL)
        label = time_math.punctuality(show.row.pick(*_START), raw)
        details.append(f"Actual start {ledger.render_date(data, raw)} ({label})")
    if req.has(
        "seat|left|full|filled|occupied|sold out|capacity|remaining|space|enough|how many tickets"
    ):
        total, taken = show.seats()
        left = total - taken
        enough = ""
        if count:
            enough = f", {'enough' if left >= count else 'not enough'} for {qty(count)}"
        details.append(f"{qty(left)} seats left ({qty(taken)} of {qty(total)} filled){enough}")
    if (
        frame.get("budget")
        or frame.get("rank")
        or req.has(
            "price|cost|rate|surcharge|total cost|kitna hua|base|cheapest|cheaper|most expensive|how much|pricey"
        )
    ):
        details.append(_quote(data, show.format, count, group, frame.get("base")))
    return show.label + (". " + ". ".join(details) if details else "")


def resolve(data, req):
    if result := _cancellation(data, req):
        return result, Frame("policy", "refund")
    if req.has(
        "refund|cancel|cancell?ed|cancellation|phone|address|email|opening|closing|open|status|booking|reservation|child|children|kids?|age|free"
    ):
        return None
    rows = data.rows("offer", "site")
    formats = {r for r in rows if r.has(*_FORMAT) and r.has(*_FARE)}
    films = {r for r in rows if r.has(*_TITLE) and r.field("name") and not _entry(r.shape)}
    if not formats or not films:
        return None
    index = Index()
    for i, row in enumerate(rows):
        if row in films:
            index.add(i, "work", row.get("name"))
            index.add(i, "genre", row.pick(*_CATEGORY), exact=True)
        elif row in formats:
            index.add(i, "format", row.get("name"))
        elif row.kind == "site":
            index.add(i, "place", row.get("name"))
            index.add(i, "city", row.get("city"))
        elif _entry(row.shape):
            index.add(i, "screening", row.pick(*_KEY), exact=True)
    # Words in an exact title must not be applied a second time as
    # independent filters. A date by itself must not match a title fragment.
    index.exclude_fragments(
        "work",
        set("last tomorrow yesterday today current new next first".split()) | set(timetable._MONTHS),
    )
    present, _ = index.search(req, Frame())
    protected = {i for hit in present.values() for i in hit.positions}
    intent = replace(
        req, q=" ".join(w if i not in protected else "label" for i, w in enumerate(req.parts))
    )
    count = _count(req)
    group_question = req.has("group|discount|discunt")
    if (
        not present
        and req.prior.topic != "films"
        and not req.has("movies?|films?|playing|screening|shows?|showtime")
        and not (group_question and count)
    ):
        return None
    if not (present.keys() - {"place", "city"}) and not (
        req.prior.topic == "films"
        or req.has("movies?|films?|playing|screening|shows?|showtimes?|tickets?|group|discount|discunt")
    ):
        return None
    if group_question and not count and req.prior.topic != "films" and not present:
        return None
    require(
        not intent.has(
            "next|last|without|except|not|nahi|after .*show|before .*show|won t|first|earliest|latest|future|new|where else|special|old|together|book for|can you book|book me|book it|yesterday.*available|available.*yesterday"
        )
    )
    fresh = (
        bool(present.keys() & {"work", "screening"})
        or req.has("all movies|all films")
        or (count and bool(present.get("format")))
    )
    initial = Frame("films") if fresh else req.frame("films", "list")
    hits, frame = index.search(req, initial)
    require(not list(relevance.unbound(data, req, hits, _EXTRA | set(timetable._MONTHS))))
    req = intent
    frame = _filter(req, frame)
    if count is not None:
        require(count > 0 and count == int(count))
        frame = frame.edit(count=count)
    elif frame.get("count") and not req.has("one ticket|per ticket|each"):
        count = number(frame.get("count"))
    if req.has("cheapest|lowest|least expensive|most expensive|highest"):
        frame = frame.edit(rank="max" if req.has("most expensive|highest") else "min")
    rule = (
        _groups(data, group_question or req.has("off")) if count is not None or group_question else None
    )
    if re.search(r"%|percent", req.raw, re.I):
        percents = re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", req.raw, re.I)
        require(rule and number(one(percents)) == rule[1])
    if not hits and (group_question or frame.operation == "discount") and rule:
        threshold, _, clause = rule
        prefix = ("Yes. " if count >= threshold else "No. ") if count else ""
        return reply(prefix + clause), frame.switch("films", "discount")
    scope = {k: {rows[i] for i in h.values} for k, h in hits.items()}
    if (
        scope.keys() == {"format"}
        and not any(frame.get(k) for k in ("rank", "runtime", "budget", "date"))
        and not req.has(
            "movies?|films?|time|seat|hall|where|what is playing|what s playing|show|playing|screening|full|available|sold out"
        )
    ):
        require(all(f.active() for f in scope["format"]))
        if req.has("surcharge"):
            require(all(f.has(*_FEE) for f in scope["format"]))
        return reply(
            ". ".join(sorted(_quote(data, f, count, rule, req.has("base")) for f in scope["format"]))
        ), frame
    # "Is it in this city?" refers to the winner of the previous
    # comparison. Ranking again within the new city could name another film.
    check_site = (
        initial.get("rank")
        and present.keys() & {"place", "city"}
        and req.has("it|that|same|this|uska|wo|woh")
    )
    if check_site:
        require(not initial.get("match_city") and not initial.get("match_place"))
    duration = unpack(frame.get("runtime", ""))
    budget = unpack(frame.get("budget", ""))
    date = timetable.requested_date(req, frame, data)
    shows = []
    for row in rows:
        if not _entry(row.shape) or not row.active():
            continue
        show = Show.lookup(data, row)
        if not (show.site.active() and show.work.active() and show.format.active()):
            continue
        roles = {
            "work": show.work,
            "format": show.format,
            "city": show.site,
            "place": show.site,
            "screening": row,
            "genre": show.work,
        }
        if any(
            roles[k] not in choices
            for k, choices in scope.items()
            if not (check_site and k in {"city", "place"})
        ):
            continue
        if date and date != policy.local_date(data, row.pick(*_START)):
            continue
        if duration and not within(number(show.work.pick(*_LENGTH)), duration):
            continue
        shows.append(show)
    if budget or frame.get("rank"):
        require(len({data.currency(s.format) for s in shows}) == 1)

        def cost(s):
            return _cost(s.format, frame.get("base"))

        shows = [s for s in shows if within(cost(s), budget)]
        if shows and (rank := frame.get("rank")):
            best = (min if rank == "min" else max)(cost(s) for s in shows)
            shows = [s for s in shows if cost(s) == best]
    if check_site:
        require(shows)
        targets = {s.work for s in shows}
        require(len(targets) == 1)
        term = one(targets)
        city_shows = []
        for row in rows:
            if not _entry(row.shape) or not row.active():
                continue
            other = Show.lookup(data, row)
            if (
                other.work is term
                and other.site.active()
                and other.format.active()
                and (not date or date == policy.local_date(data, row.pick(*_START)))
                and all(other.site in scope[k] for k in scope.keys() & {"city", "place"})
                and ("format" not in scope or other.format in scope["format"])
            ):
                city_shows.append(other)
        if not city_shows:
            return reply(f"No matching screening of {text(term.get('name'))} is listed there"), initial
        shows = city_shows
        frame = initial
    if not shows:
        require(
            not req.has(
                "next|future|when|will|expected|actual|did|genre|duration|price|cost|total|seat|why"
            )
        )
        return reply("No active screening matches those filters on the listed schedule"), frame
    return reply(". ".join(sorted({_describe(data, req, s, frame, count, rule) for s in shows}))), frame
