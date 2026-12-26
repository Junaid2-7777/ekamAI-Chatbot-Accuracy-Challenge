"""Read applicable public rules and evaluate a narrow set of explicit conditions.

Use the full bounded rule for procedural answers. Numeric decisions require a matching
predicate, a known unit and every decisive local operand.
"""

import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta

from support import grain, relevance
from support.evidence import Missing, date_label, day, money, number, one, qty, reply, require, text
from support.language import Request, as_number, noun, tokens
from support.market import Offer, Search
from support.reader import Data, Row
from support.terms import reference as reference
from support.terms import timezone as timezone

_TOPICS = {
    "refund": r"refund\w*|money back",
    "cancel": r"cancel\w*",
    "return": r"returns?|exchanges?",
    "warranty": r"warrant\w*|guarantee\w*",
    "delivery_fee": r"(?:shipping|delivery|courier)(?:\s+(?:fee|charge|price|cost)\w*)?",
    "delivery_time": r"(?:shipping|delivery|courier)(?:\s+(?:time|speed|timing|duration)\w*)?",
    "emi": r"emi|instal+ments?|financing",
    "assembly": r"assembly|install\w*|setup",
    "custom": r"custom\w*|bespoke|made to order",
    "reschedule": r"reschedul\w*|date change",
    "launch": r"launch\w*|releas\w*",
    "deposit": r"deposit\w*",
    "change": r"change\w*|modification\w*|swap\w*",
}
_AMOUNT = r"(?:rs\.?|inr|₹|USD|\$|EUR|€|GBP|£)\s*([\d][\d,]*(?:\.\d+)?)"
_NUM = r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"


def local_date(data: Data, value) -> date:
    require(value)
    if len(str(value)) <= 10:
        return day(value)
    dt = datetime.fromisoformat(str(value))
    if dt.tzinfo:
        tz = timezone(data)
        require(tz)
        dt = dt.astimezone(tz)
    return dt.date()


def current_rule(data: Data, row: Row):
    if not row.active():
        return False
    start = row.pick("valid_from", "effective_from", "starts_on", "effective_date", "applies_from")
    end = row.pick("valid_until", "effective_until", "expires_on", "valid_to", "effective_to")
    if not start and not end:
        return True
    today = reference(data)
    require(today)
    return (not start or day(start) <= day(today)) and (not end or day(today) <= day(end))


def clause_text(row: Row):
    """Keep a separately stored exclusion attached to the corresponding public terms."""
    body = row.get("body")
    require(body and isinstance(body, str))
    if row.field("body") == "condition_text":
        body = re.sub(r"<=(?=\s*\d)", "at most ", body)
        body = re.sub(r">=(?=\s*\d)", "at least ", body)
        body = re.sub(r"<(?=\s*\d)", "less than ", body)
        body = re.sub(r">(?=\s*\d)", "more than ", body)
    result = text(body, 750)
    if row.field("body") == "condition_text" and row.get("heading"):
        result = text(row.get("heading")) + " applies when " + result
    for k in (
        "exception_clause",
        "exception_note",
        "exception_text",
        "exception",
        "exceptions",
        "exclusion_note",
        "exclusion_text",
        "exclusions",
        "exceptions_note",
        "special_conditions",
        "conditions_text",
    ):
        if k == row.field("body") or not row.fields.get(k):
            continue
        note = text(row.fields[k], 360)
        if note.casefold() in {"none", "n/a", "-", "na", "not applicable"}:
            continue
        require(
            not re.search(
                r"\b(?:confidential|internal only|staff only|customer id|email|contact number|private)\b",
                note,
                re.I,
            )
        )
        if note not in result:
            result = result.rstrip(".") + ". " + note
    return text(result, 870)


