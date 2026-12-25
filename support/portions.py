"""Prices of optional sizes or servings, with independent item and option availability.

The option amount is explicitly incremental. A child row with a standalone
selling price belongs to the regular product or inventory path.
"""

import re
from dataclasses import dataclass, replace

from support import relevance, terms
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import Request, as_number, noun, tokens
from support.market import Offer, Search
from support.matching import Index
from support.ranges import bounds, pack, unpack, within
from support.reader import Data, Row

_DELTAS = (
    "extra_charge",
    "extra_charge_inr",
    "price_increment",
    "additional_cost",
    "extra_price",
    "additional_charge",
    "price_delta",
    "surcharge_amount",
)
_WEIGHTS = (
    "portion_size_g",
    "weight_g",
    "serving_size_g",
    "portion_grams",
    "weight_grams",
    "net_weight_g",
    "portion_weight_g",
)
_LABELS = (
    "variant_label",
    "variation_label",
    "option_label",
    "size_label",
    "variation_name",
    "variant_name",
    "portion_name",
    "pack_label",
)
_DEFAULT = ("is_default", "default_option", "is_standard", "is_default_variant")
_VEG = ("is_vegetarian", "is_veg", "vegetarian", "veg")
_HEAT = ("spice_level", "heat_level", "spiciness", "spice_rating", "spiciness_level")
_FOOD = set(
    map(
        noun,
        """
 veg veggie vegetarian non spicy spice spiciness heat scale level piece pcs portion food dish serving
 pack bulk weight weigh weighs heavy gram g gm kg menu default contains variation regular extra charge
 addition additional surcharge much base hot spiciest mildest mild least nonveg nonvegetarian
 lu le loon lunga leti lena luu banega padega rahega lagega lagta padta toh agar hoga kitna
 sakti kar karna order orderable nahi not unavailable inactive now listed only costlier costly
 total amount before after tax gst including plus without excluding along karu add plus milta thoda
""".split(),
    )
)


@dataclass(frozen=True, slots=True)
class Option:
    product: Row
    variant: Row | None

    @property
    def name(self):
        return text(self.product.get("name"))

    @property
    def label(self):
        return text(self.variant.pick(*_LABELS)) if self.variant else ""

    def available(self):
        return self.product.active() and (not self.variant or self.variant.active())

    def price(self, data):
        product = Offer((self.product,))
        base = product.price()
        unit = product.currency(data)
        delta = number(0)
        if self.variant:
            require(not self.variant.field("price"))
            delta = number(self.variant.pick(*_DELTAS))
            require(delta >= 0)
            if self.variant.has("extra_charge_inr"):
                require(unit in {"INR", None})
                unit = "INR"
            local = self.variant.currency()
            require(not local or local == unit)
        return unit, base, delta

    def grams(self):
        if self.variant and self.variant.has(*_WEIGHTS):
            v = number(self.variant.pick(*_WEIGHTS))
            require(v > 0)
            return v
        return None

    def describe(self, data, req, *, verbose=False):
        unit, base, delta = self.price(data)
        title = (self.name + " " + self.label).strip()
        if not self.available():
            return f"{title} is currently unavailable"
        available = "is available and " if req.has("available|availability|orderable|order kar") else ""
        line = f"{title} {available}costs {money(base + delta, unit)}"
        if self.variant and verbose:
            line += f" (base {money(base, unit)} plus {money(delta, unit)} extra)"
            if (weight := self.grams()) is not None:
                line += f", {qty(weight)} g"
            else:
                require(not req.has("weight|gram|size in|weighs?|heavy"))
        if req.has("vegetarian|veg|veggie|nonveg|nonvegetarian"):
            v = self.product.pick(*_VEG)
            require(isinstance(v, bool))
            line += ", " + ("vegetarian" if v else "non-vegetarian")
        if req.has("spicy|spice|heat|spiciness|mildest|spiciest"):
            line += f", spice level {text(self.product.pick(*_HEAT), 25)}"
        return line


def _choices(data):
    edges = [
        e
        for e in data.edges
        if data.shapes[e.child].kind == data.shapes[e.parent].kind == "offer"
        and set(_LABELS) & data.shapes[e.child].fields.keys()
        and set(_DELTAS) & data.shapes[e.child].fields.keys()
        and (set(_DEFAULT + _WEIGHTS) & data.shapes[e.child].fields.keys())
        and data.shapes[e.parent].candidates("price", "original")
    ]
    if not edges:
        return []
    edge = one(edges)
    result = []
    for product in data.tables.get(edge.parent, []):
        variants = [v for v in data.related(product, "offer", parents=False) if v.oid == edge.child]
        for v in variants or [None]:
            result.append(Option(product, v))
    return result


