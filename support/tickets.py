"""Admission products with optional inclusions and explicit eligibility limits."""

import re
from dataclasses import dataclass

from support import faq, ledger, policy, relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, normalize, noun
from support.matching import Index
from support.reader import Row
from support.structure import label

_TITLE = ("product_name", "ticket_type", "pass_name", "plan_name", "title")
_INCLUDES = (
    "includes_activity",
    "included_activity_code",
    "included_activity_id",
    "bundled_activity_id",
)
_VALID = ("valid_days", "validity_days", "days_valid", "valid_for_days")
_RATE = ledger.money_fields("price unit_price base_price ticket_price admission_fee fee")
_GROUP = (
    "admission admissions product including include includes included activity any bundle bundled "
    "ticket tickets passes pass entry karta karti kharid kharidna sakte sakta sakti hain sale available "
    "buy purchase inactive disabled without attached validity valid last long day still now koi comes jo koi nahi don t does doesn carry sale purchase still"
)
_EXTRA = {noun(t) for t in _GROUP.split()}
_PARTY = {
    noun(t)
    for t in "child children kids adult aged ages age below younger year saal kam under hain agar regular standard free visiting cost cover total enter old".split()
}


def _ticket(s):
    return s.kind == "offer" and s.fields.keys() & set(_TITLE) and s.fields.keys() & set(_INCLUDES)


def supported(data):
    return any(_ticket(s) for s in data.shapes.values())


def _inclusion(data, row):
    """A missing activity link means none listed. Never guess a dangling code."""
    value = row.pick(*_INCLUDES)
    if value is None or value is False:
        return ""
    if value is True:
        return "an activity"
    targets = [
        r
        for r in data.rows("offer")
        if r.has("activity_name", "activity_title")
        and (
            value
            in (
                r.pick("activity_code"),
                r.pick("activity_id"),
                r.pick("activity_name"),
                r.pick("activity_title"),
            )
        )
    ]
    return text(one(targets).pick("activity_name", "activity_title"))


@dataclass(frozen=True)
class Ticket:
    source: Row
    title: str
    active: bool
    included: str
    fee: ledger.Amount

    def describe(self):
        attrs = [str(self.fee), "active" if self.active else "inactive, unavailable for purchase"]
        if self.source.has(*_VALID):
            n = number(self.source.pick(*_VALID))
            require(n > 0 and n == int(n))
            attrs.append(f"valid for {qty(n)} day" + ("s" if n != 1 else ""))
        attrs.append("includes " + self.included if self.included else "no included activity listed")
        return self.title + " · " + ", ".join(attrs)

    def ordinary(self):
        # A family/group bundle's unit cannot automatically be treated as
        # a single admission. Concessions may be conditional on status.
        if not self.active or not re.fullmatch(
            r"(?:(?:adult|regular|standard|general|single|one|day) )+(?:entry|ticket|admission|pass)(?: ticket)?",
            normalize(self.title),
        ):
            return False
        if self.source.has("product_kind", "product_type", "ticket_kind"):
            kind = self.source.pick("product_kind", "product_type", "ticket_kind")
            if not kind or label(kind) not in {
                "adult",
                "day",
                "single",
                "single_day",
                "standard",
                "regular",
                "general",
                "individual",
                "day_pass",
            }:
                return False
        for key in (
            "age_limit",
            "eligibility",
            "minimum_age",
            "min_age",
            "restrictions",
            "conditions",
            "audience_type",
            "requires_membership",
            "member_only",
            "is_group",
            "group_size",
            "minimum_group_size",
        ):
            if self.source.has(key) and self.source.pick(key) is not False:
                return False
        return True


def _party(data, req, tickets):
    # Only a strict age comparison plus an explicit, current free-entry
    # rule justifies zero. Show every condition, including accompaniment.
    require(not list(relevance.unbound(data, req, {}, _EXTRA | _PARTY)))
    require(
        not req.has("more than|over|older|not|without|discount|tax|gst|except|only|plus|additional|or")
    )
    adults = int(one(re.findall(r"\b(\d+) adults?\b", req.q)))
    children = int(one(re.findall(r"\b(\d+) (?:children|kids?|child)\b", req.q)))
    age = int(
        one(
            x or y
            for x, y in re.findall(
                r"\b(?:below |under |younger than )(\d+)\b|\b(\d+) (?:saal|year) se kam\b", req.q
            )
        )
    )
    require(0 < adults <= 100 and 0 < children <= 100 and 0 < age < 18)
    require(len([t for t in req.parts if as_number(t) is not None]) == 3)
    candidates = []
    for r in data.rows("rule"):
        if not r.get("body") or not policy.current_rule(data, r) or not faq.allowed(r):
            continue
        if r.has("is_enforced", "is_applicable") and r.pick("is_enforced", "is_applicable") is not True:
            continue
        if r.has("applies_to") and normalize(r.pick("applies_to")) not in {
            "admission",
            "entry",
            "all",
            "visitor",
            "all visitor",
            "all admission",
            "everyone",
        }:
            continue
        clause = policy.clause_text(r)
        m = re.fullmatch(
            r"(?:children|kids) (?:under|below|younger than) ([a-z]+|\d+) (?:years?(?: of age| old)? )?(?:enter free|enter for free|admitted free|are admitted free|have free entry)(?: (?:but |and )?(?:must be |when |if )?accompanied by an adult(?: at all times)?)?\.?",
            clause,
            re.I,
        )
        if m:
            candidates.append((clause, as_number(m[1])))
        elif re.search(r"\b(?:children|kids|child)\b", clause, re.I):
            require(False)
    clause, limit = one(candidates)
    require(limit and age <= limit)
    regular = [t for t in tickets if t.ordinary()]
    require(regular and len({t.fee.currency for t in regular}) == 1)
    best = min(t.fee.value for t in regular)
    choices = " or ".join(sorted(t.title for t in regular if t.fee.value == best))
    rate = money(best, regular[0].fee.currency)
    result = money(best * adults, regular[0].fee.currency)
    return reply(
        f"{clause.rstrip('.')}. For {children} children under {age}, entry is free on those terms. Lowest regular single-entry price I found for {adults} adults is {choices} at {rate} each, {result} before separate fees or taxes. This excludes special rates and group packages"
    )