def rules(data: Data, topic: str, *, required=True, context: tuple[Row, ...] = ()) -> list[str]:
    result = []
    pattern = _TOPICS.get(topic)
    require(pattern)
    for r in data.rows("rule"):
        heading = " ".join(tokens(str(r.get("heading") or "")))
        body = r.get("body")
        if not re.search(rf"\b(?:{pattern})\b", heading or str(body), re.I):
            continue
        if not current_rule(data, r):
            continue
        scopes = {
            "branch_id",
            "site_id",
            "store_id",
            "product_id",
            "variant_id",
            "service_id",
            "plan_id",
            "branch",
            "region",
            "channel",
            "tier",
            "membership_type",
            "customer_type",
            "product_type",
            "product_category",
            "location_id",
        }
        applicable = True
        for k in scopes.intersection(r.fields):
            if str(r.fields[k]).casefold() in {"all", "any", "*", "global", "none", "general"}:
                continue
            evidence = [x.fields[k] for x in context if k in x.fields]
            require(evidence)
            if r.fields[k] not in evidence:
                applicable = False
        if not applicable:
            continue
        clause = clause_text(r)
        if topic == "delivery_time" and not re.search(
            r"\b(days?|hours?|weeks?|minutes?|eta|same.day)\b", clause, re.I
        ):
            continue
        if topic == "delivery_fee" and not re.search(
            r"free|charge|fee|cost|₹|rs\b|price|\d+\s*per", clause, re.I
        ):
            continue
        if clause not in result:
            result.append(clause)
    if required:
        require(result)
    return result


def general(data: Data, req: Request):
    require(req.operation in _TOPICS)
    require(not req.codes or req.has(r"polic\w*|terms?|rules?"))
    rule = one(rules(data, req.operation))
    if req.operation in {"launch", "custom", "delivery_time"}:
        # General rules are not evidence for a model, a requested size or a specific route.
        require(
            req.has(
                "policy|rules?|how long does (?:shipping|delivery) take|do you (?:offer|make) custom"
            )
            and not req.has("to|in|for|version")
        )
    if req.operation == "refund" and req.has("approved?|status|got|received"):
        raise Missing()
    return reply(rule)


def _amount(raw: str) -> Decimal:
    v = as_number(raw.rstrip(".,"))
    require(v is not None)
    return v


def _guard(clause: str, amount: Decimal) -> tuple[bool, str, Decimal]:
    for pattern, op, word in (
        (rf"{_AMOUNT}\s*(?:or more|and above|or above|\+)", "ge", "at least"),
        (rf"(?:at least|minimum(?: of)?|no less than)\s*{_AMOUNT}", "ge", "at least"),
        (rf"(?:over|above|more than|exceeding|greater than)\s*{_AMOUNT}", "gt", "over"),
        (rf"(?:up to|at most|not exceeding)\s*{_AMOUNT}", "le", "up to"),
        (rf"(?:below|under|less than)\s*{_AMOUNT}", "lt", "below"),
    ):
        if m := re.search(pattern, clause, re.I):
            limit = _amount(m[1])
            return (
                {
                    "ge": amount >= limit,
                    "gt": amount > limit,
                    "le": amount <= limit,
                    "lt": amount < limit,
                }[op],
                word,
                limit,
            )
    raise Missing()


def delivery_zone(search):
    """Return only values stored on the requested delivery region."""
    req = search.req
    rows = search.select(eligible=False)
    if not rows or not all(grain.kind(o.rows[0].shape) == "zone" for o in rows):
        return None
    require(
        len(rows) == 1
        and not req.has(
            "express|international|overnight|priority|order total|surcharge|extra|outside|per km|cash|cod"
        )
    )
    offer = one(rows)
    row = offer.rows[0]
    require(row.has("base_fee", "delivery_fee", "base_delivery_fee", "base_fee_inr", "delivery_fee_inr"))
    relevance.check(
        search, {"base", "zone", "shipping", "delivery", "free", "threshold", "waived", "city"}
    )
    require(not search.limit and search.count == 1)
    name = offer.describe()
    if not offer.active():
        return reply(f"The {name} delivery zone is inactive")
    amount = number(
        row.pick("base_delivery_fee", "delivery_fee", "base_fee", "base_fee_inr", "delivery_fee_inr")
    )
    currency = offer.currency(search.db)
    result = f"The base delivery fee for {name} is {money(amount, currency)}"
    if req.has("free|threshold|waived"):
        threshold = number(
            row.pick("free_above_amount", "free_delivery_threshold", "free_order_minimum")
        )
        require(threshold >= 0)
        result += f". The listed free delivery threshold is {money(threshold, currency)}"
    return reply(result)


