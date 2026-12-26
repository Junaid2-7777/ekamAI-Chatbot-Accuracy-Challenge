"""Resolve a branch price at the intersection of stock, product and rate history.

An override is optional. It cannot suppress an unrelated product or establish
that an item is stocked in a branch. Every returned price keeps its scope.
"""

import re
from dataclasses import dataclass
from decimal import Decimal

from support import period, terms
from support.evidence import money, number, one, qty, require, text
from support.inventory import balance
from support.market import Offer, site_label
from support.reader import Data, Row

_LOCATION_PRICES = (
    "discount_price",
    "discounted_price",
    "store_price",
    "branch_price",
    "site_price",
    "outlet_price",
    "effective_price",
    "local_price",
    "shelf_price",
    "current_price",
    "sale_price",
    "selling_price",
    "markdown_price",
    "offer_price",
    "unit_price",
    "price",
)
_PRICE_FIELDS = {
    k + s
    for k in _LOCATION_PRICES
    for s in ("", "_inr", "_rs", "_usd", "_eur", "_gbp", "_cents", "_paise", "_paisa")
}
_SCOPE = {
    "membership",
    "member_id",
    "membership_type",
    "min_qty",
    "minimum_quantity",
    "min_quantity",
    "min_spend",
    "audience_type",
    "channel",
    "sales_channel",
    "required_coupon",
    "promo_code",
    "customer_group",
    "category_id",
}


def has_local_rates(data: Data):
    return any(
        s.kind == "local_price"
        or (s.kind == "stock" and s.fields.keys() & _PRICE_FIELDS and s.candidates("stock", "quantity"))
        for s in data.shapes.values()
    )


def linked(data, offer, kind):
    # Taking only the first key of a composite reference is never valid here.
    matches = []
    for row in offer.rows:
        for edge in data.edges:
            if edge.parent != row.oid or data.shapes[edge.child].kind != kind:
                continue
            key = row.key(edge.target)
            require(None not in key and len(data.matches(row.oid, edge.target, key)) == 1)
            matches.extend(data.matches(edge.child, edge.source, key))
    return list(dict.fromkeys(matches))


def _price(data, row):
    from support.ledger import currency_of

    fields = [k for k in row.fields.keys() & _PRICE_FIELDS if row.shape.fields[k].numeric]
    if not fields and row.kind == "stock":
        return None
    key = one(fields or row.shape.candidates("price"))
    val = number(row.fields[key])
    require(0 <= val)
    if key.endswith(("_paise", "_paisa", "_cents")):
        val /= 100
    require(all(row.fields[k] in {None, "all", "any", "*"} for k in _SCOPE & row.fields.keys()))
    return val, currency_of(data, row, key)


def _quantity(r):
    if r is None:
        return None
    value = r.get("stock", "quantity")
    if value is None:
        return None
    return int(balance(r).free)


def catalog_discount(o):
    row = o.for_role("price") or o.for_role("original")
    if not row or row.field("price", "original") not in {
        "list_price",
        "list_price_inr",
        "list_price_rs",
        "nominal_price",
        "mrp",
        "mrp_inr",
        "listed_price",
    }:
        return None
    fields = row.fields.keys() & {
        "discount_pct",
        "discount_percentage",
        "discount_percent",
        "percent_off",
        "sale_discount_pct",
    }
    if not fields:
        return None
    require(all(row.fields[k] in {None, "all", "any", "*"} for k in _SCOPE & row.fields.keys()))
    percent = number(row.fields[one(fields)])
    require(0 <= percent <= 100)
    return percent


def caption(o: Offer):
    parts = []
    for r in reversed(o.rows):
        name = r.pick("full_title", "product_title", "display_name", "public_title") or r.get("name")
        if name and name not in parts:
            parts.append(text(name))
    require(parts)
    name = " ".join(parts)
    for extra in (o.pick("format", "book_format", "edition_format"), o.get("size"), o.get("colour")):
        if extra and str(extra).casefold() not in name.casefold():
            name += " " + text(extra)
    return name


