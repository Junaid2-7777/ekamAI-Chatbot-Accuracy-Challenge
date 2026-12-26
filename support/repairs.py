"""Public serviceability, device-specific cover, stocked parts and repair bills."""

import re

from support import baskets, ledger, policy, relevance, retail, time_math
from support.dialogue import Frame
from support.evidence import number, one, qty, reply, require, text
from support.language import mobile_product, noun, tokens
from support.market import add_sites, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within

_SERVICED = ("is_serviced", "service_supported", "is_repairable")
_FAMILY = ("device_family", "device_type", "product_family")
_LIST = ledger.money_fields("list_price retail_price price mrp")
_PART = ("part_name", "component_name", "spare_name")
_FITS = ("fits_family", "compatible_family", "device_family")
_DEDUCTIBLE = ledger.money_fields("deductible deductible_amount excess_amount")
_WAIVER = ("labour_waiver", "labor_waiver", "waives_labour", "labour_waived")
_LABOUR = ledger.money_fields("base_labour base_labor labour_charge labor_charge")
_EXTRA = ledger.money_fields("express_surcharge rush_surcharge")
_PLAN = ("plan_name", "cover_name", "coverage_name")
_QUOTE = ledger.money_fields("quote quoted_amount estimate quoted_price")
_FINAL = ledger.money_fields("final_charge final_amount final_bill")
_BOOKED = ("booked_at_planned", "planned_at", "appointment_datetime", "scheduled_at")
_ACTUAL = ("booked_at_actual", "actual_at", "actual_start", "actual_appointment_time")
_ALLOW = {
    noun(w)
    for w in """
device model brand repair serviced serviceable servicing repairable repair service supported get done
spare part stock desk center shop hub city panel total pack pricing currently s available any there
plan coverage cover insurance deductible labour labor waiver waive waived claims year per max current
base express extra fee plus cost optional standard quote required work replacement charge
""".split()
}


def _device(s):
    return s.kind == "offer" and s.fields.keys() & set(_SERVICED) and s.fields.keys() & set(_LIST)


def _part(s):
    return (
        s.kind == "offer"
        and s.fields.keys() & set(_PART)
        and s.candidates("price")
        and s.candidates("stock")
    )


def _plan(s):
    return s.kind == "offer" and s.fields.keys() & set(_DEDUCTIBLE) and s.fields.keys() & set(_PLAN)


def supported(data):
    return any(_device(s) or _plan(s) for s in data.shapes.values())


def references(req, refs):
    if req.has("i had a service for|my service reference|my service was|my last service was"):
        return (one(req.codes),)
    if req.has(
        "booking|i had|booked|status|repair ref|appointment|claim|my|the repair|billed|was|paid|history|invoice|claim id|refund|order|bill|did i|when"
    ):
        return refs
    if req.has(
        "repair shops?|repair cent(?:re|er)s?|(?:get |do you )(?:a )?repair for|do you repair|can you repair|do you service|stock|price|serviced"
    ):
        return ()
    return refs


def _terms(data, req, plans):
    if not plans or not (
        req.has("deductible|claim limit|claims per year|which plans?|labou?r waiver|coverage plans?")
        or req.prior.topic == "cover"
    ):
        return None
    ix = Index()
    for i, r in enumerate(plans):
        ix.add(i, "cover", r.pick(*_PLAN))
        ix.add(i, "cover", r.get("code"), exact=True)
        ix.add(i, "family", r.pick(*_FAMILY))
    current, _ = ix.search(req, Frame())
    if not current and (req.prior.topic != "cover" or not req.short):
        return None
    start = Frame("cover") if current else req.frame("cover", "list")
    hits, frame = ix.search(req, start)
    require(hits and not list(relevance.unbound(data, req, hits, _ALLOW)))
    require(
        not req.has(
            "no deductible|under|less|most|minimum|maximum price|lowest|cheapest|without|before|after|renew|not|doesn t|instead of"
        )
    )
    matched = [r for i, r in enumerate(plans) if all(i in hit.values for hit in hits.values())]
    lines = []
    for r in matched:
        name = text(r.pick(*_PLAN))
        if not policy.current_rule(data, r):
            if len(matched) == 1:
                return reply(name + " is not currently active"), frame
            continue
        line = f"{name} has a deductible of {ledger.price_of(r, data, _DEDUCTIBLE)}"
        if r.has(*_WAIVER):
            flag = r.pick(*_WAIVER)
            require(isinstance(flag, bool))
            line += ", " + ("includes" if flag else "does not include") + " a labour waiver"
        else:
            require(not req.has("waive|waiver|labou?r"))
        if r.has("max_claims_per_year"):
            maximum = number(r.pick("max_claims_per_year"))
            require(maximum >= 0 and maximum == int(maximum))
            line += f" and allows up to {qty(maximum)} claim{'s' if maximum != 1 else ''} a year"
        else:
            require(not req.has("claims?"))
        lines.append(line)
    require(lines)
    return reply(". ".join(sorted(lines))), frame