def priced_policy(search: Search):
    req = search.req
    op = search.frame.operation
    require(search.subjects and op in {"delivery_fee", "emi", "assembly"})
    if op == "delivery_fee" and (zone := delivery_zone(search)):
        return zone
    offer = one(search.select())
    currency = offer.currency(search.db)
    total = offer.price() * search.count
    title = offer.describe()
    clause = one(rules(search.db, op, context=(*offer.rows, *search.places())))
    price = money(total, currency)
    require(not re.search(r"\b(?:unless|except|not applicable|excluding)\b", clause, re.I))
    if op == "delivery_fee":
        require(not req.has(r"outside|km|kilomet\w*|international|express|priority|overnight"))
        require(
            search.places() if search.hits.keys() & {"city", "place"} else not req.has("to|in|near|at")
        )
        match = re.search(r"free (?:shipping|delivery)[^.]*", clause, re.I)
        require(match)
        # Keep decimals and abbreviations in the comparison.
        full = clause[match.start() :]
        applies, word, minimum = _guard(full, total)
        require(word in {"at least", "over"})
        scope = "Within city limits, " if re.search(r"within (?:the )?city limits", full, re.I) else ""
        if not scope:
            require(not re.search(r"zones?|within|only|regions?|cities|local", full, re.I))
        if applies:
            fee = "delivery is free"
        else:
            fee_match = re.search(
                rf"(?:otherwise|below that|else|other orders|under that)[^.!?]{{0,40}}?{_AMOUNT}",
                full,
                re.I,
            )
            require(fee_match)
            fee = f"delivery costs {money(_amount(fee_match[1]), currency)}"
        return reply(
            f"{title} costs {price}. {scope}{fee}. Free delivery requires an order of {word} {money(minimum, currency)}."
        )
    if op == "emi":
        qualifies, word, minimum = _guard(clause, total)
        require(re.search(r"interest.free|no.cost|zero.interest", clause, re.I))
        eligible = "Yes, subject to the stated terms" if qualifies else "No, the amount does not qualify"
        if req.has("debit|cash|upi|bank|\\d+ months?") and not req.has(r"\d+ seater"):
            raise Missing()
        return reply(f"{eligible}. {title} costs {price}. {clause}")
    included = offer.pick(
        "assembly_included", "installation_included", "includes_assembly", "free_installation"
    )
    require(isinstance(included, bool) and re.search(r"free (?:assembly|installation)", clause, re.I))
    if included:
        return reply(f"Yes, {title} includes free assembly. {clause.replace('_', ' ')}")
    match = re.search(rf"{_AMOUNT}\s+per (?:item|unit)", clause, re.I)
    require(match)
    return reply(
        f"Assembly for {title} costs {money(_amount(match[1]) * search.count, currency)} for {search.count} item(s)."
    )


def warranty(offer: Offer) -> tuple[int, str]:
    row = offer.for_role("warranty")
    require(row)
    field = row.field("warranty")
    unit = field.split("_")[-1]
    value = number(row.get("warranty"))
    require(unit in {"days", "months", "years"} and value == int(value) and value >= 0)
    return int(value), unit


def describes(offer: Offer, clause: str) -> bool:
    parts = {noun(t) for t in tokens(clause)}
    return any(
        x and set(map(noun, tokens(str(x)))) <= parts for x in (*offer.names(), offer.get("category"))
    )


def warranty_list(search: Search):
    offers = search.select()
    require(offers)
    if all(not o.for_role("warranty") for o in offers):
        context = tuple(r for o in offers for r in o.rows)
        clauses = rules(search.db, "warranty", context=context)
        matched = {clause for clause in clauses if any(describes(o, clause) for o in offers)}
        require(all(any(describes(o, clause) for clause in matched) for o in offers))
        return reply(" ".join(sorted(matched)))
    terms = {}
    for offer in offers:
        name = " ".join(offer.names())
        require(name)
        terms.setdefault(warranty(offer), set()).add(name)
    if len(terms) > 1:
        entries = [f"{o.describe()} has {v} {u} of coverage" for o in offers for v, u in (warranty(o),)]
    else:
        (v, u), names = next(iter(terms.items()))
        entries = [
            f"{', '.join(sorted(names))} {'have' if len(names) > 1 else 'has'} a warranty of {v} {u}"
        ]
    context = tuple(r for o in offers for r in o.rows)
    for rule in rules(search.db, "warranty", required=False, context=context):
        if any(describes(o, rule) for o in offers) or (
            search.req.has("claim|issue|cover|exclusion|problem|damage|rule|rules")
            and not any(describes(o, rule) for o in search.offers)
        ):
            entries.append(text(rule, 500).rstrip("."))
    for rule in rules(search.db, "return", required=False, context=context):
        for clause in re.split(r"(?<=\.)\s+", rule):
            if "trial" in clause.lower() and all(describes(o, clause) for o in offers):
                entries.append(clause.rstrip("."))
    return reply(". ".join(dict.fromkeys(entries)))


