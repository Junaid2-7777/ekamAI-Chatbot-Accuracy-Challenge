"""Labelled retail variants. Bind pack, capacity, suffix and price as independent dimensions."""

import re
from dataclasses import dataclass, replace

from support import relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun, parse, tokens
from support.market import Search, add_sites
from support.matching import Index
from support.ranges import bounds, pack, unpack, within
from support.reader import Data, Row
from support.thresholds import currency_check

_PACK = (
    "pack_grams",
    "pack_size_grams",
    "pack_weight_grams",
    "weight_per_pack_g",
    "pack_size_g",
    "net_weight_grams",
    "pack_weight_g",
    "unit_weight_grams",
)
_FACETS = {
    "variety": ("bean_type", "bean_variety", "leaf_type", "cocoa_variety", "variety_name"),
    "roast": ("roast_level", "roast_type", "roast", "roast_profile"),
    "grind": ("grind_type", "grind_size", "grind", "grind_style"),
    "processing": ("preparation_style", "processing_type", "preparation_type"),
}
_TASTE = ("flavour", "flavor", "flavour_note", "flavor_note", "flavour_name", "flavor_name")
_ENERGY = ("energy_rating", "energy_label", "energy_class", "energy_efficiency_rating")
_LIMITED = ("is_limited_edition", "limited_edition")
_CARE = ("care_washing", "washing_instructions", "wash_care", "washing_care", "care_instructions")
_SECONDARY = ("colour_secondary", "color_secondary", "secondary_color", "secondary_colour")
_GLOBAL = (
    "stock_qty_all_stores",
    "total_stock_qty",
    "total_stock",
    "stock_all_stores",
    "stock_across_stores",
)
_VARIANTS = frozenset(_PACK + _ENERGY + _CARE + _GLOBAL)
_LOCAL = {"city", "place"}
_IDENT = {"subject", "category", "code"}
_DIM = r"kg|kgs|kilo|kilos|kilograms?|g|gms?|grams?|l|lit(?:re|er)s?|ml|inch|inches|cm"
_EXTRA = set(
    map(
        noun,
        """
    pack packet kg gram gm g kilogram kilo l litre liter ml inch cm actual capacity energy rating efficiency star rated
    label grade size flavor flavour color fabric material wash care washing instruction something edition limited
    extended warranty guarantee extension eligible eligibility coverage add rate including excluded excluding before
    after tax gst vat total final combined subtotal plus along per together unit choose pay s otherwise product item
    cart basket buy bill would if get give price list purchase purchasing does each cost how much currently left
    remaining availability sold soldout sku stock right now option looking marked need machine load which
    kitna lagega hoga padega lunga lu order chahiye kya wala meri ya hai chalega
""".split(),
    )
)
_NAMES = {
    "refrigerator": ("fridge", "refrigerators", "fridges"),
    "television": ("tv", "tvs"),
    "washer": ("washing machine",),
    "washing machine": ("washer",),
    "air conditioner": ("ac", "aircon"),
    "mobile phone": ("phone", "smartphone"),
    "cellphone": ("phone", "smartphone"),
}


def standalone(data, s):
    """A direct site parent makes the SKU itself an outlet listing."""
    return not any(e.child == s.oid and data.shapes[e.parent].kind == "site" for e in data.edges)


def supports(data):
    return any(
        s.kind == "offer"
        and s.fields.keys() & _VARIANTS
        and s.candidates("price")
        # Pack weight alone cannot turn an outlet's menu into a freestanding catalog.
        # Keep its local prices, feature flags and discounts on the site-aware path.
        and standalone(data, s)
        for s in data.shapes.values()
    )


def _flavour(row):
    raw = row.pick(*_TASTE)
    if not raw or str(raw).strip().lower() in {
        "n/a",
        "not applicable",
        "not_applicable",
        "none",
        "na",
        "-",
    }:
        return None
    return text(raw, 60)


def _measure(value, unit):
    if unit in {"inch", "inches"}:
        return "inch", value
    if unit == "cm":
        return "cm", value
    if unit in {"l", "liter", "litre", "litres", "liters", "ml"}:
        return "ml", value * (1 if unit == "ml" else 1000)
    return "g", value * (1000 if unit.startswith("k") else 1)


def _size(row):
    if row.has(*_PACK):
        if row.pick(*_PACK) is None:
            return None
        return "g", number(row.pick(*_PACK))
    if val := row.pick("capacity", "capacity_label", "size_label", "pack_size", "size"):
        match = re.fullmatch(rf"(\d+(?:\.\d+)?)\s*({_DIM})", str(val).strip().casefold())
        if match:
            return _measure(number(match[1]), match[2])
    return None


