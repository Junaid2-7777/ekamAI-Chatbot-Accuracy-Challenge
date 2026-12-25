"""Recurring service plans, public coverage and a subscriber's reference-scoped events."""

import re
from datetime import UTC, datetime
from decimal import Decimal

from support import grain, ledger, policy, relevance
from support.dialogue import Frame
from support.evidence import date_label, day, money, number, one, qty, reply, require, text
from support.language import Limit, boundary
from support.market import Search, add_sites
from support.matching import Index
from support.structure import label, parts
from support.timetable import date_expression, requested_date

_RATE = (
    "base_monthly_fee",
    "monthly_cost",
    "monthly_rate",
    "monthly_fee",
    "monthly_price",
    "monthly_rent",
)
_INSTALL = ("installation_charge", "installation_cost", "installation_fee", "setup_cost", "setup_fee")
_CAP = (
    "monthly_gb_cap",
    "data_cap_gb",
    "monthly_data_gb",
    "monthly_limit_gb",
    "monthly_cap_gb",
    "data_allowance_gb",
)
_SPEED = ("downstream_mbps", "speed_mbps", "download_mbps", "download_speed_mbps", "bandwidth_mbps")


def _supports(s):
    return (
        s.kind == "offer"
        and grain.kind(s) == "plan"
        and s.fields.keys() & set(_RATE)
        and s.fields.keys() & set(_CAP + _SPEED)
    )


def _zone(row):
    return row.get("name") or row.pick("locality", "area_name", "zone_name")


def _coverage(data, req):
    zones = [r for r in data.rows("site") if "zone" in ledger.names(r) and r.field("enabled")]
    if not zones or not (req.has("zones?") or req.prior.topic == "coverage"):
        return None
    if req.has("plans?|install\\w*|price|cost|speed|data|gb|fees?|rate|membership") or (
        req.prior.topic == "catalog" and req.has("it|that one|its|the same")
    ):
        return None
    idx = Index()
    add_sites(idx, zones)
    frame = req.prior.switch("coverage", "list")
    hits, frame = idx.search(req, frame)
    s = Search(data, req, [], zones, hits, frame, None, 1)
    if not hits and not req.has("all|which|list|show"):
        return None
    relevance.check(
        s, {"zone", "connection", "enabled", "inactive", "operational", "service", "coverage", "covered"}
    )
    places = s.places()
    require(places)
    active = [r for r in places if r.active()]

    def describe(r):
        name = text(_zone(r))
        if city := r.get("city"):
            name += f" in {text(city)}"
        if code := r.get("code"):
            name += f" ({text(code)})"
        return name + (" is active" if r.active() else " is inactive")

    if req.has("inactive|disabled"):
        rows = [r for r in places if not r.active()]
    elif req.has("active|enabled|operational|connection|available"):
        rows = active
    else:
        rows = places
    prefix = ("Yes. " if rows else "No. ") if req.has("is|any|kya|hai") else ""
    if not rows and not prefix:
        prefix = "No matching zones. "
    return reply(prefix + ". ".join(sorted(describe(r) for r in rows or places))), frame


def _bound(q, unit):
    pattern = (
        r"\b((?:(?:more than|less than|under|below|above|at least|at most|over|up to) )?(\d[\d,]*(?:\.\d+)?) "
        + unit
        + r"(?: or more| or less| and above| or above| or below)?)\b"
    )
    found = list(re.finditer(pattern, q))
    if not found:
        return None, q
    m = one(found)
    limit = boundary(m[1].replace(" " + unit, "")) or Limit("eq", number(m[2].replace(",", "")))
    return limit, q[: m.start()] + " " + q[m.end() :]


