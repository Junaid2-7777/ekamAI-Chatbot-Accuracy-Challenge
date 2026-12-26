"""Quotes using explicit price units and a requested physical quantity."""

from support import locations, relevance
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.market import Search, site_label

_UNITS = {
    "kg": "kgs kilo kilos kilogram kilograms",
    "g": "gram grams gm gms",
    "piece": "pieces pcs pc article articles garment garments",
    "litre": "litres liter liters ltr ltrs",
    "metre": "meter meters metres",
    "pair": "pairs",
    "pack": "packs packet packets",
    "item": "items",
    "kWh": "kwh kilowatt",
    "unit": "units",
    "page": "pages",
    "box": "boxes",
    "spool": "spools",
    "ream": "reams",
    "tube": "tubes",
    "pad": "pads",
    "person": "persons people head pax",
    "visit": "visits",
    "session": "sessions",
    "ticket": "tickets",
    "plate": "plates",
    "km": "kilometer kilometers kilometre kilometres",
    "dozen": "dozens",
    "night": "nights",
}
_ALIAS = {w.lower(): key for key, variants in _UNITS.items() for w in (key + " " + variants).split()}


def basis(o):
    v = o.get("basis")
    if v:
        name = str(v).casefold().strip().replace("_", " ").replace("-", " ").removeprefix("per ").strip()
        return _ALIAS.get(name)
    if rate := o.for_role("price"):
        words = rate.field("price").split("_")
        if "per" in words:
            return _ALIAS.get(words[words.index("per") + 1])
    return None


def _qty(req, positions):
    for i, w in enumerate(req.parts):
        if i in positions or w not in _ALIAS:
            continue
        num = as_number(req.parts[i - 1]) if i and i - 1 not in positions else None
        if num is not None and not (
            req.parts[i - 2 : i - 1] and req.parts[i - 2] in {"under", "below", "above", "over"}
        ):
            require(0 < num <= 100000)
            return num, _ALIAS[w]
        if (i and req.parts[i - 1] in {"per", "each", "a", "one", "by"}) or req.parts[i + 1 : i + 2] == (
            "based",
        ):
            return None, _ALIAS[w]
    return None, None


def _converted(n, unit, rate_unit):
    if unit == rate_unit or not unit:
        return n
    if unit == "kg" and rate_unit == "g":
        return n * 1000
    if unit == "g" and rate_unit == "kg":
        return n / 1000
    if unit == "piece" and rate_unit == "dozen":
        require(n % 12 == 0)
        return n / 12
    raise Missing()


def _unit_total(search, offer, n, unit, site):
    rate_unit = basis(offer)
    require(rate_unit)
    if rate_unit not in {"kg", "g", "litre", "metre", "kWh", "km"}:
        require(n == int(n))
    count = _converted(n, unit, rate_unit)
    if (
        search.req.has("base (?:rate|price|cost)")
        and (base := offer.pick("base_rate", "base_rate_inr", "base_price", "base_price_inr"))
        is not None
    ):
        rate = number(base)
    else:
        rate = offer.price()
    unit_currency = offer.currency(search.db)
    subtotal = count * rate
    title = offer.describe()
    if site:
        title += " at " + site_label(site)
    result = f"{title} costs {money(rate, unit_currency)} per {rate_unit}"
    if count != 1 or search.req.has("total|surcharge|before|after"):
        unit_name = rate_unit + (
            "s"
            if count != 1
            and rate_unit
            in {"piece", "item", "ticket", "pack", "page", "visit", "session", "night", "plate", "pair"}
            else ""
        )
        result += f". For {qty(count)} {unit_name}, the base amount is {money(subtotal, unit_currency)}"
    if site and site.has(*locations._SURCHARGE):
        pct = locations.surcharge(site)
        extra = round(subtotal * pct / 100, 2)
        if search.req.has("alone|only the surcharge|just the surcharge"):
            return f"The {qty(pct)}% surcharge on {money(subtotal, unit_currency)} is {money(extra, unit_currency)} at {site_label(site)}"
        if not pct:
            return result + ". This location has no surcharge"
        if not search.req.has("before surcharge|exclude|excluding|without surcharge|base price only"):
            result += f". The {qty(pct)}% location surcharge adds {money(extra, unit_currency)}, bringing it to {money(subtotal + extra, unit_currency)} before any other fees"
    elif search.req.has("surcharge"):
        raise Missing()
    return result


def quote(search: Search):
    req = search.req
    frame = search.frame
    if not any(
        s.kind == "offer" and (s.candidates("basis") or any("_per_" in n for n in s.candidates("price")))
        for s in search.db.shapes.values()
    ):
        return None
    if req.has(
        "capacity|duration|stock|available units|how many|how long|hold|taken|extra cost for|difference|most expensive|cheapest|seat left"
    ):
        return None
    if req.has(
        "unit of measure|unit of sale|what unit|which unit|(?:ki|ka) unit kya|selling unit"
    ) and not req.has("cost|price|rate|quantity|per unit|stock|how much|fees?"):
        require(search.subjects)
        relevance.check(search, {"measure", "sold", "selling", "sale"})
        selected = one(search.select())
        raw = selected.pick(
            "unit_of_measure", "sales_uom", "uom", "sell_unit", "selling_unit", "sales_unit", "unit_name"
        ) or selected.get("basis")
        require(raw and not req.has("weight|length|size"))
        search.frame = frame.edit(unit_count=None, measure_unit=None, quantity=None)
        return reply(f"The selling unit for {selected.describe()} is {text(raw).replace('_', ' ')}")
    positions = {i for h in search.hits.values() for i in h.positions}
    n, unit = _qty(req, positions)
    newly_bound = any(
        h.positions for k, h in search.hits.items() if k in {"subject", "code", "category"}
    )
    if newly_bound and not req.has("same|also|instead|what about"):
        frame = frame.edit(unit_count=None, measure_unit=None)
    if n is None and frame.get("unit_count") and unit is None:
        n = number(frame.get("unit_count"))
        unit = frame.get("measure_unit")
    if (
        not unit
        and not req.has("surcharge|charged by|per unit|per piece|by weight")
        and not frame.get("unit_count")
    ):
        return None
    if not search.subjects and not unit:
        return None
    available = search.select()
    if not available:
        return None
    if not search.subjects - {"grain"}:
        if not req.has("services|items|products|options"):
            return None
        require(unit)
        available = [o for o in available if basis(o) == unit]
    if available and unit and any(o.get("basis") for o in available):
        require(all(basis(o) for o in available))
    if not available or not any(basis(o) for o in available):
        if req.has("surcharge|per kg|kg|kilogram|per piece") and unit:
            raise Missing()
        return None
    require(not search.limit)
    if unit and n is None:
        require(all(basis(o) == unit for o in available))
    if not n:
        n = number(search.count)
    require(n > 0)
    if len(available) > 1:
        require(n == 1 and not req.has("total|combined|together|both"))
    if req.has(
        "gst|tax|fees included|final bill|delivery|minimum|discount|express service|rounding|offer|rush|rush order|urgent"
    ):
        raise Missing()
    relevance.check(
        search,
        {noun(x) for x in _ALIAS}
        | set(
            "before base actual only alone same total include plus surcharge based branch additional extra order calculate per quantity book would work including payment separately part separate charge will".split()
        ),
    )
    target = one(search.places()) if search.hits.keys() & {"place", "city"} else None
    if target:
        require(target.active())
    search.frame = frame.edit(unit_count=n, measure_unit=unit)
    return reply(". ".join(sorted(_unit_total(search, o, n, unit, target) for o in available)))
