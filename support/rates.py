"""Rates differentiated by participant category and by physical resource."""

from support import relevance, terms
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.ledger import currency_of
from support.market import Search, site_label

_GROUPS = {
    "adult": ("adult", "adults", "grownups", "grownup"),
    "child": ("children", "child", "kid", "kids", "bachche", "bachcha", "minor", "minors"),
    "senior": ("senior", "seniors", "elderly"),
    "student": ("student", "students"),
    "infant": ("infant", "infants", "baby", "babies"),
    "member": ("member", "members"),
    "guest": ("guest", "guests"),
    "visitor": ("visitor", "visitors"),
}
_COMPONENTS = {
    "adult": "adult",
    "child": "child kid kids children minor",
    "senior": "senior senior_citizen",
    "student": "student",
    "infant": "infant baby",
    "member": "member membership",
    "guest": "guest",
    "visitor": "visitor",
}
_FIELDS = {
    k: tuple(
        name + suffix
        for role in variants.split()
        for term in (
            "rate",
            "price",
            "fare",
            "fee",
            "cost",
            "charge",
            "ticket_price",
            "ticket",
            "ticket_fee",
            "admission",
            "entry_fee",
            "base_price",
        )
        for name in (
            role + "_" + term,
            term + "_" + role,
            term + "_per_" + role,
            "per_" + role + "_" + term,
        )
        for suffix in ("", "_inr", "_usd", "_paise", "_cents", "_eur", "_gbp", "_rs")
    )
    for k, variants in _COMPONENTS.items()
}
_ROLES = {n: k for k, ns in _FIELDS.items() for n in ns}
_RATE_WORDS = {w for group in _GROUPS.values() for w in group} | set(
    "tour day pass fare book trip rail entry outing each group night base person ticket party passenger ticket pay include cost calculate charges plus admission citizen family people total child rate travel go travelling combined before including after taxed tax gst vat entry".split()
)


def period_price(search: Search):
    """Only quote a period the operator explicitly sells, without extrapolating."""
    req = search.req
    if not search.subjects or not req.has("price|fee|fees|charge|rate|cost|how much|per day|per month"):
        return None
    spans = {"day": "daily", "month": "monthly", "week": "weekly", "hour": "hourly", "year": "annual"}
    asked = [k for k, v in spans.items() if req.has(rf"{v}|per {k}|each {k}|{k} rate")]
    if not asked:
        return None
    unit = one(asked)
    options = search.select()
    if not options:
        return None
    keys = {f"{spans[unit]}_{name}" for name in ("fee", "charge", "cost", "price", "rate")}
    keys.update(f"base_{k}" for k in list(keys))
    keys.update(f"{name}_per_{unit}" for name in ("fee", "charge", "cost", "price", "rate"))
    if not any(
        o.for_role("duration")
        or (o.for_role("price") and o.for_role("price").field("price").removesuffix("_inr") in keys)
        for o in options
    ):
        return None
    relevance.check(search, {unit, spans[unit], "base"})
    require(search.count == 1)
    lines = []
    for o in search.ranked(options):
        row = o.for_role("price")
        require(row)
        if row.field("price").removesuffix("_inr") not in keys:
            from support.attributes import _duration

            duration, basis = _duration(o)
            require(duration == 1 and basis.rstrip("s") == unit)
        lines.append(f"{search.describe(o)} costs {money(o.price(), o.currency(search.db))} per {unit}")
    require(lines)
    return reply(". ".join(lines))


def participant_rates(search: Search):
    if not any(_ROLES.keys() & set(s.fields) for s in search.db.shapes.values() if s.kind == "offer"):
        return None
    req = search.req
    if not search.subjects:
        return None
    wanted = {}
    for i, word in enumerate(req.parts):
        for role, forms in _GROUPS.items():
            if word in forms:
                amount = as_number(req.parts[i - 1]) if i else None
                if not amount and i and req.parts[i - 1] in {"a", "an"}:
                    amount = number(1)
                require(role not in wanted)
                if amount is not None:
                    require(0 <= amount <= 1000 and int(amount) == amount)
                wanted[role] = amount
    options = search.select()
    if not options:
        if req.has("active|available|availability"):
            return search.catalog()
        return None
    rates = {}
    for o in options:
        rows = [r for r in o.rows if r.fields.keys() & _ROLES.keys()]
        if not rows:
            return None
        row = one(rows)
        rates.setdefault(row, o)
    if req.has(
        "age|minimum|maximum|how many|requirements?|restrictions?|eligible|date|duration|departure time|return|baggage|departure|start|end|nights?|seats?|stock|discount|non member|membership|under age|with meal|youngest"
    ):
        return None
    if req.has("pensioner|senior citizen|additional|accompanied|concession|years? old") and not wanted:
        raise Missing()
    if not wanted and not req.has(
        r"cost|price|rates?|fees?|charges?|how much|tariff|adult|fares?|active|available|which|tours?|trips?|cheapest|expensive|list|show"
    ):
        return None
    relevance.check(search, {noun(v) for v in _RATE_WORDS})
    listing = []
    for r, o in rates.items():
        groups = {_ROLES[n] for n in r.fields if n in _ROLES}
        require(wanted.keys() <= groups)
        entries = wanted or {k: None for k in _GROUPS if k in groups}
        units = set()
        lines = []
        amount = number(0)
        counted = any(n is not None for n in entries.values())
        for group, n in entries.items():
            key = one(k for k in r.fields if _ROLES.get(k) == group)
            unit = currency_of(search.db, r, key)
            units.add(unit)
            v = number(r.fields[key])
            if key.endswith(("_paise", "_cents")):
                v /= 100
            if counted:
                require(n is not None)
                label_ = group if n == 1 else "children" if group == "child" else group + "s"
                lines.append(f"{qty(n)} {label_} × {money(v, unit)}")
                amount += n * v
            else:
                lines.append(f"{money(v, unit)} per {group}")
                amount += v
        unit = one(units)
        title = text(r.get("name") or o.describe())
        if counted:
            require(len(rates) == 1)
            minimum = r.pick("min_adults", "minimum_adults", "min_adult_count", "min_adults_required")
            if minimum is not None and number(entries.get("adult", 0)) < number(minimum):
                return reply(
                    f"{title} requires at least {qty(minimum)} adults. The quoted group is below the minimum"
                )
            line = title + ". " + " plus ".join(lines) + f" gives a base total of {money(amount, unit)}"
            if req.has(
                "including tax|plus tax|with tax|after tax|including gst|plus gst|with gst|including vat"
            ):
                pct = terms.tax_rate(search.db)
                tax = round(amount * pct / 100, 2)
                line += f". The {qty(pct)}% tax adds {money(tax, unit)}, bringing the total to {money(amount + tax, unit)}"
        else:
            line = title + " is " + ", ".join(lines)
        listing.append((amount, unit, line))
    if search.limit or req.operation in {"minimum", "maximum"}:
        require(len(wanted) == 1 and len({row[1] for row in listing}) == 1)
        if search.limit:
            listing = [row for row in listing if search.limit.accepts(row[0])]
        if not listing:
            return reply("No matching rate meets that price limit")
        if req.operation in {"minimum", "maximum"}:
            v = (min if req.operation == "minimum" else max)(row[0] for row in listing)
            listing = [row for row in listing if row[0] == v]
    require(listing)
    return reply(". ".join(sorted(line for _, _, line in listing)))


