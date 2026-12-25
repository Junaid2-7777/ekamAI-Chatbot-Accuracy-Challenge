"""Validity windows for offers and dated price revisions."""

from datetime import date, datetime

from support import terms
from support.evidence import day, one, require
from support.reader import Data, Row

_START = (
    "effective_from",
    "valid_from",
    "applies_from",
    "active_from",
    "effective_date",
    "valid_from_date",
    "sale_start_date",
    "price_start",
)
_END = (
    "effective_to",
    "effective_until",
    "valid_to",
    "valid_until",
    "expires_on",
    "applies_until",
    "valid_through",
    "sale_end_date",
    "price_end",
)
_PRICE_START = (*_START, "starts_on", "from_date", "start_date", "date_from", "starts_at", "start_at")
_PRICE_END = (*_END, "ends_on", "to_date", "end_date", "date_to", "ends_at", "end_at")


def window(row: Row, at: datetime | date | None, *, price=False):
    start = row.pick(*(_PRICE_START if price else _START))
    end = row.pick(*(_PRICE_END if price else _END))
    if not (start or end):
        return True
    require(at)
    for raw, lower in ((start, True), (end, False)):
        if not raw:
            continue
        if len(str(raw)) <= 10:
            if day(raw) > day(at) if lower else day(raw) < day(at):
                return False
        else:
            # No timestamp precision from a date-only reference.
            require(isinstance(at, datetime))
            dt = datetime.fromisoformat(str(raw))
            require(bool(at.tzinfo) == bool(dt.tzinfo))
            if dt > at if lower else dt < at:
                return False
    return True


def attach(data: Data, offers, when=None):
    rate_parents = {e.parent for e in data.edges if data.shapes[e.child].kind == "tariff"}
    if not rate_parents and not any(
        s.kind == "offer" and s.fields.keys() & set(_START + _END) for s in data.shapes.values()
    ):
        return
    at = when or terms.reference(data)
    for option in offers:
        option.at = at
        option.rates = tuple(
            dict.fromkeys(
                r
                for parent in option.rows
                if parent.oid in rate_parents
                for r in data.related(parent, "tariff", parents=False)
            )
        )


def quote(rates, at, rows):
    require(at)
    active = [r for r in rates if r.active() and window(r, at, price=True)]
    # When changes have only a start column, each succeeding entry supersedes
    # the preceding one. With explicit end columns, reject overlapping prices.
    if len(active) > 1 and all(not r.has(*_PRICE_END) and r.pick(*_PRICE_START) for r in active):
        require(len({r.oid for r in active}) == 1)
        since = max(r.pick(*_PRICE_START) for r in active)
        active = [r for r in active if r.pick(*_PRICE_START) == since]
    chosen = one(active)
    for name in (
        "store_id",
        "branch_id",
        "site_id",
        "location_id",
        "region",
        "tier",
        "customer_type",
        "channel",
        "minimum_qty",
        "min_quantity",
        "membership_type",
    ):
        if chosen.fields.get(name) not in (None, "all", "global", "*"):
            require(any(r.fields.get(name) == chosen.fields[name] for r in rows))
    return chosen