def _labour(data, req):
    rows = [r for r in data.rows("offer") if r.has(*_LABOUR) and r.has("service_kind", "repair_type")]
    if not rows or not req.has("labou?r|express|surcharge"):
        return None
    ix = Index()
    for i, r in enumerate(rows):
        ix.add(i, "family", r.pick(*_FAMILY))
        ix.add(i, "task", r.pick("service_kind", "repair_type"))
    hits, frame = ix.search(req, req.frame("repair_rate", "price"))
    require(hits and not list(relevance.unbound(data, req, hits, _ALLOW)))
    require(
        not req.has(
            r"not|except|without|under|cheapest|after|waive|waived|waiver|claim|parts?|discount|\d+"
        )
    )
    choices = [r for i, r in enumerate(rows) if all(i in h.values for h in hits.values())]
    lines = []
    for r in choices:
        title = (
            text(r.pick(*_FAMILY)) + " " + text(r.pick("service_kind", "repair_type")).replace("_", " ")
        )
        if not r.active():
            if len(choices) == 1:
                return reply(f"{title} is not currently offered"), frame
            continue
        charge = ledger.price_of(r, data, _LABOUR)
        line = f"{title} has a labour charge of {charge}"
        if req.has("express|surcharge"):
            extra = ledger.price_of(r, data, _EXTRA)
            line += f". With the express surcharge of {extra} the labour total is {charge.add(extra)}"
        lines.append(line)
    require(lines)
    return reply(". ".join(sorted(lines))), frame


def _devices(data, req, products):
    ix = Index()
    for i, r in enumerate(products):
        ix.add(i, "device", r.get("name"))
        for fragment in tokens(str(r.get("name") or "")):
            if re.fullmatch(r"[a-z]{1,5}\d{1,5}[a-z]?", fragment):
                ix.add(i, "device", fragment, exact=True)
        ix.add(i, "device", r.get("code"), exact=True)
        ix.add(i, "family", r.pick(*_FAMILY))
        ix.add(i, "variant", r.pick("variant_label", "variant_name"))
    fresh, _ = ix.search(req, Frame())
    if not fresh and req.prior.topic != "devices":
        return None
    frame = Frame("devices") if fresh.keys() & {"device", "family"} else req.frame("devices", "price")
    hits, frame = ix.search(req, frame)
    require(hits and not list(relevance.unbound(data, req, hits, _ALLOW)))
    require(
        not req.has(
            "when|where|new|return|except|only if|will|discount|buy|sell|parts?|total|without|not|which plan|labou?r|fee|stock|service cost|repair price|cost (?:to|of) repair"
        )
    )
    active = req.has(
        "serviced|serviceable|repairable|supported|repairs?|service|servicing"
    ) or frame.get("serviced")
    if req.has("price|cost|how much|kitna") and req.has("repair|service"):
        require(req.has("list price|device price|product price"))
    if limits := bounds(req.q, bare=True):
        frame = frame.edit(budget=pack(limits))
    frame = frame.edit(serviced="yes" if active else None)
    candidates = [
        p for i, p in enumerate(products) if all(i in hit.values for hit in hits.values()) and p.active()
    ]
    require(candidates)
    if mobile_product(req.q):
        require(" ".join(tokens(str(one(candidates).get("name")))) in req.q)

    def price(p):
        return ledger.price_of(p, data, _LIST)

    def enabled(p):
        v = p.pick(*_SERVICED)
        require(isinstance(v, bool))
        return v

    if frame.get("budget") or req.operation in {"minimum", "maximum"}:
        require(len({price(p).currency for p in candidates}) == 1)
    in_budget = [p for p in candidates if within(price(p).value, unpack(frame.get("budget", "")))]
    matches = [p for p in in_budget if not active or enabled(p)]
    if not matches:
        if len(in_budget) == 1 and "device" in hits and active:
            return reply(f"No. {text(one(in_budget).get('name'))} is not serviced"), frame
        require(active and in_budget)
        return reply("None of the matching devices is serviced"), frame
    if req.has("any cheaper|anything cheaper|koi sasta"):
        current = one(matches)
        alternatives = [
            p
            for p in products
            if p.active()
            and p.pick(*_FAMILY) == current.pick(*_FAMILY)
            and price(p).currency == price(current).currency
            and price(p).value < price(current).value
        ]
        if not alternatives:
            return reply(
                f"No lower-priced model is listed in this family than {text(current.get('name'))} at {price(current)}"
            ), frame
        matches = alternatives
    elif req.operation in {"minimum", "maximum"}:
        target = (min if req.operation == "minimum" else max)(price(m).value for m in matches)
        matches = [p for p in matches if price(p).value == target]
    lines = []
    for product in matches:
        title = text(product.get("name"))
        variant = product.pick("variant_label", "variant_name")
        if variant:
            title += f" ({text(variant)})"
        lines.append(
            f"{title} has a list price of {price(product)} and is "
            + ("serviced" if enabled(product) else "not serviced")
        )
    return reply(". ".join(sorted(lines))), frame


