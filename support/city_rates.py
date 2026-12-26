"""Quoted base rates, regional multipliers and estimates, separate from actual charges."""

from support import ranges, terms
from support.dialogue import Frame
from support.evidence import date_label, day, money, number, one, qty, reply, require, text
from support.language import as_number, normalize
from support.matching import Index
from support.reader import Data
from support.relevance import unbound

_FACTOR = ("multiplier", "price_multiplier", "regional_multiplier", "rate_multiplier", "city_multiplier")
_CITY = ("city_name", "city", "service_city", "municipality", "city_code")
_TIME = (
    "est_duration_mins",
    "estimated_duration_minutes",
    "estimated_minutes",
    "duration_mins",
    "est_minutes",
    "service_duration_minutes",
    "duration_minutes",
)
_DESC = (
    "model_description",
    "service_title",
    "service_name",
    "model_name",
    "item_name",
    "product_name",
    "title",
)
_BASE = ("base_rate", "base_price", "base_charge", "base_fee", "listed_price", "standard_rate")
_COVER = ("coverage_type", "coverage", "warranty_type", "guarantee_type", "cover_type")
_VOID = ("is_void", "voided", "is_voided", "void")
_END = ("expiry_date", "expires_on", "warranty_end", "end_date", "valid_until")
_GRAMMAR = "s install installation servicing estimate estimated long duration time base standard city local multiplier factor region charge service listed total take kitna kya uska koi ho hota laga lagake wale batao rate they one current currently right active in available still model only repair".split()


def supported(data):
    return any(s.kind == "local_price" and s.fields.keys() & set(_FACTOR) for s in data.shapes.values())


def _name(row):
    name = text(row.pick(*_DESC) or row.get("name"))
    category = row.get("category")
    if category and normalize(text(category)) not in normalize(name):
        name += " " + text(category)
    return name


def _valid(row, data):
    start = row.pick("valid_from", "starts_on", "effective_from")
    end = row.pick("valid_until", "ends_on", "effective_to", "valid_to")
    if not start and not end:
        return row.active()
    today = day(terms.reference(data))
    return row.active() and (not start or day(start) <= today) and (not end or today <= day(end))


def _catalog(data):
    # Index a service once even when it has many city prices or no price in
    # one city. Availability of the city itself is an independent question.
    prices = [p for p in data.rows("local_price") if p.has(*_FACTOR) and p.has(*_CITY)]
    oids = {
        e.parent
        for e in data.edges
        if data.shapes[e.child].kind == "local_price"
        and data.shapes[e.child].fields.keys() & set(_FACTOR)
    }
    services = [r for r in data.rows("offer") if r.oid in oids and r.has(*_BASE)]
    require(services and prices)
    index = Index()
    for i, r in enumerate(services):
        index.add(i, "model", _name(r).removesuffix(" " + str(r.get("category"))))
        index.add(i, "model", r.get("code"), exact=True)
        index.add(i, "brand", r.pick("brand_family", "brand_name", "brand"))
        category = r.get("category")
        index.add(i, "kind", category)
        if category and normalize(text(category)) == "installation":
            index.add(i, "kind", "install")
    for i, p in enumerate(prices):
        index.add(i, "city", p.pick(*_CITY), exact=True)
    return services, prices, index


def _quantity(req, hits):
    used = {pos for h in hits.values() for pos in h.positions}
    nums = [
        v
        for i, k in enumerate(req.parts)
        if i not in used and (v := as_number(k)) is not None and k != "one"
    ]
    if not nums:
        return None
    n = one(nums)
    require(n == int(n) and 1 <= n <= 500 and req.has("book|total|amount|want|cost|quote"))
    return n


