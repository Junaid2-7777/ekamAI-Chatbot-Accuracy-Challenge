"""Scoped transaction facts at their recorded grain, including child events.

Resolve only non-contact facts for exact caller-supplied references. Never infer
a receipt from today's catalog price or settlement from a booking's status.
"""

from datetime import datetime

from support import ledger
from support.evidence import Missing, day, money, number, one, qty, reply, require, text
from support.language import Request
from support.ledger import names, render_date
from support.structure import label, parts

_STAY_DATES = {
    "in": ("check_in_date", "checkin_date", "arrival_date"),
    "out": ("check_out_date", "checkout_date", "departure_date"),
}


def _stay(data, header, req):
    """A reservation date alone is not evidence of an arrival or departure."""
    if not (header.has(*_STAY_DATES["in"]) and header.has(*_STAY_DATES["out"])):
        return None
    which = [k for k in _STAY_DATES if req.has(rf"check(?:ed)? ?{k}")]
    if not which and req.has("dates|what date|which date|what days|which days|for when"):
        which = list(_STAY_DATES)
    length = req.has("nights?|how long|length of stay")
    guests = req.has("how many guests?|number of guests?|guest count|kitna guests?|party size")
    if not (which or length or guests) or req.has(
        r"cancel\w*|refund\w*|cutoff|charge\w*|booked on|policy"
    ):
        return None
    start, end = [header.pick(*fields) for fields in _STAY_DATES.values()]
    require(start and end and start <= end)
    parts = []
    if guests:
        n = number(header.get("party"))
        require(n > 0 and int(n) == n)
        parts.append(f"The booking is for {qty(n)} guest" + ("s" if n != 1 else ""))
    if length or len(which) == 2:
        require(
            not length
            or not req.has("actually|actual|did i stay|did we stay|spent|extended|remaining|add|extend")
        )
        n = (day(end) - day(start)).days
        require(
            n >= 0
            and (
                not header.has("nights", "number_of_nights", "num_nights")
                or number(header.pick("nights", "number_of_nights", "num_nights")) == n
            )
        )
        parts.append(f"The booked stay is {n} night" + ("s" if n != 1 else ""))
    for k in which:
        planned = header.pick(*_STAY_DATES[k])
        actual = header.pick(
            f"actual_check_{k}",
            f"actual_check{k}",
            f"actual_check_{k}_date",
            f"actual_check_{k}_at",
            f"checked_{k}_at",
            f"checked_{k}_on",
        )
        state = label(str(header.get("state") or ""))
        done = state in {"checked_out", "completed"} or (k == "in" and state == "checked_in")
        if req.has("actual|actually|did i|did we|what time did"):
            require(actual or (done and not req.has("actual|actually|time")))
        if req.has("what time|kitna time|kis time|time of") and len(str(actual)) <= 10:
            raise Missing()
        parts.append(f"Booked check-{k} date is {render_date(data, planned)}")
        if actual:
            require(state not in {"pending", "cancelled", "canceled"})
            parts.append(f"Recorded check-{k} was {render_date(data, actual)}")
    return parts


