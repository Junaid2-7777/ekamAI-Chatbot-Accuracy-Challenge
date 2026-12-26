"""Reconcile one version of a numbered payment schedule with its order."""

import re
from dataclasses import dataclass

from support import ledger
from support.evidence import number, one, reply, require, text
from support.structure import label

_SEQ = (
    "instalment_no",
    "installment_no",
    "installment_number",
    "instalment_number",
    "installment_seq",
    "instalment_seq",
    "emi_no",
    "payment_number",
)
_ORD = {
    "first": 1,
    "1st": 1,
    "pehli": 1,
    "pehla": 1,
    "pahli": 1,
    "pehela": 1,
    "second": 2,
    "2nd": 2,
    "dusri": 2,
    "doosri": 2,
    "dusra": 2,
    "third": 3,
    "3rd": 3,
    "teesri": 3,
    "teesra": 3,
    "fourth": 4,
    "4th": 4,
    "fifth": 5,
    "5th": 5,
}
_KIND = r"install?ments?|emis?|payments?"


def _position(req):
    orders = [_ORD[m[1]] for m in re.finditer(rf"\b({'|'.join(_ORD)}) (?:{_KIND})\b", req.q)]
    orders.extend(int(m[1]) for m in re.finditer(rf"\b(?:{_KIND}) (?:no |number )?(\d+)\b", req.q))
    return one(orders) if orders else None


@dataclass(slots=True, frozen=True)
class Entry:
    serial: int
    planned: ledger.Amount
    paid: ledger.Amount
    due: str
    date: str | None
    state: str

    def detail(self):
        line = f"Instalment {self.serial} of {self.planned} due on {self.due} is {self.state}"
        if self.paid.value:
            line += f". Paid {self.paid}" + (" on " + self.date if self.date else "")
        if self.paid != self.planned:
            line += f". {self.planned.add(self.paid, -1)} remains on this instalment"
        return line


def _read(data, row):
    n = number(row.pick(*_SEQ))
    require(1 <= n <= 360 and int(n) == n)
    expected = ledger.amount(data, row, "scheduled")
    paid = ledger.amount(data, row, "paid")
    require(
        paid
        and expected
        and expected.currency == paid.currency
        and 0 <= paid.value <= expected.value
        and expected.value > 0
    )
    state = row.pick(
        "instalment_status",
        "installment_status",
        "plan_state",
        "payment_state",
        "payment_status",
        "status",
        "state",
    )
    if state is not None:
        s = text(state).casefold().replace("_", " ").replace("-", " ")
        if paid == expected:
            require(
                s
                in {
                    "settled",
                    "paid",
                    "completed",
                    "received",
                    "success",
                    "successful",
                    "paid in full",
                    "fully paid",
                    "cleared",
                }
            )
        elif paid.value:
            require(
                s in {"partial", "partially paid", "part paid", "partially settled", "partial payment"}
            )
        else:
            require(
                s
                in {
                    "scheduled",
                    "outstanding",
                    "pending",
                    "due",
                    "not paid",
                    "unpaid",
                    "overdue",
                    "open",
                    "not due",
                    "upcoming",
                }
            )
    date = row.pick("paid_at", "paid_date", "paid_on", "payment_date", "received_on")
    require(not date or paid.value > 0)
    return Entry(
        int(n),
        expected,
        paid,
        ledger.render_date(data, row.get("due")),
        ledger.render_date(data, date) if date else None,
        "paid" if paid == expected else "partly paid" if paid.value else "unpaid",
    )


