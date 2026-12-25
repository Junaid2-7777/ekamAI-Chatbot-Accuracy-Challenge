"""Re-evaluate a bounded calculation over references explicitly supplied by the caller."""

import json
import re

from support import ledger, receipt
from support.dialogue import Frame
from support.evidence import money, one, reply, require, text
from support.language import Request
from support.reader import Data

_ARITHMETIC = r"sum|total|difference|combined|together|more|less|cheaper|larger|smaller|both|compare|altogether|add|minus|subtract|discounts?|plus"


def expression(req, refs):
    if req.prior.topic == "record":
        if saved := req.prior.get("calculation"):
            previous = json.loads(saved)
        elif req.prior.get("ref") and req.prior.get("measure"):
            previous = [[req.prior.get("ref"), req.prior.get("measure"), 1]]
        else:
            previous = []
    else:
        previous = []
    current = ledger.metrics(req)
    separate = [r for r in refs if r in req.codes]
    if len(separate) > 1:
        if not req.has(_ARITHMETIC):
            return []
        role = one(current)
        return [(k, role, 1) for k in separate]
    if not previous:
        return []
    if not separate and len(previous) > 1 and req.has("those|these|them|both|together|each"):
        if req.has("kits?") and req.has("add|plus|include|including"):
            require(all(r == "total" and sign == 1 for _, r, sign in previous))
            return [(k, "total+kit", 1) for k, _, _ in previous]
        require(current or req.has("sum|how much|together|altogether|combined"))
        role = one(current) if current else one({e[1] for e in previous})
        return [(k, role, 1) for k, _, _ in previous]
    if not separate:
        return []
    if req.has("add|plus|subtract|minus|deduct") and req.has(
        "that|previous|from|this|to it|now|combined|together"
    ):
        sign = -1 if req.has("subtract|minus|deduct") else 1
        require(not req.has("plus tax|including tax"))
        return [*previous, (one(separate), one(current), sign)]
    if req.has("more|difference|less|than|cheaper|compare"):
        require(len(previous) == 1)
        ref, role, _ = previous[0]
        new = one(current) if current else role
        if role == "base_tax" and new == "total":
            new = role
        require(role == new)
        return [(ref, role, 1), (one(separate), new, 1)]
    return []


async def compare(conn, data: Data, req: Request, expr):
    require(2 <= len(expr) <= 3 and not req.prior.get("place"))
    refs = tuple(k for k, _, _ in expr)
    require(all(re.fullmatch(r"[\w/-]{1,70}", k) for k in refs))
    if len(set(refs)) != len(refs):
        # The user may explicitly subtract a component already in a combined expression.
        ref, role, sign = expr[-1]
        require(
            sign == -1
            and req.has("minus|subtract|deduct")
            and any(k == ref and role in r.split("+") and earlier == 1 for k, r, earlier in expr[:-1])
        )
    require(not req.has("method|gateway|what card|all|list my|email|send|owner|other|every|anyone"))
    await data.records(conn, refs)
    orders = data.rows("order")
    unmatched = [k for k in refs if not any(data.identifies(r, k) for r in orders)]
    await data.children(conn, orders, "event", also=tuple(unmatched))
    if any("kit" in r.split("+") for _, r, _ in expr):
        await data.children(conn, orders, "line")
    await data.public(conn, offers=False)
    totals = []
    labels = []
    seen = set()
    for k, metric, sign in expr:
        require(sign in {-1, 1})
        candidates = data.rows("event") if k in unmatched else orders
        record = one(r for r in candidates if data.identifies(r, k))
        require(len(record.shape.relation.pk) <= 1 and (record not in seen or sign == -1))
        seen.add(record)
        events = data.related(record, "event", parents=False) if record.kind == "order" else []
        parts = metric.split("+")
        a, _ = ledger.measure(data, record, events, req, parts[0])
        label = f"{text(k)} ({a})"
        if len(parts) > 1:
            require(parts == ["total", "kit"] and record.kind == "order")
            kits = receipt.supplement_amount(data, record)
            label = f"{text(k)} ({a} plus {kits} for kits)"
            a = a.add(kits)
        totals.append(a)
        labels.append(label)
    unit = one({v.currency for v in totals})
    value = sum(v.value * e[2] for e, v in zip(expr, totals, strict=True))
    if req.has("difference|more|less|than|cheaper|larger|smaller|compare") and not req.has(
        "sum|combined"
    ):
        require(len(expr) == 2)
        delta = totals[0].value - totals[1].value
        if not delta:
            answer = f"{labels[0]} and {labels[1]} are equal"
        else:
            hi, lo = labels if delta > 0 else reversed(labels)
            answer = f"{hi} is {money(abs(delta), unit)} more than {lo}"
    elif req.has("which|was there|did either") and all(e[1] == "discount" for e in expr):
        answer = "Recorded discounts are " + ", ".join(labels)
    else:
        op = "The difference" if any(e[2] < 0 for e in expr) else "The combined amount"
        desc = labels[0] + "".join(
            (" minus " if e[2] < 0 else " plus ") + s for e, s in zip(expr[1:], labels[1:], strict=True)
        )
        answer = f"{op} is {money(value, unit)} from {desc}"
    return reply(answer), Frame("record", "total").edit(
        calculation=json.dumps(expr, separators=(",", ":"))
    )
