"""Configurable products, package contents, explicit base quotes and price snapshots."""

import re
from calendar import month_abbr, month_name

from support import relevance
from support.evidence import date_label, money, number, one, qty, reply, require, text
from support.language import normalize
from support.market import Search
from support.structure import label, parts


def _option(row):
    kind = row.pick(
        "option_name", "attribute_name", "option_type", "attribute", "group_name", "choice_type", "type"
    )
    val = row.pick("option_value", "attribute_value", "value", "choice", "option_label", "label")
    if not val:
        kind, val = "option", kind or row.get("name")
    delta = number(
        row.pick(
            "price_delta",
            "price_adjustment",
            "extra_cost",
            "surcharge",
            "additional_price",
            "add_on_price",
            "price_delta_inr",
        )
    )
    return text(kind or "option"), text(val), delta


def _choices(search):
    req = search.req
    fresh = bool(
        [h for k, h in search.hits.items() if h.positions and k in {"code", "category", "subject"}]
    )
    if fresh:
        search.frame = search.frame.edit(option_type=None, configurable=None)
    if req.has("configurable|customisable|customizable") and not req.has(
        "made to order|can you|bespoke|custom size"
    ):
        matches = []
        for row in search.db.rows("offer"):
            if not row.has(
                "is_configurable",
                "customizable",
                "is_customizable",
                "is_customisable",
                "is_configurable_product",
                "configurable",
            ):
                continue
            flag = row.pick(
                "is_configurable",
                "customizable",
                "is_customizable",
                "is_customisable",
                "is_configurable_product",
                "configurable",
            )
            require(isinstance(flag, bool))
            if flag and row.active():
                matches.append(row)
        if search.subjects - {"grain"}:
            scoped = one(search.select())
            flags = [
                r in matches
                for r in scoped.rows
                if r.has(
                    "is_configurable",
                    "configurable",
                    "is_customized",
                    "is_customizable",
                    "is_customisable",
                    "customizable",
                    "is_configurable_product",
                )
            ]
            if not one(flags):
                return reply(f"No. {scoped.describe()} is not listed as configurable")
            matches = [r for r in scoped.rows if r in matches]
        require(matches)
        search.frame = search.frame.edit(configurable="yes")
        return reply(
            "Configurable products include " + ", ".join(sorted(text(r.get("name")) for r in matches))
        )
    if not search.db.rows("adjustment"):
        return None
    if not (
        req.has(
            "color|colours?|colors?|options?|extra|upgrade|sizes?|additional|style|surcharge|customise|customize|configuration"
        )
        or search.frame.get("option_type")
    ):
        return None
    if search.frame.get("configurable"):
        choices = [
            r
            for r in search.db.rows("offer")
            if r.active()
            and r.pick(
                "is_configurable",
                "configurable",
                "is_customizable",
                "is_customisable",
                "customizable",
                "is_configurable_product",
            )
            is True
        ]
        product = one(choices)
    elif search.subjects:
        selected = search.select()
        if len(selected) != 1:
            return None
        product = one(selected).rows[0]
    else:
        return None
    rows = search.db.related(product, "adjustment", parents=False)
    if not rows:
        return None
    choices = [_option(row) for row in rows if row.active()]
    require(choices)
    mentioned = {normalize(k) for k, _, _ in choices if req.has(re.escape(normalize(k)) + "s?")}
    kind = one(mentioned) if mentioned else search.frame.get("option_type")
    matching = [row for row in choices if not kind or normalize(row[0]) == kind]
    by_value = [row for row in matching if req.has(re.escape(normalize(row[1])))]
    if by_value:
        matching = by_value
    words = {w for row in matching for name in row[:2] for w in normalize(name).split()}
    relevance.check(
        search,
        words
        | {
            "color",
            "configurable",
            "style",
            "charge",
            "upgrade",
            "charged",
            "add",
            "more",
            "extra",
            "additional",
            "expensive",
            "added",
            "difference",
            "costlier",
            "cheap",
            "include",
            "it",
        },
    )
    require(matching)
    if req.has("more|higher|costlier|most expensive|cheapest|less|lower|expensive|lowest"):
        require(len(matching) > 1)
        rate = (min if req.has("cheapest|less|lower|lowest") else max)(v for _, _, v in matching)
        matching = [r for r in matching if r[2] == rate]
    unit = search.db.currency(product)
    lines = []
    for _, name, delta in matching:
        if delta > 0:
            v = money(delta, unit) + " extra"
        elif delta < 0:
            v = money(abs(delta), unit) + " less"
        else:
            v = "no extra charge"
        if req.has("total|including|altogether|all in") and len(matching) == 1:
            option = one(o for o in search.offers if product in o.rows)
            v += f", for a total of {money(option.price() + delta, unit)}"
        lines.append(f"{name} ({v})")
    if kind:
        search.frame = search.frame.edit(option_type=kind)
    return reply(f"For {text(product.get('name'))}, " + ", ".join(sorted(lines)))


