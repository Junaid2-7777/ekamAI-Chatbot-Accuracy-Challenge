"""Public edition filters, audience limits and stores that host events."""

import re

from support import relevance, thresholds
from support.evidence import number, one, qty, reply, require
from support.language import as_number, noun
from support.market import Search, site_label
from support.matching import Hit
from support.stock import availability

_PLAYERS = ("max_players", "maximum_players", "player_limit", "player_count_max")
_AGE = ("min_age", "minimum_age", "age_min", "min_age_years")
_EVENTS = ("holds_events", "hosts_events", "event_host", "supports_events")
_GENERIC = {
    noun(t)
    for t in """
supported game edition title copies copy players player people age ages years old children event hold karte hain conduct
store shop host site branch available active minimum max maximum minimum support can play comes young saste wala
do u have list show name names suitable want handle group
""".split()
}


def known(data):
    return any(
        s.kind == "offer"
        and s.fields.keys() & {"edition_label", "edition_name"}
        and s.fields.keys() & {"language_code", "pack_type", "is_supported"}
        for s in data.shapes.values()
    )


def _events(search):
    req = search.req
    if not (
        req.has("events?")
        and req.has("holds?|hosts?|karte|supports?|event ho sakta|event conduct|events conduct")
    ) or not any(s.has(*_EVENTS) for s in search.sites):
        return None
    require(
        not search.subjects
        and not req.has("when|next|today|tomorrow|how many|time|date|past|history|where is|was|did")
    )
    require(not list(relevance.leftover(search, _GENERIC)))
    rows = search.places()
    require(rows)
    single = len(rows) == 1 and bool(search.hits)
    facts = []
    for site in rows:
        hosts = site.pick(*_EVENTS)
        require(isinstance(hosts, bool))
        if not site.active():
            if single:
                return reply(f"{site_label(site)} is inactive")
            continue
        if hosts or single:
            desc = "hosts events" if hosts else "does not host events"
            facts.append(f"{site_label(site)} {desc}")
    require(facts)
    return reply(". ".join(sorted(facts)))


def _constraint(search, role, values):
    # Store the requested age or group size, never the matching row indices.
    frame = search.frame
    if values:
        v = as_number(one(values))
        require(v is not None and 0 < v <= 250 and int(v) == v)
        frame = frame.edit(**{role: int(v)})
    elif any(
        h.positions for k, h in search.hits.items() if k in {"subject", "code"}
    ) and not search.req.has("same|also|and|those"):
        frame = frame.edit(**{role: None})
    search.frame = frame
    if not (raw := frame.get(role)):
        return
    ids = set()
    n = int(raw)
    for i, o in enumerate(search.offers):
        if not o.active():
            continue
        if role == "players":
            hi = number(o.pick(*_PLAYERS))
            lo = o.pick("min_players", "minimum_players", "player_count_min")
            matches = hi >= n and (lo is None or number(lo) <= n)
        else:
            low = number(o.pick(*_AGE))
            hi = o.pick("maximum_age", "max_age", "age_max")
            matches = low <= n and (hi is None or number(hi) >= n)
        if matches:
            ids.add(i)
    require(ids)
    search.hits[role] = Hit(role, raw, frozenset(ids))
    if values and frame.get("quantity") == raw:
        search.count = 1
        search.frame = frame.edit(quantity=None)


def answer(search: Search):
    if event := _events(search):
        return event
    if not known(search.db):
        return None
    req = search.req
    if not (search.subjects or req.has("games?|editions?|players?|age|supported")):
        return None
    if req.has(
        "when|how long|author|future|next|tomorrow|discount|applied|coupon|delivery|return|refund|change|replace|print|refund|ship|shipping|remaining time"
    ):
        return None
    if req.has(
        "unsupported|not supported|inactive|excluding|except|without|not|sold out|or more players|exactly|at most|fewer than"
    ):
        return None
    _constraint(
        search,
        "players",
        re.findall(
            r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) (?:players?|people)\b",
            req.q,
        ),
    )
    _constraint(
        search, "audience_age", re.findall(r"\b(?:age |aged )?(\d+) (?:year|years) old\b", req.q)
    )
    if not search.subjects:
        return None
    require(not list(relevance.leftover(search, _GENERIC)))
    options = search.select(eligible=False)
    require(options)
    require(all(o.pick("edition_label", "edition_name") for o in options))
    if req.has("supported"):
        require(all(o.pick("is_supported", "is_currently_supported") is not None for o in options))
    if search.limit or search.frame.operation in {"price", "total", "minimum", "maximum"}:
        thresholds.currency_check(req, one({o.currency(search.db) for o in options}))
    if req.has("minimum age|max players|maximum players|how many players"):
        item = one(options)
        field, title = (_AGE, "Minimum age") if req.has("age") else (_PLAYERS, "Maximum players")
        return reply(f"{item.describe()}. {title} {qty(number(item.pick(*field)))}")
    if (
        search.hits.keys() & {"city", "place"}
        and req.has("it|available|milta|is .*in|there|stock|we have|you have")
    ) or search.frame.operation == "stock":
        search.frame = search.frame.switch("catalog", "stock")
        return availability(search)
    if search.frame.get("players") or search.frame.get("audience_age"):
        choices = search.ranked(search.select())
        facts = []
        for o in choices:
            body = search.card(o)
            if search.frame.get("players"):
                body += f", up to {qty(number(o.pick(*_PLAYERS)))} players"
            if search.frame.get("audience_age"):
                body += f", minimum age {qty(number(o.pick(*_AGE)))}"
            facts.append(body)
        require(facts and len(facts) == len(set(facts)))
        return reply(". ".join(facts))
    if req.has("supported|games?|editions?|saste|wala") and search.frame.operation in {
        "list",
        "minimum",
        "maximum",
        "price",
        "total",
        "count",
    }:
        return search.catalog()
    return None