@dataclass(frozen=True, slots=True)
class Cell:
    product: Offer
    place: Row | None
    stock: Row | None
    unit: Decimal
    currency: str | None

    def count(self):
        count = _quantity(self.stock)
        require(count is not None)
        return count

    def title(self):
        return caption(self.product) + (" at " + site_label(self.place) if self.place else "")

    def render(self, *, count=1, inventory=False, where=False, show_base=True):
        title = self.title()
        parts = []
        if where:
            require(self.place)
            if self.stock and (
                aisle := self.stock.pick(
                    "aisle_label",
                    "aisle",
                    "aisle_code",
                    "shelf_label",
                    "shelf",
                    "shelf_code",
                    "bin_location",
                )
            ):
                title += ", aisle " + text(aisle)
        if inventory or where:
            n = self.count()
            title += f" has {qty(n)} in stock" if n else " is out of stock (0 units)"
            title += balance(self.stock).detail()
        if not where or count > 1:
            base = self.product.price()
            amount = money(self.unit, self.currency)
            line = title + (" at " if inventory else " costs ") + amount
            if self.stock and self.stock.has("shelf_price") and self.stock.get("stock") is not None:
                require(self.stock.pick("shelf_price") is not None)
                line += " (shelf price)"
            if show_base and self.place and base != self.unit:
                line += f" (base {money(base, self.currency)})"
            if self.place is None and (percent := catalog_discount(self.product)) is not None:
                line = title + f" lists at {money(base, self.currency)}"
                if percent and self.unit != base:
                    line += f". With the {qty(percent)}% catalog discount, that is {amount}"
                elif not percent:
                    line += " (no catalog discount)"
            if count > 1:
                line += f" each. {qty(count)} × {amount} = {money(self.unit * count, self.currency)}"
            parts.append(line)
        else:
            parts.append(title)
        return ". ".join(parts)


class PriceBook:
    def __init__(self, data: Data):
        self.data = data
        self.overrides = [s for s in data.shapes.values() if s.kind == "local_price"]
        self.stock = [s for s in data.shapes.values() if s.kind == "stock"]
        self.at = terms.reference(data) if self.overrides else None
        for s in self.overrides:
            parents = [data.shapes[e.parent].kind for e in data.edges if e.child == s.oid]
            require(parents.count("site") == parents.count("offer") == 1)

    def base(self, o, *, listed=False):
        amount = o.price()
        if not listed and (percent := catalog_discount(o)):
            amount = amount * (100 - percent) / 100
        return Cell(o, None, None, amount, o.currency(self.data))

    def cells(self, o, sites=(), *, price=True, complete=True):
        active = {
            s
            for s in (sites or self.data.rows("site"))
            if s.active() and (not s.has("is_open") or s.pick("is_open") is True)
        }
        require(active)
        inventory = {}
        for row in linked(self.data, o, "stock"):
            location = one(self.data.related(row, "site"))
            if location not in active:
                continue
            require(location not in inventory)
            inventory[location] = row
        values = {}
        if price:
            for row in linked(self.data, o, "local_price"):
                location = one(self.data.related(row, "site"))
                if location in active and row.active() and period.window(row, self.at, price=True):
                    require(location not in values)
                    values[location] = _price(self.data, row)
        scope = inventory.keys() if self.stock else (sites or values.keys())
        base = self.base(o, listed=True)
        cells = []
        for site in scope:
            if site not in active:
                continue
            stock = inventory.get(site)
            if stock and not stock.active():
                continue
            value = values.get(site)
            if price and stock and stock.fields.keys() & _PRICE_FIELDS:
                # A store that explicitly lists zero stock and a null markdown
                # still has evidence for a negative inventory reply.
                if _quantity(stock) != 0 or any(
                    stock.fields[k] is not None for k in stock.fields.keys() & _PRICE_FIELDS
                ):
                    direct = _price(self.data, stock)
                    if direct:
                        require(value is None or direct == value)
                        value = direct
            unit, currency = value if value else (base.unit, base.currency)
            require(not base.currency or not currency or currency == base.currency)
            cells.append(Cell(o, site, stock, unit, currency or base.currency))
        if self.stock and sites and complete:
            # Absence is not a zero. A direct request needs a cell for every named site.
            require(active == {c.place for c in cells})
        return cells


def unit_label(o):
    name = (
        str(o.pick("unit_label", "sale_unit", "price_unit", "unit_of_sale", "pack_type") or "")
        .strip()
        .casefold()
    )
    if re.fullmatch("[a-z]{1,16}", name):
        return name
    return ""
