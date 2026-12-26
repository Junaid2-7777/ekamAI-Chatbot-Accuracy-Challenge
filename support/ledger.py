"""Measure cash flows, tax, balances and invoice amounts at their recorded grain.

Resolve only non-contact facts for exact caller-supplied references. Never infer
a receipt from today's catalog price or settlement from a booking's status.
"""

from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal

from support import policy
from support.evidence import Missing, clock, date_label, money, number, one, reply, require, text
from support.language import Request
from support.reader import Data, Row
from support.structure import label, parts

_SETTLED = {
    "successful",
    "cleared",
    "received",
    "paid",
    "success",
    "settled",
    "completed",
    "captured",
    "succeeded",
    "posted",
    "collected",
    "confirmed_paid",
    "complete",
}
_UNSETTLED = {
    "failed",
    "pending",
    "cancelled",
    "canceled",
    "void",
    "voided",
    "declined",
    "unpaid",
    "rejected",
    "not paid",
    "aborted",
    "open",
    "processing",
    "not_paid",
    "initiated",
    "expired",
    "denied",
    "invalid",
    "authorized",
    "reversed",
}
INVOICE = {"invoice", "bill", "billing", "receipt", "statement"}
_PAYMENT = INVOICE | {
    "payment",
    "settlement",
    "transaction",
    "collection",
    "payout",
    "installment",
    "instalment",
}
_UNITS = ("", "_inr", "_usd", "_paise", "_paisa", "_cents", "_eur", "_gbp", "_rs", "_aud", "_cad")
_MONETARY = {
    "payable": "amount_payable total_payable fee_payable net_payable payable_amount final_payable",
    "scheduled": "planned_amount scheduled_amount installment_amount instalment_amount expected_amount amount_scheduled",
    "tax": "tax_amount tax tax_total total_tax taxes tax_paid taxes_paid gst_amount gst gst_paid tax_charged vat vat_amount sales_tax",
    "base": "base_amount base_charge base_price base_fee subtotal_amount base_cost subtotal sub_total base_fare amount_before_tax pre_tax_amount base_cost basic_charge principal_amount",
    "total": "grand_total order_total total_billed billed_amount amount_billed fee_charged total_amount total_charge invoice_total total_due total_payable final_cost total_fare total_price bill_amount final_amount total_cost charge_amount total_charged total_paid total",
    "discount": "discount_amount discount_applied discount total_discount discount_total discount_value discount_given discount_received rebate_amount rebate coupon_discount",
    "paid": "amount_paid paid_amount paid_total total_paid collected_amount amount_received actual_paid paid received_amount payment_amount",
    "value": "declared_value value_declared insured_value declared_amount",
    "refund": "approved_amount approved_refund refund_approved refund_amount amount_refunded refunded_amount refund_total total_refunded",
    "net": "net_amount net_charge net_total final_amount net_paid paid_amount amount_paid",
    "charge": "charged_amount gross_amount amount_charged charge_amount total_charged total_charge",
    "final_charge": "final_charge final_charges final_charge_amount final_cost",
    "fee": "change_fee reschedule_fee amendment_fee modification_fee",
    "room": "total_room_charge room_charge room_charges accommodation_charge accommodation_amount",
    "amenity": "amenity_charge amenities_charge amenity_charges amenities_total amenity_total",
    "deposit": "deposit_paid deposit_amount security_deposit advance_paid deposit",
    "balance": "balance_due outstanding_amount outstanding_balance remaining_balance remaining_due balance_amount unpaid_amount amount_outstanding amount_due balance",
    "unit": "unit_price line_unit_price line_unit_rate unit_price_charged unit_rate price_per_unit rate_per_unit unit_charge billed_rate unit_price_at_order unit_price_at_sale price_at_sale price_each unit_price_at_purchase billed_unit_price",
    "line": "line_total item_total extended_price total_price total_amount subtotal line_charge",
}
LABELS = {
    "tax": "tax",
    "base": "base amount",
    "total": "total",
    "discount": "discount",
    "paid": "amount paid",
    "value": "declared value",
    "refund": "refund amount",
    "net": "net amount",
    "charge": "amount charged",
    "final_charge": "final charge",
    "fee": "change fee",
    "room": "room charge",
    "amenity": "amenity charge",
    "deposit": "deposit",
    "balance": "balance due",
    "unit": "unit rate",
    "line": "line total",
}
_NAMES = {
    k: tuple(dict.fromkeys(w + s for w in words.split() for s in _UNITS))
    for k, words in _MONETARY.items()
}


