"""Order-specific services and item-specific discounts and refund decisions."""

import re
from dataclasses import replace

from support import ledger, relevance
from support.dialogue import Frame
from support.evidence import number, one, reply, require, text
from support.language import tokens
from support.market import Search
from support.matching import Index

_TYPE = ("service_type", "service_name", "service_kind", "ticket_type")
_SCHEDULE = (
    "scheduled_at",
    "scheduled_for",
    "scheduled_time",
    "scheduled_date",
    "planned_at",
    "planned_time",
)
_COMPLETION = (
    "completed_at",
    "completed_on",
    "completion_time",
    "completion_date",
    "finished_at",
    "finished_on",
)
_ID = ("ticket_id", "ticket_ref", "ticket_number", "ticket_no", "ticket_code")
_DISCOUNT = (
    "line_discount",
    "item_discount",
    "line_discount_amount",
    "line_discount_inr",
    "line_discount_paise",
    "discount_amount",
)
_LINE = ("line_no", "line_number", "item_number", "line_id", "order_line_id", "order_item_id")
_STATES = (
    "case_status",
    "refund_state",
    "refund_status",
    "request_status",
    "return_status",
    "status",
    "state",
)


def _service(shape):
    keys = set(shape.fields)
    return (
        shape.kind == "event"
        and keys.intersection(_TYPE)
        and keys.intersection(_ID)
        and keys.intersection(_SCHEDULE)
    )


def _ticket(row, data):
    code = text(row.pick(*_ID))
    name = text(row.pick(*_TYPE))
    status = text(row.pick("ticket_status", "service_status", "status", "state")).replace("_", " ")
    schedule = row.pick(*_SCHEDULE)
    done = row.pick(*_COMPLETION)
    s = f"{name} ticket {code} is {status}. "
    s += (
        "Scheduled for " + ledger.render_date(data, schedule)
        if schedule
        else "No scheduled time is recorded"
    )
    if done:
        s += ". Completed on " + ledger.render_date(data, done)
    elif row.has(*_COMPLETION):
        s += ". No completion time is recorded"
    return s


async def tickets(conn, purchase):
    req, header, data = purchase.req, purchase.header, purchase.data
    ids = {s.oid for s in data.shapes.values() if _service(s)}
    if not ids:
        return None
    direct = header.oid in ids
    context = purchase.frame.get("service_question")
    if context and req.has("order|purchase") and not req.has("service|tickets?"):
        purchase.frame = purchase.frame.edit(service_question=None)
        return None
    if (
        not direct
        and not req.has(
            "service tickets?|tickets?|which services?|what services?|service.*schedul\\w*|scheduled service"
        )
        and not (
            context
            and req.has("complete|completed|when|what time|finished|was it|status|schedule|other")
        )
    ):
        return None
    if not direct:
        edges = [e for e in data.edges if e.parent == header.oid and e.child in ids]
        if not edges:
            return None
        edge = one(edges)
        await data.children(conn, [header], "event")
        choices = [r for r in data.related(header, "event", parents=False) if r.oid == edge.child]
    else:
        choices = [header]
    require(
        not req.has(
            r"refund\w*|price|pay|billed|amount|cost|discount|where|charge|why|cancel\w*|reschedule\w*|reason|contact|assigned|close|open|book|send|adjust|set|mark|change|another order|confirm|new ticket|request|move|modify|make|update|rate|rating|today|tomorrow|later|delay duration"
        )
    )
    require(len(choices) <= 6)
    if not choices:
        require(edge.validated and edge.declared)
        return reply(f"No service tickets are recorded for {purchase.title}")
    if req.has("other|else|also|koi aur|aur bhi (?:service )?tickets?") and context:
        require(not direct)
        if len(choices) == 1:
            return reply(
                f"No other service tickets are recorded for {purchase.title}. The only ticket is {text(choices[0].pick(*_ID))}"
            )
    if req.has("it|this one|that one") and len(choices) > 1:
        require(req.has("order|all|every|which"))
    if req.has(r"complet\w*|finish\w*"):
        require(all(r.has(*_COMPLETION) for r in choices))
    lines = sorted(_ticket(r, data) for r in choices)
    require(len(lines) == len(set(lines)))
    purchase.frame = purchase.frame.edit(service_question="tickets")
    prefix = f"{purchase.title} has {len(lines)} service tickets. " if len(lines) > 1 else ""
    return reply(prefix + ". ".join(lines))


