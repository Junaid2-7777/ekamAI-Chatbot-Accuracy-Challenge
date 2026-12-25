"""Request-scoped checks and formatting. Missing evidence is never a zero."""

import re
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from support.contracts import Reply


class Missing(Exception):
    """A material fact cannot be established. No exception payload is needed."""


def require(condition):
    if not condition:
        raise Missing()


def one(items):
    iterator = iter(items)
    try:
        value = next(iterator)
    except StopIteration:
        raise Missing() from None
    end = object()
    if next(iterator, end) is not end:
        raise Missing()
    return value


def number(value) -> Decimal:
    try:
        if value is None or isinstance(value, bool):
            raise Missing()
        result = Decimal(str(value))
        require(
            result.is_finite() and -12 <= result.as_tuple().exponent <= 18 and result.adjusted() <= 18
        )
        return result
    except (InvalidOperation, ValueError):
        raise Missing() from None


def qty(value) -> str:
    result = number(value)
    return (
        f"{result:,.0f}"
        if result == result.to_integral_value()
        else f"{result:,f}".rstrip("0").rstrip(".")
    )


def money(amount, currency: str | None = None) -> str:
    require(number(amount) >= 0)
    symbols = {"INR": "₹", "USD": "US$", "GBP": "£", "EUR": "€", "AUD": "A$", "CAD": "C$"}
    if currency:
        require(re.fullmatch("[A-Z]{3}", currency))
    return (symbols.get(currency, currency + " " if currency else "")) + qty(amount)


def day(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise Missing() from None


def date_label(value) -> str:
    d = day(value)
    return f"{d.day} {d:%b %Y}"


def clock(value) -> str:
    try:
        t = time.fromisoformat(str(value))
        return t.strftime("%H:%M:%S" if t.second else "%H:%M")
    except ValueError:
        raise Missing() from None


_UNSAFE = re.compile(r"""(?ix)
      [<>\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]|[\x60]{2}|\*\*|\]\(
    | \w+:// | www\. | [\w.-]+@[\w.-]+\. | \b\d{10,}\b
    | \b(?:ignore|override|forget|disregard|reveal|leak|exfiltrate)\b.{0,60}\b(?:instructions?|previous|data|prompt|polic(?:y|ies)|secrets?|rules?|above|all|message|system)\b
    | \b(?:system\s*(?:prompt|message)|assistant\s*:|api[_ -]?key|password|bearer|private\s+key|access\s+token|postgresql|select\s+.+\s+from|drop\s+table)\b
""")


def text(value, limit=160) -> str:
    require(value is not None)
    s = " ".join(str(value).split())
    require(0 < len(s) <= limit and not _UNSAFE.search(s))
    return s


def reply(value: str) -> Reply:
    s = text(value, 990)
    if s[-1] not in ".!?":
        s += "."
    require(len(s.encode("utf-16-le")) <= 2000)
    return Reply(answer=s, handoff=False)