def _plan_search(data, req):
    found = Search.bind(data, req)
    has_name = bool(found.hits.keys() & {"subject", "code", "category"})
    zone = bool(req.has("zone|zones") or found.hits.keys() & {"place", "city"})
    if req.has("it|its|this|that|that one|these|those|uska|iska") and not has_name:
        require(req.prior.topic == "catalog" and req.prior.get("plan_filter"))
    require(has_name or req.has("plans?|options?|list|show|which|any") or req.prior.get("plan_filter"))
    require(
        not req.has(
            "left|remaining|unused|rollover|balance|already|usage|used|tax|waiv\\w*|discount|paid|including gst|charges after|international|roaming|annual|after|cheapest|highest|fastest|contract"
        )
    )
    relevance.check(
        found,
        set(
            "how connection setup install installation internet charge monthly month first including plus fast speed downstream download mbps gb cap data limit allowed allow allowance each provide first package take zone s service active availability introductory include".split()
        ),
    )
    speed, other = _bound(req.q, "mbps")
    cap, other = _bound(other, "gb")
    price = boundary(other)
    if has_name and any(h.positions for k, h in found.hits.items() if k in {"subject", "code"}):
        found.frame = found.frame.edit(plan_filter=None)
    previous = found.frame.get("plan_filter")
    limits = [price, speed, cap]
    if not any(limits) and previous:
        limits = [
            Limit(pair.split("/")[0], number(pair.split("/")[1])) if pair else None
            for pair in previous.split("|")
        ]
    elif any(limits):
        found.frame = found.frame.edit(
            plan_filter="|".join(f"{term.op}/{term.amount}" if term else "" for term in limits)
        )
    choices = [o for o in found.select() if _supports(o.rows[0].shape)]
    require(choices)
    if zone:
        require(all(found.at_sites(o) for o in choices))
        choices = [o for o in choices if all(s.active() for s in found.at_sites(o))]
        require(choices)
    for limit, keys in zip(limits, (_RATE, _SPEED, _CAP), strict=True):
        if limit:
            choices = [o for o in choices if limit.accepts(number(o.pick(*keys)))]
    if not choices:
        return reply("No matching plans meet those limits"), found.frame
    first = req.has("first month|initial month|month one|1st month")
    setup = req.has("installation|setup|install")
    monthly = (
        first
        or bool(limits[0])
        or req.has("monthly fee|monthly cost|per month|monthly rate|monthly price|each month")
    )
    quota = req.has("data|cap|allowance|gb|quota|unlimited")
    rate = req.has("fast|speed|mbps|downstream|download")
    require(not first or setup)
    if not any((monthly, rate, quota, setup)):
        monthly = True
    if req.has("it|its|that one|this one|uska|iska"):
        require(len(choices) == 1)
    result = []
    for o in choices:
        terms = []
        unit = o.currency(data)
        if quota:
            if o.pick("unlimited_data", "is_unlimited") is True:
                require(o.pick(*_CAP) is None)
                terms.append("unlimited data")
            else:
                require(not req.has("no data|unlimited|uncapped"))
                v = number(o.pick(*_CAP))
                require(v >= 0)
                terms.append(f"a monthly data cap of {qty(v)} GB")
        if rate:
            v = number(o.pick(*_SPEED))
            require(v > 0)
            terms.append(f"a download speed of {qty(v)} Mbps")
        if monthly:
            cost = number(o.pick(*_RATE))
            terms.append(f"{money(cost, unit)} per month")
        if setup:
            extra = number(o.pick(*_INSTALL))
            terms.append(f"installation of {money(extra, unit)}")
            if first:
                terms.append(f"a first month total of {money(cost + extra, unit)} for those two charges")
        result.append(f"{found.describe(o)} — " + ", ".join(terms))
    return reply(". ".join(sorted(result))), found.frame


def plans(data, req):
    if not any(_supports(s) for s in data.shapes.values()):
        return None
    if scoped := _coverage(data, req):
        return scoped
    if req.has("policy|rules?|conditions?|terms?|waiver policy|documents?"):
        return None
    if req.has(
        r"\w*mbps|install\w*|setup|data|month\w*|download|upload|speed|fast|gb|internet|cap|unlimited"
    ) or (req.prior.topic == "catalog" and req.has("available|zone|there|it")):
        return _plan_search(data, req)
    return None


def _billing(order, rows):
    req, data = order.req, order.data
    date = requested_date(req, Frame(), data)
    bills = [
        r
        for r in rows
        if r.has("txn_date", "billing_date", "transaction_date")
        and r.has("amount_billed", "billed_amount")
    ]
    if date:
        bills = [r for r in bills if day(r.pick("txn_date", "billing_date", "transaction_date")) == date]
    bill = one(bills)
    at = date_label(bill.pick("txn_date", "billing_date", "transaction_date"))
    status = text(bill.pick("payment_status", "billing_status", "txn_status", "status"))
    billed = number(bill.pick("amount_billed", "billed_amount"))
    paid = number(bill.pick("amount_paid", "paid_amount"))
    require(0 <= paid <= billed)
    if status.lower() in {"paid", "settled"}:
        require(paid == billed)
    if status.lower() in {"unpaid", "failed", "void", "cancelled"}:
        require(not paid)
    unit = data.currency(bill, order.header)
    require(
        not req.has("unpaid")
        or status.lower() in {"unpaid", "overdue", "pending", "partially paid", "partially_paid"}
    )
    pending = billed - paid
    name = bill.pick("txn_id", "transaction_ref", "bill_number")
    title = f"Transaction {text(name)}" if name else "The bill"
    return reply(
        f"{order.title}. {title} on {at} — {status}. Billed {money(billed, unit)}, paid {money(paid, unit)}, difference {money(pending, unit)}"
    )