def _index(options):
    index = Index()
    for i, o in enumerate(options):
        index.add(i, "subject", o.name)
        index.add(i, "category", o.product.get("category"))
        index.add(i, "code", o.product.get("code"))
        if o.variant:
            index.add(i, "variant", o.label, exact=True)
            short = re.sub(
                r"\b\d+(?:\.\d+)?\s*(?:g|gm|grams?|kgs?|ml)\b", "", o.label, flags=re.I
            ).strip()
            if short and short != o.label:
                index.add(i, "variant", short, exact=True)
            if match := re.fullmatch(r"(\w+) (?:pcs|pieces?)", " ".join(tokens(o.label))):
                v = as_number(match[1])
                if v:
                    index.add(i, "variant", f"{v} pieces", exact=True)
            if o.variant.has(*_WEIGHTS) and o.variant.pick(*_WEIGHTS) is not None:
                index.add(i, "variant", f"{qty(o.grams()).replace(',', '')} g", exact=True)
    return index


def _selected(options, hits):
    return [o for i, o in enumerate(options) if all(i in h.values for h in hits.values())]


def _defaults(items, *, specific=False):
    by_product = {}
    for o in items:
        by_product.setdefault(o.product, []).append(o)
    out = []
    for group in by_product.values():
        if specific:
            out.extend(group)
        elif not group[0].variant:
            out.append(one(group))
        elif group[0].variant.has(*_DEFAULT):
            require(all(isinstance(o.variant.pick(*_DEFAULT), bool) for o in group))
            out.append(one(o for o in group if o.variant.pick(*_DEFAULT)))
        else:
            out.append(one(group))
    return out


def _check(data, req, hits, frame):
    require(
        not req.has(
            "without|with no|excluding|after|discount|shipping|delivery|pickup|return|except|vegan|gluten|allerg\\w*|policy|refund|recommend|today|tomorrow|yesterday|was|were|previous|sold|sold out|remaining stock|inventory|stock"
        )
    )
    require(not re.search(r"(?<!\w)-\d", req.raw))
    view = Search(data, req, [], [], hits, frame, None, 1)
    require(not list(relevance.leftover(view, _FOOD)))


def _positioned(req, hits, spans=()):
    bound = {j for h in hits.values() for j in h.positions}
    pending = []
    start = 0
    for i, w in enumerate(req.parts):
        n = as_number(w)
        if n is not None and i not in bound and not any(s.start <= start < s.end for s in spans):
            if w != "one" or not req.has("which one|that one|this one|same one"):
                pending.append((i, n))
        start += len(w) + 1
    return pending


def _cart(data, req, index, options):
    if not req.has("total|cost|price|how much|together|kitna|combined|sum|amount|pay") or req.has(
        "which|cheapest|costlier|or|ya|price difference|compare|how many|how spicy|non veg|vegetarian|spice|available|unavailable|extra charge|how heavy|weight|under|below|over|above|cheaper|not|nahi|budget|instead|how long|discount|before and after"
    ):
        return None
    parts = re.split(r"\b(?:and|aur|plus|along with)\b(?! (?:tax|gst))", req.q)
    cart = []
    for part in parts:
        q = part.strip()
        chunk = replace(req, parts=tuple(q.split()), q=q, prior=Frame())
        hits, frame = index.search(chunk, Frame())
        if not hits.keys() & {"subject", "code"}:
            return None
        pending = _positioned(chunk, hits)
        if not pending and len(parts) == 1:
            return None
        _check(data, chunk, hits, frame)
        selected = _defaults(_selected(options, hits), specific="variant" in hits)
        item = one(selected)
        require(item.available())
        n = number(1)
        if pending:
            pos, n = one(pending)
            require(0 < n <= 10000 and n == int(n))
            require(
                pos < min(i for h in hits.values() for i in h.positions)
                or (pos and chunk.parts[pos - 1] in {"x", "qty", "quantity"})
            )
        cart.append((item, n))
    require(1 <= len(cart) <= 8)
    units = set()
    labels = []
    total = number(0)
    for item, n in cart:
        unit, base, delta = item.price(data)
        units.add(unit)
        price = base + delta
        total += n * price
        name = (item.name + " " + item.label).strip()
        labels.append(f"{name} ({qty(n)} × {money(price, unit)} = {money(n * price, unit)})")
    unit = one(units)
    labels.append(f"Item total is {money(total, unit)}")
    if req.has("gst|tax"):
        if req.has("including|plus|include|with"):
            require(not req.has("before|pre"))
            rate = terms.tax_rate(data)
            tax = total * rate / 100
            require(round(tax, 2) == tax)
            labels.append(
                f"Adding {qty(rate)}% tax ({money(tax, unit)}) gives {money(total + tax, unit)}"
            )
        else:
            require(req.has("before|pre"))
            labels[-1] = f"Item total before tax is {money(total, unit)}"
    return reply(". ".join(labels)), Frame("portions", "cart")


