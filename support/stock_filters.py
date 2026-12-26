"""Comparisons in physical units. A price ceiling is a different constraint."""

import re

from support import ranges, relevance
from support.evidence import money, number, one, qty, reply, require
from support.inventory import balance
from support.language import tokens
from support.market import Search, site_label
from support.pricebook import linked

_LOW = r"lowest|least|fewest|smallest"
_HIGH = r"highest|most|largest"
_LEVEL = r"stock(?: level)?|quantity|inventory|units?|pieces?"
_POINT = r"restock threshold|reorder (?:point|level|threshold)|stock threshold|inventory threshold"
_THRESHOLDS = {
    "restock_threshold",
    "reorder_level",
    "reorder_point",
    "stock_threshold",
    "reorder_threshold",
    "inventory_threshold",
}
_WORDS = set(
    "threshold level restock reorder point exceed above below far fall short difference against fewer fewest least most less largest smallest listed certain which kitna given zyada by left exceeding exceeds".split()
)


def _extreme(req):
    for words, op in ((_LOW, "minimum"), (_HIGH, "maximum")):
        if req.has(rf"(?:{words}) (?:available )?(?:{_LEVEL})|(?:{_LEVEL}) (?:is )?(?:{words})"):
            return op
    return ""


def _threshold(req):
    return req.has(_POINT) or (
        req.has("threshold") and req.has("stock|inventory|how far|restock|how much above")
    )


_CURRENCIES = {
    "rs": "INR",
    "inr": "INR",
    "rupee": "INR",
    "usd": "USD",
    "eur": "EUR",
    "gbp": "GBP",
    "dollar": "USD",
    "dollars": "USD",
    "euro": "EUR",
    "pound": "GBP",
}


def _dimensions(req):
    q = req.q
    if re.search(r"[₹$€£]", req.raw):
        raw = req.raw.translate(str.maketrans({"₹": " rs ", "$": " usd ", "€": " eur ", "£": " gbp "}))
        q = " ".join(tokens(raw, language=True))
    amounts = ranges.bounds(q)
    for s in reversed(amounts):
        q = q[: s.start] + " price " + q[s.end :]
    return ranges.bounds(q, r"units?|pieces?", bare=True, equal=True), amounts


def _amounts(req):
    if not req.has(
        r"stock|inventory|units? (?:left|available)|units? in stock|available quantity|quantity available"
    ):
        return ()
    # A bare "in stock under 500" means a price filter. An explicit "at
    # least 500 units in stock" or "stock above 500" supplies a count.
    candidate = req.has(
        r"(?<!in )(?:stock|inventory|available quantity|quantity available)(?: available| level)? (?:at least|at most|over|above|below|under|more than|less than|greater than|exactly|of at least|of more than)"
        r"|\d+ (?:units?|pieces?) (?:in stock|left|available)|\d+ (?:se zyada|se kam|or more|or fewer) (?:units?|stock|in stock)"
    )
    if not candidate:
        return ()
    return _dimensions(req)[0]


def requested(req):
    if req.has(r"delivery|shipping|sales?|bulk|minimum order|restock(?:ed)? (?:on|when)|when|kab"):
        return False
    return bool(
        _threshold(req)
        or _extreme(req)
        or _amounts(req)
        or (
            req.prior.topic == "catalog"
            and req.prior.get("stock_bounds")
            and req.has(
                "of (?:those|them|these)|one of|those|inme|unme|among|which is|cheapest one|cheapest of"
            )
        )
    )


def _cells(search, options):
    """Yield existing entries only. A missing stock row is not a zero."""
    data = search.db
    by_site = bool(search.hits.keys() & {"city", "place"})
    active = set(r for r in search.places() if r.active())
    require(not by_site or active)
    separate = any(s.kind == "stock" for s in data.shapes.values())
    for offer in options:
        if separate and (by_site or not offer.for_role("stock")):
            seen = set()
            for row in linked(data, offer, "stock"):
                site = one(data.related(row, "site"))
                if site not in active:
                    continue
                require(site not in seen)
                seen.add(site)
                yield offer, site, row, balance(row)
        else:
            row = offer.for_role("stock")
            require(row)
            direct = search.at_sites(offer)
            site = one(direct) if direct else None
            require(not by_site or site)
            if not site or site in active:
                yield offer, site, row, balance(row, fractional=True)


