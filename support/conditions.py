"""Bind a general question to the decisive condition before using prior receipt state."""

import re

from support import faq, policy, terms, time_rules
from support.dialogue import Frame
from support.evidence import one, reply, require
from support.language import Request, tokens


def topic(req: Request):
    timed = req.has(r"\d+ (?:min|hour)") and all(
        s.isdigit() and req.has(rf"{s} (?:min|hour)") for s in req.codes
    )
    if (req.codes and not timed) or req.has(
        r"my|our|this|that|it|its|mere|mera|mereko|meri|mujhe|is order|uska|iska|already|yesterday|today|changed|please (?:cancel|move|reschedule)|for me|do it|made|gave|paid|received|refund\w*|actual|complaint|waive|apply|credit my"
    ):
        return None
    if (
        req.has(r"cancel\w*")
        and req.has("avoid|bachne|bacha|bachu|bache")
        and req.has("fee|charge|penalty|fine")
        and req.has("pehle|pahle|before|advance|how early|how far|notice|how long")
    ):
        return "notice"
    if (
        req.has(r"reschedul\w*|date change|change the date|move a booking")
        and req.has(
            r"kitna baar|how many times?|maximum number|unlimited|as many times|jitn[ai].*baar|limit"
        )
        and not req.has(
            "discount|cost|fee|price|charge|previously|remaining|left|last|history|did i|done|was"
        )
    ):
        return "changes"
    if (
        req.has("late|der")
        and req.has("pahunch|pahuncha|pahunchi|arrive|arriving|reach")
        and req.has("if|agar")
        and not req.has("fee|charge|cost|pay|price|discount|cancel|policy for")
    ):
        return "arrival"
    if (
        req.has("returns?|returning|returned")
        and req.has(
            r"without (?:the |a |an )?(?:original )?receipt|no receipt|bina (?:original )?receipt|receipt ke bina"
        )
        and not req.has("how many|how long|window|day")
    ):
        return "receipt"
    if (
        req.has("bulk|volume|quantity")
        and req.has("discounts?|chhoot")
        and req.has(
            r"kitna (?:quantity|units?|pieces?)|minimum (?:quantity|order quantity|units?)|how many (?:units?|items?|pieces?)|at what quantity"
        )
        and not req.has(r"\d+|percent|rate|how much")
    ):
        return "volume"
    if (
        req.has("express (?:delivery|shipping)")
        and req.has("available|availability|offer|option|enabled|milta|milti")
        and not req.has(
            "charges?|cost|price|time|how long|fee|contact|phone|hours?|when|kab|code|zip|where"
        )
    ):
        return "express"
    return None


# Quoting the exact clause can preserve a restriction that a yes/no answer would lose.
# Use only directly relevant, unscoped and current clauses.
_EVIDENCE = {
    "notice": (
        r"cancel\w*",
        r"hours?|days?|minutes?|min",
        r"fee|charge|penalt\w*|fine",
        r"before|advance|prior|notice",
    ),
    "changes": (r"reschedul\w*|date changes?", r"once|twice|times?|unlimited"),
    "arrival": (r"arriv\w*|reach\w*", r"late|after (?:the )?.*time"),
    "receipt": (
        r"return\w*|exchange\w*",
        r"without (?:the |a |an )?(?:original )?receipt|no receipt|receipt is not",
    ),
    "volume": (r"bulk|quantity|volume", r"discounts?|off", r"quantit\w*|units?|pieces?|items?"),
    "express": (
        r"express",
        r"shipping|delivery",
        r"unavailable|available|enabled|disabled|suspended|offered",
    ),
}
_OPERATORS = set(
    """
a an the for on to in of with at about me please i if allowed possible could can may must how many what when would
have do does get is are be need should there one as like up option you your allow maximum before advance time ko early far
or long only and full much wants main mai now right currently we have any kitna kya hai hain agar toh to ka ki se ke
ho pe par ek me mein liye kar karna karne lagega karein karu karun sakta sakte kiya hoga hote hogi batao dena
bataiye bataiyega dene hai bhi hota wala more than over after less within at least exactly just want need
minimum max min details rule rules policy booking bookings appointment allowed confirm per order
""".split()
)
_VOCAB = {
    "notice": "cancellation cancel avoid bachne bachu bacha bache charge fee penalty fine notice pehle pahle batana zaroori zaruri give service slot charges",
    "changes": "reschedule rescheduled rescheduling change date number many times time baar bar jitna jitni utni utna chahein chahe unlimited limit maximum possible move",
    "arrival": "late arrival arrive arriving pahunch pahuncha pahunchi gaya der reach min hour zyada kam slot start happens happen",
    "receipt": "returns return returned returning exchange receipt bina original without no allowed milta milega milti credit store items item",
    "volume": "quantity units unit pieces items bulk volume discount discounts milta chhoot get applies apply minimum eligible qualify",
    "express": "express delivery shipping availability available offer option options enabled provide milta milti mil sakti sakta this time",
}


def general(data, req, key):
    allowed = _OPERATORS | set(_VOCAB[key].split())
    if any(w not in allowed and not (key == "arrival" and w.isdigit()) for w in req.parts):
        return None
    rows = []
    for row in data.rows("rule"):
        if not row.get("body") or not faq.allowed(row) or not policy.current_rule(data, row):
            continue
        words = " ".join(
            tokens(str(row.get("heading") or "") + " " + str(row.get("body")), language=True)
        )
        if not all(re.search(rf"\b(?:{p})\b", words) for p in _EVIDENCE[key]):
            continue
        if row.pick("applies_to", "applicability") not in (None, "all", "everyone", "global", "*"):
            continue
        rows.append(faq.Clause(row, set(), set(), 1))
    if not rows:
        return None
    winner = one(rows)
    if key == "arrival":
        if value := time_rules.late(req, rows):
            return value, Frame("policy", "arrival")
    line = winner.render(req)
    if key == "express":
        state = terms.values(data, "express")
        if state:
            disabled = bool(
                re.search(
                    r"\b(?:disabled|suspended|unavailable|not (?:available|offered)|no longer)\b",
                    line,
                    re.I,
                )
            )
            require(terms.boolean(one(state)) != disabled)
    return reply(line), Frame("policy", key)