def _parts(data, req, parts):
    if not parts:
        return None
    ix = Index()
    sites = data.rows("site")
    add_sites(ix, sites)
    ix.exclude_place_fragments(
        set(
            "repair service tablet smartphone laptop battery screen charging jack display electronics devices parts audio earphone".split()
        )
    )
    for i, r in enumerate(parts):
        ix.add(i, "subject", r.pick(*_PART))
        ix.add(i, "code", r.get("code"), exact=True)
        ix.add(i, "family", r.pick(*_FITS), exact=True)
    current, _ = ix.search(req, Frame())
    if (
        req.prior.topic != "parts"
        and req.prior.topic != "basket"
        and not current.keys() & {"subject", "code"}
    ):
        return None
    exact = any(" ".join(tokens(str(r.pick(*_PART)))) in req.q for r in parts)
    if (
        req.prior.topic == "devices"
        and not exact
        and not req.has("parts?|battery|stock|display|fan|panel|assembly|jack|keyboard")
    ):
        return None
    shelf = retail.Shelf(data, parts, sites, ix)
    if (
        req.prior.topic == "basket" or req.has("price|total|cost|how much|kitna|tax|vat")
    ) and not req.has("available|stock|where|store|shop|city|location|service|repairs?|branch|desk"):
        if result := baskets.quote(shelf, req, current, lambda r: text(r.pick(*_PART))):
            answer, frame = result
            for line in baskets.prior_lines(frame):
                r = baskets.current(shelf, req, line)
                require(one(data.related(r, "site")).active())
            return answer, frame
    if not current.keys() & {"subject", "code"} and req.prior.topic != "parts":
        return None
    start = Frame("parts") if current.keys() & {"subject", "code"} else req.frame("parts", "stock")
    hits, frame = ix.search(req, start)
    require(not list(relevance.unbound(data, req, hits, _ALLOW)))
    require(
        not req.has(
            "why|how long|labou?r|claim|free|when|cheapest|fee|under|not|total|discount|after|including|plus|order me"
        )
    )
    matches = [
        r
        for i, r in enumerate(parts)
        if all(i in hits[k].values for k in hits.keys() & {"code", "family", "subject"})
    ]
    require(matches)
    places = [
        r
        for i, r in enumerate(sites)
        if all(i in hits[k].values for k in hits.keys() & {"place", "city"})
    ]
    require(places)
    stock = req.has("stock|available|left|how many|shop|where") or start.operation == "stock"
    lines = []
    for r in matches:
        location = one(data.related(r, "site"))
        if location not in places or not location.active():
            continue
        name = text(r.pick(*_PART))
        if not r.active():
            if len(matches) == 1:
                return reply(f"{name} is not orderable at {site_label(location)}"), frame
            continue
        units = number(r.get("stock"))
        require(units >= 0 and int(units) == units)
        if stock and len(matches) > 1 and not units and req.has("has|have|in stock"):
            continue
        line = f"{name} at {site_label(location)} costs {ledger.price_of(r, data, (r.field('price'),))} each"
        line += f" with {qty(units)} in stock" if units else " and is out of stock (0 units)"
        lines.append(line)
    if not lines:
        require(len(matches) == 1 and "subject" in hits and hits.keys() & {"place", "city"})
        return reply(
            f"No listing for {text(one(matches).pick(*_PART))} at the selected location. Current stock there is unknown"
        ), frame.switch("parts", "stock")
    return reply(". ".join(sorted(lines))), frame.switch("parts", "stock" if stock else "price")


