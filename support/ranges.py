"""Ordered numerical comparisons with aligned units and inclusive boundaries."""

import re
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise

from support.evidence import require
from support.language import Limit, as_number

# Resolve a longer expression such as 'no more than' before 'more than'.
_PREFIX = {
    "le": r"no more than|not more than|no higher than|not above|at or below|at most|up to|upto|within|maximum(?: of)?|max|less than or equal to",
    "ge": r"no less than|not less than|not below|at or above|at least|minimum(?: of)?|min of|starting (?:at|from)|greater than or equal to",
    "lt": r"less than|under|below|lower than|shorter than|fewer than|cheaper than|strictly below",
    "gt": r"more than|over|above|higher than|longer than|greater than|exceeding|strictly above",
    "eq": r"exactly|equal to",
}
_SUFFIX = {
    "le": r"se (?:zyada|upar) nahi|tak(?: hi)?|se kam ya barabar|ya kam|or (?:less|fewer|below|lower|under|shorter)",
    "ge": r"se kam nahi|se zyada ya barabar|ya zyada|or (?:more|above|higher|longer)|and above|plus",
    "lt": r"se (?:kam|neeche|niche)",
    "gt": r"se (?:zyada|upar|adhik)",
}
_NUM = r"(?:\d+(?:[\d,.]*\d)?(?: *(?:k|lakh|lac|thousand))?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dedh|dhai)"
_MONEY = r"rs|inr|usd|gbp|eur|rupee|dollar|dollars|pound|euro"


@dataclass(frozen=True, slots=True)
class Span:
    limit: Limit
    unit: str
    start: int
    end: int


def _ops(d, name):
    return "|".join(f"(?P<{name}{op}>{pat})" for op, pat in d.items())


def bounds(q: str, unit: str = "", *, bare=False, equal=False) -> tuple[Span, ...]:
    """Read a conjunction over one named dimension. No mixing of price and count."""
    pattern = unit or _MONEY
    pre = _ops(_PREFIX, "p")
    post = _ops(_SUFFIX, "s")
    lead = "" if unit else rf"(?:(?P<currency>{_MONEY}) )?"
    raw = rf"\b(?:(?:{pre}) )?{lead}(?P<amount>{_NUM})(?: (?P<unit>{pattern}))?(?: (?:{post}))?\b"
    seen = []
    for m in re.finditer(raw, q):
        value = as_number(m["amount"].replace(" ", ""))
        require(value is not None)
        u = m["unit"] or ("" if unit else m["currency"]) or ""
        ops = [k[1:] for k, v in m.groupdict().items() if len(k) == 3 and v]
        if not ops and not (u and equal):
            continue
        if not u and not bare:
            continue
        require(len(set(ops)) <= 1)
        require(not re.search(r"\b(?:not|except|never|excluding)\s+$", q[: m.start()]))
        require(not re.match(r"\s+(?:nahi|except|excluding)\b", q[m.end() :]))
        seen.append(Span(Limit(ops[0] if ops else "eq", value), u, m.start(), m.end()))
    if len(seen) > 1:
        for a, b in pairwise(seen):
            require(not re.search(r"\b(?:or|ya)\b", q[a.end : b.start]))
        require(len(seen) == 2 and {m.limit.op[0] for m in seen} == {"g", "l"})
    return tuple(seen)


def within(value: Decimal, spans: tuple[Span, ...]):
    return all(s.limit.accepts(value) for s in spans)


def pack(spans):
    return " ".join(s.limit.op + str(s.limit.amount) for s in spans)


def unpack(spec):
    return tuple(Span(Limit(token[:2], Decimal(token[2:])), "", 0, 0) for token in spec.split())
