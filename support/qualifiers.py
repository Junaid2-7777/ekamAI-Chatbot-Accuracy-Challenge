"""Apply a measured constraint before choosing a cheapest, largest or matching item."""

import re
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise

from support import policy, relevance
from support.evidence import money, number, one, qty, reply, require, text
from support.language import Limit, noun
from support.market import Search
from support.matching import Hit
from support.ranges import Span, bounds, within


@dataclass(frozen=True, slots=True)
class Scale:
    attribute: str
    keys: tuple[str, ...]
    terms: str
    unit: str
    description: str
    filler: str


_SCALES = (
    Scale(
        "interval",
        (
            "service_interval_km",
            "maintenance_interval_km",
            "recommended_interval_km",
            "recommended_service_km",
            "service_every_km",
        ),
        r"service interval|maintenance interval|service every|how often.*(?:maintain|service)|kitna km",
        "km",
        "service interval",
        "maintenance maintain recommended every regularly often model vehicle",
    ),
    Scale(
        "duration",
        (
            "duration_minutes",
            "duration_mins",
            "duration_min",
            "base_duration_minutes",
            "base_duration_mins",
            "length_minutes",
            "run_time_minutes",
            "time_minutes",
            "service_time_minutes",
            "service_duration_minutes",
            "default_duration_min",
            "class_duration_minutes",
            "default_duration_minutes",
        ),
        r"duration|kitna (?:min|time|samay)|how (?:long|many min)|takes?|in min|\d+ min",
        "minute",
        "duration",
        "takes take time required how long lagta lagti lagte samay hota hote complete last lasts base actual",
    ),
    Scale(
        "coverage",
        ("warranty_months", "warranty_period_months", "guarantee_months", "warranty_in_months"),
        r"warranty|guarantee",
        "month",
        "warranty",
        "guarantee cover coverage valid period",
    ),
    Scale(
        "capacity",
        (
            "max_guests",
            "guest_capacity",
            "max_people",
            "max_persons",
            "max_participants",
            "max_pax",
            "max_occupancy",
            "maximum_occupancy",
            "person_capacity",
        ),
        r"accommodate\w*|people|sleeps?|guests?|occupancy|pax|participants?",
        "guest",
        "capacity",
        "accommodate accommodates sleep fit maximum up to people participant occupancy guest capacity hold pax",
    ),
)

_UNITS = {
    "km": "km|kilometres?|kilometers?",
    "month": "months?",
    "minute": "min|minutes?",
    "guest": "guests?|people|persons?|participants?|pax",
}
_QUALIFIERS = set(
    """
    no not more less allowed respectively above over below under longer shorter either higher greater lower than fewer least most maximum minimum within
    kam lekin zyada jyada adhik nahi month min hour after last take total count se kitna ho hi bas nahi ke tak sa toh inki jinki
    hota hoti hote order sabhi ho bhi hain walo sirf wali jinka jisme jo jiske milti koi sab kaunsa kaun exactly equal
    costliest longest shortest find show regular list option with kitna dena or for available current what amount
""".split()
)


def _display(v, scale):
    s = scale.unit
    return f"{qty(v)} {s}" + ("s" if s != "km" and v != 1 else "")


def _limits(req, scale):
    pattern = _UNITS[scale.unit]
    # '6 months ke andar ... problem' is an eligibility question, not an equality filter.
    filtering = req.has(
        "which|list|show|only|all|any|whose|jinka|jinki|with|under|over|at least|more than|less than|se kam|se zyada|at most|up to|shorter|longer|below|above|no more|exactly|within"
    )
    if not filtering and not req.has(
        "how many|minimum|maximum|fewest|longest|shortest|or less|or more|tak"
    ):
        return ()
    bare = not req.has("cost|price|rate|rs|inr|usd|gbp|eur|budget|fees?|charges?|years?|day|per")
    result = bounds(req.q, pattern, bare=bare, equal=True)
    if result:
        require(any(s.unit for s in result))
    if (
        scale.attribute == "capacity"
        and len(result) == 1
        and result[0].limit.op == "eq"
        and not req.has("exactly|equal|capacity of")
    ):
        s = one(result)
        result = (Span(Limit("ge", s.limit.amount), s.unit, s.start, s.end),)
    return result