def handset(data, req):
    return _devices(data, req, [r for r in data.rows("offer") if _device(r.shape)])


def resolve(data, req):
    if req.has(
        "my booking|cancel|delivery|address|phone|when|service history|return|policy|rules?|refund|exception|before|after|who|contact|manager|opening|closing|how do|how can"
    ):
        return None
    offers = data.rows("offer")
    parts = [r for r in offers if _part(r.shape)]
    plans = [r for r in offers if _plan(r.shape)]
    products = [r for r in offers if _device(r.shape)]
    if req.has("plan|deductible|waiver|claims?|cover") or (req.prior.topic == "cover" and req.short):
        if result := _terms(data, req, plans):
            return result
    if result := _labour(data, req):
        return result
    if req.has("serviced|do you repair|get a repair|serviceable|device price|model price"):
        return _devices(data, req, products)
    if result := _parts(data, req, parts):
        return result
    return _devices(data, req, products)


async def booking(conn, purchase):
    data, req, row = purchase.data, purchase.req, purchase.header
    if (
        not supported(data)
        or not row.has(*_FINAL)
        or not row.has("product_code", "device_code", "model_id", "product_id")
    ):
        return None
    if not req.has(
        "details?|status|bill|final|quote|estimate|charged|plan|labou?r|waive|parts?|items?|difference|total|actual|scheduled|late|return visit"
    ):
        return None
    require(
        not req.has(
            "when will|expected|ready|due|refund|who|why|waive it|pay now|paid|can i|can you|change|update|cancel|proof|tax|discount|address|when can|outstanding|approval"
        )
    )
    details = req.has("details?|items?|parts?")
    linked = data.related(row, "offer")
    product = one(r for r in linked if _device(r.shape))
    status = text(row.pick("claim_status", "booking_status", "status", "repair_status")).replace(
        "_", " "
    )
    lines = [f"{purchase.title} for {text(product.get('name'))} is {status}"]
    if details or req.has("actual|scheduled|late|return visit"):
        planned = row.pick(*_BOOKED)
        actual = row.pick(*_ACTUAL)
        if req.has("actual|late"):
            require(actual)
        if planned:
            lines.append("Scheduled for " + ledger.render_date(data, planned))
        if actual:
            lines.append(
                "Actual visit "
                + ledger.render_date(data, actual)
                + (f" ({time_math.punctuality(planned, actual)})" if planned else "")
            )
        if req.has("return visit"):
            flag = row.pick("is_return_visit")
            require(isinstance(flag, bool))
            lines.append("This is a return visit" if flag else "This is not a return visit")
    if details or req.has("plan|labou?r|waive"):
        plan = one(p for p in linked if _plan(p.shape))
        require(plan.pick(*_FAMILY) == product.pick(*_FAMILY))
        clause = f"The plan is {text(plan.pick(*_PLAN))}"
        if req.has("labou?r|waive"):
            flag = plan.pick(*_WAIVER)
            require(isinstance(flag, bool))
            clause += (
                ". It includes a labour waiver" if flag else ". It does not include a labour waiver"
            )
        lines.append(clause)
    if details:
        await data.children(conn, [row], "line")
        items = []
        for line in purchase.lines():
            item = one(p for p in data.related(line, "offer") if _part(p.shape))
            items.append(f"{qty(number(line.get('quantity')))} × {text(item.pick(*_PART))}")
        require(items or not req.has("parts?|items?"))
        if items:
            lines.append("Parts listed are " + ", ".join(sorted(items)))
    final = ledger.price_of(row, data, _FINAL)
    if req.has("quote|estimate|difference") or (details and row.has(*_QUOTE)):
        quote = ledger.price_of(row, data, _QUOTE)
        lines.append(f"Quoted amount {quote}")
        require(final.currency == quote.currency)
        if req.has("difference"):
            delta = final.value - quote.value
            lines.append(
                f"Difference {ledger.Amount(abs(delta), final.currency)} "
                + ("higher" if delta > 0 else "lower" if delta < 0 else "(same)")
            )
    lines.append(f"Recorded final charge {final}")
    return reply(". ".join(lines))
