"""Menu items with their own portion, diet label, outlet and optional dated charges."""

import re
from datetime import timedelta

from support import faq, ledger, policy, ranges, terms
from support.dialogue import Frame
from support.evidence import day, money, number, one, qty, reply, require, text
from support.language import as_number, normalize
from support.matching import Index
from support.reader import Data
from support.relevance import unbound

_DIET = (
    "diet_class",
    "diet_type",
    "diet_label",
    "food_type",
    "dietary_class",
    "dietary_type",
    "dietary_category",
)
_SIZE = ("portion_label", "serving_size", "portion_name", "size_label", "portion_size", "pack_label")
_DISH = (
    "short_label",
    "short_name",
    "product_title",
    "display_name",
    "item_title",
    "item_name",
    "dish_name",
    "menu_name",
)
_CHARGE = ("extra_charge", "surcharge", "price_adjustment", "price_delta", "extra_cost")
_NONVEG = ("contains_non_veg", "contains_non_vegetarian", "non_veg_included")
_MENU_WORDS = "s snack dish portion plate serving piece food meal menu currently listed listing right base instead buy take will packing packaging charge weekend surcharge extra festival vegan vegetarian non veg only one ones cheaper costlier bought order now their".split()


def _eligible(fields):
    return fields.keys() & set(_DIET) and fields.keys() & set(_SIZE)


def item(row):
    return row.has(*_DIET) and row.has(*_SIZE)


def supported(data: Data):
    return any(s.kind == "offer" and _eligible(s.fields) for s in data.shapes.values())


def label(row):
    title = text(row.get("name") or row.pick(*_DISH))
    size = text(row.pick(*_SIZE))
    return f"{title} ({size})"


def _base(row):
    value = (
        number(row.pick("base_price", "base_price_inr"))
        if row.has("base_price", "base_price_inr")
        else row.amount()
    )
    require(value >= 0)
    return value


def _diet(row):
    s = normalize(text(row.pick(*_DIET)))
    return {
        "veg": "vegetarian",
        "non veg": "non vegetarian",
        "nonveg": "non vegetarian",
        "nonvegetarian": "non vegetarian",
    }.get(s, s)


def _index(data, rows):
    index = Index()
    for i, r in enumerate(rows):
        for title in [r.get("name"), *(r.pick(k) for k in _DISH)]:
            index.add(i, "dish", title)
        index.add(i, "dish", r.get("code"), exact=True)
        index.add(i, "portion", r.pick(*_SIZE), exact=True)
        diet = _diet(r)
        index.add(i, "diet", diet, exact=True)
        if diet in {"vegetarian", "non vegetarian"}:
            index.add(i, "diet", diet.replace("vegetarian", "veg"), exact=True)
        for site in data.related(r, "site"):
            for value in (
                site.get("name"),
                site.pick("area_name", "area", "locality"),
                site.get("city"),
                site.get("code"),
            ):
                index.add(i, "outlet", value)
    # "plates of" denotes quantity, while "plate" may also occur inside a
    # different dish title. A generic food noun is not an outlet constraint.
    for role in ("dish", "outlet"):
        index.exclude_fragments(
            role,
            (
                "plate",
                "bowl",
                "snack",
                "dish",
                "piece",
                "tumbler",
                "serving",
                "portion",
                "meal",
                "food",
                "bite",
                "pack",
                "box",
                "cup",
                "cafe",
                "corner",
                "counter",
                "regular",
            ),
        )
    return index


def _adjustments(data, row):
    return [adj for adj in data.related(row, "adjustment", parents=False) if adj.has(*_CHARGE)]


def _applies(r, when):
    start = r.pick("effective_from", "valid_from", "starts_on", "start_date")
    end = r.pick("effective_to", "valid_to", "valid_until", "end_date")
    if (start and day(start) > when) or (end and day(end) < when) or not r.active():
        return False
    if r.has("adjustment_note", "charge_type", "adjustment_type"):
        kind = normalize(text(r.pick("adjustment_note", "charge_type", "adjustment_type")))
        if "weekend" in kind and when.weekday() < 5:
            return False
        if "weekday" in kind and when.weekday() >= 5:
            return False
    return True


def _extra(data, row, when, *, packing=False):
    found = []
    for adj in _adjustments(data, row):
        if number(adj.pick(*_CHARGE)) <= 0 or not _applies(adj, when):
            continue
        if packing:
            kind = normalize(text(adj.pick("adjustment_note", "charge_type", "adjustment_type")))
            if not re.search(r"\b(?:packing|packaging|container)\b", kind):
                continue
        data.currency(row, adj)
        found.append(number(adj.pick(*_CHARGE)))
    return one(found) if found else None