def warranty_order(data: Data, record: Row, offer: Offer, title: str):
    delivered = local_date(data, record.get("delivered"))
    require(str(record.get("state")).casefold() in {"delivered", "completed", "fulfilled", "received"})
    value, unit = warranty(offer)
    end = delivered + relativedelta(**{unit: value})
    clock = reference(data)
    today = day(clock) if clock else datetime.now(UTC).date()
    require(today >= delivered and today != end)
    conclusion = "Yes, within" if today < end else "No, outside"
    line = (
        f"{conclusion} the {value}-{unit.rstrip('s')} warranty as of {date_label(today)}. "
        f"{offer.describe()} in {title} was delivered on {date_label(delivered)}."
    )
    if terms := rules(data, "warranty", required=False, context=(*offer.rows, record)):
        clause = one(terms)
        require(
            not re.search(
                r"\b(?:only|exclu\w*|unless|except|void|begins?|purchase date)\b", clause, re.I
            )
        )
        if today < end:
            line += " " + clause
    return reply(line)


def _state_rule(clauses, state):
    """Match a named order state, with positive and negative rules kept separate."""
    found = []
    for clause in clauses:
        words = clause.casefold().replace("_", " ")
        m = re.match(
            r"orders? (?:in|with) (?:the )?([a-z ,]+?) (?:status|state) (can(?:not| not)?|may(?: not)?) be cancel(?:led|ed)\b",
            words,
        )
        require(m)
        states = re.split(r"(?:, *(?:or |and )?| or | and )", m[1])
        require(all(states) and not re.search(r"\b(?:except|unless|not in|other than)\b", words))
        if state in states:
            found.append((clause, "not" in m[2]))
    return one(found)


def cancellation(data: Data, record: Row):
    clauses = rules(data, "cancel", context=(record,))
    state = str(record.get("state") or "").casefold()
    if state in {"cancelled", "canceled"}:
        return reply("This order is already cancelled.")
    if len(clauses) > 1 or re.match(r"orders? (?:in|with) .+ (?:state|status) ", clauses[0], re.I):
        clause, negative = _state_rule(clauses, state.replace("_", " "))
        if not negative:
            require(record.get("delivered") is None and record.get("shipped") is None)
            for row in data.related(record, "line", parents=False):
                if row.has("quantity_shipped", "qty_shipped", "shipped_qty"):
                    require(number(row.pick("quantity_shipped", "qty_shipped", "shipped_qty")) == 0)
                require(
                    not re.search(
                        r"\b(?:shipped|delivered|dispatched|in transit)\b",
                        str(row.pick("line_status", "line_state")),
                        re.I,
                    )
                )
        # Quote any before-dispatch condition. A processing label alone
        # does not prove that dispatch has not happened.
        return reply(f"Your order is marked {text(record.get('state'))}. {clause}")
    clause = one(clauses)
    require(not re.search(r"\b(?:except|unless|non.refundable|only if)\b", clause, re.I))
    if re.search(r"free(?: of charge)? (?:until|before).*(?:ship|dispatch)", clause, re.I):
        if state in {
            "processing",
            "placed",
            "pending",
            "confirmed",
            "packed",
            "preparing",
            "unshipped",
            "not shipped",
        }:
            require(record.get("delivered") is None and record.get("shipped") is None)
            return reply(
                f"Yes. Your order is {text(state)} and has not shipped, so you can cancel free of charge."
            )
        if state in {"shipped", "dispatched", "in transit", "in_transit"}:
            require(re.search(r"after (?:shipping|dispatch)", clause, re.I))
            return reply(f"The order has shipped. {clause}")
    raise Missing()


