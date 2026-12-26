"""Accessory compatibility and service terms for a family of products."""

import re

from support import faq, ledger, policy, relevance, terms, thresholds
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun
from support.market import site_label
from support.matching import Index

_ACCESSORY = ("accessory_title", "accessory_name")
_FITS = (
    "fits_family_code",
    "fits_family_id",
    "compatible_family_code",
    "fits_product_id",
    "compatible_model_id",
)
_RATE = ledger.money_fields("unit_charge unit_price accessory_price price")
_ALLOW = {
    noun(w)
    for w in """
fit fits compatible compatibility offered works go with pair this those match matches accessories accessory family
what included include free assembly bought service hub store outlet from included charge bike job labour labor
adjustment gearing repair invoice order same purchase delivery should standard threshold does will work includes
adult children kids bicycle bicycles yes paying
""".split()
}


def _rules(data, subject):
    for r in data.rows("rule"):
        if (
            r.get("body")
            and faq.allowed(r)
            and re.search(rf"\b(?:{subject})\b", str(r.get("heading") or r.get("body")), re.I)
            and policy.current_rule(data, r)
        ):
            yield policy.clause_text(r)


def _service(data, req, components, ix):
    if req.has(
        "last|paid|charged|job number|already|booking status|waive|waived|refund|code|previous|billed"
    ):
        return None
    unit = data.currency()
    thresholds.currency_check(req, unit)
    if req.has("labour|labor") and not req.has("free"):
        if not terms.values(data, "service_price"):
            return None
        # A transaction-specific job is not a public tariff. Do not borrow
        # any other customer's paid price even if their repair sounds similar.
        require(not list(relevance.unbound(data, req, {}, _ALLOW)) and not req.has(r"\d+"))
        rate = number(one(terms.values(data, "service_price")))
        return reply(
            f"The standard service fee is {money(rate, unit)}. A separate rate for that specific work is not listed"
        ), Frame("service_fee", "price")
    clauses = list(_rules(data, "service(?: fee)?|labou?r"))
    if not clauses:
        return None
    clause = one(clauses)
    if not req.has("free|threshold|qualify|eligible|order|invoice|what if"):
        return None
    if not re.search(r"\bservice (?:job )?is free\b", clause, re.I):
        return None
    require(not re.search(r"\b(?:unless|exclude\w*|except|only for|members?)\b", clause, re.I))
    _, op, cutoff = policy._guard(clause, 0)
    require(op in {"at least", "over"})
    settings = {number(k) for k in terms.values(data, "service_minimum")}
    require(not settings or settings == {cutoff})
    require(not re.search(r"₹|INR\b", clause, re.I) or unit == "INR")
    amount = None
    prefix = ""
    if req.has("that|it|this") and req.prior.topic == "accessory":
        hits, frame = ix.search(req, req.prior)
        item = one(r for i, r in enumerate(components) if i in hits["accessory"].values)
        require(item.active())
        p = ledger.price_of(item, data, _RATE)
        require(p.currency == unit)
        amount = p.value * number(frame.get("quantity", 1))
        prefix = "The accessories alone total "
    elif req.has(r"\d+"):
        amount = one(v for t in req.parts if (v := as_number(t)) is not None)
        require(req.has("order|invoice|inr|rs|rupees") and not req.has("units|items|jobs|off|percent"))
        if req.has("less|below|under|above|over|more|at least"):
            require(
                not req.has("less|under|below")
                and amount >= cutoff
                and (op == "at least" or amount > cutoff or req.has("above|over"))
            )
            amount = None
            prefix = "Yes, that meets the spend requirement. "
    if amount is not None:
        ok, _, _ = policy._guard(clause, amount)
        label = "meets" if ok else "does not meet"
        prefix += f"{money(amount, unit)}, which {label} the threshold. "
    return reply(prefix + clause), Frame("service_fee", "threshold")


def resolve(data, req):
    components = [r for r in data.rows("component") if r.has(*_ACCESSORY) and r.has(*_FITS)]
    ix = Index()
    for i, r in enumerate(components):
        ix.add(i, "accessory", r.pick(*_ACCESSORY), exact=True)
        ix.add(i, "accessory", r.get("code"), exact=True)
    if (req.has("service") and req.has("free|labour|labor|invoice|threshold")) or (
        req.prior.topic == "service_fee" and (req.short or req.has("what if|if my (?:order|invoice)"))
    ):
        if result := _service(data, req, components, ix):
            return result
    if not components:
        return None
    present, _ = ix.search(req, Frame())
    fits = req.has("fit|fits|compatible|go with|work with")
    if not (present or (req.prior.topic == "accessory" and (fits or req.has("price|total|how much")))):
        return None
    if req.has(
        "cancel|refund|order|install|deliver|shipping|in stock|together|discount|warranty|available in|tomorrow|change|next|book|hold|reserve|above|under|below|expensive|cheapest|except|other than"
    ):
        return None
    frame = Frame("accessory", "price") if present and not fits else req.frame("accessory", "price")
    if fits:
        for i, r in enumerate(data.rows("offer")):
            ix.add(i, "family", r.get("name"), exact=True)
            ix.add(i, "family", r.get("code"), exact=True)
    hits, frame = ix.search(req, frame)
    require("accessory" in hits and not list(relevance.unbound(data, req, hits, _ALLOW)))
    item = components[one(hits["accessory"].values)]
    title = text(item.pick(*_ACCESSORY))
    if not item.active():
        return reply(f"{title} is currently unavailable"), frame
    if fits:
        parent = one(data.related(item, "offer"))
        product = text(parent.get("name"))
        if "family" in hits:
            match = one(data.rows("offer")[i] for i in hits["family"].values)
            if match is not parent:
                require(match.shape == parent.shape)
                return reply(
                    f"{title} is listed for {product}. Compatibility with {text(match.get('name'))} is not confirmed"
                ), frame
        return reply(f"{title} fits {product}"), frame
    count = number(frame.get("quantity", 1))
    given = [
        v
        for i, t in enumerate(req.parts)
        if i not in hits["accessory"].positions and (v := as_number(t)) is not None
    ]
    if given:
        count = one(given)
        require(0 < count <= 10000 and int(count) == count)
        frame = frame.edit(quantity=count)
    p = ledger.price_of(item, data, _RATE)
    thresholds.currency_check(req, p.currency)
    body = f"{title} costs {p} each"
    if count != 1:
        body += f". {qty(count)} × {p} = {money(p.value * count, p.currency)}"
    return reply(body), frame


def assembly(search):
    if not any(s.has("is_service_hub", "service_hub") for s in search.sites):
        return None
    clauses = list(_rules(search.db, "assembly|installation"))
    if not clauses:
        return None
    clause = one(clauses)
    m = re.fullmatch(
        r"assembly is included only for (.+?) bought at a service hub outlet\.?", clause, re.I
    )
    if not m or not search.req.has("included|free|policy"):
        return None
    require(not list(relevance.leftover(search, _ALLOW)))
    place = one(search.places())
    require(place.active() and search.hits.keys() & {"place", "city"})
    hub = place.pick("is_service_hub", "service_hub")
    require(isinstance(hub, bool))
    if not hub:
        return reply(f"No. {site_label(place)} is not a service hub. {clause}")
    require(m[1].casefold() in search.req.q and search.select())
    return reply(f"{site_label(place)} is a service hub. {clause}")
