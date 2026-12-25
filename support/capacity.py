"""Prove capacity at a single row grain, grouped inventory or a dated reservation ledger."""

import re
from datetime import datetime
from decimal import Decimal

from support.evidence import Missing, number, one, qty, reply, require, text
from support.language import as_number
from support.market import Offer, Search, site_label
from support.policy import reference
from support.structure import label, parts


def _sites(search: Search, offer: Offer):
    sites = []
    for row in offer.rows:
        sites.extend(search.db.related(row, "site"))
    return list(dict.fromkeys(sites))


def _scoped(search: Search):
    matches = search.select()
    if search.hits.keys() & {"place", "city"}:
        places = search.places()
        require(places)
        matches = [o for o in matches if any(r in places for r in _sites(search, o))]
    require(matches)
    return matches


def _whole(x):
    n = number(x)
    require(0 <= n == int(n))
    return n


def _remaining(search: Search, offer: Offer) -> Decimal:
    data = search.db
    row = offer.for_role("capacity")
    require(row)
    total = _whole(row.get("capacity"))
    if row.field("taken"):
        used = _whole(row.get("taken"))
    else:
        require(
            any(
                e.parent == row.oid and e.child in data.tables and data.shapes[e.child].kind == "event"
                for e in data.edges
            )
        )
        events = data.related(row, "event", parents=False)
        used = number(0)
        for event in events:
            status = str(event.get("state")).strip().casefold()
            if status in {
                "cancelled",
                "canceled",
                "expired",
                "refunded",
                "rejected",
                "withdrawn",
                "released",
            }:
                continue
            if status in {"hold", "held", "temporary", "reserved"}:
                if event.has("expires_at", "valid_until", "hold_until"):
                    until = event.pick("expires_at", "valid_until", "hold_until")
                    now = reference(data)
                    require(until and isinstance(now, datetime))
                    if datetime.fromisoformat(str(until)) <= now:
                        continue
                else:
                    require(status == "reserved")
            elif status not in {
                "confirmed",
                "enrolled",
                "paid",
                "checked_in",
                "booked",
                "active",
                "accepted",
            }:
                raise Missing()
            used += _whole(
                event.pick("seats", "reserved_seats", "quantity", "count", "places", "qty", "headcount")
            )
    require(used <= total)
    return total - used


async def details(conn, search: Search):
    """Return None only when no proposed operation in this family applies."""
    req = search.req
    op = search.frame.operation
    data = search.db
    if op in {"languages", "author"}:
        matches = _scoped(search)
        field = "language" if op == "languages" else "author"
        names = {text(o.get("name")) for o in matches}
        require(len(names) == 1)
        values = sorted({text(o.get(field) or o.pick(field)) for o in matches})
        if field == "language":
            return reply(f"{one(names)} is listed in {', '.join(values)}.")
        return reply(f"{one(names)} was written by {', '.join(values)}.")
    if (
        search.subjects
        and req.has(r"which (?:site|campus|branch|venue|centre|center|outlet)|where is|where can i")
        and op != "stock"
    ):
        choices = _scoped(search)
        names = sorted({site_label(site) for o in choices for site in _sites(search, o)})
        require(names)
        return reply("Available at " + ", ".join(names))
    if op == "capacity":
        choices = _scoped(search)
        return reply(
            ". ".join(
                f"{o.describe()} has a capacity of {qty(_whole(o.get('capacity')))}" for o in choices
            )
        )
    if op not in {"stock", "total", "count"} and not req.has("fit|slots?|seats?"):
        return None
    if data.rows("stock"):
        return None
    is_copy = any("copy" in parts(label(o.rows[0].shape.relation.name)) for o in search.offers)
    slot = any(o.pick("slots", "slots_left", "slots_available") is not None for o in search.offers)
    cap = any(o.for_role("capacity") for o in search.offers)
    if not (is_copy or slot or cap):
        return None
    require(search.subjects or req.has("all|total|copies|capacity|every"))
    matches = _scoped(search)
    if is_copy:
        require(all("copy" in parts(label(o.rows[0].shape.relation.name)) for o in matches))
        states = [text(o.rows[0].get("state")).casefold().replace("_", " ") for o in matches]
        require(
            set(states)
            <= {
                "on loan",
                "loaned",
                "checked out",
                "borrowed",
                "reserved",
                "held",
                "available",
                "lost",
                "in repair",
                "unavailable",
                "issued",
            }
        )
        n = states.count("available")
        names = sorted({text(o.get("name")) for o in matches})
        places = sorted({site_label(site, False) for o in matches for site in _sites(search, o)})
        langs = sorted({text(o.pick("language")) for o in matches if o.pick("language")})
        suffix = (" in " + ", ".join(langs) if langs else "") + (
            " at " + ", ".join(places) if places else ""
        )
        return reply(f"{n} {'copy' if n == 1 else 'copies'} of {', '.join(names)} available{suffix}.")
    if slot:
        require(all(o.for_role("stock") for o in matches))
        n = sum(_whole(o.get("stock")) for o in matches)
        places = sorted({site_label(site, False) for o in matches for site in _sites(search, o)})
        name = (
            "all listed offerings"
            if not search.subjects
            else ", ".join(sorted({o.describe() for o in matches}))
        )
        return reply(f"{n} slots available for {name}" + (" at " + ", ".join(places) if places else ""))
    if cap and req.has(r"seat|place\w*|fit|room|space\w*|available|left|vacanc\w*"):
        owners = [o.for_role("capacity") for o in matches]
        require(all(owners) and len(owners) == len(set(owners)))
        await data.children(conn, owners, "event")
        group = None
        if m := re.search(r"\b(\w+) (?:people|persons?|seats?|spots?|places?)\b", req.q):
            group = as_number(m[1])
        results = []
        for o in matches:
            n = _whole(o.get("stock")) if o.for_role("stock") else _remaining(search, o)
            lead = ("Yes, " if n >= group else "No, ") if group else ""
            results.append(f"{lead}{o.describe()} has {qty(n)} seat{'s' if n != 1 else ''} available")
        return reply(". ".join(sorted(results)))
    return None