def describe(row):
    title = text(row.pick("full_name") or row.get("name") or row.get("category") or row.get("code"))
    for role, columns in _FACETS.items():
        if value := row.pick(*columns):
            phrase = text(value)
            if role == "roast" and "roast" not in phrase.casefold():
                phrase += " roast"
            if phrase.casefold() not in title.casefold():
                title += ", " + phrase
    if row.has(*_PACK) and _size(row):
        _, n = _size(row)
        require(n > 0 and n == int(n))
        title += f" ({qty(n)} g)"
    if row.has(*_ENERGY):
        capacity = row.pick("capacity", "capacity_label", "size_label")
        if capacity:
            title += " " + text(capacity)
        if code := row.get("code"):
            title += " " + text(code)
        if (energy := row.pick(*_ENERGY)) is not None:
            title += f" (energy rating {text(energy)})"
    return title


def _rating(raw):
    # Keep punctuation before tokenization so A, A+ and A++ never collapse.
    return "grade" + raw[0].lower() + str(len(raw) - 1)


def normalize(req):
    raw = re.sub(r"(?i)\b([a-g]\++)(?![+\w])", lambda m: _rating(m[1]), req.raw)
    raw = re.sub(
        r"(?i)\b((?:energy |efficiency )?(?:rating|rated|class|grade)) ([a-g])\b",
        lambda m: m[1] + " " + _rating(m[2]),
        raw,
    )
    raw = re.sub(r"(?i)\b([a-g]) (?=energy (?:rating|label|class))", lambda m: _rating(m[1]) + " ", raw)
    raw = re.sub(rf"(?i)(\d)({_DIM})\b", r"\1 \2", raw)
    # Inserting A+ and A++ labels must not undo a price constraint.
    # Use exactly the same grammar as the initial request.
    parts = parse(raw, req.prior).parts
    return replace(req, parts=parts, q=" ".join(parts))


def _register(index, i, row):
    name = row.get("name")
    flavour = _flavour(row)
    if flavour:
        index.add(i, "taste", flavour, exact=True)
        if name:
            # Separate a variant adjective from the family even inside a title.
            name = re.sub(r"\b" + re.escape(flavour) + r"\b", " ", str(name), flags=re.I)
    if name:
        index.add(i, "subject", name)
    for k in ("full_name", "item_title", "short_name", "short_label", "product_title", "alias"):
        if title := row.pick(k):
            if flavour:
                title = re.sub(r"\b" + re.escape(flavour) + r"\b", " ", str(title), flags=re.I)
            index.add(i, "subject", title)
    for role, columns in _FACETS.items():
        if value := row.pick(*columns):
            index.add(i, role, value, exact=True)
            if role == "roast" and "roast" not in str(value).casefold():
                index.add(i, role, str(value) + " roast", exact=True)
    kind = row.get("category") or row.pick("pet_category", "food_category")
    index.add(i, "category", kind)
    code = row.get("code")
    index.add(i, "code", code)
    index.add(i, "code", row.pick("sku_id"))
    if row.has(*_ENERGY):
        topic = str(kind).casefold()
        for synonym in _NAMES.get(topic, ()):
            index.add(i, "category", synonym, exact=True)
        if topic in {"washer", "washing machine"}:
            for side in ("front", "top"):
                if side in tokens(code):
                    index.add(i, "load", side + " load", exact=True)
        rating = str(row.pick(*_ENERGY))
        if re.fullmatch("[a-gA-G][+]*", rating):
            index.add(i, "rating", _rating(rating), exact=True)
    for key in ("material", "colour", "brand"):
        index.add(i, key, row.get(key))
    index.add(i, "colour", row.pick(*_SECONDARY))


