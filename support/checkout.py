"""Quotes for additions to a shopping list and spend-based delivery terms.

Store only the user's item selectors and requested quantities. Reconstruct
every line at the current price, including when computing the shortfall.
An order's recorded shipping charge is handled separately by records.
"""

import re
from dataclasses import dataclass, replace
from decimal import Decimal

from support import baskets, faq, policy, relevance, terms, thresholds
from support.dialogue import Frame
from support.evidence import Missing, money, number, one, reply, require, text
from support.language import Limit, as_number, noun, parse
from support.market import Search
from support.ranges import bounds

_SIMPLE = set(
    """
a an is my that if you i me us was does do will would free cost costs charge charges fee fees for of all it this
and at to my the or much more get eligible qualify enough reach need spend add delivery shipping ship standard
order orders basket cart amount items total grand value comes come worth stuff over under above below than be
before discount after just online threshold minimum min exactly rupees rupee rs inr usd eur gbp dollars dollar
do yes buy buying can we what happens how s with much short am far away from still there that please
kitna kitne ka lagega lagegi milega milegi kya hai aur hoga h ya toh agar mujhe pe par se cross hota hoti ho bane came
""".split()
)
_COST = r"(?:free (?:standard )?(?:shipping|delivery)|(?:ship|ships|delivered|delivery|shipping) (?:is )?free)"
_MONEY = r"(?:₹|inr|rs\.?|usd|gbp|eur|£|€|\$)"
_BELOW = re.compile(
    rf"orders? (?:below|under|less than) {_MONEY}\s*([\d,.]+) (?:incur|incurs|have|attract) (?:a )?(?:flat |standard )?(?:shipping|delivery) (?:fee|charge) of {_MONEY}\s*([\d,.]+)(?: per order)?\.?",
    re.I,
)
_ALWAYS = re.compile(
    r"(?i)\b(?:not free|never|unless|not available|not eligible|no free|unavailable|do not|may|might|sometimes|occasionally|only for|premium|express|international|surcharge)\b"
)


@dataclass(frozen=True)
class Shipping:
    currency: str
    minimum: Limit
    clauses: str
    fee: Decimal | None = None
    exact_boundary: bool = True


def _currency(clause):
    names = {
        "₹": "INR",
        "RS": "INR",
        "RS.": "INR",
        "RUPEES": "INR",
        "RUPEE": "INR",
        "€": "EUR",
        "£": "GBP",
    }
    # A dollar sign alone doesn't select between AUD, CAD and USD.
    raw = re.findall(r"(?:₹|€|£|\b(?:INR|USD|EUR|GBP|rupees?|Rs\.?)\b)", clause, re.I)
    return {names.get(s.upper(), s.upper()) for s in raw}