async def report(conn, purchase):
    header, req, data = purchase.header, purchase.req, purchase.data
    if header.kind != "order" or not req.has(
        r"install?ments?|emis?|paid|pending|balance|outstanding|payment|payable|did i pay|kitna pay (?:kiya|hua)|pay kar diya|due|baaki|baki"
    ):
        return None
    edges = [
        e
        for e in data.edges
        if e.parent == header.oid
        and data.shapes[e.child].kind == "event"
        and data.shapes[e.child].fields.keys() & set(_SEQ)
        and (
            data.shapes[e.child].fields.keys() & (set(_SEQ) - {"payment_number"})
            or ledger.amount_field(data.shapes[e.child], "scheduled")
        )
    ]
    if not edges:
        return None
    e = one(edges)
    if e.declared:
        require(e.validated)
    else:
        # Absent FK metadata, the header's PK must be the exact same
        # named reference, and the linked instalments must independently
        # reconcile in full, even for an individual payment question.
        require(
            len(e.source) == 1
            and e.source == e.target == header.shape.relation.pk
            and label(e.source[0]).endswith(("_ref", "_number", "_reference", "_code", "_id", "_no"))
            and data.shapes[e.child].relation.pk
            and not header.shape.relation.rls
            and not data.shapes[e.child].relation.rls
        )
    require(
        not req.has(
            r"refund\w*|cancel\w*|credit\w*|transfer\w*|can i|allow\w*|i want|apply|make|initiate|pay now|reschedule|change|interest|penalty|waive|late|tax|overdue|will|charge|charged|before|after|early|days?|months?|why|if|last|latest|next|first successful"
        )
    )
    ordinal = _position(req)
    if req.has("first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|[0-9]+(?:st|nd|rd|th)"):
        require(ordinal)
    if (
        not ordinal
        and purchase.frame.get("instalment")
        and req.has("it|that|its|same|uska|iska|this")
        and not req.has("balance|outstanding|all|total|pending amount")
    ):
        ordinal = int(purchase.frame.get("instalment"))
    purchase.frame = purchase.frame.edit(instalment=ordinal, measure=None)
    if header.get("state"):
        require(
            str(header.get("state")).casefold()
            not in {"void", "cancelled", "canceled", "reversed", "refunded"}
        )
    await data.children(conn, [header], "event")
    events = data.related(header, "event", parents=False)
    rows = [r for r in events if r.oid == e.child]
    require(rows)
    schedule = sorted((_read(data, r) for r in rows), key=lambda p: p.serial)
    require([p.serial for p in schedule] == list(range(1, len(rows) + 1)))
    if not e.declared or ordinal is None:
        require(not ledger.payments([r for r in events if r.oid != e.child]))
        expected = ledger.amount(data, header, "payable") or ledger.amount(data, header, "total")
        require(expected and ledger.sum_of(x.planned for x in schedule) == expected)
        received = ledger.sum_of(x.paid for x in schedule)
        if direct := ledger.amount(data, header, "paid"):
            require(received == direct)
        if not e.declared:
            require(all(x.planned.value > 0 for x in schedule))
    if ordinal is not None:
        require(1 <= ordinal <= len(rows))
        part = schedule[ordinal - 1]
        require(
            part.date or not part.paid.value or not req.has("when|kab|date|which day") or req.has("due")
        )
        require(not req.has("total|all|rest|and how much"))
        return reply(purchase.title + ". " + part.detail())

    require(not req.has("when|kab|what date|kis date|due date|ab tak kab"))
    prefix = purchase.title
    if req.has("batch|course|class|plan"):
        parent = one(data.related(header, "offer"))
        items = [
            parent.get("name"),
            parent.pick("teaching_language", "language", "language_name", "medium_of_instruction"),
            parent.get("code"),
        ]
        require(items[0])
        prefix += " is for " + ", ".join(text(x) for x in items if x)
    if req.has("discount"):
        disc = ledger.amount(data, header, "discount")
        require(disc)
        prefix += f". Discount {disc}"
    due = expected.add(received, -1)
    line = f"{prefix}. Total payable {expected} in {len(rows)} instalments. Paid {received} so far. Outstanding balance {due}"
    if req.has("breakdown|which|each|every|all|schedule"):
        require(len(rows) <= 8)
        line += ". " + ". ".join(x.detail() for x in schedule)
    elif req.has("so far|pending|balance|outstanding|baki|baaki|remaining|ab tak"):
        for x in schedule:
            if x.paid.value and x.paid != x.planned:
                line += f". Instalment {x.serial} is partly paid ({x.paid} of {x.planned}, {x.planned.add(x.paid, -1)} remaining)"
    return reply(line)