def times(data, header, events, req):
    kind = ""
    for event, pattern in [
        ("pickup", r"pick ?up|pick(?:ed)? up|collection|collected"),
        ("delivery", r"deliver\w*|drop ?off|arrival|received"),
        ("end", r"end\w*|finish\w*|check ?out|completion|completed"),
        ("start", r"start\w*|beg\w*|check ?in|arrival"),
    ]:
        if req.has(pattern):
            kind = event
            break
    if req.has("start time|planned start|actual start|check in time"):
        kind = "start"
    if not kind:
        return []
    planned = req.has("planned|scheduled|expected|promised|estimated|originally|supposed to")
    actual = req.has("actual|actually|real|really")
    time_question = req.has(r"when|time|at what|how late|date|kab|samay|delay|on time|early|late")
    if kind == "pickup" and not req.has(
        "how much|fee|charges?|where|location|price|cost|can i|change|reschedule|address"
    ):
        time_question |= req.has("status|state|pick ?up (?:for|of)|pick ?up$|and pick ?up")
    if not time_question and not (planned or actual):
        return []
    aliases = {
        "pickup": ("pickup", "pick_up", "collection", "collect", "picked_up"),
        "delivery": ("delivery", "delivered", "arrival", "dropoff", "drop_off", "receipt"),
        "end": ("end", "finish", "checkout", "check_out", "completion", "completed"),
        "start": ("start", "begin", "checkin", "check_in", "started"),
    }[kind]
    candidates = [
        r
        for r in events
        if label(
            str(
                r.pick(
                    "event_type",
                    "event_name",
                    "stage",
                    "step",
                    "activity_type",
                    "action_type",
                    "operation",
                    "step_name",
                    "milestone",
                    "event",
                    "action",
                    "kind",
                    "type",
                )
                or ""
            )
        )
        in aliases
    ]
    if candidates:
        row = one(candidates)
        fields = (
            "planned_at",
            "planned_time",
            "scheduled_at",
            "scheduled_time",
            "expected_at",
            "target_time",
            "planned_date",
            "estimated_at",
            "scheduled_date",
        )
        recorded = (
            "actual_at",
            "actual_time",
            "occurred_at",
            "actual_date",
            "executed_at",
            "completed_at",
            "event_at",
            "recorded_at",
            "happened_at",
        )
    else:
        row = header

        def keys(prefixes):
            return tuple(
                f"{p}_{k}{s}"
                for p in prefixes
                for k in aliases
                for s in ("", "_at", "_time", "_on", "_date", "_ts")
            )

        fields = keys(("planned", "scheduled", "expected", "estimated", "promised", "original"))
        fields += tuple(f"{k}_scheduled_for" for k in aliases)
        recorded_suffixes = tuple(f"{k}_completed_at" for k in aliases)
        recorded = (
            keys(("actual", "real"))
            + recorded_suffixes
            + tuple(f"{k}{s}" for k in aliases for s in ("_at", "_time", "_on", "_date"))
        )
        if kind == "delivery":
            # The full status renderer also validates dates against the header state.
            if not row.has(*keys(("planned", "actual"))) or not (planned or actual):
                return []
            fields += row.shape.candidates("promised")
            recorded += row.shape.candidates("delivered")
    if not row.has(*fields, *recorded):
        return []
    a, b = row.pick(*fields), row.pick(*recorded)
    out = []
    both = actual == planned or req.has(
        "delay|late|early|on time|difference|compared to|compared with|versus|vs"
    )
    if row.has(*fields) and (planned or both):
        require(a)
        out.append(f"Planned {kind} was {render_date(data, a)}")
    if row.has(*recorded) and (actual or both):
        if b:
            out.append(f"Actual {kind} was {render_date(data, b)}")
        else:
            out.append(f"No actual {kind} is recorded")
    if req.has("delay|late|early|on time|difference|compared to|compared with|versus|vs") and a and b:
        diff = datetime.fromisoformat(str(b)) - datetime.fromisoformat(str(a))
        minutes = number(diff.total_seconds()) / 60
        if minutes == 0:
            out.append("It was on time")
        else:
            unit = "minutes"
            if len(str(a)) == len(str(b)) == 10:
                minutes /= 1440
                unit = "days"
            out.append(f"It was {qty(abs(minutes))} {unit} {'late' if minutes > 0 else 'early'}")
    require(out)
    return out