def _shipping(data):
    matches = []
    below = []
    units = set()
    for r in data.rows("rule"):
        raw = str(r.get("body") or "")
        if not re.search(r"\b(?:shipping|delivery|ships?|delivered)\b", raw, re.I):
            continue
        if not (
            re.search(_COST, raw, re.I) or re.search(r"\b(?:charge|fee|cost|waive\w*)\b", raw, re.I)
        ):
            continue
        if not policy.current_rule(data, r):
            continue
        require(faq.allowed(r) and r.pick("is_enforced", "is_applicable") is not False)
        body = policy.clause_text(r)
        scope = r.pick("applies_to", "applicability")
        rendered = (
            "For " + text(scope, 72).replace("_", " ") + " — " + body
            if scope and str(scope).lower() not in {"all", "*", "general"}
            else body
        )
        units.update(_currency(body))
        if re.search(_COST, raw, re.I):
            require(not _ALWAYS.search(raw))
            # Test the monetary guard in the free clause itself. A later
            # unrelated cutoff (weight, radius, special service) cannot win.
            first = re.split(r"[;!?]|\.\s+(?=[A-Z])", raw)[0]
            require(re.search(_COST, first, re.I))
            normalized = re.sub(
                r"([\d,]+(?:\.\d+)?)\s+(inr|usd|gbp|eur|rupees?)\b", r"\2 \1", first, flags=re.I
            )
            normalized = re.sub(r"\brupees?\b", "INR", normalized, flags=re.I)
            require(len(re.findall(policy._AMOUNT, normalized, re.I)) == 1)
            _, op, value = policy._guard(normalized, Decimal(0))
            require(op in {"over", "at least"})
            for field in ("threshold_amount", "threshold_value", "min_amount", "minimum_amount"):
                if r.pick(field) is not None:
                    require(value == number(r.pick(field)))
            matches.append((Limit("gt" if op == "over" else "ge", value), rendered))
        elif m := _BELOW.fullmatch(raw):
            below.append((policy._amount(m[1]), policy._amount(m[2]), rendered))
        else:
            return None
    if not (matches or below):
        return None
    if c := data.currency():
        units.add(c)
    unit = one(units)
    settings = {number(x) for x in terms.values(data, "shipping")}
    fee = None
    if matches:
        guard, description = one(matches)
        require(not settings or settings == {guard.amount})
        if below:
            limit, fee, extra = one(below)
            require(limit == guard.amount)
            description = description.rstrip(".") + ". " + extra
    else:
        limit, fee, description = one(below)
        if not settings:
            return None
        require(settings == {limit})
        # A below-only fee and the same free threshold agree strictly
        # above it. The equality case still needs an explicit rule.
        guard = Limit("gt", limit)
        description = (
            description.rstrip(".") + f". The listed free delivery threshold is {money(limit, unit)}"
        )
    require(guard.amount >= 0)
    return Shipping(unit, guard, description, fee, bool(matches))


def _decision(spend, minimum):
    k, v = spend.op, spend.amount
    if k == "eq":
        return minimum.accepts(v)
    if k in {"gt", "ge"}:
        require(v > minimum.amount or (v == minimum.amount and (k == "gt" or minimum.op == "ge")))
        return True
    if k in {"lt", "le"}:
        require(v < minimum.amount or (v == minimum.amount and (k == "lt" or minimum.op == "gt")))
        return False
    raise Missing()


def _render(rule, spend, *, gap=False):
    if not rule.exact_boundary:
        require(spend.amount != rule.minimum.amount or spend.op in {"gt", "lt"})
        require(not gap)
    ok = _decision(spend, rule.minimum)
    amount = money(spend.amount, rule.currency)
    relation = {"eq": "", "gt": "over ", "ge": "at least ", "lt": "under ", "le": "at most "}[spend.op]
    label = "meets" if ok else "does not meet"
    result = f"{relation.capitalize()}{amount} {label} the minimum for free delivery"
    if not ok and rule.fee is not None and (spend.amount < rule.minimum.amount or spend.op == "lt"):
        result += f". The listed fee is {money(rule.fee, rule.currency)}"
    if gap:
        require(spend.op == "eq")
        if ok:
            result += ". No extra spend is needed for that minimum"
        else:
            delta = rule.minimum.amount - spend.amount
            if rule.minimum.op == "gt":
                result += f". Increase the order by more than {money(delta, rule.currency)}"
            else:
                result += f". You need {money(delta, rule.currency)} more"
    return result + ". " + rule.clauses


def _explicit(req):
    numbers = [v for w in req.parts if (v := as_number(w)) is not None]
    if not numbers:
        return None
    value = one(numbers)
    limits = bounds(req.q, bare=True)
    if limits:
        limit = one(limits).limit
        require(value == limit.amount)
        return limit
    require(not req.has("over|above|under|below|than"))
    return Limit("eq", value)