def line_request(data, req):
    return (
        req.has("discounts?|rebates?")
        or (req.prior.get("bought_item") and req.has("refund|that item|that product"))
    ) and any(s.kind == "line" and set(s.fields).intersection(_DISCOUNT) for s in data.shapes.values())


def _item(purchase):
    data, req = purchase.data, purchase.req
    ref = purchase.frame.get("ref")
    lines = purchase.lines()
    ix = Index()
    for i, line in enumerate(lines):
        product = purchase.line_offer(line)
        for name in product.names():
            ix.add(i, "subject", name)
        ix.add(i, "subject", product.get("code"), exact=True)
    # Remove only the exact order reference. Require a positive label on the purchased line.
    remainder = re.sub(r"(?<![\w-])" + re.escape(ref) + r"(?![\w-])", " ", req.raw)
    parts = tokens(remainder, language=True)
    query = replace(req, parts=parts, q=" ".join(parts))
    frame = Frame().edit(match_subject=purchase.frame.get("bought_item"))
    hits, frame = ix.search(query, frame)
    if not hits:
        require(
            not re.search(
                r"\bdiscounts? (?:on|for) (?:the )?(?!(?:my |this |that )?(?:order|purchase)\b)[a-z]{2,}",
                query.q,
            )
        )
        return None
    view = Search(data, query, [], [], hits, frame, None, 1)
    require(
        not list(
            relevance.leftover(
                view,
                {
                    "m",
                    "am",
                    "order",
                    "checking",
                    "check",
                    "did",
                    "was",
                    "applied",
                    "receive",
                    "got",
                    "discount",
                    "given",
                    "on",
                    "receipt",
                    "refund",
                    "approved",
                    "status",
                    "approval",
                    "line",
                    "received",
                    "rebate",
                    "sku",
                    "rejected",
                    "pending",
                    "mila",
                    "tha",
                    "thi",
                },
            )
        )
    )
    chosen = one(hits["subject"].values)
    line = lines[chosen]
    purchase.frame = purchase.frame.edit(bought_item=frame.get("match_subject"))
    return line


async def line_fact(conn, purchase):
    data, req, header = purchase.data, purchase.req, purchase.header
    if header.kind != "order" or not line_request(data, req):
        return None
    require(
        not req.has(
            "reason|why|method|when|where|fee|tax|total|before|after|who|request|give|offer|allow|grant|apply|add|increase|new|change|claim|file|send|adjust|paid|credited|received refund|today|yesterday"
        )
    )
    await data.children(conn, [header], "line")
    if not purchase.lines() or not all(line.has(*_DISCOUNT) for line in purchase.lines()):
        return None
    line = _item(purchase)
    if not line:
        return None
    name = purchase.line_offer(line).describe()
    if not req.has("refund"):
        require(req.has("discounts?|rebates?"))
        key = one(k for k in _DISCOUNT if line.has(k))
        value = number(line.fields[key])
        require(value >= 0)
        if key.endswith("_paise"):
            value /= 100
        amount = ledger.Amount(value, ledger.currency_of(data, line, key))
        return reply(f"{purchase.title}. The recorded line discount for {name} was {amount}")
    require(req.has("approved|approval|status|rejected|amount|pending"))
    await data.children(conn, [header], "event")
    serial = line.pick(*_LINE)
    require(serial is not None and one(r for r in purchase.lines() if r.pick(*_LINE) == serial) is line)
    cases = [
        r
        for r in data.related(header, "event", parents=False)
        if ledger.names(r) & {"refund", "return"} and r.pick(*_LINE) == serial and r.has(*_STATES)
    ]
    case = one(cases)
    state = text(case.pick(*_STATES)).replace("_", " ")
    s = f"{purchase.title}. The refund request for {name} is {state}"
    key = next(
        (k for k in ("approved_amount", "approved_refund", "approved_amount_inr") if case.has(k)), None
    )
    if key and case.fields[key] is not None:
        n = number(case.fields[key])
        require(n >= 0)
        s += f". The recorded approved amount is {ledger.Amount(n, ledger.currency_of(data, case, key))}"
    else:
        require(not req.has("amount"))
    return reply(s)