def _numbers(req, hits, frame):
    """Remove labelled measurements before extracting quantity and currency filters."""
    dimensions = bounds(req.q, _DIM, equal=True)
    if dimensions:
        units = {_measure(1, s.unit)[0] for s in dimensions}
        dimension = one(units)
        converted = " ".join(s.limit.op + str(_measure(s.limit.amount, s.unit)[1]) for s in dimensions)
        frame = frame.edit(dimension=dimension, size=converted)
    body = req.q
    for s in reversed(dimensions):
        body = body[: s.start] + " " * (s.end - s.start) + body[s.end :]
    price = bounds(body, bare=True)
    if price:
        frame = frame.edit(budget=pack(price))
    bound = {i for hit in hits.values() for i in hit.positions}
    counts = []
    pos = 0
    for i, word in enumerate(req.parts):
        if i not in bound and not any(s.start <= pos < s.end for s in (*dimensions, *price)):
            n = as_number(word)
            if n is not None and not (word == "one" and req.has("that one|which one|this one|the one")):
                # Currency markers are not part of the numeric token.
                # Never treat an unmatched budget or comparison as units.
                require(not re.search(r"[₹$€£]|[<>≤≥]", req.raw) or price)
                require(
                    not req.has(
                        "budget|se kam|se zyada|ke neeche|ke andar|maximum|minimum|inr|rupees?|rs"
                    )
                    or price
                )
                require(
                    not req.has("up to|above|below|less than|more than|at least|under|over")
                    or price
                    or dimensions
                )
                counts.append(n)
        pos += len(word) + 1
    if counts:
        n = one(counts)
        require(1 <= n <= 100000 and n == int(n))
        frame = frame.edit(quantity=int(n))
    return frame


@dataclass(slots=True)
class Shelf:
    db: Data
    rows: list[Row]
    sites: list[Row]
    index: Index

    @classmethod
    def build(cls, data):
        products = [r for r in data.rows("offer") if r.fields.keys() & _VARIANTS and r.field("price")]
        index = Index()
        sites = data.rows("site")
        add_sites(index, sites)
        for i, row in enumerate(products):
            _register(index, i, row)
        return cls(data, products, sites, index)

    def resolve(self, req, frame):
        hits, frame = self.index.search(req, frame)
        require(not any(" | " in h.utterance for h in hits.values()))
        scoped = Search(self.db, req, [], self.sites, hits, frame, None, 1)
        require(not list(relevance.leftover(scoped, _EXTRA)))
        require(
            not req.has(
                "except|without|exclude|excluding|other than|not|nahi|neither|discount|free|delivery|shipping|order|purchase history|last|was|bought|return|instead of|yesterday|tomorrow|expiry|expired|or|ya|compare|different|reviews?|newer|remaining stock yesterday"
            )
        )
        require(not re.search(r"(?<!\w)-\s*\d", req.raw))
        frame = _numbers(req, hits, frame)
        if req.has("limited edition") and not (
            hits.keys() & _IDENT
            and req.has("is|hai|was|does|still")
            and not req.has("any|list|which|stock|available")
        ):
            frame = frame.edit(limited=1)
        if req.has("cheapest|lowest price|most affordable|costliest|highest price|most expensive"):
            frame = frame.edit(
                rank="high" if req.has("costliest|most expensive|highest price") else "low"
            )
        selected = self.matched(hits, frame)
        if req.has("that|it|this|the one") and not frame.get("quantity") and not hits.keys() & _IDENT:
            require(len(selected) == 1)
        require(hits.keys() - _LOCAL or frame.get("limited") or frame.get("size"))
        return selected, frame, hits

    def matched(self, hits, frame):
        items = [
            r
            for i, r in enumerate(self.rows)
            if all(i in h.values for k, h in hits.items() if k not in _LOCAL)
        ]
        if frame.get("size"):
            spans = unpack(frame.get("size"))
            items = [
                r
                for r in items
                if (m := _size(r)) and m[0] == frame.get("dimension") and within(m[1], spans)
            ]
        if frame.get("limited"):
            require(all(isinstance(r.pick(*_LIMITED), bool) for r in items))
            items = [r for r in items if r.pick(*_LIMITED)]
        if frame.get("budget"):
            spans = unpack(frame.get("budget"))
            items = [r for r in items if within(r.amount(), spans)]
        return items

    def choose(self, items, req, frame):
        active = [r for r in items if r.active()]
        require(active)
        unit = one({self.db.currency(r) for r in active})
        currency_check(req, unit)
        if frame.get("in_stock"):
            active = [r for r in active if _posted(self.db, r) > 0]
            require(active)
        if frame.get("rank"):
            price = (max if frame.get("rank") == "high" else min)(r.amount() for r in active)
            active = [r for r in active if r.amount() == price]
        return sorted(active, key=lambda r: (r.amount(), describe(r)))


def _warranty(shelf, req, items):
    from support import policy

    kind = one({r.get("category") for r in items})
    require(kind)
    policies = [
        r
        for r in shelf.db.rows("rule")
        if r.pick("product_type", "item_type", "product_category", "category") == kind
        and r.has("standard_months", "warranty_months", "warranty_period_months")
        and policy.current_rule(shelf.db, r)
    ]
    p = one(policies)
    months = number(p.pick("standard_months", "warranty_months", "warranty_period_months"))
    require(months >= 0 and months == int(months))
    flag = p.pick(
        "extended_eligible", "is_extendable", "extended_warranty_available", "extension_available"
    )
    more = ""
    if isinstance(flag, bool):
        more = " Eligible for extended warranty." if flag else " No extended warranty is offered."
    if req.has("extended|extension"):
        require(more)
    clause = policy.clause_text(p)
    products = ", ".join(describe(r) for r in items)
    return reply(f"{products}. The standard warranty is {qty(months)} months.{more} {clause}")


