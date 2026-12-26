"""Bind public attributes, filters and arithmetic to the same eligible offering."""

import re

from support import grain, relevance
from support.evidence import Missing, date_label, money, number, one, qty, reply, require, text
from support.language import Limit, boundary
from support.market import Offer, Search
from support.matching import Hit

_FEATURES = (
    ("online", "online virtual remote"),
    ("offline", "offline onsite"),
    ("certificate", "certificate certification certified"),
    ("wheelchair", "accessible accessibility wheelchair"),
    ("vegetarian", "veg vegetarian"),
    ("vegan", "vegan"),
    ("parking", "parking carpark"),
    ("wifi", "wifi internet"),
    ("refundable", "refundable"),
    ("waterproof", "waterproof"),
    ("wireless", "wireless cordless"),
    ("renewable", "renewable"),
    ("care required", ""),
    ("delivery", "delivery deliverable"),
    ("pickup", "pickup collection"),
    ("breakfast", "breakfast"),
    ("material", "materials supplies"),
    ("kids", "children child kids"),
    ("pet friendly", "pets pet"),
    ("air conditioning", "aircon ac"),
    ("complimentary", "complimentary"),
)
_SKIP = {
    "enabled",
    "disabled",
    "availability",
    "active",
    "public",
    "listed",
    "visible",
    "published",
    "included",
    "flag",
    "available",
    "offered",
    "allowed",
    "includes",
    "supports",
    "has",
    "is",
    "provides",
    "with",
    "can",
    "ok",
    "for",
    "access",
    "only",
}
_UNSAFE_FLAGS = {
    "paid",
    "staff",
    "cost",
    "card",
    "internal",
    "credential",
    "commission",
    "primary",
    "eligible",
    "expense",
    "personal",
    "tax",
    "sensitive",
    "auth",
    "salary",
    "pay",
    "age",
    "used",
    "hold",
    "approved",
    "not",
    "hidden",
    "adult",
    "verified",
    "refunded",
    "deposit",
    "experimental",
    "allow",
    "active",
}
_WORDING = {
    "online": {"available online", "online option", "virtual"},
    "wheelchair": {"step free", "wheelchair access", "wheelchair accessible"},
    "air conditioning": {"air conditioned", "air conditioning"},
    "certificate": {"certificate included", "certification"},
    "wifi": {"wi fi"},
    "pet friendly": {"pet friendly", "pets allowed"},
    "material": {"supplies", "materials provided"},
    "gluten free": {"gluten free"},
    "sugar free": {"sugar free"},
    "care required": {"requires care", "require care", "need care", "needs care"},
}


def _phrases(field):
    words = field.split("_")
    if set(words) & _UNSAFE_FLAGS or field in {
        "assembly_included",
        "includes_assembly",
        "free_installation",
    }:
        return None
    if field in {
        "accepts_walkin",
        "accepts_walkins",
        "walk_ins_allowed",
        "walkin_allowed",
        "allow_walkins",
    }:
        return "walk-ins", {"walk in", "walk ins", "walkin", "walkins"}
    name = " ".join(w for w in words if w not in _SKIP)
    if name == "remote" and field == "is_remote":
        return name, {name}
    if len(name) < 2:
        return None
    for head, variants in _FEATURES:
        forms = {head, *variants.split(), *_WORDING.get(head, set())}
        if name in forms or field.replace("_", " ") in forms:
            return head, forms
    return name, {name}


def available_flags(options):
    fields = {}
    for shape in {r.oid: r.shape for o in options for r in o.rows}.values():
        for field, col in shape.fields.items():
            if col.kind == "bool" and field not in shape.candidates(
                "enabled", "disabled", "availability"
            ):
                if info := _phrases(field):
                    key, forms = info
                    for form in forms:
                        fields.setdefault(form, {}).setdefault(key, set()).add(field)
    return fields


def _apply(search, base, asked, fields):
    clauses = []
    base = set(base)
    valid = {i for i, o in enumerate(search.offers) if o in base}
    for form, negative in asked.items():
        require(form in fields)
        meaning = fields[form]
        name = one(meaning)
        columns = meaning[name]
        clauses.append(("without " if negative else "") + name)
        subset = set()
        for i in valid:
            flags = {r.fields[k] for r in search.offers[i].rows for k in columns if k in r.fields}
            value = one(flags)
            require(isinstance(value, bool))
            if value != negative:
                subset.add(i)
        valid = subset
    return " and ".join(clauses), frozenset(valid)