def _bind(data, index, options, req):
    prior = req.frame("portions", "list")
    hits, frame = index.search(req, Frame("portions", prior.operation))
    fresh = bool(hits.keys() & {"subject", "code", "category"})
    if (
        not fresh
        and prior.slots
        and (req.short or "variant" in hits or req.has("default|variant|portion|the option|other size"))
    ):
        if req.has("default|options|sizes|variants|portions|variations"):
            prior = prior.edit(match_variant=None)
        hits, frame = index.search(req, prior)
    if (
        not hits
        and not frame.slots
        and not req.has("menu|dishes|items|options|vegetarian|spiciest|food")
    ):
        return None
    _check(data, req, hits, frame)
    spans = bounds(req.q, bare=True)
    require(not _positioned(req, hits, spans))
    if spans:
        require(
            not req.has("weight|kg|g|gram|serving|portion|pieces?|spice level|scale|heat|qty|how heavy")
        )
        frame = frame.edit(price_terms=pack(spans))
    elif req.has("any price|no budget"):
        frame = frame.edit(price_terms=None)
    elif frame.get("price_terms"):
        spans = unpack(frame.get("price_terms"))
    items = _selected(options, hits)
    require(items)
    show_options = req.has("options|portions|variations|sizes|variants|all packs|packs available")
    specific = show_options or "variant" in hits
    if req.has("default|standard"):
        require(all(o.variant and o.variant.has(*_DEFAULT) for o in items))
        specific = False
    chosen = _defaults(items, specific=specific)
    single = (
        len(chosen) == 1
        and "subject" in hits
        and not req.has("which|list|cheapest|costlier|cheaper|costly|expensive")
    )
    unavailable = req.has("unavailable|not available|inactive|available nahi")
    if not single:
        chosen = [o for o in chosen if o.available() != unavailable]
        if req.has("veg|veggie|vegetarian|nonveg|nonvegetarian"):
            nonveg = req.has("non veg|non vegetarian|nonveg|nonvegetarian|not veg|not vegetarian")
            frame = frame.edit(diet="meat" if nonveg else "veg")
        if frame.get("diet"):
            require(all(isinstance(o.product.pick(*_VEG), bool) for o in chosen))
            chosen = [o for o in chosen if o.product.pick(*_VEG) == (frame.get("diet") == "veg")]
    if req.has("nahi|not") and not unavailable:
        require(req.has("not veg|not vegetarian"))
    if req.has("costlier|cheaper|more expensive") and not req.has("cheaper than (?:rs |inr )?\\d+"):
        require(
            "subject" in hits and not frame.get("diet") and not hits.keys() & {"category", "variant"}
        )
        anchor = one(chosen)
        unit, b, d = anchor.price(data)
        lower = req.has("costlier|more expensive")
        chosen = []
        for item in _defaults(options):
            if item.available() and item.product is not anchor.product:
                u, x, y = item.price(data)
                require(u == unit)
                if (lower and x + y > b + d) or (not lower and x + y < b + d):
                    chosen.append(item)
        frame = Frame("portions", "list")
    if spans:
        require(one({o.price(data)[0] for o in chosen}) in {None, "INR"})
        require(all(v.unit in {"", "rs", "rupee", "inr"} for v in spans))
        chosen = [o for o in chosen if within(sum(o.price(data)[1:]), spans)]
    if chosen and (
        req.has("cheapest|costliest|most expensive|least expensive|lowest price|highest price")
        or frame.get("cost_order")
    ):
        require(all(o.available() for o in chosen))
        one({o.price(data)[0] for o in chosen})
        high = req.has("costliest|most expensive|highest price") or (
            frame.get("cost_order") == "high" and not req.has("cheapest|least expensive|lowest price")
        )
        extreme = (max if high else min)(sum(o.price(data)[1:]) for o in chosen)
        chosen = [o for o in chosen if sum(o.price(data)[1:]) == extreme]
        frame = frame.edit(cost_order="high" if high else "low")
    if chosen and (req.has("highest spice|lowest spice|spiciest|mildest") or frame.get("heat_order")):
        high = req.has("highest spice|spiciest") or (
            frame.get("heat_order") == "high" and not req.has("lowest spice|mildest")
        )
        frame = frame.edit(heat_order="high" if high else "low")
        extreme = (max if high else min)(number(o.product.pick(*_HEAT)) for o in chosen)
        chosen = [o for o in chosen if number(o.product.pick(*_HEAT)) == extreme]
    if not chosen:
        return reply("No items meet these conditions"), frame
    if (
        req.has("weight|heavy|weigh\\w*|extra charge|portion|default|pieces?|variant")
        and not show_options
    ):
        require(all(o.variant for o in chosen))
    lines = [
        o.describe(data, req, verbose=specific or single or req.has("default"))
        for o in sorted(chosen, key=lambda o: (o.name, o.label))
    ]
    if (
        req.has("how many|kitna")
        and req.has("items|dishes|options|variants|portions")
        and not req.has("cost|price")
    ):
        lines.insert(0, f"{len(chosen)} matching options")
    return reply(". ".join(lines)), frame


def quote(data: Data, req: Request):
    options = _choices(data)
    if not options:
        return None
    index = _index(options)
    if basket := _cart(data, req, index, options):
        return basket
    return _bind(data, index, options, req)