def names(r: Row):
    return parts(label(r.shape.relation.name))


def render_date(data: Data, raw):
    require(raw is not None)
    s = str(raw)
    if len(s) <= 10:
        try:
            return clock(time.fromisoformat(s).isoformat()) if ":" in s else date_label(raw)
        except ValueError:
            raise Missing() from None
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        raise Missing() from None
    tz = policy.timezone(data)
    if dt.tzinfo and tz:
        dt = dt.astimezone(tz)
    return f"{date_label(dt)} at {dt:%H:%M} {dt.tzname() or ''}".strip()


@dataclass(frozen=True, slots=True)
class Amount:
    value: Decimal
    currency: str | None

    def __str__(self):
        return money(self.value, self.currency)

    def add(self, other, sign=1):
        require(self.currency == other.currency)
        return Amount(self.value + sign * other.value, self.currency)


def sum_of(values):
    xs = list(values)
    require(xs)
    result = xs[0]
    for x in xs[1:]:
        result = result.add(x)
    return result


def amount_field(shape, role: str):
    candidates = (*_NAMES.get(role, ()), *shape.candidates(role))
    return next((n for n in candidates if n in shape.fields and shape.fields[n].numeric), None)


def amount(data: Data, row: Row, role: str):
    key = amount_field(row.shape, role)
    if not key:
        return None
    value = number(row.fields[key])
    require(value >= 0)
    if key.endswith(("_paise", "_paisa", "_cents")):
        value /= 100
    return Amount(value, currency_of(data, row, key))


def currency_of(data, row, key):
    suffix = key.rsplit("_", 1)[-1]
    symbol = {
        "paise": "INR",
        "paisa": "INR",
        "inr": "INR",
        "rs": "INR",
        "usd": "USD",
        "eur": "EUR",
        "gbp": "GBP",
        "cad": "CAD",
        "aud": "AUD",
    }.get(suffix)
    unit = str(row.get("currency") or "").strip().upper() or symbol or data.currency()
    require(not symbol or symbol == unit)
    return unit


def money_fields(names):
    return tuple(
        n + s for n in names.split() for s in ("", "_inr", "_usd", "_eur", "_rs", "_paise", "_cents")
    )


def price_of(row, data, names):
    key = one(k for k in names if row.has(k))
    value = number(row.pick(key))
    require(value >= 0)
    if key.endswith(("_paise", "_cents")):
        value /= 100
    return Amount(value, currency_of(data, row, key))


def payment_state(r):
    state = r.pick(
        "payment_status",
        "payment_state",
        "settlement_status",
        "payment_result",
        "payment_outcome",
        "txn_status",
        "is_paid",
        "paid_status",
        "payment_successful",
        "paid_in_full",
    )
    if state is None and "paid" in r.fields and isinstance(r.fields["paid"], bool):
        state = r.fields["paid"]
    if state is None and (r.kind == "event" or names(r) & _PAYMENT):
        state = r.get("state") or r.pick("outcome", "result", "success", "successful", "is_successful")
    if isinstance(state, bool):
        return "paid" if state else "unpaid"
    return text(state).casefold() if state is not None else None


def _payments(events):
    return [
        r
        for r in events
        if not names(r) & {"refund", "reversal", "change", "return"}
        and (names(r) & _PAYMENT or (r.field("paid_time") and r.field("paid")))
    ]


def is_settled(row):
    s = payment_state(row)
    if s is None:
        # Some ledgers record receipts only, with a mandatory payment instant.
        require(
            row.get("paid_time") is not None
            and not row.field("state")
            and not row.has("payment_status", "payment_state", "is_paid")
        )
        return True
    require(s in _SETTLED | _UNSETTLED)
    return s in _SETTLED


def _chronological(rows):
    dated = []
    for r in rows:
        at = r.get("paid_time") or r.get("updated")
        require(at)
        dated.append((datetime.fromisoformat(str(at)), r))
    require(len({t for t, _ in dated}) == len(rows))
    return [r for _, r in sorted(dated, key=lambda v: v[0])]


def paid_value(data, row):
    # Distinguish the amount actually received from a pre-discount charge.
    v = amount(data, row, "net") or amount(data, row, "paid") or amount(data, row, "total")
    require(v)
    return v