def _line(data, frame):
    require(frame.topic == "catalog" and not frame.get("budget") and not frame.get("ranked"))
    search = Search.bind(data, parse("price", frame))
    require(search.subjects and not search.hits.keys() & {"city", "place"})
    require(all(" | " not in h.utterance for h in search.hits.values()))
    item = one(search.select())
    require(all(s.active() for s in search.at_sites(item)))
    unit = item.currency(data)
    require(unit)
    n = search.count
    cost = item.price()
    require(0 <= cost and 0 < n <= 100000)
    return (
        unit,
        cost * n,
        f"{search.describe(item)}. {n} × {money(cost, unit)} = {money(n * cost, unit)}",
    )


def _frames(frame):
    if frame.topic == "catalog":
        return [frame]
    require(frame.topic == "checkout")
    return [
        Frame("catalog", "total", tuple((k[2:], v) for k, v in frame.slots if k.startswith(f"{i}_")))
        for i in range(int(frame.get("lines")))
    ]


def _total(data, frames):
    require(1 <= len(frames) <= 5)
    items = [_line(data, f) for f in frames]
    unit = one({item[0] for item in items})
    price = sum(item[1] for item in items)
    return unit, price, ". ".join(item[2] for item in items)


def _add(data, req):
    frames = _frames(req.prior)
    # Bind the new product independently. Only explicit selectors are
    # carried into the combined quote. Never attach it to a customer order.
    raw = re.sub(r"^(?:and |also )?(?:add|plus|include) ", "", req.q)
    raw = re.sub(r" (?:also|too|as well|to that)$", "", raw)
    new = Search.bind(data, parse("i want " + raw, Frame()))
    require(new.subjects and not new.limit)
    require(not list(relevance.leftover(new, {noun(x) for x in "add total also too".split()})))
    frames.append(new.frame)
    return _combine(data, req, frames)


def _combine(data, req, frames):
    unit, price, details = _total(data, frames)
    thresholds.currency_check(req, unit)
    frame = Frame("checkout", "total").edit(lines=len(frames))
    for i, f in enumerate(frames):
        frame = frame.edit(
            **{
                f"{i}_{k}": v
                for k, v in f.slots
                if k.startswith("match_") or k in {"quantity", "label_size", "label_unit"}
            }
        )
    require(_total(data, _frames(frame)) == (unit, price, details))
    return reply(details + ". Combined subtotal " + money(price, unit)), frame


def _cart(data, req):
    """Bind independently quantified names. Do not share one item's size,
    price or quantity with its neighbour in a compound question.
    """
    if (
        not req.has("and|aur|plus")
        or not req.has("total|subtotal|cost|how much|kitna|together|altogether|pay")
        or req.has(
            "stock|shipping|delivery|gst|tax|vat|with|without|remaining|before|after|discount|includes?|bought|purchase|one of|each of|or|extra|difference|buying again|under|over|already|was|did|change|instead|plus tax|additional"
        )
        or not any(
            s.kind == "offer" and "product_name" in s.fields and "unit_price" in s.fields
            for s in data.shapes.values()
        )
    ):
        return None
    pieces = re.split(r" (?:and|aur|plus) ", req.q)
    require(len(pieces) <= 6)
    if len(pieces) < 2:
        return None
    pieces[0] = re.sub(
        r"^(?:(?:what is|what s|the|sum|how much|would|will|do|i|we|if|want|buy|get|cost|pay|for|a|total|subtotal|cost of|of|agar|main|koi|mujhe) )+",
        "",
        pieces[0],
    )
    lead = r"^(\d+|one|two|three|four|five|six|seven|eight|nine|ten|ek|teen|chaar|paanch) (.+)"
    if not all(re.match(lead, p) for p in pieces):
        return None
    require(2 <= len(pieces) <= 5)
    frames = []
    for p in pieces:
        count, phrase = re.match(lead, p).groups()
        v = as_number(count)
        require(v and 1 <= v <= 10000 and int(v) == v)
        scoped = Search.bind(data, parse("i want " + phrase, Frame()))
        require(
            not scoped.limit
            and not scoped.frame.get("quantity")
            and scoped.subjects & {"subject", "code"}
        )
        require(
            not list(
                relevance.leftover(
                    scoped,
                    {
                        "le",
                        "lu",
                        "toh",
                        "to",
                        "dono",
                        "hoga",
                        "lagega",
                        "milake",
                        "together",
                        "altogether",
                        "subtotal",
                        "agar",
                        "koi",
                        "aayega",
                    },
                )
            )
        )
        require(
            all(
                as_number(w) is None or any(i in h.positions for h in scoped.hits.values())
                for i, w in enumerate(scoped.req.parts)
            )
        )
        item = one(scoped.select())
        require(
            len(item.rows) == 1
            and item.rows[0].has("unit_price")
            and item.rows[0].has("product_name")
            and item.active()
        )
        require(all(site.active() for site in scoped.at_sites(item)))
        require(
            not item.rows[0].has(
                "minimum_order",
                "min_quantity",
                "min_order_qty",
                "price_per_kg",
                "pack_price",
                "sale_unit",
                "sell_unit",
                "billing_unit",
            )
        )
        frames.append(scoped.frame.edit(quantity=int(v)))
    return _combine(data, req, frames)


