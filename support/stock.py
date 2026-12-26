"""Inventory cells at the requested item-location grain."""

from support import relevance
from support.evidence import money, one, qty, reply, require
from support.inventory import balance
from support.market import Search, site_label
from support.matching import Hit
from support.pricebook import linked


def _catalogue_location(search):
    """A product directly assigned to a shop establishes a listing there.
    It cannot establish a stock count, delivery area, or sale at a closed shop.
    """
    req = search.req
    if (
        not req.has(r"shops?|stores?|branches|branch|outlets?|locations?")
        or not req.has("where|which|kis|kidhar|list|show|located")
        or not req.has("products?|items?|prices?|listed|sells?|carry|milta|milti|milte|available|kitna")
        or req.has(
            "stock|units?|pieces|inventory|on hand|qty|quantity|remaining|tax|gst|buy|deliver|pick ?up|ready|nearby|discount|offers?|sale|today|left|closed|inactive|total|costliest"
        )
        or search.count != 1
        or search.limit
        or any(s.kind in {"stock", "local_price"} for s in search.db.shapes.values())
        or any(o.for_role("stock") for o in search.offers)
    ):
        return None
    edges = [
        e
        for e in search.db.edges
        if e.declared
        and e.validated
        and search.db.shapes[e.parent].kind == "site"
        and search.db.shapes[e.child].kind == "offer"
    ]
    if not edges or not (search.hits.keys() & {"subject", "code", "place", "city", "category"}):
        return None
    edge = one(edges)
    require(not list(relevance.leftover(search, {"saath", "located", "carry"})))
    choices = search.select(eligible=False)
    require(choices and all(any(r.oid == edge.child for r in o.rows) for o in choices))
    if req.has("available") and not req.has("prices?|listed|catalogue|catalog"):
        return None
    if req.has("cheapest|lowest|highest|most expensive"):
        require(all(o.active() and one(search.at_sites(o)).active() for o in choices))
        choices = search.ranked(choices)
    results = []
    for item in choices:
        place = one(search.at_sites(item))
        title = item.describe()
        value = f"{title} is listed at {site_label(place)}"
        if req.has("prices?|cost|kitna|rate|cheapest|most expensive"):
            value += f" for {money(item.price(), item.currency(search.db))}"
        if not place.active():
            value += ". This location is inactive"
        if not item.active():
            value += ". This product is inactive"
        results.append(value)
    require(len(set(results)) == len(choices))
    return reply(". ".join(sorted(results)))


def shop_offers(search: Search):
    """Resolve a site-only product request even when no child labels exist at that site."""
    req = search.req
    if loc := _catalogue_location(search):
        return loc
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


def _overall(search, offers, ranking):
    """Only use an explicit variant balance for a catalogue-wide question.

    Sparse outlet records describe particular counters. They may not cover
    the whole business, so adding them up is not a replacement for this field.
    """
    req = search.req
    if req.has(
        r"which (?:store|branch|shop|outlet)|where|kahan|near|across|per (?:store|outlet)|location|by store|closed|inactive|pickup"
    ):
        return None
    if not all(
        o.rows[0].field("stock")
        in {"stock_level", "total_stock", "total_inventory", "global_stock", "overall_stock"}
        and not search.at_sites(o)
        for o in offers
    ):
        return None
    counts = {}
    for o in offers:
        count = balance(o.rows[0])
        local = [(balance(r), one(search.db.related(r, "site"))) for r in linked(search.db, o, "stock")]
        require(len(local) == len({s for _, s in local}))
        require(sum(n.free for n, _ in local) <= count.free)
        counts[o] = (count, local)
    choices = offers
    if ranking or (
        req.has("which|list|show")
        and req.has("in stock|stocked|available")
        and not req.has("out of stock")
    ):
        choices = [o for o in choices if counts[o][0].free > 0]
        if not choices:
            return reply("None of the matching variants has stock listed")
        choices = search.ranked(choices)
    facts = []
    for o in choices:
        count, local = counts[o]
        title = o.describe()
        line = (
            f"{title} has {qty(count.free)} in stock overall"
            if count.free
            else f"{title} is out of stock overall (0 units)"
        )
        if req.has("price|cost|how much|kitna") or search.limit or ranking:
            line += f" at {money(o.price(), o.currency(search.db))} each"
        if local and count.free:
            active = [f"{qty(n.free)} at {site_label(s)}" for n, s in local if n.free and s.active()]
            if active:
                line += ". Confirmed locally, " + ", ".join(sorted(active))
        facts.append(line)
    require(facts and len(facts) == len(set(facts)))
    return reply(". ".join(sorted(facts)))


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
    if has_table and not specific and (overall := _overall(search, offers, ranking)):
        return overall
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