def payments(events):
    rows = _payments(events)
    if not rows:
        return []
    # Do not add a matched payment and the matching invoice twice.
    ledger = [r for r in rows if not names(r) & INVOICE]
    chosen = ledger or rows
    require(len({r.oid for r in chosen}) == 1)
    return chosen


def payment_status(header, events):
    if state := payment_state(header):
        return state.replace("_", " ")
    rows = payments(events)
    require(rows)
    states = [payment_state(r) for r in rows]
    require(all(states))
    return ", ".join(f"{states.count(s)} {s}" if len(rows) > 1 else s for s in sorted(set(states)))


def paid(data: Data, header: Row, events: list[Row], req: Request, metric: str):
    rows = payments(events)
    if (
        metric == "paid"
        and header.has(*_NAMES["paid"])
        and (v := amount(data, header, "paid")) is not None
        and (not rows or not req.has("sum|payments|transactions"))
    ):
        # An issued invoice may carry its face amount in a paid column before settlement.
        state = payment_state(header)
        require(not state or state in _SETTLED or v.value == 0 or state.startswith("partial"))
        return v, []
    if header.kind == "event" and not rows:
        require(is_settled(header))
        return paid_value(data, header), [header]
    require(rows)
    if metric in {"first", "second", "third"}:
        i = {"first": 0, "second": 1, "third": 2}[metric]
        if req.has("success\\w*|settled|completed"):
            rows = [r for r in rows if is_settled(r)]
        require(len(rows) > i)
        r = _chronological(rows)[i]
        return paid_value(data, r), [r]
    settled = [r for r in rows if is_settled(r)]
    require(settled)
    if metric in {"last", "earliest"}:
        settled = [_chronological(settled)[0 if metric == "earliest" else -1]]
    return sum_of(paid_value(data, r) for r in settled), settled


def _monetary_row(header, events, role):
    if header.has(*_NAMES.get(role, ())) or header.field(role):
        return header
    choices = [r for r in events if r.has(*_NAMES.get(role, ()))]
    if role == "refund":
        choices = [r for r in choices if names(r) & {"refund", "return", "request", "reimbursement"}]
    if role in {"base", "tax", "total", "charge", "balance", "discount", "net", "unit"}:
        choices = [r for r in choices if names(r) & INVOICE] or [
            r for r in choices if r in _payments(events)
        ]
    return one(choices)


def measure(data, header, events, req, role):
    if role in {"paid", "last", "first", "second", "third", "earliest"}:
        return paid(data, header, events, req, role)
    if role == "base_tax":
        base = _monetary_row(header, events, "base")
        tax = _monetary_row(header, events, "tax")
        require(base is tax)
        a, b = amount(data, base, "base"), amount(data, tax, "tax")
        require(a and b)
        return a.add(b), [base]
    if role == "after_discount":
        row = _monetary_row(header, events, "total")
        a, b = amount(data, row, "total"), amount(data, row, "discount")
        require(a and b)
        return a.add(b, -1), [row]
    row = _monetary_row(header, events, role)
    if role == "refund" and req.has("approved"):
        if row.get("state") or not row.has("approved_amount", "approved_refund"):
            require(
                str(row.get("state")).casefold() in {"approved", "processed", "completed", "refunded"}
            )
    v = amount(data, row, role)
    require(v)
    return v, [row]


def recorded_refund(req):
    return req.has(
        r"refund (?:mila|mili|aaya|hua|mil gaya)|was there (?:a |any )?refund|did i (?:get|receive) (?:a |any )?refund|how much (?:was |is )?refunded"
    ) and not req.has(
        r"eligible|should|if|policy|terms|why|how long|when|duration|request|can i|will i|fee|rejected|pending|issue"
    )