def answer(data, req):
    if req.has(
        "cancel|cancelled|refund|reschedule|rule|policy|student|discount|fee waiver|already|my booking|payment|paid"
    ):
        return None
    prior = (
        req.prior
        if req.prior.topic == "ticket" and req.has("that|these|it|them|those|its|and how|uska")
        else Frame("ticket")
    )
    rows = [r for r in data.rows("offer") if _ticket(r.shape)]
    index = Index()
    for i, r in enumerate(rows):
        index.add(i, "subject", r.pick(*_TITLE), exact=True)
        index.add(i, "code", r.get("code"), exact=True)
    hits, frame = index.search(req, prior)
    if (
        not hits
        and req.has("free|policy|allowed|children|child|rules|restrictions")
        and not req.has("adults?")
    ):
        return None
    if not hits and not prior.operation and not req.has("admissions?|ticket|tickets|entry|passes|pass"):
        return None
    require(prior.operation != "party" or hits)
    require(
        rows
        and not req.has(
            "refund|cancel|service|contact|address|opening|location|book for me|buy for me|place order"
        )
    )
    choices = [r for i, r in enumerate(rows) if all(i in h.values for h in hits.values())]
    require(choices)
    tickets = [
        Ticket(
            r,
            text(r.pick(*_TITLE)),
            policy.current_rule(data, r),
            _inclusion(data, r),
            ledger.price_of(r, data, _RATE),
        )
        for r in choices
    ]
    if (
        req.has("adults?")
        and req.has("kids?|child|children")
        and req.has("price|cost|total|cheapest|lowest")
    ):
        require(not hits)
        return _party(data, req, tickets), Frame("ticket", "party")
    require(not list(relevance.unbound(data, req, hits, _EXTRA)))
    require(
        not req.has(
            r"tax|gst|budget|before|after|under|above|below|except|excluding|remaining|at least|less than|more than|total|together|stock|where|when|capacity"
        )
    )
    require(
        all(
            as_number(t) is None or any(i in h.positions for h in hits.values())
            for i, t in enumerate(req.parts)
        )
    )
    if hits:
        if any(h.positions for h in hits.values()):
            frame = frame.edit(rank=None, active=None, included=None)
        require(len(tickets) == 1 or req.has("and|or|aur|compare|vs|versus"))
    else:
        if req.has("inactive|disabled|not active|not available"):
            frame = frame.edit(active="no")
        elif req.has("active|available") or not frame.get("active"):
            frame = frame.edit(active="yes")
        if req.has("activities|activity|bundled"):
            negative = req.has("without|no|nahi|not|don t|doesn t")
            frame = frame.edit(included="no" if negative else "yes")
        elif req.has("without|not|no|nahi") and frame.get("active") != "no":
            require(False)
        tickets = [t for t in tickets if t.active == (frame.get("active") == "yes")]
        if frame.get("included"):
            tickets = [t for t in tickets if bool(t.included) == (frame.get("included") == "yes")]
    if not tickets:
        return reply("No listed admission products match those requirements"), frame.switch(
            "ticket", "list"
        )
    rank = frame.get("rank")
    if req.has("cheapest|lowest|least expensive"):
        rank = "lowest"
    elif req.has("highest|most expensive"):
        rank = "highest"
    if rank:
        require(len({t.fee.currency for t in tickets}) == 1)
        extreme = (min if rank == "lowest" else max)(t.fee.value for t in tickets)
        tickets = [t for t in tickets if t.fee.value == extreme]
        frame = frame.edit(rank=rank)
    if req.has("long|valid|validity|how many day"):
        require(all(t.source.has(*_VALID) for t in tickets))
    prefix = (
        "Lowest listed unit price. "
        if rank == "lowest"
        else "Highest listed unit price. "
        if rank
        else ""
    )
    return reply(
        prefix + ". ".join(t.describe() for t in sorted(tickets, key=lambda t: t.title))
    ), frame.switch("ticket", "list")
