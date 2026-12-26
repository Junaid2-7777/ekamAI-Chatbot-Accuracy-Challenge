"""Evaluate a public tier offer without inspecting a private customer profile."""

import re

from support.evidence import money, one, reply, require, text
from support.faq import SCOPED_FIELDS, Clause
from support.language import Request, as_number, tokens
from support.policy import current_rule
from support.ranges import bounds, within
from support.reader import Data

# An amount is accepted only when explicitly named as money. "Order 1200"
# on its own is a possible order reference, never a customer's spend.
_MONEY = r"(?:inr|rs|rupee)"
_DIGITS = r"\d+(?:[,.]\d+)*(?:k)?"
_LEVELS = {"tier", "loyalty_tier", "membership_tier", "membership_type", "customer_type"}
_ALL = {"*", "all", "any", "general", "global", "everyone"}


def requested(req: Request):
    return (
        req.has("discounts?|rebates?|loyalty benefits?")
        and req.has("tier|members?|membership|loyalty|rewards?|level")
        and not req.has(
            "mila|mili|paid|applied|availed|received|deducted|discounted|invoice|statement|last order|did i|on file|history|register|apply|redeem|approve|points|status|account|balance"
        )
    )


_FILLER = set(
    """
    tier loyalty reward every all your their my any a the as what this kya mera meri which rewards
    of for membership customer customers member members discount price and level gets can ka ke ko
    mein koi pe par are receive receives has hai hain only is on to with offers applies
""".split()
)


def _level(words: str):
    candidates = re.findall(r"\b([a-z]+) (?:tier|members?|membership|level)\b", words)
    candidates.extend(re.findall(r"\b(?:tier|level) (?:is |hai )?([a-z]+)\b", words))
    return set(candidates) - _FILLER


def _amount(q):
    found = [m[1] or m[2] for m in re.finditer(rf"\b(?:{_MONEY} ({_DIGITS})|({_DIGITS}) {_MONEY})\b", q)]
    return as_number(one(found)) if found else None


def match(data: Data, req: Request):
    if req.has(
        r"kitna (?:bachega|bachta|bachenge)|how much (?:do|will|would|can) i save|amount saved|calculate my savings"
    ):
        require(_amount(" ".join(tokens(req.raw.replace("₹", " INR "), language=True))))
    selected = _level(req.q)
    require(len(selected) <= 1)
    statements = []
    for row in data.rows("rule"):
        if not row.get("body") or not current_rule(data, row):
            continue
        topic = str(row.get("heading") or "")
        body = " ".join(tokens(str(row.get("body")), language=True))
        if not re.search(
            r"\b(?:discounts?|rebates?|\d+(?:\.\d+)? (?:percent )?off)\b", topic + " " + body, re.I
        ):
            continue
        if any(
            str(row.fields[k]).lower() not in _ALL for k in row.fields.keys() & (SCOPED_FIELDS - _LEVELS)
        ):
            continue
        tiers = {str(row.fields[k]).strip().casefold() for k in row.fields.keys() & _LEVELS}
        tiers -= _ALL
        explicit = " ".join(tokens(topic, language=True))
        if not tiers and not re.search(
            r"\b(?:member\w*|tier|loyalty|rewards?)\b", explicit + " " + body
        ):
            continue
        rendered = Clause(row, set(), set(), 0).render(req)
        if tiers:
            rendered = f"For {text(one(tiers), 35)} members, {rendered}"
        statements.append((tiers | _level(body) | _level(explicit), rendered))
    require(statements)
    quoted = [line for targets, line in statements if not selected or not targets or selected & targets]
    if not quoted:
        require(selected)
        # No claim that the user has this tier or that other programs cannot exist.
        quoted = [
            f"No matching {text(one(selected), 35)} tier discount is listed here.",
            *(line for _, line in statements),
        ]
    elif (
        len(quoted) == 1
        and selected
        and req.has("orders?|bill|basket|cart|spend|purchase|labor|labour|value")
    ):
        if spent := _amount(" ".join(tokens(req.raw.replace("₹", " INR "), language=True))):
            decision = _calculation(quoted[0], spent, req, data)
            if decision:
                quoted.append(decision)
    return reply(". ".join(dict.fromkeys(s.rstrip(".") for s in quoted)))


def _calculation(clause, spent, req, data):
    q = " ".join(tokens(clause.replace("₹", " INR ").replace("%", " percent "), language=True))
    if data.currency() not in {None, "INR"} or req.has(
        "usd|dollar|eur|gbp|not|except|plus|or|under|over|above|below|points|multiple|less|more"
    ):
        return None
    if re.search(
        r"\b(?:except|only|not|capped|limit|up to|maximum|coupon|after|before|first|minimum|tax|selected|eligible|exclusive|unless|additional|delivery|but|plus|and|or|valid|until|exclud\w*|voucher|once|combined|weekend\w*|weekday\w*)\b",
        q,
    ):
        return None
    if not re.search(r"\b(?:orders?|bills?|purchases?|cart|basket)\b", q):
        return None
    pct = re.search(r"\b(\d+(?:\.\d+)?) percent (?:discount|rebate|off)\b", q)
    if not pct or len(re.findall(r"\b\d+(?:[.,]\d+)*\b", q)) != 2:
        return None
    rate = as_number(pct[1])
    guard = bounds(q)
    if len(guard) != 1 or guard[0].unit not in {"rs", "rupee", "inr"} or not rate or rate > 100:
        return None
    if not within(spent, guard):
        return f"An order of {money(spent, 'INR')} does not meet the stated threshold."
    saving = spent * rate / 100
    if round(saving, 2) != saving:
        return None
    return f"For an order of {money(spent, 'INR')} under these conditions, the discount would be {money(saving, 'INR')}, leaving {money(spent - saving, 'INR')}."
