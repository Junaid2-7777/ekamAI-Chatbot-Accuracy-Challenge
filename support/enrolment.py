"""Offer-level capacity and prices can be filtered independently of branch attributes."""

import re

from support import ledger, relevance
from support.evidence import money, number, one, qty, reply, require, text
from support.language import noun
from support.market import Search, site_label
from support.ranges import bounds, pack, unpack, within
from support.thresholds import currency_check

LANGUAGE = (
    "teaching_language",
    "language_of_instruction",
    "instruction_language",
    "medium_of_instruction",
    "language",
    "language_name",
    "delivery_language",
    "medium",
)
MODE = (
    "delivery_mode",
    "teaching_mode",
    "class_mode",
    "learning_mode",
    "mode_of_instruction",
    "study_mode",
    "course_mode",
    "format_mode",
    "mode",
)
_EXTRA = {
    noun(w)
    for w in """batch date start starting end ending ends date schedule scheduled commencement begin finish last first taken already booked seats teaching taught language mode holds filled occupied enrolled capacity space spot fit vacant vacancy available unfilled still taught instruction teaching jisme us kab bola bolo bacha bache khali baaki total day""".split()
}


def _applicable(o):
    head = o.rows[0]
    return head.field("capacity") and head.field("taken") and head.has(*LANGUAGE, *MODE)


def _info(o):
    row = o.rows[0]
    values = [o.describe()]
    if code := row.get("code"):
        if not str(code).isnumeric() and str(code) not in values:
            values.append(text(code))
    for key in (LANGUAGE, MODE):
        val = row.pick(*key)
        if val and str(val).casefold() not in values[0].casefold():
            values.append(text(val))
    return ", ".join(values)


def _whole(n):
    v = number(n)
    require(0 <= v == int(v))
    return v


def _counts(o):
    r = o.rows[0]
    capacity = _whole(r.get("capacity"))
    used = _whole(r.get("taken"))
    require(used <= capacity)
    if r.field("stock"):
        require(capacity - used == _whole(r.get("stock")))
    return capacity, used


def choices(search: Search):
    req, frame = search.req, search.frame
    if not any(_applicable(o) for o in search.offers):
        return None
    if not (search.subjects or frame.get("posted") or req.has("batch(?:es)?|courses?|classes")):
        return None
    if not (
        frame.get("posted")
        or req.has(
            "batch(?:es)?|courses?|classes|fee|seat|spots?|mode|taught|teaching|capacity|slot|vacant|vacancy|start date|end date"
        )
    ):
        return None
    if req.has("centre|center|branch|store|outlet") and not req.has(
        "batch(?:es)?|courses?|classes|taught|seat|slot"
    ):
        return None
    found = search.select(eligible=False, ordered=False)
    if not found or not all(_applicable(o) for o in found):
        return None
    require(
        not req.has(
            "withdraw|cancel|rule|policy|guarantee|enroll?|register|refund|book for|why|except|exclude|without|other|transfer|what if|can i join|last day|next|today|tomorrow|now open|earliest|latest|inactive|past|discount|tax|including gst"
        )
    )
    relevance.check(search, _EXTRA)
    require(not list(relevance.leftover(search, _EXTRA)))
    if req.has("language|taught|teaching"):
        require(all(o.rows[0].pick(*LANGUAGE) for o in found))
    if req.has("mode"):
        require(all(o.rows[0].pick(*MODE) for o in found))
    if req.has("start|begin|commencement|starting"):
        ask = "start"
    elif req.has("end|finish|ending"):
        ask = "end"
    else:
        ask = req.operation or frame.operation
    if req.has("start|begin|starting") and req.has("end|finish|ending"):
        ask = "both"
    possible = [o for o in found if o.active() and all(r.active() for r in search.at_sites(o))]
    if search.hits.keys() & {"city", "place"}:
        require(all(search.at_sites(o) for o in found))
    require(possible)
    # Exclude explicit counts like '40 seats, 35 taken' from price constraints.
    numbers = req.q
    numbers = re.sub(
        r"\b(\d+) (or more|or less|or fewer) (seat|spot|slot|place)\b", r"\1 \3 \2", numbers
    )
    counts = bounds(numbers, r"seats?|places?|spots?|slots?", equal=True)
    body = numbers
    for span in reversed(counts):
        body = body[: span.start] + " " + body[span.end :]
    fees = bounds(body, bare=True)
    if fees:
        frame = frame.edit(posted_fee=pack(fees))
    elif req.has("any fee|any price|no limit|regardless"):
        frame = frame.edit(posted_fee=None)
    if req.has("seat|spots?|slot|vacanc\\w*|available|remaining|left") and (
        req.has(
            "which|kaun|show|where|list|any|koi|looking for|batao|jisme|all|with|cheapest|under|below"
        )
        and not req.has("how many|kitna|how much")
    ):
        frame = frame.edit(seats_open=1)
    if counts:
        bound = one(counts)
        require(bound.limit.amount == int(bound.limit.amount))
        if bound.limit.op != "eq":
            require(req.has("remaining|available|left|vacant|free"))
            frame = frame.edit(min_seats=pack(counts))
        elif req.has("need|for|want|can.*fit"):
            require(not req.has("taken|already|has|total|capacity"))
            frame = frame.edit(min_seats="ge" + str(bound.limit.amount))
        elif not req.has("taken|has|capacity|out of"):
            require(False)
    if frame.get("posted_fee") or req.operation in {"minimum", "maximum"} or req.has("fee|price|cost"):
        c = one({o.currency(search.db) for o in possible})
        currency_check(req, c)
    if frame.get("posted_fee"):
        possible = [o for o in possible if within(o.price(), unpack(frame.get("posted_fee")))]
    at_price = possible
    if frame.get("seats_open"):
        possible = [o for o in possible if _counts(o)[0] > _counts(o)[1]]
    if frame.get("min_seats"):
        possible = [
            o for o in possible if within(_counts(o)[0] - _counts(o)[1], unpack(frame.get("min_seats")))
        ]
    if not possible:
        search.frame = frame.edit(posted=1)
        if len(at_price) == 1:
            o = one(at_price)
            capacity, used = _counts(o)
            free = capacity - used
            return reply(
                f"No. {_info(o)} has {qty(free)} seat{'s' if free != 1 else ''} available ({qty(used)} taken, capacity {qty(capacity)})"
            )
        return reply("No listed option meets those requirements")
    if frame.get("ranked"):
        require(len({o.currency(search.db) for o in possible}) == 1)
        extreme = min if frame.get("ranked") == "minimum" else max
        amount = extreme(o.price() for o in possible)
        possible = [o for o in possible if o.price() == amount]
    lines = []
    for o in possible:
        title = _info(o)
        if sites := search.at_sites(o):
            title += " at " + site_label(one(sites))
        capacity, taken = _counts(o)
        if ask in {"start", "end", "both"}:
            parts = []
            for field, verb in (("start", "starts"), ("end", "ends")):
                if field == ask or ask == "both":
                    parts.append(verb + " on " + ledger.render_date(search.db, o.rows[0].get(field)))
            lines.append(title + " " + " and ".join(parts))
        else:
            free = capacity - taken
            s = f"{title} has {qty(free)} seat{'s' if free != 1 else ''} available ({qty(taken)} taken, capacity {qty(capacity)})"
            if o.for_role("price") or req.has("price|fee|cost"):
                s += ". Fee " + money(o.price(), o.currency(search.db))
            lines.append(s)
    require(len(lines) == len(set(lines)))
    search.frame = frame.edit(posted=1).switch("catalog", ask)
    return reply(". ".join(sorted(lines)))