def metrics(req: Request):
    found = []
    if recorded_refund(req):
        found.append("refund")
    for role, pattern in [
        ("amenity", r"(?:amenity|amenities) (?:charge|fee|cost)s?"),
        ("room", r"(?:room|accommodation) (?:charge|cost)s?"),
        ("tax", r"tax|gst|vat|taxes"),
        ("base", r"base (?:amount|price|fare|charge|cost|fees?|rate)|subtotal|pre tax|before tax"),
        ("discount", r"discounts?|rebate|discounted"),
        ("value", r"declared (?:value|amount|cost)|insured value"),
        (
            "refund",
            r"refund amount|approved (?:refund|amount)|amount refunded",
        ),
        ("net", r"net (?:amount|paid|charge\w*|cost|payment)|amount after discount"),
        ("final_charge", r"final charges?"),
        ("fee", r"(?:modification|change|amendment|reschedule) (?:cost|fee|charge)"),
        ("deposit", r"(?:security )?deposit|advance paid"),
        (
            "balance",
            r"(?:outstanding|remaining) (?:amount|balance|due)|unpaid amount|balance due|owe|left to pay",
        ),
        ("unit", r"unit (?:rate|price|charge)|rate per unit|price per unit"),
    ]:
        if req.has(pattern):
            found.append(role)
    if "base" in found and "tax" in found and req.has("plus|total|sum|combined|add"):
        return ["base_tax"]
    if "discount" in found and req.has(
        "subtracting|minus|subtract|less the|deducting|discount (?:deducted|ghatane ke baad)|taking off any discount"
    ):
        return ["after_discount"]
    if req.has(
        r"payments?|did i pay|last paid|paid (?:when|how much)|amount paid|total paid|paid in total|how much (?:have i |was |is )?paid|i paid|paid amount"
    ):
        if not req.has(
            r"payment (?:status|state|received)|status of (?:the |my )?payment|was it paid|how (?:did i|was it) pay|fee|method|gateway"
        ) or req.has("amount|total paid|how much"):
            for order, pattern in [
                ("last", "last|latest|most recent"),
                ("first", "first|1st"),
                ("second", "second|2nd"),
                ("third", "third|3rd"),
                ("earliest", "earliest"),
            ]:
                if req.has(pattern):
                    found.append(order)
                    break
            else:
                if (
                    not req.has("when.*due|due date|payment due")
                    and not (
                        set(found) & {"net", "discount", "refund", "deposit", "value", "unit", "balance"}
                    )
                    and req.has(
                        "how much|total paid|amount paid|paid in total|paid amount|sum|total of|amount.*payment|payment amount|payments|did i pay|when did i pay|payment date|paid on"
                    )
                ):
                    found.append("paid")
    if not found and req.has(
        "total|billed amount|was billed|(?:what|how much).*billed|fee charged|bill amount|amount due|cost in total|how much (?:did|does|was|is|will) .*cost"
    ):
        found.append("total")
    if not found and req.has("how much.*charged|amount charged|gross (?:amount|charge)"):
        found.append("charge")
    if (
        req.has("payment status|payment state")
        and req.has("total amount|total charge|billed amount|invoice total")
        and not found
    ):
        found.append("total")
    return list(dict.fromkeys(found))


def describe(data, header, events, req, role):
    value, rows = measure(data, header, events, req, role)
    if role == "base_tax":
        r = one(rows)
        return f"Base {amount(data, r, 'base')} plus tax {amount(data, r, 'tax')} comes to {value}"
    if role == "after_discount":
        r = one(rows)
        return f"The recorded charge of {amount(data, r, 'total')} minus the discount of {amount(data, r, 'discount')} is {value}"
    if role in {"first", "second", "third", "last", "earliest", "paid"}:
        if role == "paid" and len(rows) > 1:
            return f"The total paid is {value} across {len(rows)} successful payments"
        if rows:
            r = one(rows)
            display = (
                "The "
                + (role + " " if role != "paid" else "")
                + ("successful " if is_settled(r) else f"{payment_state(r)} ")
                + "payment"
            )
            when = r.get("paid_time") or r.get("updated")
            if req.has("when|date|time|last|most recent"):
                require(when)
            return display + " was " + str(value) + (f" on {render_date(data, when)}" if when else "")
        require(not req.has("date|when|time"))
    result = f"The {LABELS[role]} is {value}"
    if rows and role in {"total", "net", "charge", "refund"}:
        r = one(rows)
        if role == "refund" and r.get("state"):
            result += f" (status {text(r.get('state')).replace('_', ' ')})"
        elif (state := payment_state(r)) and (r.kind == "event" or state not in _SETTLED):
            result += f" (payment {state})"
    return result


def payment_report(purchase):
    events = purchase.data.related(purchase.header, "event", parents=False)
    report = describe(
        purchase.data,
        purchase.header,
        events,
        purchase.req,
        "last" if purchase.req.has("last|latest") else "paid",
    )
    return reply(f"{purchase.title}. {report}")