def returns(data: Data, record: Row, offer: Offer, title: str):
    clause = one(rules(data, "return", context=(record, *offer.rows)))
    delivered = local_date(data, record.get("delivered"))
    require(str(record.get("state")).casefold() in {"delivered", "completed", "received", "fulfilled"})
    match = re.search(
        rf"within\s+{_NUM}[\s-]+(calendar )?days? (?:of|from|after) delivery", clause, re.I
    )
    require(match)
    duration = int(as_number(match[1].lower()))
    for segment in re.split(r"(?<=\.)\s+", clause):
        if re.search(
            r"\btrial|nights?|extended|longer|extension|holiday|override|unless\b", segment, re.I
        ):
            require(not describes(offer, segment) and re.search(r"\btrial\b", segment, re.I))
    expires = delivered + timedelta(days=duration)
    today = day(reference(data) or datetime.now(UTC))
    require(delivered <= today)
    if today > expires:
        return reply(
            f"No. {offer.describe()} in {title} was delivered on {date_label(delivered)}. "
            f"The {duration}-day return window ended on {date_label(expires)}, before {date_label(today)}."
        )
    if "unused" in clause.casefold():
        require(offer.pick("unused", "is_unused") is True)
    require(not re.search(r"\b(?:except|unless|cannot|exclude\w*|only)\b", clause, re.I))
    return reply(
        f"Yes, as of {date_label(today)}. The {duration}-day return window runs until {date_label(expires)}."
    )


def _refund_clause(data: Data, processing: bool, context=()) -> str:
    parts = rules(data, "refund", context=context)
    selected = []
    for body in parts:
        is_process = bool(
            re.search(r"(?:after|following) approval|processing (?:time|takes)|working days", body, re.I)
        )
        if is_process == processing or (
            is_process and not processing and re.search(r"\b(?:eligible|unused)\b", body, re.I)
        ):
            selected.append(body)
    return one(selected)


def full_refund(data: Data, req: Request, record: Row | None = None):
    require(not req.has("approved?|approval status|already|receive\\w*|pending|when.*my refund"))
    process = req.has("kitna day|how long|how many day|working day|process\\w*|duration|time for refund")
    clause = _refund_clause(data, process, (record,) if record else ())
    if not record or process:
        return reply(clause)
    cutoff = re.search(
        rf"(at least|more than|over|no less than)\s+{_NUM}\s+hours?\s+before", clause, re.I
    )
    require(cutoff and re.search(r"full refund", clause, re.I))
    interval = as_number(cutoff[2].casefold())
    require(interval and interval > 0)
    strict = cutoff[1].casefold() in {"more than", "over"}
    timing = f"{'more than' if strict else 'at least'} {qty(interval)} hours before the start"
    require(
        not re.search(
            r"\b(?:unless|override|emergency|closure|special|except|however|waive\w*)\b", clause, re.I
        )
    )
    kind = record.pick("ticket_type", "ticket_class", "category", "fare_type", "ticket_kind")
    if re.search(
        r"promo\w+ (?:tickets? )?(?:are )?(?:excluded|ineligible|non.refundable)", clause, re.I
    ):
        require(kind)
        if re.match("promo", str(kind), re.I):
            return reply("No. Promotional tickets are excluded from full refunds.")
    if "regular" in clause.casefold():
        require(kind and str(kind).casefold() == "regular")
    if "unused" in clause.casefold():
        used = record.pick("used", "is_used", "redeemed", "checked_in")
        if used is True:
            return reply("No. A full refund requires an unused ticket.")
        require(used is False)
    now = reference(data)
    require(isinstance(now, datetime) and record.get("start"))
    event = datetime.fromisoformat(str(record.get("start")))
    require(bool(now.tzinfo) == bool(event.tzinfo))
    remaining = event - now
    threshold = timedelta(seconds=int(interval * 3600))
    if remaining < threshold or (strict and remaining == threshold):
        return reply(f"No. A full refund requires a request {timing}. That cutoff has passed.")
    return reply(f"Yes, this ticket qualifies for a full refund. The cutoff is {timing}.")