def _adjusted(data, req, row, count):
    """Only apply a supplement on request. A quote is not a final bill."""
    now = day(terms.reference(data))
    packing = req.has("packing|packaging")
    weekend = req.has("weekend")
    require(not req.has("next|yesterday|tomorrow|last|previous|before|after|ago"))
    dates = [now]
    if weekend:
        sat = now + timedelta(days=5 - now.weekday())
        dates = [sat, sat + timedelta(days=1)]
    delta = one({_extra(data, row, d, packing=packing) for d in dates})
    if not delta:
        require(
            any(
                e.parent == row.oid
                and e.declared
                and e.validated
                and data.shapes[e.child].kind == "adjustment"
                and data.shapes[e.child].fields.keys() & set(_CHARGE)
                and not data.shapes[e.child].relation.rls
                for e in data.edges
            )
        )
        return (
            f"No applicable {'packing charge' if packing else 'surcharge'} is listed for {label(row)}"
            + (" this weekend" if weekend else "")
        )
    base = _base(row)
    currency = data.currency(row)
    fee = "packing charge" if packing else "surcharge"
    title = f"{label(row)} is {money(base, currency)} plus {money(delta, currency)} {fee} per portion"
    return title + f". With that charge, {qty(count)} costs {money(count * (base + delta), currency)}"


def _seating(data, req):
    index = Index()
    sites = data.rows("site")
    for i, r in enumerate(sites):
        for title in (r.get("name"), r.pick("area_name", "area", "locality"), r.get("code")):
            index.add(i, "place", title)
    hits, frame = index.search(req, req.frame("dining", "capacity"))
    require("place" in hits)
    require(
        not list(
            unbound(
                data,
                req,
                hits,
                "seating dining eat sitting people comfortably capacity sit hold restaurant".split(),
            )
        )
    )
    site = sites[one(hits["place"].values)]
    seats = number(
        site.pick(
            "seating_capacity",
            "seating_capacity_people",
            "dining_capacity",
            "dine_in_seats",
            "num_seats",
        )
    )
    require(
        seats >= 0
        and seats == int(seats)
        and not req.has("right now|available|reserve|today|tomorrow|tonight|free")
    )
    state = "active" if site.active() else "inactive"
    return reply(
        f"{text(site.get('name'))} is listed as {state} with seating capacity for {qty(seats)} people"
    ), frame


def _ordering(data, req):
    minimum = req.has("minimum|min|below.*minimum") and req.has("pick ?up|order")
    prep = req.has("prep|preparation|prepare|large order") and req.has("order")
    if not (minimum or prep):
        return None
    rules = []
    for r in data.rows("rule"):
        if not (r.get("body") and faq.allowed(r) and policy.current_rule(data, r)):
            continue
        if r.has("applies_to_diet") and normalize(text(r.pick("applies_to_diet"))) not in {
            "any",
            "all",
            "everyone",
        }:
            continue
        body = policy.clause_text(r)
        if minimum and re.search(r"\bminimum\b", body, re.I) and re.search(r"\bpickup\b", body, re.I):
            rules.append((r, body))
        elif prep and re.search(r"\b(?:prep|preparation|notice)\b", body, re.I):
            rules.append((r, body))
    if not rules:
        return None
    r, clause = one(rules)
    require(not req.has("delivery|shipping|bulk|vegan|vegetarian|discount|coupon|cancel|refund"))
    threshold = r.pick("threshold_amount", "minimum_amount", "min_amount")
    if minimum:
        settings = terms.values(data, "order_minimum")
        if threshold is not None:
            settings.add(str(threshold))
        amount = one({number(s) for s in settings})
        clause = f"The pickup order minimum is {money(amount, data.currency(r))}. " + clause
    elif prep and threshold is not None:
        given = re.search(r"\b(?:total (?:is |of )?|worth |for )(\d[\d,.]*)\b", req.q)
        m = re.search(r"\b(above|over|greater than|more than|at least) (\d[\d,.]*)\b", clause, re.I)
        if given and m:
            value = as_number(given[1])
            require(value is not None and as_number(m[2]) == number(threshold))
            if value > number(threshold) or (
                value == number(threshold) and m[1].casefold() == "at least"
            ):
                clause = "Yes. " + clause
    return reply(clause), Frame("policy", "order")


def _servings(req, hits):
    used = {i for h in hits.values() for i in h.positions}
    amounts = [
        v
        for i, t in enumerate(req.parts)
        if i not in used and (v := as_number(t)) is not None and t not in {"one", "ones"}
    ]
    if not amounts:
        return None
    value = one(amounts)
    require(1 <= value <= 300 and int(value) == value)
    return value