def quote(data, req):
    if cart := _cart(data, req):
        return cart
    prior = req.prior
    if (
        prior.topic in {"catalog", "checkout"}
        and prior.operation in {"price", "total", "delivery_fee"}
        and re.match(r"^(?:(?:and|also) )?(?:add|plus|include) ", req.q)
        and not req.has(
            "more|tax|gst|vat|discount|address|my|cart|now|order|coupon|to it|delivery|shipping"
        )
    ):
        return _add(data, req)
    if (
        prior.topic == "checkout"
        and req.has("total|subtotal|final|vat|gst|tax")
        and not req.has("delivery|shipping")
    ):
        require(
            all(
                re.fullmatch(
                    r"and|the|a|new|combined|now|how|much|both|kitna|hua|hoga|in|is|s|of|with|including|add|before|without|after|pre|at|on|to|plus|it|that|those|this|would|be|please|what|amount|cost|price|final|total|subtotal|tax|gst|vat|percent|\d+(?:\.\d+)?",
                    s,
                )
                for s in req.parts
            )
        )
        require(
            not req.has(r"\d+") or (req.has("tax|gst|vat") and ("%" in req.raw or req.has("percent")))
        )
        unit, price, details = _total(data, _frames(prior))
        tail, frame = baskets.tax_quote(data, req, prior, price, unit)
        return reply(details + ". Combined subtotal " + money(price, unit) + "." + tail), frame
    continuing = prior.operation in {"delivery_fee", "shipping"} and prior.topic in {
        "catalog",
        "checkout",
        "delivery_quote",
        "terms",
    }
    freight = req.has("delivery|shipping|ship") and req.has("free|charge|cost|fee|kitna|charges|fees")
    if not (freight or continuing or req.has("worth of stuff")):
        return None
    if not all(w in _SIMPLE or as_number(w) is not None for w in req.parts):
        return None
    if req.has("after discount") or (req.has("how much is delivery") and not req.has("if|total|order")):
        return None
    spend = _explicit(req)
    gap = req.has("how much more|short|reach|how far|how much .*add")
    if not spend and not (
        prior.topic in {"catalog", "checkout"} or (prior.topic == "delivery_quote" and gap)
    ):
        return None
    if not spend and not (freight or gap):
        return None
    if prior.topic == "checkout" and prior.get("tax") and not spend:
        raise Missing()
    rule = _shipping(data)
    if not rule:
        return None
    thresholds.currency_check(req, rule.currency)
    if spend:
        frame = Frame("delivery_quote", "shipping").edit(rel=spend.op, spend=spend.amount)
    elif prior.topic == "delivery_quote":
        spend = Limit(prior.get("rel"), number(prior.get("spend")))
        frame = prior
    else:
        unit, price, _ = _total(data, _frames(prior))
        require(unit == rule.currency)
        spend = Limit("eq", price)
        frame = replace(prior, operation="delivery_fee")
    return reply(_render(rule, spend, gap=gap)), frame