def _bundle(search):
    req = search.req
    if not search.db.rows("component") or not search.subjects:
        return None
    if not req.has(
        r"contents?|inside|include\w*|components?|comes? with|what (?:is|s) in|how many|contains?|part of"
    ):
        return None
    choices = search.select()
    if len(choices) != 1:
        return None
    product = one(choices)
    if not (
        parts(label(product.rows[0].shape.relation.name))
        & {"bundle", "package", "kit", "set", "combo", "offer"}
    ) or req.has("stock|inventory|available"):
        return None
    lines = search.db.related(product.rows[0], "component", parents=False)
    if not lines:
        return None
    items = []
    units = 0
    for line in lines:
        item = one(r for r in search.db.related(line, "offer") if r not in product.rows)
        count = number(line.get("quantity"))
        require(count > 0)
        units += count
        items.append(f"{qty(count)} × {text(item.get('name'))}")
    result = f"{search.describe(product)} contains " + ", ".join(sorted(items))
    if req.has("how many|total units"):
        result += f". The total is {qty(units)} units"
    if req.has("price|cost|how much"):
        result += f". The package price is {money(product.price(), product.currency(search.db))}"
    return reply(result)


def quote(search: Search):
    req = search.req
    if result := _choices(search):
        return result
    if result := _bundle(search):
        return result
    if (
        search.frame.get("rate_date")
        or req.has("base price|list price|original price|mrp|base rate|base cost")
    ) and not req.has(
        "stock|minimum|lowest|highest|cheapest|most expensive|discount|extra|surcharge|fare|adult|children|child|each|seat|ticket|show|number of|pieces|service|kg|per unit"
    ):
        if not search.subjects:
            return None
        from support.timetable import requested_date

        at = (
            requested_date(req, search.frame.edit(date=search.frame.get("rate_date")), search.db)
            if search.frame.get("rate_date")
            else None
        )
        choices = search.select()
        require(choices and not search.limit)
        relevance.check(
            search,
            {
                "historical",
                "past",
                "price",
                "date",
                "yesterday",
                "was",
                "then",
                "what",
                "valid",
                "effective",
                "base",
                "list",
                "mrp",
                "today",
                "previous",
                "as",
                "charged",
                "cost",
            }
            | {w.casefold() for w in [*month_name, *month_abbr]},
        )
        lines = []
        for o in choices:
            if at:
                require(o.rates)
                p = o.price()
                unit = o.currency(search.db)
                lines.append(
                    f"The price for {search.describe(o)} on {date_label(at)} is {money(p, unit)}"
                )
            else:
                price = one(r for r in o.rows if r.field("original"))
                kind = price.field("original")
                if req.has("base"):
                    require("base" in kind)
                if req.has("mrp"):
                    require("mrp" in kind)
                v = price.amount("original")
                lines.append(
                    f"The {kind.split('_')[0]} price of {search.describe(o)} is {money(v, search.db.currency(price, role='original'))}"
                )
        return reply(". ".join(sorted(lines)))
    return None
