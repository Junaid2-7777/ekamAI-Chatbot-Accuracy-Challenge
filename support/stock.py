"""Inventory cells at the requested item-location grain."""

from support.evidence import money, number, qty, reply, require
from support.market import Search, site_label
from support.reader import Row


def availability(search: Search):
    offers = search.select()
    if not offers:
        return search.catalog()
    data = search.db
    sites = search.places()
    specific = bool(search.hits.keys() & {"city", "place"})
    require(not specific or sites)
    if not data.rows("stock"):
        require(not specific)
        result = []
        for offer in offers:
            amount = number(offer.get("stock"))
            require(amount >= 0)
            result.append(f"{offer.describe()} has {qty(amount)} in stock")
        return reply(". ".join(sorted(result)))
    if not search.sites:
        sites = [None]

    def cell(site: Row | None, offer, *, optional=False):
        available = []
        for edge in data.edges:
            if data.shapes[edge.child].kind != "stock":
                continue
            parent = next((r for r in offer.rows if r.oid == edge.parent), None)
            if not parent:
                continue
            key = parent.key(edge.target)
            require(None not in key and len(data.matches(parent.oid, edge.target, key)) == 1)
            for row in data.matches(edge.child, edge.source, key):
                if site is not None and data.related(row, "site") != [site]:
                    continue
                available.append(row)
        if optional and (len(available) != 1 or available[0].get("stock") is None):
            return None
        require(len(available) == 1)
        amount = number(available[0].get("stock"))
        require(amount >= 0 and amount == int(amount))
        return amount

    require(1 <= len(offers) * len(sites) <= 200)
    results = []
    for offer in offers:
        counts = [(cell(site, offer), site) for site in sites]
        counts.sort(key=lambda p: (-p[0], site_label(p[1]) if p[1] else ""))
        title = offer.describe()
        if len(counts) == 1:
            amount, site = counts[0]
            location = f" at {site_label(site)}" if site else ""
            line = (
                f"{title} is out of stock{location} (0 units)"
                if not amount
                else f"{title} has {qty(amount)} in stock{location}"
            )
            if site and not site.active():
                line += ". This location is inactive"
            elif amount and offer.for_role("price"):
                line += f" at {money(offer.price(), offer.currency(data))} each"
            if not amount and site and site.get("city") and len(offers) == 1:
                for other in search.sites:
                    if (
                        other != site
                        and other.active()
                        and other.get("city") == site.get("city")
                        and (n := cell(other, offer, optional=True))
                    ):
                        line += f". {site_label(other, False)} has {qty(n)} available"
        else:
            yes = [
                f"{site_label(s, False)} ({qty(v)}{'' if s.active() else ', inactive location'})"
                for v, s in counts
                if v > 0
            ]
            no = [site_label(s, False) for v, s in counts if not v]
            line = f"{title} has {qty(sum(v for v, _ in counts))} in stock"
            if yes:
                line += " across " + ", ".join(yes)
            if no:
                line += ". Out of stock at " + ", ".join(no)
        results.append(line)
    return reply(". ".join(results))