def resources(search: Search):
    """Identify individual machines or other public units linked to a type and location."""
    data = search.db
    req = search.req
    candidates = {
        s.oid
        for s in data.shapes.values()
        if s.kind == "offer"
        and s.fields.keys()
        & {
            "is_functional",
            "functional",
            "is_operational",
            "is_working",
            "operational",
            "working",
            "in_service",
            "is_in_service",
            "out_of_service",
            "is_out_of_service",
        }
    }
    if not candidates or req.has(
        "how many kw|maximum kw|max kw|power|distance|how long|duration|minimum age|warranty|cost for|total cost|kwh|how many hour|how many min"
    ):
        return None
    if not (
        req.has(
            "functional|operational|working|out of service|plug|per unit|site name|station|machines?|points?|ports?|pumps?|chargers?|charg\\w*"
        )
        or search.frame.get("unit_role")
        or search.subjects
    ):
        return None
    if req.has("right now") and (
        not req.has("functional|operational|working")
        or req.has("free|available|busy|vacant|in use|empty")
    ):
        return None
    all_choices = search.select(eligible=False)
    raw = [o for o in all_choices if o.rows[0].oid in candidates]
    if not raw:
        return None
    if req.has(
        "when|how soon|fix|maintenance|because|reason|reserved|can i book|availability at|occupied|when.*online|can i use|open|refund|another|phone|contact|hours"
    ):
        return None
    relevance.check(
        search,
        {
            "functional",
            "operational",
            "working",
            "station",
            "plug",
            "standard",
            "charging",
            "point",
            "unit",
            "used",
            "device",
            "port",
            "charger",
            "output",
            "site",
            "name",
            "machine",
            "type",
            "price",
            "other",
            "pump",
            "connected",
            "power",
            "plugged",
            "use",
            "running",
            "location",
            "installed",
        },
    )
    choices = [o for o in raw if o.active() and all(r.active() for r in search.at_sites(o))]
    if req.has("not functional|non functional|not operational|out of service"):
        choices = [o for o in raw if not o.active()]

    def title(o):
        identity = text(o.rows[0].get("code") or o.rows[0].get("name"))
        info = o.describe()
        parent_codes = {
            text(r.get("code")) for r in o.rows[1:] if r.get("code") and not str(r.get("code")).isdigit()
        }
        if parent_codes:
            info += " (" + ", ".join(sorted(parent_codes)) + ")"
        desc = f"{identity} — {info}" if identity != info else identity
        if loc := search.at_sites(o):
            desc += f" at {site_label(one(loc))}"
        return desc

    if not choices:
        name = ", ".join(sorted(title(o) for o in raw)) if len(raw) <= 4 else "The matching units"
        return reply("No. " + name + " " + ("is" if len(raw) == 1 else "are") + " not in service")
    search.frame = search.frame.edit(unit_role="requested")
    if req.has("how many|number of|count"):
        return reply(f"There are {len(choices)} matching units. " + ", ".join(title(o) for o in choices))
    if (
        not req.has("rate|charge|cost|price|per unit")
        and req.has("which station|location|site name|which site|where")
        and req.has("cheapest|lowest|highest|most expensive|that|it|its|one")
    ):
        chosen = one(search.ranked(choices))
        return reply(title(chosen))
    if (
        req.has("cheapest|lowest|highest|expensive|costs?|prices?|rate|per unit|charges?")
        or search.limit
    ):
        choices = search.ranked(choices)
        lines = []
        for o in choices:
            rate = o.for_role("price")
            require(rate)
            k = rate.field("price")
            unit = " per " + k.split("_per_")[-1].replace("_", " ") if "_per_" in k else ""
            lines.append(f"{title(o)} costs {money(o.price(), o.currency(data))}{unit}")
        require(lines)
        return reply(". ".join(lines))
    if req.has("functional|working|operational|available|which|list|show"):
        return reply("Yes. " + ", ".join(sorted(title(o) for o in choices)))
    return None