def features(search):
    """A filter is a user constraint. A yes/no question tests the prior selection."""
    prior = search.frame.get("flag_requirements", "")
    if not search.offers or (not search.subjects and "feature" in search.hits):
        return None
    fields = available_flags(search.offers)
    req = search.req
    asks = {}
    used = set()
    for form in sorted(fields, key=lambda x: (-len(x), x)):
        for m in re.finditer(r"\b" + re.escape(form) + r"\b", req.q):
            earlier = req.q[: m.start()].split()
            positions = set(range(len(earlier), len(earlier) + len(form.split())))
            if positions & used:
                continue
            negative = bool(
                re.search(
                    r"\b(?:without|except|excluding|not(?: (?:include|offer|have|provide|support))?|non|no|nahi)(?: a| any)? $",
                    req.q[: m.start()],
                )
            )
            if re.match(r" (?:hai )?nahi\b", req.q[m.end() :]) or re.search(
                r"\b(?:doesn t|don t|does not|do not) $", req.q[: m.start()]
            ):
                negative = True
            require(form not in asks or asks[form] == negative)
            asks[form] = negative
            used.update(positions)
    remembered = {term[1:]: term[0] == "-" for term in prior.split("|") if term}
    if not asks and not remembered:
        return None
    base = search.select(ordered=False)
    require(base)
    singular = bool(
        (
            search.hits.keys() & {"subject", "code"}
            or req.has("it|that one|this one|iska|uska|that|the cheapest")
        )
        and req.operation in {"", "list", "stock"}
        and not req.has("price|cost|how many|left|stock|show|list|which|under|below|any|all")
    )
    if remembered:
        if not singular:
            for form in asks:
                remembered.pop(form, None)
        phrase, ids = _apply(search, base, remembered, fields)
        search.hits["flag"] = Hit("flag", phrase, ids)
        base = search.select(ordered=False)
        require(base)
    if not asks:
        return None
    require(not req.has("or|versus|vs|either") or len(asks) == 1)
    if singular and search.frame.get("ranked"):
        base = search.select()
        if search.frame.operation in {"minimum", "maximum"}:
            base = search.ranked(base)
    require(base)
    phrase, ids = _apply(search, base, asks, fields)
    search.hits["flag"] = Hit("flag", phrase, ids, frozenset(used))
    relevance.check(
        search,
        {
            "come",
            "comes",
            "included",
            "include",
            "does",
            "do",
            "suggest",
            "recommend",
            "jinme",
            "jo",
            "jinko",
            "jinhe",
            "jisme",
            "without",
            "excluding",
            "except",
            "non",
            "not",
            "member",
        },
    )
    if singular:
        require(len(asks) == 1 and (not ids or len(ids) == len(base)))
        titles = ", ".join(sorted({search.describe(x) for x in base}))
        form, neg = next(iter(asks.items()))
        n = one(fields[form])
        included = bool(ids) != neg
        if n == "care required":
            statement = "requires care" if included else "does not require care"
        elif n == "online":
            statement = "is offered online" if included else "is not offered online"
        elif n in {
            "remote",
            "vegan",
            "vegetarian",
            "refundable",
            "wireless",
            "waterproof",
            "renewable",
            "pet friendly",
            "unisex",
            "perishable",
            "premium",
        } or n.endswith(" free"):
            statement = f"is {n}" if included else f"is not {n}"
        else:
            statement = ("includes " if included else "does not include ") + n
        prefix = "Yes" if ids else "No"
        return reply(f"{prefix}. {titles} {statement}")
    if not ids:
        return reply(f"No matching offering meets the requested {phrase} condition.")
    remembered.update(asks)
    search.frame = search.frame.edit(
        flag_requirements="|".join(("-" if neg else "+") + form for form, neg in remembered.items())
    )
    if req.operation in {"", "list", "tier"} and not search.limit:
        selected = search.select()
        lines = []
        for o in selected:
            name = search.describe(o)
            if o.for_role("price") or o.for_role("original"):
                cost = money(o.price(), o.currency(search.db))
                if unit := grain.billing_period(o):
                    cost += f" per {unit}"
                name += f" ({cost})"
            lines.append(name)
        require(lines)
        return reply(f"Matching options for {phrase} include " + ", ".join(sorted(lines)))
    return None


def _duration(offer):
    row = offer.for_role("duration")
    require(row)
    field = row.field("duration")
    value = number(row.get("duration"))
    require(value > 0)
    unit = field.split("_")[-1]
    if unit == "duration":
        unit = text(row.pick("duration_unit", "time_unit")).lower()
    unit = {"mins": "minutes", "min": "minutes", "hrs": "hours", "hr": "hours"}.get(unit, unit)
    require(unit in {"minutes", "hours", "days", "weeks", "months"})
    return value, unit


def _in_minutes(value, unit):
    require(unit in {"minutes", "hours", "days", "weeks"})
    return value * {"minutes": 1, "hours": 60, "days": 1440, "weeks": 10080}[unit]


def _spans(search):
    limit = boundary(search.req.q)
    if m := re.search(r"\b\d+(?:\.\d+)? (min|hour|day|weeks?)\b", search.req.q):
        if limit:
            unit = {"min": "minutes", "hour": "hours", "day": "days", "week": "weeks", "weeks": "weeks"}[
                m[1]
            ]
            return Limit(limit.op, _in_minutes(limit.amount, unit))
    return None