def quote(data: Data, req):
    if req.has(
        "void|cancel|refund|guarantee|warranty|payment|booking|charged|payable|price policy|rules?|polic\\w*|appointment|receipt|scheduled|paid|discount|fee for changing"
    ):
        return None
    services, prices, index = _catalog(data)
    fresh, _ = index.search(req, Frame())
    frame = req.prior.switch("regional")
    if fresh.keys() & {"model", "brand"} and not req.has(
        "same|instead|too|aur|what about|how about|this|that"
    ):
        frame = Frame("regional")
    if not fresh and not frame.slots and not req.has("base|multiplier|city rates?|services"):
        return None
    hits, frame = index.search(req, frame)
    require(not list(unbound(data, req, hits, _GRAMMAR)))
    require(
        not req.has(
            "without|except|exclude|not|or|discount|why|commission|gst|tax|today|yesterday|tomorrow|next|past|schedule|opening|stock|seat|orders?|when|warranty|book me|can you|per day|what time|instead of"
        )
    )
    if req.has("installation|install|servicing"):
        require("kind" in hits or "model" in hits)
    selected = [
        s for i, s in enumerate(services) if all(i in h.values for k, h in hits.items() if k != "city")
    ]
    require(selected)
    active = [s for s in selected if _valid(s, data)]
    if not active:
        require(req.has("active|available|listed|offer"))
        return reply(
            "No active matching service is listed. " + _name(one(selected)) + " is marked inactive"
        ), frame
    durations = req.has("duration|how long|estimate|estimated|time|minutes?|kitna samay")
    location = "city" in hits
    if req.has("base") and "city" not in fresh:
        location = False
        frame = frame.edit(match_city=None)
    require(location or not (req.has("city|multiplier|local|factor") or durations))
    places = {}
    if location:
        all_prices = [prices[i] for i in hits["city"].values]
        city = one({text(p.pick(*_CITY)) for p in all_prices})
        for p in all_prices:
            if _valid(p, data):
                service = one(data.related(p, "offer"))
                require(service not in places)
                places[service] = p
    limits = ranges.bounds(req.q, bare=True)
    if limits:
        require(not durations)
        frame = frame.edit(limits=ranges.pack(limits), count=None)
    elif frame.get("limits"):
        limits = ranges.unpack(frame.get("limits"))
    elif count := _quantity(req, hits):
        frame = frame.edit(count=qty(count))
    n = number(frame.get("count", 1))
    require(n == 1 or len(active) == 1)
    currency = one({data.currency(r) for r in active})
    require(not req.has("inr|rs|rupee") or currency == "INR")
    require(not req.has("usd|dollar") or currency == "USD")
    results = []
    for r in active:
        base = number(r.pick(*_BASE))
        require(base >= 0)
        rate = base
        display = f"{_name(r)} has a base rate of {money(base, currency)}"
        if location:
            price = places.get(r)
            if price is None:
                continue
            require(data.currency(r, price) == currency)
            factor = number(price.pick(*_FACTOR))
            require(factor > 0)
            rate *= factor
            require(rate == round(rate, 2))
            display = f"{_name(r)} in {city} costs {money(base, currency)} × {qty(factor)} = {money(rate, currency)}"
            if durations:
                mins = number(price.pick(*_TIME))
                require(mins > 0)
                display += f". Estimated duration is {qty(mins)} minutes"
        if n != 1:
            display += f". For {qty(n)} the total is {money(n * rate, currency)}"
        if ranges.within(rate, limits):
            results.append((rate, display))
    if not results:
        if location and not any(r in places for r in active):
            require(len(active) == 1)
            return reply(f"No current {city} rate is listed for {_name(active[0])}"), frame
        require(limits)
        return reply("No active listed service matching those conditions meets that rate limit"), frame
    if req.operation in {"minimum", "maximum"}:
        best = (min if req.operation == "minimum" else max)(v for v, _ in results)
        results = [r for r in results if r[0] == best]
    return reply(". ".join(s for _, s in sorted(results))), frame.switch(
        "regional", "duration" if durations else "price"
    )


async def guarantee(conn, purchase):
    header, req, data = purchase.header, purchase.req, purchase.data
    if purchase.frame.operation != "warranty" and not req.has("guarantee|warranty"):
        return None
    edges = [
        e
        for e in data.edges
        if e.parent == header.oid
        and data.shapes[e.child].kind == "event"
        and data.shapes[e.child].fields.keys() & set(_COVER)
        and data.shapes[e.child].fields.keys() & set(_END)
    ]
    if not edges:
        return None
    require(
        not req.has(
            "why|how to|if|claim|refund|issue|extend|repair|replace|reason|who|pay|price|fee|charges?|cancellation|terms?|policy|rules?"
        )
    )
    edge = one(edges)
    await data.children(conn, [header], "event")
    records = [r for r in data.related(header, "event", parents=False) if r.oid == edge.child]
    if not records:
        require(edge.declared and edge.validated and not data.shapes[edge.child].relation.rls)
        return reply(f"No guarantee is recorded for {purchase.title}")
    lines = []
    for r in records:
        void = r.pick(*_VOID)
        require(type(void) is bool)
        expiry = day(r.pick(*_END))
        now = terms.reference(data)
        code = text(r.pick("guarantee_id", "warranty_id", "guarantee_ref", "warranty_code"))
        state = "void" if void else "not marked void"
        if now and not void and expiry < day(now):
            state = "expired"
        lines.append(
            f"Guarantee {code} for {text(r.pick(*_COVER))} is {state}. Listed expiry {date_label(expiry)}"
        )
    purchase.frame = purchase.frame.switch("record", "warranty")
    return reply(purchase.title + ". " + ". ".join(sorted(lines)))