def _posted(data, row):
    if row.field("stock"):
        amount = number(row.get("stock"))
    elif row.has(*_GLOBAL):
        amount = number(row.pick(*_GLOBAL))
    else:
        cells = data.related(row, "stock", parents=False)
        require(cells)
        amounts = [number(c.get("stock")) for c in cells]
        require(all(n >= 0 and int(n) == n for n in amounts))
        amount = sum(amounts)
    require(amount >= 0 and int(amount) == amount)
    return amount


def _detail(req, items):
    lines = []
    for row in items:
        name = describe(row)
        if req.has("limited edition"):
            flag = row.pick(*_LIMITED)
            require(isinstance(flag, bool))
            lines.append(
                f"Yes. {name} is a limited edition" if flag else f"No. {name} is not a limited edition"
            )
        if req.has("care|washing instructions?|how.*wash"):
            lines.append(f"Care for {name} — " + text(row.pick(*_CARE)))
        if req.has("fabric|material"):
            lines.append(f"{name} is made of {text(row.get('material'))}")
        if req.has("color|colou?rs?"):
            color = text(row.get("colour"))
            if secondary := row.pick(*_SECONDARY):
                color += ", with " + text(secondary) + " as the secondary colour"
            lines.append(f"{name} is {color}")
    require(lines)
    return reply(". ".join(lines))


def _availability(shelf, req, hits, items):
    from support.market import site_label

    selected = [
        s for i, s in enumerate(shelf.sites) if all(i in hits[k].values for k in hits.keys() & _LOCAL)
    ]
    specific = bool(hits.keys() & _LOCAL)
    require(not specific or selected)
    result = []
    listing = (
        specific
        and req.has("limited edition")
        and req.has("items?|any|which|what|list")
        and not hits.keys() & _IDENT
    )
    if listing:
        require(all(s.active() and shelf.db.related(s, "stock", parents=False) for s in selected))
    for row in items:
        if (
            not specific
            and not row.field("stock")
            and not row.has(*_GLOBAL)
            and not any(s.kind == "stock" for s in shelf.db.shapes.values())
            and row.pick("is_available", "available", "in_stock", "is_in_stock") is True
        ):
            require(not req.has("how many|number|units|quantity|remaining|qty|left"))
            phrase = (
                f"{describe(row)} is marked available at {money(row.amount(), shelf.db.currency(row))}"
            )
            result.append(phrase)
            continue
        if row.field("stock") and not specific:
            cells = [(None, number(row.get("stock")))]
        else:
            cells = []
            rows = shelf.db.related(row, "stock", parents=False)
            if not rows and not specific and row.has(*_GLOBAL):
                cells = [(None, _posted(shelf.db, row))]
            for site in selected:
                matches = [n for n in rows if shelf.db.related(n, "site") == [site]]
                if not matches and (not specific or listing):
                    continue
                cell = one(matches)
                cells.append((site, number(cell.get("stock"))))
            if not cells and listing:
                continue
            require(cells)
        require(all(n >= 0 and int(n) == n for _, n in cells))
        total = sum(n for _, n in cells)
        inventory = f"has {qty(total)} in stock" if total else "is out of stock (0 units)"
        if (
            len(items) > 1
            and not total
            and req.has("in stock|available")
            and req.has("which|show|list|find|any")
        ):
            continue
        details = [
            f"{site_label(k)} has {qty(n)}" + ("" if k.active() else " (inactive)")
            for k, n in cells
            if k
        ]
        cost = money(row.amount(), shelf.db.currency(row))
        if details and len(selected) > len(details):
            line = f"{describe(row)} costs {cost}. The listed stores report {qty(total)} in stock"
        else:
            line = f"{describe(row)} costs {cost} and {inventory}"
        if details:
            line += ". " + ", ".join(sorted(details))
            if not specific and row.has(*_GLOBAL):
                aggregate = number(row.pick(*_GLOBAL))
                require(aggregate >= 0 and int(aggregate) == aggregate)
                if aggregate != total or len(selected) > len(details):
                    line += f". The catalog reports {qty(aggregate)} across all stores"
                    if aggregate != total:
                        line += ". These counts differ"
        result.append(line)
    if not result and listing:
        return reply(
            "No limited edition items are listed in stock at "
            + ", ".join(sorted(map(site_label, selected)))
        )
    return reply(". ".join(result) if result else "None of the matching items is in stock")


