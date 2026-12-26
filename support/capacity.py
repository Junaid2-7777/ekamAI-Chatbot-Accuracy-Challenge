"""Prove capacity at a single row grain, grouped inventory or a dated reservation ledger."""

import re
from datetime import datetime
from decimal import Decimal

from support import relevance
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


def _copies(search):
    """Inventory of physical copies. A holding location is not proof of loanability."""
    req = search.req
    if not search.subjects and not req.has("copies|books|titles|borrow"):
        return None
    choices = search.select(eligible=False)

    def is_copy(o):
        return "copy" in parts(label(o.rows[0].shape.relation.name))

    if not any(is_copy(o) for o in choices):
        return None
    where = req.has("which (?:library|branch|location|site)|where")
    if (
        not where
        and search.frame.operation not in {"stock", "count", "total"}
        and not req.has("borrow|can be borrowed|available|copies left|is it there (?:in|at)")
    ):
        return None
    require(search.subjects or req.has("all|every|copies|books|titles"))
    require(all(is_copy(o) for o in choices))
    relevance.check(
        search,
        {
            "edition",
            "right",
            "now",
            "borrow",
            "borrowing",
            "borrowed",
            "library",
            "genre",
            "title",
            "holding",
            "carry",
            "stocked",
            "find",
            "shelf",
            "physical",
            "actually",
            "still",
            "lend",
            "language",
        },
    )
    groups = {}
    for o in choices:
        r = o.rows[0]
        state = text(r.get("state")).casefold().replace("_", " ")
        require(
            state
            in {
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
                "maintenance",
                "in maintenance",
                "damaged",
                "under maintenance",
                "in stock",
            }
        )
        if r.has("is_damaged", "damaged"):
            damaged = r.pick("is_damaged", "damaged")
            require(isinstance(damaged, bool) and not (damaged and state in {"available", "in stock"}))
        require(all(x.active() for x in o.rows[1:]))
        label_ = text(o.get("name"))
        if lang := o.pick("language"):
            label_ += " in " + text(lang)
        if edition := o.pick("edition", "edition_number"):
            label_ += f" (edition {text(edition)})"
        locations = _sites(search, o)
        site = one(locations) if locations else None
        if search.hits.keys() & {"place", "city"}:
            require(site)
        if site and not site.active():
            state = "inactive branch"
        groups.setdefault(label_, {}).setdefault(site, []).append(state)
    lines = []
    for title, holdings in sorted(groups.items()):
        total = 0
        locations = []
        for site, states in holdings.items():
            available = sum(s in {"available", "in stock"} for s in states)
            total += available
            note = site_label(site) if site else "Stock"
            if len(holdings) > 1:
                note += f" ({available} available)"
            if available == 0:
                note += " — " + ", ".join(sorted(set(states)))
            if site or available == 0:
                locations.append(note)
        if len(groups) > 1 and not total and req.has("which|available|any|show|list"):
            continue
        suffix = ". " + ", ".join(sorted(locations)) if locations else ""
        lines.append(f"{total} {'copy' if total == 1 else 'copies'} of {title} available{suffix}")
    if not lines and groups:
        return reply("No matching copy is marked available")
    require(lines)
    return reply(". ".join(lines))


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
    if any("copy" in parts(label(s.relation.name)) for s in data.shapes.values() if s.kind == "offer"):
        if result := _copies(search):
            return result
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
        # A business may sell retail goods and run classes in the same
        # location. Its inventory table is no reason to ignore a class ledger.
        if not (
            search.subjects
            and req.has("seats?|vacancies|fit|class|room for")
            and (matched := search.select())
            and all(o.for_role("capacity") and o.for_role("taken") for o in matched)
        ):
            return None
    slot = any(o.pick("slots", "slots_left", "slots_available") is not None for o in search.offers)
    cap = any(o.for_role("capacity") for o in search.offers)
    if not (slot or cap):
        return None
    require(search.subjects or req.has("all|total|copies|capacity|every"))
    matches = _scoped(search)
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
        if any(not r.field("taken") for r in owners):
            await data.children(conn, owners, "event")
        group = None
        if m := re.search(r"\b(\w+) (?:people|persons?|seats?|spots?|places?)\b", req.q):
            group = as_number(m[1])
        results = []
        for o in matches:
            n = _whole(o.get("stock")) if o.for_role("stock") else _remaining(search, o)
            lead = ("Yes, " if n >= group else "No, ") if group else ""
            detail = ""
            if not n and o.for_role("taken") and o.get("capacity") is not None:
                size = _whole(o.get("capacity"))
                if _whole(o.get("taken")) == size and size:
                    detail = f". It is full with {qty(size)} of {qty(size)} seats taken"
            results.append(
                f"{lead}{o.describe()} has {qty(n)} seat{'s' if n != 1 else ''} available{detail}"
            )
        return reply(". ".join(sorted(results)))
    return None