def _details(data, header, req):
    parts = []
    if req.has("quoted") and req.has("day"):
        days = number(header.pick("quoted_days", "rental_days_quoted", "days_quoted"))
        require(days > 0 and days == int(days))
        parts.append(f"The quote was for {qty(days)} day{'s' if days != 1 else ''}")
    if req.has("energy|kwh|kilowatt hour"):
        energy = number(
            header.pick(
                "energy_kwh",
                "kwh",
                "energy_used_kwh",
                "kwh_consumed",
                "kwh_delivered",
                "consumption_kwh",
                "energy_delivered_kwh",
                "total_kwh",
            )
        )
        require(energy >= 0)
        parts.append(f"Energy delivered was {qty(energy)} kWh")
    if req.has("attendance"):
        x = number(header.pick("attendance_pct", "attendance_percent", "attendance_percentage"))
        require(0 <= x <= 100)
        parts.append(f"Attendance was {qty(x)}%")
    if req.has("how many adults|how many children|number of adults|number of children|adult and child"):
        for singular, k in [("adult", "adults"), ("child", "children")]:
            if header.has(k, singular + "_count", "num_" + k):
                v = number(header.pick(k, singular + "_count", "num_" + k))
                require(v >= 0 and v == int(v))
                parts.append(f"{qty(v)} {singular if v == 1 else k}")
    if req.has("how long|duration|elapsed") and header.has(
        "actual_start", "actual_start_time", "started_at"
    ):
        a = header.pick("actual_start", "actual_start_time", "started_at")
        b = header.pick("actual_end", "actual_end_time", "ended_at")
        require(a and b)
        v = number((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds()) / 60
        require(v >= 0)
        parts.append(f"The recorded duration is {qty(v)} minutes")
    return parts


def _public_ancestors(data, record):
    pending = [record]
    seen = set()
    while pending:
        row = pending.pop(0)
        for r in data.related(row, "offer"):
            if r not in seen:
                seen.add(r)
                require(len(seen) <= 10)
                pending.append(r)
                yield r


def site_requested(req):
    return req.has(
        r"was (?:that|my|the|this) (?:order|purchase|booking) from|se aa (?:raha|rahi|rha|rhi) hai"
    ) or req.has(
        r"(?:which|what|kis|kaun ?se|kaunsi|kaun si|kon se) (?:branch|location|outlet|store|shop|hub|station|site|center|centre|counter|dukan|dukaan)"
    )


def location(data, header):
    from support.market import site_label

    linked = data.related(header, "site")
    if not linked:
        linked = list(
            dict.fromkeys(s for r in _public_ancestors(data, header) for s in data.related(r, "site"))
        )
    site = one(linked)
    code = site.get("code")
    suffix = (
        f" ({text(code)})" if code and str(code).casefold() not in site_label(site).casefold() else ""
    )
    return [f"The location is {site_label(site)}{suffix}"]


def _linked(data, header, req):
    if site_requested(req):
        return location(data, header)
    for token, pattern in (
        ("plan", "what plan|which plan|plan name|what subscription"),
        ("product", "sku|product code|item code|product name|which product"),
        ("plug", "plug code|plug standard"),
        ("course", "which course|what course"),
        ("service", "which service|what service"),
        ("package", "which package|what package|kis package"),
        ("zone", "which zone|what zone"),
        ("deal", "which deal|what deal"),
        ("batch", "which batch|what batch"),
        ("tour", "which tour|what tour"),
        ("room", "which room|what room"),
        ("class", "which class|what class"),
    ):
        if req.has(pattern):
            rows = list(_public_ancestors(data, header))
            choices = [r for r in rows if token in names(r)]
            if token == "deal":
                choices.extend(
                    r for r in data.related(header, "adjustment") if r.has("deal_label", "deal_code")
                )
                if choices:
                    deal = one(choices)
                    return [
                        f"The applied deal was {text(deal.get('name'))} ({text(deal.pick('deal_code'))})"
                    ]
            if not choices and token == "package":
                choices = [r for r in rows if r.has("package_name", "package_title")]
            if not choices and token == "product":
                choices = [r for r in rows if r.has("sku", "product_code", "item_code")]
            require(choices or token not in {"deal", "zone", "package"})
            r = one(choices or rows)
            value = r.get("name")
            if req.has("code|sku"):
                value = r.pick("sku", token + "_code") or r.get("code")
            return [f"The {token}{' code' if req.has('code|sku') else ''} is {text(value)}"]
    return []


def _invoice(events):
    rows = [r for r in events if names(r) & ledger.INVOICE]
    if not rows:
        return []
    invoices = []
    for r in rows:
        code = r.pick(
            "invoice_no",
            "inv_id",
            "invoice_id",
            "invoice_code",
            "invoice_number",
            "invoice_ref",
            "bill_id",
            "bill_no",
            "receipt_no",
            "number",
            "code",
        )
        desc = f"Invoice {text(code)}" if code is not None else "An invoice"
        if status := ledger.payment_state(r):
            desc += f" ({status})"
        invoices.append(desc)
    return ["Yes. " + ", ".join(sorted(invoices)) + " on file"]


def _tracking(data, events):
    rows = [
        r
        for r in events
        if names(r)
        & {"tracking", "scan", "update", "movement", "event", "history", "milestone", "log", "progress"}
        and r.has(
            "status_text",
            "checkpoint",
            "event_type",
            "status",
            "event_name",
            "event",
            "stage",
            "status_name",
            "scan_type",
        )
    ]
    dated = []
    for r in rows:
        at = r.get("updated") or r.pick(
            "update_timestamp",
            "status_at",
            "actual_at",
            "scanned_on",
            "event_timestamp",
            "scan_at",
            "recorded_on",
            "last_updated_at",
        )
        if not at and r.has("actual_at"):
            continue
        require(at)
        dated.append((datetime.fromisoformat(str(at)), r))
    require(dated)
    at = max(dt for dt, _ in dated)
    r = one(row for dt, row in dated if dt == at)
    info = text(
        r.pick(
            "status_text",
            "checkpoint",
            "event_type",
            "status",
            "event_name",
            "event",
            "stage",
            "status_name",
            "scan_type",
        )
    )
    return f"The latest recorded update was {info.replace('_', ' ')} on {render_date(data, at)}"


def needs_catalog(req: Request):
    return site_requested(req) or req.has(
        r"kya kya items?|what items?|what products?|what plan|kis package|which (?:plan|branch|location|store|hub|outlet|shop|station|site|center|centre|service|product|batch|class|course|room|tour)|which (?:package|zone|deal)|what (?:package|zone|deal|location|service|branch|course|store|shop|hub|station|batch|class|room|tour|subscription)|plug|plan name|sku|item code|product (?:code|name)|kits?|add ons?|line items?|what did i|contents|which (?:book|items?)"
    )


async def report(conn, purchase):
    req = purchase.req
    data = purchase.data
    header = purchase.header
    frame = purchase.frame
    # Never let a partial match turn a command or a private subject into a status request.
    require(
        not req.has(
            "why|method|instrument|card|gateway|mode of payment|payment mode|reason|who|whose|manager|agent|owner|name of the customer|learner|contact|sender|recipient|driver|address|details of|list all|request a refund|give me my money"
        )
    )
    if req.operation in {
        "warranty",
        "emi",
        "cancel",
        "renewal",
        "expired",
        "voided",
        "ordered",
        "assembly",
        "due",
        "delivery_fee",
        "penalty",
        "monthly",
    }:
        if not req.has(
            "actual|planned|energy|amount paid|status|invoice|tax|grand total|total charge|check in|check out"
        ):
            return None
    if (
        req.operation == "refund"
        and req.has("approved|rejected|declined|processed|status")
        and not req.has("amount|why|method|reason")
    ):
        if names(header) & {"refund", "return"}:
            state = text(
                header.pick("refund_status", "request_status", "return_status", "status", "state")
            )
            return reply(f"{purchase.title}. The recorded status is {state.replace('_', ' ')}")
        if header.field("state") and header.has("refund_status", "refund_state"):
            return reply(
                f"{purchase.title}. Refund status is {text(header.pick('refund_status', 'refund_state'))}"
            )
        if any(
            e.parent == header.oid
            and parts(label(data.shapes[e.child].relation.name)) & {"refund", "return"}
            for e in data.edges
        ):
            await data.children(conn, [header], "event")
            row = one(
                r
                for r in data.related(header, "event", parents=False)
                if names(r) & {"refund", "return"}
            )
            return reply(f"{purchase.title}. Refund status is {text(row.get('state'))}")
        raise Missing()
    if (
        req.operation == "refund"
        and not ledger.recorded_refund(req)
        and not req.has(
            "approved amount|refund amount|approved refund|status|refunded amount|amount refunded"
        )
    ):
        return None
    if req.operation == "return" and not req.has(
        "status|code|sku|name|location|branch|item|quantity|approved|amount|tax|total|refund"
    ):
        return None
    if req.operation == "contents" or (
        req.has("items?|products?|line items?")
        and req.has("total|bought|ordered|quantity")
        and not req.has("declared value")
    ):
        return None
    if req.has("amenity|amenities") and req.has(
        "cover|covers|items?|itemi[sz]ed|include|includes|breakdown|what for|for which|which amenities"
    ):
        raise Missing()
    roles = ledger.metrics(req)
    payment_state = req.has(
        "payment (?:state|status|received)|settled|has .* been paid|is (?:it|this|that|my .*?) paid|status of (?:my |the )?payment|is payment|is the payment|payment (?:successful|hua|hui|ho gay[ai]|completed|done|pending|clear(?:ed)?)|did .*payment go through"
    )
    status = req.has("status|state|tracking") and not payment_state
    if (
        status
        and not roles
        and req.has(r"amount (?:and|aur) status|status (?:and|aur) (?:the )?amount")
        and not req.has(
            "refund|return|due|tax|fee|advance|balance|payment|remaining|pending|discount|deposit|interest|late|penalty|reward|settled"
        )
    ):
        roles = ["total"]
    if payment_state and not roles:
        purchase.frame = frame = frame.switch("record", "status").edit(measure=None)
    if (
        not roles
        and not payment_state
        and frame.get("measure")
        and not req.operation
        and req.codes
        and req.has("and|what about|how about|instead|other|ka|aur|ke baare mein")
    ):
        roles = [frame.get("measure")]
    if (
        not roles
        and not payment_state
        and header.kind == "event"
        and not req.operation
        and req.has("amount|how much")
    ):
        roles = ["total"]
    if (
        not roles
        and req.operation == "price"
        and req.has("cost|much|total")
        and not req.has("shipping|freight|postage|delivery|fee|late|penalty")
    ):
        roles = ["total"]
    linked = _linked(data, header, req) if needs_catalog(req) else []
    facts = [*linked, *_details(data, header, req)]
    if (
        roles
        and req.operation == "ordered"
        and req.has("ordered|booked|did i book|order date|booking date|placed")
    ):
        facts.append("Booked on " + render_date(data, header.get("ordered")))
    if (
        roles
        or payment_state
        or req.has(
            "invoice|receipt|bill|status|actual|planned|scheduled|latest|tracking|when|time|delay|pickup|collection|was it paid|last update"
        )
    ):
        if header.kind == "order":
            await data.children(conn, [header], "event")
        events = data.related(header, "event", parents=False) if header.kind == "order" else []
    else:
        events = []
    if stay := _stay(data, header, req):
        facts.extend(stay)
    elif req.has(
        "start\\w*|end\\w*|pick ?up|collect\\w*|deliver\\w*|check ?in|check ?out|completion|finish\\w*|drop ?off|arrival"
    ):
        facts += times(data, header, events, req)
    if req.has(
        "latest (?:status|activity|scan|update|event)|last (?:event|scan|update|activity)|most recent (?:event|update)|last tracked"
    ) or (status and not header.get("state") and events):
        facts.append(_tracking(data, events))
        status = False
    if (
        req.has("invoice|receipt|bill")
        and req.has("is there|any|issued|generated|have an|invoice number|invoice id|bill no")
        and header.kind == "order"
    ):
        invoices = _invoice(events)
        if not invoices:
            require(
                any(
                    e.parent == header.oid
                    and data.shapes[e.child].kind == "event"
                    and e.declared
                    and parts(label(data.shapes[e.child].relation.name)) & ledger.INVOICE
                    for e in data.edges
                )
            )
            return reply(f"There is no recorded invoice for {purchase.title}")
        facts += invoices
    if payment_state:
        facts.append(f"Payment status is {ledger.payment_status(header, events)}")
    if req.has("difference|more than|less than") and len(roles) == 2:
        a, b = (ledger.measure(data, header, events, req, k)[0] for k in roles)
        require(a.currency == b.currency)
        facts.append(
            f"The difference between the {ledger.LABELS[roles[0]]} ({a}) and the {ledger.LABELS[roles[1]]} ({b}) is {money(abs(a.value - b.value), a.currency)}"
        )
    elif roles:
        require(len(roles) <= 3)
        facts.extend(ledger.describe(data, header, events, req, k) for k in roles)
    if (
        roles
        and req.has("freight|shipping (?:fee|charge|cost)")
        and not req.has("include|including|minus|before|after|without|plus")
    ):
        require(header.field("freight"))
        facts.append(
            f"The shipping fee is {money(header.amount('freight'), data.currency(header, role='freight'))}"
        )
    if len(roles) == 1:
        purchase.frame = frame.edit(measure=roles[0])
    elif req.operation or linked:
        purchase.frame = frame.edit(measure=None)
    if status and (facts or frame.operation in {"return", "refund", "cancel"} or header.kind == "event"):
        state = header.get("state") or header.pick("status_text", "payment_status")
        if req.has("refund status|status of (?:my |the )?refund") and not names(header) & {
            "refund",
            "return",
        }:
            state = one(r.get("state") for r in events if names(r) & {"refund", "return"})
        facts.insert(0, f"Status is {text(state).replace('_', ' ')}")
    if not facts:
        return None
    return reply(f"{purchase.title}. " + ". ".join(facts))