def quote(data, req):
    if req.has("seat|seats|seating|dine in|sit|sitting"):
        return _seating(data, req)
    if rule := _ordering(data, req):
        return rule
    if req.has(
        "vegan label|marked vegan|labelled|receipt|phone|location|area|hours|open|closes?|refund|cancel|milk|honey|separate|allergen|gluten|allergy|ingredient|delivers?|delivery|my order|ordered|policy"
    ):
        return None
    rows = [r for r in data.rows("offer") if item(r)]
    if not rows:
        return None
    index = _index(data, rows)
    fresh, _ = index.search(req, Frame())
    frame = req.prior.switch("menu")
    if "dish" in fresh and not req.has("same|instead|aur|with|also"):
        frame = Frame("menu")
    if not fresh and not frame.slots and not req.has("menu|snacks?|food|dishes"):
        return None
    hits, frame = index.search(req, frame)
    require(
        not req.has(
            "not|except|exclude|without|stock|who|why|else|each.*and|including tax|tax|coupon|discount|per piece|cheaper|combo|why|organic"
        )
    )
    require(not list(unbound(data, req, hits, _MENU_WORDS)))
    if req.has("vegan|vegetarian|non veg|veg"):
        require("diet" in hits)
    selected = [r for i, r in enumerate(rows) if all(i in h.values for h in hits.values())]
    require(selected)
    active = [r for r in selected if r.active() and all(s.active() for s in data.related(r, "site"))]
    if not active:
        require(req.has("available|list|listed|active|have"))
        return reply(f"{label(one(selected))} is not listed as available"), frame
    limits = ranges.bounds(req.q, bare=True)
    if limits:
        frame = frame.edit(budget=ranges.pack(limits), count=None)
    elif frame.get("budget"):
        limits = ranges.unpack(frame.get("budget"))
    currency = one({data.currency(r) for r in active})
    require(not req.has("rs|inr|rupees?") or currency == "INR")
    require(not req.has("usd|dollars?") or currency == "USD")
    matches = [r for r in active if ranges.within(_base(r), limits)]
    if not matches:
        return reply("No matching listed portion meets that base price limit"), frame
    if req.operation in {"minimum", "maximum"}:
        best = (min if req.operation == "minimum" else max)(_base(r) for r in matches)
        matches = [r for r in matches if _base(r) == best]
    adjusted = req.has("packing|packaging|surcharge|extra charge")
    count = _servings(req, hits) if not limits else None
    if count:
        frame = frame.edit(count=qty(count))
    if adjusted:
        require(not limits and req.has("with|including|charge|surcharge"))
        return reply(_adjusted(data, req, one(matches), number(frame.get("count", 1)))), frame
    if count or req.operation == "total":
        row = one(matches)
        n = count or number(frame.get("count", 1))
        base = _base(row)
        return reply(
            f"{qty(n)} × {label(row)} at {money(base, currency)} = {money(n * base, currency)} at the listed base price"
        ), frame
    require(hits or req.has("menu|all|snacks?|food|dishes"))
    lines = []
    for r in sorted(matches, key=lambda t: (_base(t), label(t))):
        suffix = ""
        sites = data.related(r, "site")
        if sites:
            suffix = " at " + text(one(sites).get("name"))
        lines.append(f"{label(r)}{suffix} — {money(_base(r), currency)}")
    return reply("Listed base prices. " + ". ".join(lines)), frame


async def receipt(conn, purchase):
    data, req, header = purchase.data, purchase.req, purchase.header
    if req.has("veg|vegan|vegetarian|nonveg|non vegetarian") and header.has(*_NONVEG):
        flag = header.pick(*_NONVEG)
        require(
            type(flag) is bool
            and not req.has("vegan|ingredient|gluten|milk|allerg\\w*|how many|which|list|why|price")
        )
        return reply(
            f"{purchase.title} is marked as "
            + ("containing non-vegetarian items" if flag else "all veg, with no non-vegetarian items")
        )
    if not req.has("surcharge|packing charge|extra charge") or not supported(data):
        return None
    require(not req.has("change|waive|why|refunded|refund|total paid|all orders"))
    await data.children(conn, [header], "line")
    lines = purchase.lines()
    rows = [one(data.related(r, "offer")) for r in lines]
    hits, _ = _index(data, rows).search(req, Frame())
    require(not list(unbound(data, req, hits, "surcharge charge extra packing was festival".split())))
    i = one(i for i in range(len(rows)) if all(i in h.values for h in hits.values()))
    row, line = rows[i], lines[i]
    placed = header.get("ordered") or header.pick("placed_at", "ordered_at", "order_date")
    when = policy.local_date(data, placed)
    extra = _extra(data, row, when, packing=req.has("packing"))
    price = ledger.amount(data, line, "unit")
    require(extra and price and _base(row) + extra == price.value)
    n = number(line.get("quantity"))
    require(n > 0 and n == int(n))
    currency = data.currency(line, row, header)
    return reply(
        f"{purchase.title}, {label(row)}. The recorded unit price of {money(price.value, currency)} matches the base price plus a {money(extra, currency)} surcharge per portion ({money(extra * n, currency)} for {qty(n)})"
    )