def _detail(search: Search, o: Offer, op):
    if op == "duration":
        v, unit = _duration(o)
        return f"takes {qty(v)} {unit if v != 1 else unit[:-1]}"
    if op == "age":
        low = o.pick(
            "min_age",
            "minimum_age",
            "min_age_years",
            "minimum_age_years",
            "age_min",
            "age_limit_min",
            "minimum_age_yrs",
        )
        high = o.pick("max_age", "maximum_age", "max_age_years", "age_max", "age_limit_max")
        require(low is not None or high is not None)
        if search.req.has("minimum|min|youngest"):
            require(low is not None)
        clauses = []
        if low is not None:
            clauses.append(f"a minimum age of {qty(low)}")
        if high is not None:
            clauses.append(f"a maximum age of {qty(high)}")
        return "has " + " and ".join(clauses) + " years"
    if op == "description":
        return text(o.get("description"), 450)
    if op == "weight":
        field = o.for_role("weight")
        require(field)
        k = field.field("weight")
        unit = (
            "kg"
            if k.endswith("kg")
            else "g"
            if k in {"weight_g", "grams", "weight_grams", "weight_in_grams", "weight_gm"}
            else text(o.pick("weight_unit"))
        )
        return f"weighs {qty(o.get('weight'))} {unit}"
    if op in {"start", "end"}:
        raw = text(o.get(op))
        action = "starts" if op == "start" else "ends"
        if ":" not in raw:
            return f"{action} on {date_label(raw)}"
        if len(raw) > 10 and "-" in raw:
            from support.records import _render_date

            return f"{action} on {_render_date(search.db, raw)}"
        from support.evidence import clock

        return f"{action} at {clock(raw)}"
    if op == "publisher":
        return "is published by " + text(o.get("publisher"))
    if op == "shelf":
        return "is at shelf " + text(o.get("shelf"))
    if op in {"material", "brand", "code", "category", "size", "colour", "author", "language"}:
        value = text(o.get(op) if op != "language" else o.pick("language"))
        return f"has {op} {value}"
    raise Missing()


def details(search: Search):
    req = search.req
    op = search.frame.operation
    if special := features(search):
        return special
    if not search.subjects:
        return None
    if op in {
        "duration",
        "age",
        "description",
        "weight",
        "publisher",
        "shelf",
        "material",
        "brand",
        "code",
        "category",
        "size",
        "colour",
        "start",
        "end",
    } or _spans(search):
        offers = search.select()
        require(offers)
        if span := _spans(search):
            offers = [o for o in offers if span.accepts(_in_minutes(*_duration(o)))]
            if not offers:
                return reply("None of the matching options meets that duration limit.")
            op = "duration"
        lines = []
        for o in offers:
            info = _detail(search, o, op)
            name = search.describe(o)
            if op == "description":
                line = f"{name}. {info}"
            else:
                line = f"{name} {info}"
            if req.has("price|fees?|cost") and op not in {"age", "description"}:
                line += f" and costs {money(o.price(), o.currency(search.db))}"
            lines.append(line.rstrip("."))
        return reply(". ".join(sorted(set(lines))))
    compare = req.has("difference|how much (?:more|cheaper|less)|compare|vs|versus|costlier by")
    if compare and op == "discount" and req.has("difference|minus") and len(search.select()) == 1:
        return search.catalog()
    if (compare and req.has("price|cost|more|cheaper|less|rate|fee|expensive|costlier")) or (
        op == "total" and req.has("and|plus|together|both|combined") and len(search.select()) > 1
    ):
        choices = search.select()
        require(
            (len(choices) == 2 if compare else len(choices) > 1)
            and not search.limit
            and search.count == 1
        )
        require(
            not req.has(
                "tax|taxes|gst|vat|shipping|delivery|deposit|coupon|cashback|surcharge|extra|after|before|including|plus fees"
            )
        )
        relevance.check(search, {"dono", "combined", "plus", "costlier", "vs", "versus"})
        grain.comparable(choices)
        # A union of names is a list of constraints, not a request for
        # every pack size or every outlet listing that shares those names.
        unions = [h for h in search.hits.values() if " | " in h.utterance]
        require(
            (len(unions) == 1 and len(unions[0].utterance.split(" | ")) == len(choices))
            or (not unions and req.has("both") and len(choices) == 2)
        )
        unit = one({o.currency(search.db) for o in choices})
        sorted_opts = sorted(choices, key=lambda o: o.price())
        lines = [search.card(o) for o in sorted_opts]
        if compare:
            diff = sorted_opts[-1].price() - sorted_opts[0].price()
            if diff:
                lines.append(f"{search.describe(sorted_opts[0])} is {money(diff, unit)} cheaper")
            else:
                lines.append("Both cost the same")
        else:
            suffix = f" per {period}" if (period := grain.billing_period(choices[0])) else ""
            lines.append(f"The combined price is {money(sum(o.price() for o in choices), unit)}{suffix}")
        return reply(". ".join(lines))
    return None