def _difference(cells):
    offer, site, row, count = one(cells)
    point = number(row.fields[one(row.fields.keys() & _THRESHOLDS)])
    require(point >= 0 and not count.held)
    gap = count.free - point
    detail = f"{qty(abs(gap))} {'above' if gap > 0 else 'below'}" if gap else "at"
    place = f" at {site_label(site)}" if site else ""
    return reply(
        f"{offer.describe()}{place} has {qty(count.free)} in stock, {detail} the restock threshold of {qty(point)}"
    )


def quantities(search: Search):
    req = search.req
    ranking = _extreme(req)
    threshold = _threshold(req)
    bounds = _amounts(req)
    prices = _dimensions(req)[1] if bounds else ()
    currency = one({_CURRENCIES[s.unit] for s in prices}) if prices else None
    rerank = False
    if not any((bounds, ranking, threshold)):
        bounds = ranges.unpack(search.frame.get("stock_bounds", ""))
        require(bounds and req.operation in {"minimum", "maximum"})
        prices = ranges.unpack(search.frame.get("stock_prices", ""))
        currency = search.frame.get("stock_currency")
        rerank = True
    require(sum(map(bool, (bounds, ranking, threshold))) == 1)
    require(
        not req.has(
            r"sale|tax|discount|delivery|shipping|fee|capacity|order|combined|total|across|excluding|inactive|except|or (?!less|more|fewer|below|above|equal)"
        )
    )
    if not prices:
        require(
            not req.has("rupee|inr|rs|dollar|usd|price|cost|eur|gbp")
            and not re.search(r"[₹$€£]", req.raw)
        )
    if prices and not rerank:
        require(len(prices) == 1 and not req.has("or (?:cost|priced|with|under|over)|ya (?:under|over)"))
    require(search.subjects or req.has(r"products?|items?|stock|inventory"))
    require(not any(h for h in search.hits if h in {"feature", "flag"}))
    relevance.check(search, _WORDS | (set(_CURRENCIES) if prices else set()))
    search.limit = None
    search.count = 1
    search.frame = search.frame.switch("catalog", "stock").edit(
        comparison=None,
        budget=None,
        quantity=None,
        ranked=None,
        stock_filter=None,
        stock_bounds=ranges.pack(bounds) if bounds else None,
        stock_prices=ranges.pack(prices) if prices else None,
        stock_currency=currency,
    )
    options = search.select(ordered=False)
    require(options)
    cells = list(_cells(search, options))
    require(cells)
    if threshold:
        require(len(options) == 1)
        return _difference(cells)
    if ranking:
        extreme = (min if ranking == "minimum" else max)(b.free for _, _, _, b in cells)
        selected = [c for c in cells if c[-1].free == extreme]
        prefix = "Lowest listed quantity" if ranking == "minimum" else "Highest listed quantity"
    else:
        require(all(s.limit.amount >= 0 for s in bounds))
        selected = [c for c in cells if ranges.within(c[-1].free, bounds)]
        if prices:
            require(all(o.currency(search.db) == currency for o, _, _, _ in selected))
            selected = [c for c in selected if ranges.within(c[0].price(), prices)]
        if not selected:
            return reply("No listed inventory quantity meets that condition")
        prefix = (
            f"{len(selected)} matching stock entries"
            if req.has("how many")
            else "Matching stock entries"
        )
    if rerank:
        search.frame = search.frame.switch("catalog", req.operation)
        ranked = search.ranked(list(dict.fromkeys(c[0] for c in selected)))
        selected = [c for c in selected if c[0] in ranked]
        prefix = "Lowest price" if req.operation == "minimum" else "Highest price"
    lines = []
    for offer, site, _, count in selected:
        name = offer.describe()
        if site:
            name += " at " + site_label(site)
        rate = f", {money(offer.price(), offer.currency(search.db))} each" if rerank or prices else ""
        lines.append(f"{name} has {qty(count.free)} in stock{count.detail()}{rate}")
    require(len(set(lines)) == len(lines))
    return reply(prefix + ". " + ". ".join(sorted(lines)))