def answer(data, request):
    if not supports(data):
        return None
    from support import baskets

    req = normalize(request)
    shelf = Shelf.build(data)
    new, _ = shelf.index.search(req, Frame())
    prior = req.prior
    if (
        not new.keys() - _LOCAL - {"feature"}
        and prior.topic not in {"retail", "basket"}
        and not req.has("limited edition")
    ):
        return None
    if basket := baskets.quote(shelf, req, new, describe):
        return basket
    old = prior.switch("retail")
    if prior.topic == "basket" and not new.keys() & _IDENT:
        old = Frame("retail", "price", one(baskets.prior_lines(prior)).slots).edit(quantity=None)
    if new.keys() & _IDENT:
        old = Frame("retail", old.operation if req.has("what about|how about|instead") else "")
    if "load" in new and old.get("match_category"):
        old = old.edit(budget=None, rank=None, size=None, dimension=None)
    earlier_flavour = old.get("match_taste")
    if req.has("other flavou?rs?"):
        old = old.edit(match_taste=None)
    if req.has("other flavou?rs?") and earlier_flavour:
        old = old.edit(omit=earlier_flavour)
    if "taste" in new:
        old = old.edit(omit=None)
    items, frame, hits = shelf.resolve(req, old)
    require(items)
    if not any(r.active() for r in items) and len(items) == 1:
        row = one(items)
        if (
            row.pick("is_available", "available", "in_stock", "is_in_stock") is False
            and not hits.keys() & _LOCAL
        ):
            return reply(f"{describe(row)} is marked unavailable"), frame
        return reply(f"{describe(row)} is not currently listed"), frame
    if frame.get("rank") and req.has("available|in stock") and not hits.keys() & _LOCAL:
        frame = frame.edit(in_stock=1)
    if req.has("available|in stock") and frame.get("rank") and hits.keys() & _LOCAL:
        require(False)
    items = shelf.choose(items, req, frame)
    op = req.operation or old.operation or "list"
    if hits.keys() & _FACETS.keys() and req.has("kitna|price|cost|amount"):
        op = "price"
    if req.has("warranty|guarantee|extended|extension"):
        op = "warranty"
    if req.has("flavou?rs?"):
        op = "flavour"
    if req.has("stock|available|availability|left|remaining|inventory") or (
        frame.get("limited") and hits.keys() & _LOCAL
    ):
        op = "stock"
    if not hits.keys() & _LOCAL and (
        (req.has("limited edition") and not frame.get("limited"))
        or req.has("care|how.*wash|washing instructions?")
        or (
            req.has("color|colou?rs?|fabric|material")
            and not req.has("stock|price|cost|available|under|cheapest")
        )
    ):
        return _detail(req, items), frame.switch("retail", "list")
    frame = frame.switch("retail", op)
    if op == "warranty":
        require(not hits.keys() & _LOCAL)
        answer = _warranty(shelf, req, items)
        if len(items) == 1 and req.has("price|cost|what about|and for"):
            answer = reply(answer.answer + f" Price {money(items[0].amount(), data.currency(items[0]))}")
        return answer, frame
    if op == "stock":
        return _availability(shelf, req, hits, items), frame
    require(not hits.keys() & _LOCAL)
    if op == "flavour":
        names = sorted({_flavour(r) for r in items if _flavour(r)})
        require(names)
        if frame.get("omit"):
            names = [x for x in names if x.casefold() != frame.get("omit")]
        if (
            req.has("other")
            and prior.topic == "retail"
            and (not names or (len(names) == 1 and not frame.get("omit")))
        ):
            return reply("No other flavours are listed for that selection"), frame
        require(names and (len(names) == 1 or req.has("flavou?rs")))
        return reply(
            "Listed flavours for "
            + ", ".join(sorted({text(x.get("name")) for x in items}))
            + " — "
            + ", ".join(names)
        ), frame
    require(op in {"price", "total", "minimum", "maximum", "list", "", "capacity", "weight", "size"})
    count = number(frame.get("quantity", "1"))
    require(count == 1 or len(items) == 1)
    result = []
    for row in items:
        unit = data.currency(row)
        line = f"{describe(row)} costs {money(row.amount(), unit)}"
        if count > 1:
            line += f" each, {money(row.amount() * count, unit)} for {qty(count)}"
        result.append(line)
    require(len(result) == len(set(result)))
    return reply(". ".join(result)), frame
