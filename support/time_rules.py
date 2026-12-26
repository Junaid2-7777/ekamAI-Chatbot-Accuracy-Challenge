"""Evaluate complementary relative time conditions on public policy text.

Operate only on complete applicable clauses. Preserve the actual text,
the basis for the comparison and the distinction between may and must.
"""

import re

from support import policy
from support.evidence import number, one, qty, reply, require, text
from support.language import as_number, tokens

_UNITS = {"min": 1, "hour": 60, "day": 1440}
_TEENS = "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def _value(s):
    if s in _TEENS:
        return 13 + _TEENS.index(s)
    head, _, tail = s.partition(" ")
    if head in _TENS:
        units = as_number(tail) if tail else 0
        require(units is not None and 0 <= units < 10 and int(units) == units)
        return 20 + _TENS.index(head) * 10 + units
    if s in {"a", "an"}:
        return 1
    v = as_number(s)
    require(v is not None)
    return v


def _minutes(phrase, unit):
    v = _value(phrase)
    require(v > 0)
    return v * _UNITS[unit]


def _duration(minutes):
    for name, size in (("day", 1440), ("hour", 60), ("minute", 1)):
        if minutes % size == 0 and (name != "day" or minutes >= 4320):
            v = minutes / size
            return f"{qty(v)} {name}" + ("" if v == 1 else "s")
    return f"{qty(minutes)} minutes"


def _lead(req):
    if not req.has("before|ahead|prior|pehle|pahle"):
        return None
    vals = re.findall(r"\b([\d.]+) (min|hour|day) (?:before|ahead|prior|pehle|pahle)\b", req.q)
    if not vals:
        return None
    require(
        not req.has(
            "after|later|approximately|about|less|more|except|within|under|over|at least|at most|business|working|medical|weather|staff|operator|waiver|promo|or|extra|emergency|dispatch|shipping|payment date|no show"
        )
        and len([t for t in req.parts if re.match(r"\d", t)]) == 1
    )
    value, unit = one(vals)
    return number(value) * _UNITS[unit]


def refund(req, winners):
    if (
        len(winners) != 2
        or not req.has("refund|refundable|paise wapas|money back")
        or not req.has(r"cancel\w*")
    ):
        return None
    rows = [w.row for w in winners]
    fields = ("applies_to", "applies_to_type", "scope", "applicable_to", "applies_to_class")
    if any(r.pick(*fields) != rows[0].pick(*fields) for r in rows):
        return None
    rules = []
    for winner in winners:
        # An appended exception changes the conditions of the rule.
        require(policy.clause_text(winner.row) == text(winner.row.get("body"), 750))
        require(winner.row.pick("is_enforced") is not False)
        body = " ".join(tokens(winner.row.get("body"), language=True))
        m = re.fullmatch(
            r"(?:cancellation(?:s)?(?: made)?|booking(?:s)? cancel(?:led|ed)) "
            r"(more than|over|at least|within|less than|under|at most) "
            r"([a-z]+(?: [a-z]+)?|\d+(?:\.\d+)?) (min|hour|day) "
            r"(?:before|prior to|of) (?:the )?((?:scheduled )?(?:event|session|visit|departure|start|class|appointment|check in|tour)(?: date| time| start time)?) "
            r"(receive (?:a )?full refund(?: of (?:the )?advance paid)?|are fully refundable|are (?:not|non) refundable|receive no refund|are ineligible for (?:(?:a|any) )?refund)",
            body,
        )
        if not m:
            return None
        positive = bool(re.search(r"\bfull(?:y)?\b", m[5]))
        if winner.row.has("is_refundable"):
            require(winner.row.pick("is_refundable") is positive)
        rules.append((m[1], _minutes(m[2], m[3]), m[4], positive, winner))
    lead = _lead(req)
    if lead is None:
        return None
    limit = one({r[1] for r in rules})
    anchor = one({r[2] for r in rules})
    require(
        all(
            not req.has(k) or k in anchor
            for k in (
                "departure",
                "arrival",
                "pickup",
                "boarding",
                "check in",
                "appointment",
                "visit",
                "session",
                "class",
                "flight",
                "trip",
                "delivery",
            )
        )
    )
    # Don't infer equality from an isolated "within" or fill a gap between
    # two strict thresholds. Distinct sides must agree on the anchor.
    require({r[3] for r in rules} == {True, False})
    ops = {r[0] for r in rules}
    require(
        bool(ops & {"over", "more than", "at least"})
        and bool(ops & {"within", "less than", "at most", "under"})
    )
    applies = {
        "over": lead > limit,
        "more than": lead > limit,
        "at least": lead >= limit,
        "within": lead <= limit,
        "at most": lead <= limit,
        "under": lead < limit,
        "less than": lead < limit,
    }
    _, _, _, positive, w = one(r for r in rules if applies[r[0]])
    relation = "more than" if lead > limit else "less than" if lead < limit else "exactly"
    answer = "Yes" if positive else "No"
    return reply(
        f"{answer}. {_duration(lead)} before the {anchor} is {relation} {_duration(limit)}. {w.render(req)}"
    )


def late(req, winners):
    if (
        len(winners) != 1
        or not req.has("late|delay|der")
        or not req.has("arrive|arrival|reach|slot|pahunche|pahunchu")
    ):
        return None
    winner = one(winners)
    rendered = winner.render(req)
    v = re.findall(r"\b(\d+(?:\.\d+)?) (min|hour) late\b", req.q)
    if not v or req.has(
        "more|less|under|over|at least|at most|before|early|refund|pay|cost|before|approximately"
    ):
        return None
    rule = " ".join(tokens(winner.row.get("body"), language=True))
    m = re.fullmatch(
        r"(?:visitors?|customers?|guests?|attendees?) arriving (more than|at least|over) ([a-z]+(?: [a-z]+)?|\d+) (min|hour) after (?:the )?(?:scheduled )?(?:slot|start|appointment|entry|session) time (?:may|can|will|must|are) .+",
        rule,
    )
    if not m or winner.row.pick("is_enforced") is False:
        return None
    cutoff = _minutes(m[2], m[3])
    given = _minutes(*one(v))
    qualifies = given >= cutoff if m[1] == "at least" else given > cutoff
    compare = "meets" if qualifies else "does not meet"
    return reply(
        f"Arriving {_duration(given)} late {compare} the condition of {m[1]} {_duration(cutoff)}. {rendered}"
    )