def _resolved(search, scale, spans):
    req = search.req
    options = search.select(ordered=False)
    offers = [o for o in options if any(r.has(*scale.keys) for r in o.rows)]
    if not offers:
        return None
    if search.subjects:
        require(len(offers) == len(options))
    if search.hits.keys() & {"place", "city"}:
        require(all(search.at_sites(o) for o in offers))
    if (
        not spans
        and scale.attribute != "interval"
        and not (
            scale.attribute == "duration"
            and any(o.pick("base_duration_minutes", "base_duration_mins") is not None for o in offers)
        )
    ):
        return None
    if (
        not spans
        and scale.attribute == "duration"
        and req.has(
            "price|cost|fee|deposit|combined|sum|hour|under|below|over|at least|greater|less|above"
        )
    ):
        return None
    if not search.subjects and not req.has(
        "which|list|all|show|any|give|find|longest|shortest|how many|count|cheapest"
    ):
        return None
    require(
        not req.has(
            "except|other than|exclude|no warranty|without|including|yesterday|tomorrow|past|discontinued"
        )
    )
    if req.has("not|nahi|no"):
        require(any(re.search(r"\b(no|not|nahi)\b", req.q[s.start : s.end]) for s in spans))
    allowed = (
        _QUALIFIERS
        | {noun(x) for x in scale.filler.split()}
        | {noun(x) for x in re.findall("[a-z]+", scale.terms)}
    )
    allowed.update(noun(x) for x in scale.description.split())
    allowed.update(noun(x) for x in re.findall("[a-z]+", _UNITS[scale.unit]))
    require(not list(relevance.leftover(search, allowed)))
    costs = bounds(req.q) if req.has("price|cost|rate|rs|usd|eur|gbp|inr|budget|fee") else ()
    prices = req.has("prices?|costs?|rates?|fees?|charges?")
    require(not req.has("sum|combined|actual duration|actual time|excluding|total cost|total price"))
    if costs:
        ordered = sorted((*spans, *costs), key=lambda s: s.start)
        for a, b in pairwise(ordered):
            require(not re.search(r"\b(?:or|ya)\b", req.q[a.end : b.start]))
    for m in re.finditer(r"\b\d+(?:\.\d+)?\b", req.q):
        if not any(s.start <= m.start() < s.end for s in (*spans, *costs)):
            require(
                any(
                    m.start() == len(" ".join(req.parts[:i])) + int(i > 0)
                    for h in search.hits.values()
                    for i in h.positions
                )
            )
    ranked = req.has("cheapest|least expensive|lowest price|most expensive|costliest")
    order = (
        ("price_high" if req.has("most expensive|costliest") else "price_low")
        if ranked
        else ("high" if req.has("longest") else "low")
        if req.has("shortest|longest")
        else ""
    )
    require(not (ranked and req.has("longest|shortest")))
    measured = _choose(offers, scale, spans, costs, order)
    if costs or ranked:
        unit = one({o.currency(search.db) for o in offers})
        for s in costs:
            require((s.unit in {"", "rs", "rupee"} and unit in {None, "INR"}) or s.unit.upper() == unit)
    search.frame = search.frame.edit(quantity=None, budget=None, comparison=None, ranked=None)
    if spans or order:
        search.frame = search.frame.edit(
            dimension=scale.attribute, values=_pack(spans), cost_limits=_pack(costs), ordering=order
        )
    if not measured:
        require(spans)
        return reply(f"No active option matches the stated {scale.description} conditions")
    lines = []
    for v, o in sorted(measured, key=lambda x: (x[0], x[1].describe())):
        title = search.describe(o)
        val = _display(v, scale)
        if scale.attribute == "duration":
            line = f"{title} takes {val}"
        elif scale.attribute == "capacity":
            line = f"{title} accommodates up to {val}"
        else:
            line = f"{title} has a {scale.description} of {val}"
        if costs or ranked or prices:
            line += f" at {money(o.price(), o.currency(search.db))}"
        lines.append(line)
    if req.has("how many|count") and not req.has(
        "how many min|how many km|how many people|how many guests"
    ):
        lines.insert(0, f"{len(measured)} matching options")
    if scale.attribute == "coverage":
        for clause in policy.rules(
            search.db, "warranty", required=False, context=tuple(r for _, o in measured for r in o.rows)
        ):
            if any(policy.describes(o, clause) for _, o in measured):
                lines.append(text(clause, 500).rstrip("."))
    return reply(". ".join(dict.fromkeys(lines)))


def _pack(spans):
    return " ".join(s.limit.op + str(s.limit.amount) for s in spans)


def _unpack(spec):
    return tuple(Span(Limit(token[:2], Decimal(token[2:])), "", 0, 0) for token in spec.split())


def _choose(offers, scale, spans, costs, order):
    measured = []
    for o in offers:
        r = next(r for r in o.rows if r.has(*scale.keys))
        v = number(one({r.fields[k] for k in scale.keys if k in r.fields}))
        require(v >= 0)
        if within(v, spans) and (not costs or within(o.price(), costs)):
            measured.append((v, o))
    if order and measured:

        def metric(item):
            return item[1].price() if order.startswith("price") else item[0]

        target = (max if order.endswith("high") else min)(map(metric, measured))
        measured = [x for x in measured if metric(x) == target]
    return measured


def _restore(search):
    """Re-evaluate only user-entered bounds against this turn's active rows."""
    req = search.req
    prior = search.frame
    kind = prior.get("dimension")
    if not kind:
        return
    if any(
        h.positions for k, h in search.hits.items() if k in {"subject", "category", "code", "brand"}
    ) or not req.has(
        "it|its|that|those|these|them|their|among|of the above|what about|how about|iska|uska|unme|inme|uski|iski|wahi|same|and|aur"
    ):
        search.frame = prior.edit(dimension=None, values=None, cost_limits=None, ordering=None)
        return
    scale = one(s for s in _SCALES if s.attribute == kind)
    offers = [o for o in search.select(ordered=False) if any(r.has(*scale.keys) for r in o.rows)]
    costs = _unpack(prior.get("cost_limits"))
    order = prior.get("ordering")
    if costs or order.startswith("price"):
        one({o.currency(search.db) for o in offers})
    selected = {o for _, o in _choose(offers, scale, _unpack(prior.get("values")), costs, order)}
    require(selected)
    search.hits["qualified"] = Hit(
        "qualified", "", frozenset(i for i, o in enumerate(search.offers) if o in selected)
    )


def measured_search(search: Search):
    _restore(search)
    req = search.req
    if req.has(
        r"polic\w*|rules?|did i|purchased|ordered|delivered|claim|repair it|broken|problem|issue|expires?|since|warranty claim|available on|next day"
    ):
        return None
    if "flag" in search.hits:
        return None
    candidates = [
        s
        for s in _SCALES
        if req.has(s.terms)
        and any(h.kind == "offer" and set(s.keys) & h.fields.keys() for h in search.db.shapes.values())
    ]
    if len(candidates) != 1:
        return None
    scale = one(candidates)
    return _resolved(search, scale, _limits(req, scale))