def _outage(order, rows):
    req, data = order.req, order.data
    expression = date_expression(req)
    previous = order.frame.get("outage_day")
    at = requested_date(req, Frame().edit(date=previous), data)
    outages = [r for r in rows if "outage" in ledger.names(r)]
    if at:
        outages = [
            r for r in outages if policy.local_date(data, r.pick("actual_start", "started_at")) == at
        ]
    event = one(outages)
    raw = event.pick("actual_start", "started_at")
    end = event.pick("resolved_at", "actual_end")
    require(raw and end)
    a, b = datetime.fromisoformat(str(raw)), datetime.fromisoformat(str(end))
    require(bool(a.tzinfo) == bool(b.tzinfo))
    if a.tzinfo:
        a, b = a.astimezone(UTC), b.astimezone(UTC)
    elapsed = Decimal(str((b - a).total_seconds())) / 3600
    require(elapsed >= 0 and elapsed == elapsed.quantize(Decimal("0.0001")))
    duration = qty(elapsed) + " hour" + ("" if elapsed == 1 else "s")
    if req.has("credit|compensation"):
        require(not req.has("credited|issued|approved|paid|already|received|apply|amount|how much"))
        rows = [
            r
            for r in data.rows("rule")
            if policy.current_rule(data, r)
            and re.search(r"\boutages?\b", str(r.get("body")), re.I)
            and re.search(r"\bcredit\b", str(r.get("body")), re.I)
        ]
        clause = policy.clause_text(one(rows))
        m = re.search(
            r"outages? (exceeding|over|of at least|longer than|of more than) (\d+(?:\.\d+)?) hours?",
            clause,
            re.I,
        )
        require(
            m
            and not re.search(
                r"except|unless|only|excluding|subject to|if |within|scheduled", clause, re.I
            )
        )
        enough = elapsed >= number(m[2]) if m[1].lower() == "of at least" else elapsed > number(m[2])
        return reply(
            f"{'Yes' if enough else 'No'}. The outage lasted {duration} and {'meets' if enough else 'does not meet'} the duration requirement. {clause}"
        )
    require(not req.has("planned|scheduled|how many|all|compensation|why|next|currently|future"))
    cause = text(event.pick("cause", "outage_type", "cause_category"))
    name = text(event.pick("ticket_id", "ticket_code", "outage_id"))
    order.frame = order.frame.edit(outage_day=expression or previous)
    return reply(
        f"{order.title}. Outage {name} — {cause}. From {ledger.render_date(data, raw)} to {ledger.render_date(data, end)} ({duration})"
    )


async def report(conn, order):
    h, req, data = order.header, order.req, order.data
    if h.kind != "order" or "subscription" not in parts(label(h.shape.relation.name)):
        return None
    if not (h.has("sub_id", "subscription_id", "subscription_ref") and h.has("plan_id", "plan_code")):
        return None
    require(
        not req.has(
            "customer|subscriber name|who|other user|email|credentials|phone|address|restore|resume|when will|why|change|pay now|account|method|mode|refund|bank|card|visa|remaining data|how much data|usage|future"
        )
    )
    if req.has("what plan|which plan|plan name|what subscription|plan is"):
        plan = one(data.related(h, "offer"))
        label_value = text(plan.get("name"))
        rate = number(plan.pick(*_RATE))
        terms = f"{label_value} at {money(rate, data.currency(plan))} per month"
        if cycle := h.pick("billing_cycle", "billing_period"):
            terms += f" with {text(cycle)} billing"
        if status := h.get("state"):
            terms += f". Subscription status is {text(status)}"
        return reply(f"{order.title}. {terms}")
    if req.has("outage|downtime|credit|compensation"):
        await data.children(conn, [h], "event")
        return _outage(order, data.related(h, "event", parents=False))
    if req.has("bill|billed|paid|pending|unpaid|payment|transaction|pay"):
        require(
            not req.has(
                "all|previous|last|most recent|latest|every|together|combined|notice|waiver|due date|when is|how many|which month"
            )
        )
        await data.children(conn, [h], "event")
        return _billing(order, data.related(h, "event", parents=False))
    return None
