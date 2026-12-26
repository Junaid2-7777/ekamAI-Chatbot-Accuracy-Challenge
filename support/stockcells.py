"""Options held directly on inventory rows instead of a separate variant catalog."""

from collections import defaultdict

from support import relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.market import Search, site_label
from support.matching import Hit, Index

_SIZE = (
    "size_uk",
    "uk_size",
    "size_us",
    "us_size",
    "size_eu",
    "eu_size",
    "size_name",
    "size",
    "size_label",
    "size_value",
)
_COLOUR = ("colour_name", "color_name", "color", "colour", "shade", "finish")


def supports(data):
    return any(
        s.kind == "stock" and (s.fields.keys() & set(_SIZE + _COLOUR)) and s.candidates("stock")
        for s in data.shapes.values()
    )


def _size(r):
    k = next((n for n in _SIZE if r.has(n)), None)
    if k:
        v = text(r.fields[k])
        system = next((u.upper() + " " for u in ("us", "uk", "eu") if u in k.split("_")), "")
        return f"{system}size {v}"
    return ""


def _label(r):
    colour = text(r.pick(*_COLOUR)) if r.has(*_COLOUR) else ""
    return " ".join(x for x in [colour, _size(r)] if x)


def _match(search, cells):
    index = Index()
    for i, r in enumerate(cells):
        if r.has(*_COLOUR):
            index.add(i, "shade", r.pick(*_COLOUR))
        if r.has(*_SIZE):
            index.add(i, "dimension", _size(r))
            index.add(i, "dimension", f"size {text(r.pick(*_SIZE))}")
    f = search.frame
    current = any(
        h.positions for k, h in search.hits.items() if k in {"subject", "code", "category", "brand"}
    )
    prior = Frame()
    if not current or search.req.has("same size|same color"):
        prior = prior.edit(
            match_dimension=f.get("inventory_size"), match_shade=f.get("inventory_colour")
        )
    matches, remember = index.search(search.req, prior)
    if search.req.has("all colors?|which colors?|what colors?"):
        matches.pop("shade", None)
        remember = remember.edit(match_shade=None)
    if search.req.has("all sizes?|which sizes?|what sizes?"):
        matches.pop("dimension", None)
        remember = remember.edit(match_dimension=None)
    search.frame = f.switch("catalog", "stock").edit(
        inventory_size=remember.get("match_dimension"), inventory_colour=remember.get("match_shade")
    )
    for k, h in matches.items():
        search.hits[k] = Hit(k, h.utterance, frozenset(range(len(search.offers))), h.positions)
    return [r for i, r in enumerate(cells) if all(i in h.values for h in matches.values())]


def inspect(search: Search):
    data, req = search.db, search.req
    if not supports(data) or not search.subjects:
        return None
    asking = req.has(
        "color|colors|shade|sizes?|inventory|stock|quantity|qty|how many|left|in stores?|at stores?|in shops?|in outlets?|(?:stores?|outlets?|shops?) (?:pe|par|mein)|pairs?|variant|sell offline"
    )
    if not asking and not (
        search.frame.operation == "stock" and not req.has("under|less than|budget|cheaper|price range")
    ):
        return None
    if req.has("price|cost|charge|cheapest|discount") and not req.has("available|in stock"):
        return None
    options = search.select(eligible=False)
    if not options:
        return None
    sites = search.places()
    require(sites)
    if search.limit:
        options = search.ranked(search.select())
        require(options)
    by_row = {}
    for o in options:
        for parent in o.rows:
            for r in data.related(parent, "stock", parents=False):
                if r.has(*_SIZE, *_COLOUR):
                    require(by_row.setdefault(r, o) is o)
    if req.has(
        "in stores?|offline|in shops?|in outlets?|at stores?|(?:stores?|outlets?|shops?) (?:pe|par|mein)"
    ) and all(o.pick("is_ecommerce_only", "online_only", "is_online_only") is True for o in options):
        relevance.check(search, {"shoe", "offline", "physical"})
        return reply("No. The matching products are marked online only")
    require(by_row and all(o.active() for o in options))
    selected = _match(search, list(by_row))
    relevance.check(
        search,
        {
            "uk",
            "us",
            "eu",
            "size",
            "color",
            "shade",
            "pair",
            "shoe",
            "variant",
            "finish",
            "colour",
            "physical",
        },
    )
    require(selected)
    groups = defaultdict(dict)
    for r in selected:
        place = one(data.related(r, "site"))
        if place not in sites:
            continue
        n = number(r.get("stock"))
        require(n >= 0 and int(n) == n)
        o = by_row[r]
        key = (place, _label(r))
        require(key not in groups[o])
        groups[o][key] = n
    require(set(options) == groups.keys())
    lines = []
    for o, cells in groups.items():
        title = o.describe()
        if req.has("color|colors|sizes|shade") and not req.has("available|in stock|quantity|left|stock"):
            labels = sorted(set(label for _, label in cells))
            lines.append(f"Listed options for {title} include " + ", ".join(labels))
            continue
        total = sum(cells.values())
        details = []
        for (site, label), v in cells.items():
            name = site_label(site, False)
            inactive = "" if site.active() else " (inactive location)"
            details.append(f"{name}{inactive}, {label} — {qty(v)}")
        item = "unit" if total == 1 else "units"
        status = "out of stock (0 units)" if not total else f"{qty(total)} {item} in stock"
        line = f"{title} — {status}. " + ". ".join(sorted(details))
        if req.has("price|cost|how much"):
            line += f". The listed price is {money(o.price(), o.currency(data))}"
        lines.append(line)
    return reply(". ".join(sorted(lines)))
