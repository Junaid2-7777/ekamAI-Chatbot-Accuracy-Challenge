"""Public procedures. Match complete clauses and headings, not arbitrary row snippets."""

import re

from support import policy
from support.evidence import money, number, one, qty, reply, require, text
from support.language import Request, as_number, noun, tokens
from support.reader import Data

_GROUPS = [
    {"damage", "damaged", "damages", "broken", "breakage", "compensation"},
    {"pick", "pickup", "collect", "collection", "collecting"},
    {"document", "documents", "proof", "bring", "carry"},
    {"transfer", "switch", "transferring", "transferred"},
    {"reschedule", "rescheduling", "postpone"},
    {"late", "overdue", "delay", "delayed"},
    {"renew", "renewal", "renewals", "renewing", "extend", "extension"},
    {"payment", "pay", "paying", "payments"},
    {"delivery", "deliver", "shipping", "ship"},
    {"replacement", "replace", "exchange"},
    {"refund", "refunded", "refunds"},
    {"dispatch", "dispatched", "dispatching"},
    {"parking", "park", "carpark"},
    {"bag", "luggage", "baggage"},
    {"change", "modify", "modification"},
    {"children", "child", "kid", "kids"},
    {"wifi", "wi-fi", "internet"},
]
_LEXICON = {v: min(group) for group in _GROUPS for v in group}
_COMMON = set(
    "a the by for to an your i my our their is be are how can what when policy rule term do does on in it time have has me at and need free fee charge cost if this that you allow price one day book customer of with or per please about tell any get".split()
)


def concepts(value: str):
    words = {noun(t) for t in tokens(value)}
    return {_LEXICON.get(t, t) for t in words - _COMMON if len(t) > 2 and not t.isdigit()}


def candidate(data: Data, req: Request):
    if (
        req.has(r"what if|can i still|am i|my order|is it possible|is my|can you|are we|should i pay")
        or req.codes
    ):
        return None
    if not req.has(
        r"how|what|when|polic\w*|rules?|terms?|documents?|bring|require\w*|conditions?|need|do i|can i"
    ):
        return None
    keys = concepts(req.q)
    matches = []
    for row in data.rows("rule"):
        if not row.get("body"):
            continue
        title = concepts(str(row.get("heading") or ""))
        body = concepts(str(row.get("body")))
        specific = keys & title
        related = keys & body
        if not specific and len(related) < 2:
            continue
        if any(
            k in row.fields and row.fields[k] is not None
            for k in ("branch_id", "site_id", "product_id", "plan_id", "tier", "region", "channel")
        ):
            continue
        if not policy.current_rule(data, row):
            continue
        matches.append((3 * len(specific) + len(related), row))
    if not matches:
        return None
    best = max(s for s, _ in matches)
    row = one(r for score, r in matches if score == best)
    return reply(text(row.get("body"), 750))


def overdue(data: Data, req: Request):
    clause = one(
        text(r.get("body"), 750)
        for r in data.rows("rule")
        if re.search(r"\b(?:overdue|late|fine)\b", str(r.get("heading")), re.I)
        and policy.current_rule(data, r)
    )
    m = re.search(r"\b(\d+) day\b", req.q)
    if not m:
        return reply(clause)
    count = re.search(r"\b(\w+) (?:copies|copy|items?|books?)\b", req.q)
    require(count)
    n = as_number(count[1])
    require(n and n == int(n))
    rate = re.search(policy._AMOUNT + r"\s+per day per (?:overdue )?(?:copy|item|book)", clause, re.I)
    require(rate and not re.search(r"(?:except|grace|waiver|working days|unless)", clause, re.I))
    daily = policy._amount(rate[1])
    subtotal = daily * number(m[1])
    if maximum := re.search(
        rf"(?:maximum|cap)\D*?{policy._AMOUNT} per (?:copy|item|book)", clause, re.I
    ):
        subtotal = min(subtotal, policy._amount(maximum[1]))
    else:
        require(not re.search(r"maximum|limit|cap", clause, re.I))
    return reply(
        f"For {qty(n)} {'copy' if n == 1 else 'copies'} overdue by {m[1]} days, the fine is {money(n * subtotal, data.currency())}. {clause}"
    )
