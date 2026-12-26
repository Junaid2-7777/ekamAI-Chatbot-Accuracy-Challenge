"""A linked return request has its own state and timeline, separate from delivery."""

from support import ledger, policy, terms
from support.evidence import day, number, one, qty, reply, require, text
from support.language import noun, points_used, tokens
from support.packs import UNIT_WORDS
from support.structure import label, parts

_REQUESTED = (
    "requested_on",
    "requested_at",
    "return_requested_on",
    "return_requested_at",
    "request_date",
    "request_time",
    "initiated_on",
    "initiated_at",
    "submitted_at",
    "submitted_on",
)
_RESOLVED = ("resolved_on", "resolved_at", "resolution_date", "resolved_date", "closed_on", "closed_at")
_EARNED = (
    "loyalty_points_earned",
    "points_earned",
    "reward_points_earned",
    "loyalty_points_awarded",
    "points_awarded",
    "earned_points",
    "points_credited",
)


def points(purchase):
    req = purchase.req
    if not req.has("points?"):
        return None
    if points_used(req.q):
        header = purchase.header
        key = one(
            k
            for k in (
                "points_redeemed",
                "loyalty_points_redeemed",
                "redeemed_points",
                "reward_points_used",
            )
            if header.has(k)
        )
        n = number(header.pick(key))
        require(n >= 0 and n == int(n))
        return reply(f"{purchase.title} records {qty(n)} loyalty points redeemed")
    if not req.has(
        "did i (?:get|earn|receive)|i (?:got|earned|received)|points (?:were )?(?:earned|awarded|credited)|kitna.*points"
    ):
        return None
    require(
        not req.has(
            "would|will|balance|account|total so far|all|lifetime|current|remaining|if|worth|value|convert|redeem|spend next|status"
        )
    )
    keys = [k for k in _EARNED if purchase.header.has(k)]
    n = number(purchase.header.pick(one(keys)))
    require(n >= 0 and n == int(n))
    return reply(f"{purchase.title} earned {qty(n)} loyalty points")


def _applies(purchase):
    req = purchase.req
    if req.has(
        "can i|if i|deadline|eligible|eligibility|window|period|before|allowed|policy|rules?|guarantee|where|instructions?|want to|complaint|approve it|how to|how do i|how can i"
    ):
        return False
    if req.has(
        "order status|delivery status|when.*delivered|when.*placed|booking status|payment status"
    ):
        return False
    if req.has("return|returns") or "return" in ledger.names(purchase.header):
        return req.has(
            r"status|state|when|date|pending|approved|processed|resolved|refund amount|refunded|rejected|denied|update|kab|kitna day"
        )
    return purchase.frame.get("returned") and req.has(
        r"requested?|submitted|opened|approv\w*|pending|status|resolved|how long ago|refund(?:ed)?|kitna day|how much|when|date|submitted|rejected"
    )


def _scope(req, frame):
    containers = set(map(noun, req.parts)) & UNIT_WORDS
    if containers:
        return one(containers)
    return frame.get("return_product")


async def report(conn, purchase):
    req, header, data = purchase.req, purchase.header, purchase.data
    if earned := points(purchase):
        return earned
    if not _applies(purchase):
        if req.has(
            "order status|delivery status|when.*delivered|when.*placed|booking status|payment status"
        ):
            purchase.frame = purchase.frame.edit(returned=None, return_product=None)
        return None
    if header.kind == "event" and "return" in ledger.names(header):
        rows = [header]
    elif any(
        e.parent == header.oid
        and (s := data.shapes[e.child]).kind == "event"
        and "return" in parts(label(s.relation.name))
        for e in data.edges
    ):
        await data.children(conn, [header], "event")
        rows = [r for r in data.related(header, "event", parents=False) if "return" in ledger.names(r)]
    else:
        # Do not substitute an order's delivery status for an unknown return.
        require(not (req.has("return") and req.has("status|request") and header.has("order_status")))
        return None
    container = _scope(req, purchase.frame)
    if container:
        await data.public(conn)
        rows = [
            r
            for r in rows
            if any(
                container
                in set(
                    map(
                        noun,
                        tokens(
                            str(
                                item.pick(
                                    "variant_label",
                                    "variant_name",
                                    "pack_label",
                                    "size_label",
                                    "pack_type",
                                    "container_type",
                                )
                                or ""
                            )
                        ),
                    )
                )
                for item in data.related(r, "offer")
            )
        ]
    row = one(rows)
    state = text(
        row.pick(
            "return_status", "request_status", "approval_status", "current_status", "status", "state"
        )
    ).replace("_", " ")
    details = [f"The return status is {state}"]
    requested = row.pick(*_REQUESTED)
    resolved = row.pick(*_RESOLVED)
    if requested and resolved:
        require(policy.local_date(data, requested) <= policy.local_date(data, resolved))
    if req.has("how much|kitna paisa|amount|sum|refund value|refunded"):
        amount = ledger.amount(data, row, "refund")
        require(amount and amount.value >= 0)
        details.append(f"The recorded refund amount is {amount}")
    if req.has("when|request date|requested|how long|how many day|kitna day|kab|date|pehle"):
        require(
            not req.has(
                "approved|credit|payment|received|refunded|refund date|process|take|remain|will|due"
            )
        )
        actual = bool(req.has("resolved|closed|completed|resolution"))
        value = resolved if actual else requested
        require(value)
        verb = "resolved" if actual else "requested"
        details.append(f"It was {verb} on {ledger.render_date(data, value)}")
        if req.has("days? ago|pehle|how long ago"):
            at = terms.reference(data)
            require(at)
            delta = (day(at) - policy.local_date(data, value)).days
            require(delta >= 0 and not req.has("working|business"))
            details[-1] += (
                f", {delta} calendar day{'s' if delta != 1 else ''} before {ledger.render_date(data, day(at))}"
            )
    purchase.frame = purchase.frame.edit(returned="1", return_product=container, measure=None)
    return reply(purchase.title + ". " + ". ".join(details))
