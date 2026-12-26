"""Inventory cells at the requested item-location grain."""

from support import relevance
from support.evidence import money, one, qty, reply, require
from support.inventory import balance
from support.market import Search, site_label
from support.matching import Hit
from support.pricebook import linked


def shop_offers(search: Search):
    """Resolve a site-only product request even when no child labels exist at that site."""
    req = search.req
    if (
        search.subjects - {"grain"}
        or not search.hits.keys() & {"place", "city"}
        or not req.has("products?|items?|models?|skus?|goods")
    ):
        return None
    relevance.check(search)
    sites = search.places()
    require(sites)
    joins = [
        e
        for e in search.db.edges
        if e.parent in {s.oid for s in sites}
        and search.db.shapes[e.child].kind == "offer"
        and e.validated
        and e.declared
    ]
    require(len(joins) == 1)
    edge = joins[0]
    selected = frozenset(
        i
        for i, o in enumerate(search.offers)
        if any(r.oid == edge.child for r in o.rows) and set(search.at_sites(o)).intersection(sites)
    )
    if not selected:
        require(not search.limit and len(sites) == 1 and not req.has("cheapest|price|discount"))
        return reply(f"No products are listed for {site_label(sites[0])}")
    search.hits["site_offers"] = Hit("site_offers", "", selected)
    return None


def _balance(data, site, offer):
    rows = [r for r in linked(data, offer, "stock") if site is None or data.related(r, "site") == [site]]
    if not rows:
        return None
    return balance(one(rows))


def _rank_in_stock(search):
    req = search.req
    return (
        search.frame.operation in {"price", "stock", "list"}
        and search.frame.get("ranked") in {"minimum", "maximum"}
        and req.prior.topic == "catalog"
        and req.prior.get("stock_filter")
        and not any(h.positions for h in search.hits.values())
        and not req.has("all|each|every|other|instead|both|regardless|even if|including out of stock")
    )


def stock_required(search):
    """Apply the stock requirement before ordering by price on this or the next turn."""
    req = search.req
    if _rank_in_stock(search):
        return True
    if req.has("in stock|stocked") and search.frame.operation in {"minimum", "maximum", "list", "price"}:
        return True
    return (
        search.frame.operation in {"minimum", "maximum"}
        and req.prior.topic == "catalog"
        and req.prior.get("stock_filter")
        and not any(search.hits[k].positions for k in search.subjects)
        and not req.has("regardless|even if|including out of stock|all items")
    )


def _held_text(counts):
    return "".join(
        f". {site_label(s, False) if s else 'Stock'}{v.detail()}"
        for v, s in counts
        if v.held is not None
    )


def availability(search: Search):
    req = search.req
    data = search.db
    if _rank_in_stock(search):
        # Rebind the winning comparison against current stock. A generic
        # catalogue re-rank would reintroduce closed or sold-out locations.
        search.frame = search.frame.switch("catalog", search.frame.get("ranked"))
    offers = search.select()
    if not offers:
        return search.catalog()
    sites = search.places()
    specific = bool(search.hits.keys() & {"city", "place"})
    require(not specific or sites)
    ranking = search.frame.operation in {"minimum", "maximum"}
    filter_stock = ranking or (
        req.has(
            "which|where|somewhere|anywhere|cheapest|lowest|highest|list|show|buyable|among|of those|of them|of these"
        )
        and not req.has("out of stock|not available|total stock|how many")
    )
    search.frame = search.frame.edit(stock_filter=1 if filter_stock else None)
    if search.limit:
        require(len({o.currency(data) for o in offers}) == 1)
        offers = [o for o in offers if search.limit.accepts(o.price())]
        if not offers:
            return reply("None of the matching items meets that price limit.")
    if not search.sites:
        sites = [None]
    has_table = bool(data.rows("stock"))
    require(1 <= len(offers) * len(sites) <= 2500)
    inventory = {}
    partial = []
    for o in offers:
        local = search.at_sites(o)
        scope = [one(local)] if local else sites
        if filter_stock:
            scope = [s for s in scope if not s or s.active()]
        if has_table:
            entries = [(_balance(data, s, o), s) for s in scope]
        else:
            require(not specific or local)
            entries = (
                [(balance(o.for_role("stock"), fractional=True), one(local) if local else None)]
                if scope
                else []
            )
        absent = [s for v, s in entries if v is None]
        counts = [(v, s) for v, s in entries if v is not None]
        if absent:
            require(filter_stock and not req.has("total|across|how many|sum"))
            partial.append(o.describe())
        if not counts:
            continue
        inventory[o] = sorted(counts, key=lambda p: (-p[0].free, site_label(p[1]) if p[1] else ""))
    require(inventory)
    available = [o for o, counts in inventory.items() if any(v.free > 0 for v, _ in counts)]
    if filter_stock and available:
        inventory = {o: inventory[o] for o in (search.ranked(available) if ranking else available)}
    elif filter_stock and not available and partial:
        require(False)
    results = []
    for offer, counts in inventory.items():
        title = offer.describe()
        if len(counts) == 1:
            amount, site = counts[0]
            location = f" at {site_label(site)}" if site else ""
            line = (
                f"{title} is out of stock{location} (0 units)"
                if not amount.free
                else f"{title} has {qty(amount.free)} in stock{location}"
            )
            line += amount.detail()
            if site and not site.active():
                line += ". This location is inactive"
            if (
                not amount.free
                and site
                and site.get("city")
                and len(offers) == 1
                and has_table
                and not search.at_sites(offer)
            ):
                for other in search.sites:
                    if (
                        other != site
                        and other.active()
                        and other.get("city") == site.get("city")
                        and (n := _balance(data, other, offer))
                        and n.free
                    ):
                        line += f". {site_label(other, False)} has {qty(n.free)} available"
        else:
            yes = [
                f"{site_label(s, False)} ({qty(v.free)}{'' if s.active() else ', inactive location'})"
                for v, s in counts
                if v.free > 0
            ]
            no = [site_label(s, False) for v, s in counts if not v.free]
            line = f"{title} has {qty(sum(v.free for v, _ in counts))} in stock"
            if yes:
                line += " across " + ", ".join(yes)
            if no:
                line += ". Out of stock at " + ", ".join(no)
            line += _held_text(counts)
        if (
            search.limit
            or ranking
            or req.has("price|prices|cost|costs")
            or (
                len(counts) == 1
                and counts[0][0].free
                and has_table
                and offer.for_role("price")
                and (not counts[0][1] or counts[0][1].active())
            )
        ):
            basis = str(offer.pick("sell_unit", "sales_unit")).casefold()
            unit = {"per_kg": "per kg", "per_pack": "per pack", "per_litre": "per litre"}.get(
                basis, "each"
            )
            line += f". The price is {money(offer.price(), offer.currency(data))} {unit}"
        results.append(line)
    prefix = ""
    if ranking and available:
        prefix = "Lowest" if search.frame.operation == "minimum" else "Highest"
        prefix += " price with confirmed stock. "
    if partial and not ranking:
        prefix += "Some locations have no inventory entry for " + ", ".join(sorted(set(partial))) + ". "
    return reply(prefix + ". ".join(sorted(results)))
