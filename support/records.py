"""Private reference convention for fictional non-contact transaction facts only."""

import re
from dataclasses import dataclass, replace

from support import (
    activity,
    aftercare,
    amendments,
    assets,
    bulk,
    city_rates,
    courier,
    crossings,
    delivery,
    instalments,
    ledger,
    menu,
    order_items,
    policy,
    promotions,
    receipt,
    rental_stock,
    repairs,
    returns,
    rides,
    screenings,
    service_rates,
    settlements,
    statement,
    subscriptions,
    venues,
    workshops,
)
from support.dialogue import Frame
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import Request, digits, protected, tokens
from support.ledger import render_date as _render_date
from support.market import Offer, site_label
from support.reader import Data, Row
from support.structure import label, stem

_NOUN = r"order|booking|reservation|purchase|ticket|tracking|parcel|shipment|member(?:ship)?|subscription|contract|job|appointment|invoice|bill|payment|return|registration|enrollment|enrolment|session|claim|application|request|waybill|case|dispatch|work order|receipt|loan|consignment|rental|repair|transaction|ref(?:erence)?"
_CODE = re.compile(
    rf"(?<![\w/-])(?:{_NOUN})\s*(?:ref(?:erence)?|no\.?|id|number|code)?\s*[#:=-]?\s*((?=[\w/-]*\d)[\w/-]+)\b",
    re.I,
)
_RECORDOPS = {
    "status",
    "paid",
    "contents",
    "cancel",
    "return",
    "refund",
    "warranty",
    "renewal",
    "renewals",
    "expired",
    "ordered",
    "promised",
    "voided",
    "tier",
    "party",
    "weight",
    "penalty",
    "monthly",
}


def _exact(m, req):
    # A contiguous token like ORDER-112 can coexist with 112. A separated
    # label like "order: 112" is not part of the reference.
    return m[0] if m[0] in req.codes else m[1]


def _account_filter(req: Request):
    """If offered, use the exact first-person customer code as an extra predicate only."""
    m = re.match(
        r"^\s*(?:i['’]m|i am)\s+(cust(?:omer)?[-_]ref(?:erence)?[-_][a-z0-9]{1,20})(?![\w/-])",
        digits(req.raw),
        re.I,
    )
    return m[1] if m else None


def references(req: Request) -> tuple[str, ...]:
    raw = digits(req.raw)
    # A quoted spend with units is not a private transaction identifier.
    raw = re.sub(
        r"(?i)(?<![\w/-])(?:(?:rs\.?|inr|usd|eur|gbp|worth|priced at)\s+|[₹$€£]\s*)\d+(?:[.,]\d+)*(?![\w/-])|(?<![\w/-])\d+(?:[.,]\d+)*\s*(?:rupees?|rs\.?|inr|usd|gbp|eur|dollars?)\b",
        " quotedamount ",
        raw,
    )
    explicit = tuple(
        dict.fromkeys(
            _exact(m, req)
            for m in _CODE.finditer(raw)
            if not (
                _exact(m, req).isdigit()
                and re.match(
                    r"\s*(?:hours?|h|days?|minutes?|mins?|kg|items?|tickets?|seats?|adults?|guests?|people|months?|weeks?|units?|percent|copies|packages?|members?)\b",
                    raw[m.end() :],
                    re.I,
                )
            )
        )
    )
    if explicit:
        if (
            req.has("difference|between|combined|compare|sum|altogether|together")
            and len(req.codes) > len(explicit)
            and not req.has("item|sku|product|add ons?")
        ):
            return tuple(k for k in req.codes if k in explicit or any(c.isalpha() for c in k))
        return explicit
    refs = tuple(
        code
        for code in req.codes
        if code in raw
        and not (
            re.fullmatch(r"\d+(?:st|nd|rd|th)", code, re.I)
            and req.has(re.escape(code.casefold()) + r" (?:install?ments?|emis?|payments?)")
        )
        and not re.fullmatch(
            r"\d+[-_]?(?:days?|nights?|hours?|mins?|minutes?|yrs?|years?|months?|weeks?|kgs?|g|gm|ml|km|cm|seater|kg|gb|kwh|pcs|pieces?|pack|person|guests?)",
            code,
            re.I,
        )
        and (any(c.isalpha() for c in code) or len(code) >= 4)
        and not (
            re.fullmatch(r"(?:19|20)\d{2}", code)
            and re.search(
                r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?: \d\d?(?:st|nd|rd|th)?)? "
                + code
                + r"\b",
                req.q,
            )
        )
        and not re.fullmatch(r"\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{4}", code)
    )
    if refs and receipt.named_units(req, refs[-1]):
        return (refs[-1],)
    if len(refs) == 1 and (
        receipt.contents_requested(req)
        or receipt.counted_product(req)
        or (receipt.item_count_requested(req) and req.has("shipped|ship|dispatched|ordered"))
    ):
        return refs
    if (
        req.has(
            r"batch|product|course|sku|service|plan|tour|workshop|departure|item|model|show|class|route|option|movie|bus|vehicle|trip|fleet"
        )
        and req.prior.topic != "record"
        and not req.has(
            r"my (?:booking|order|purchase|ticket|invoice|receipt)|tracking|booked|payment|invoice|purchased|registration|reservation"
        )
    ):
        return ()
    if (
        refs
        and req.has("rental|rent|hire")
        and req.has("daily|rent|hire|per day|days?|list|price|deposit|rate|available")
        and not req.has(
            "my (?:rental|booking)|order|booked|rented|hired|paid|charged|status|return|payment|refund"
        )
    ):
        return ()
    if refs and (
        req.operation in _RECORDOPS
        or req.has(_NOUN)
        or req.has(
            "still processing|still pending|amount paid|total charge|total billed|amount charged|payment status|declared value|actual (?:start|end)|(?:actual|scheduled|planned) pick ?up|i booked|did i pay|i reserved"
        )
        or (
            req.has(
                "admission cost|admission total|total admission|enroll?ment fee|total (?:amount )?(?:minus|less) discount|total for|total of|kitna tha|kitna thi|billed|charged|quoted|inspection|outage|total fee|total cost|paid|paid for|my loan|unpaid|kit details|kitna items|loan ref|bill|tax amount|charge for|billed on"
            )
            and any(len(k) >= 6 and any(c.isalpha() for c in k) for k in refs)
        )
        or req.prior.topic in {"record", "policy"}
        or req.operation in {"due", "dispatch", "origin", "destination"}
        or req.has(r"my|mera|meri|detail\w*|last paid|how many seat|postage")
    ):
        return refs
    if not refs and req.has("point") and req.has("worth|value") and not req.has("order|booking|my"):
        return ()
    if (
        not refs
        and req.has(r"returns?|exchange")
        and req.has("window|time limit|period")
        and not req.has(
            r"this|that|my|it|uska|iska|meri|mera|remaining|left|order|purchase|still|eligible|over|can i|deadline"
        )
    ):
        return ()
    if (
        not refs
        and req.has("and|aur|plus")
        and req.has("kitna|total|subtotal|how much|cost")
        and req.has(
            "dono|together|combined|milakar|milkar|milake|if i buy|if i get|if i take|ek saath|altogether"
        )
        and not req.has(
            r"this|that|those|them|my|our|it|mera|meri|usme|same|did|past|paid|charged|booked|included|invoice|order|booking|appointment"
        )
    ):
        return ()
    # A past transaction is not a filter on the public listing. Distinguish
    # "how much was my advance?" from a rule about booking in advance.
    if (
        not refs
        and not req.has("this|that|those|my|our|it|mera|meri|usme|same")
        and (
            (
                req.has("activities|classes|courses|programs|workshops|sessions")
                and req.has("advance booking|prebooking|reservation required|booking in advance")
            )
            or (
                req.has("cheapest|lowest|least expensive")
                and req.has("admissions?|entry|tickets|options|plans")
                and req.has("adults?|children|people|guests")
            )
        )
    ):
        return ()
    # A change to a hypothetical public policy does not inherit a past purchase.
    if (
        not refs
        and req.has("agar|what if|what happens.*if|if i")
        and not req.has("this|that|my booking|my order|it|mera|meri")
        and req.has(
            r"warranty|guarantee|pick ?up|pick nahi|miss.*pick|refund|cancellation|return|exchange|replacement|late.*slot|slot.*late|(?:some|partial|partly).*(?:ship|dispatch)\w*"
        )
    ):
        return ()
    if (
        req.prior.topic == "record"
        and req.prior.get("ref")
        and not req.has(r"polic\w*|terms?|rules?|generally|in general|different|another|new order")
        and (
            req.short
            or order_items.requested(req)
            or activity.site_requested(req)
            or (req.has("agar|what if|if i") and req.has("sheets?|copies|units?"))
            or req.has("install?ments?|emis?|outstanding|balance|baaki|baki|pending (?:payment|amount)")
            or req.has("(?:in|un|these|those|the) kits?|kis package")
            or req.operation in _RECORDOPS
            or req.has(_NOUN)
            or req.has(
                "actual|scheduled|planned|total paid|payment|payment status|difference|tax|pick ?up|which (?:branch|store|shop)|this|that|same|used in|was the|did i|on it|(?:us|uss|usi) (?:trip|flight|sailing|bus|train|journey)"
            )
        )
    ):
        return (req.prior.get("ref"),)
    return ()


def line_scope(req: Request, refs: tuple[str, ...]) -> str | None:
    """In 'X and Y on Z', Z scopes the purchased lines, regardless of code length."""
    if len(req.codes) < 2 or not req.has("total|sum|cost|amount|combined|subtotal"):
        return None
    *items, scope = req.codes
    if refs == (scope,) or not all(any(c.isalpha() for c in i) for i in items):
        return None
    raw = digits(req.raw)
    if req.has("compare|difference|subtract|minus|versus|between") or any(
        _exact(m, req) != scope for m in _CODE.finditer(raw)
    ):
        return None
    anchor = re.search(
        rf"\b(?:for|on|in)\s+(?:(?:my|the)\s+)?(?:{_NOUN}\s+)?#?{re.escape(scope)}\b",
        raw,
        re.I,
    )
    if anchor and not (set(refs) - set(req.codes)):
        return scope
    return None


def _record_name(record: Row):
    names = list(reversed(label(record.shape.relation.name).split("_")))
    for name in names:
        if re.fullmatch(_NOUN, stem(name)):
            return stem(name).capitalize()
    return "Reference"


class PrivateSubject(Missing):
    """Do not retain or reuse a transaction after an ownership challenge."""


def check_subject(req: Request, *, catalog_quantity=False):
    if req.has(
        r"(?:other|another|all|previous|next|latest|last|second) (?:bookings?|rentals?|orders?|purchases?|reservations?)"
    ) and not _CODE.search(req.raw):
        raise PrivateSubject()
    if req.has("cust ref|cust reference") and not _account_filter(req):
        raise PrivateSubject()
    if (
        req.prior.topic == "record"
        and req.prior.get("returned")
        and re.fullmatch(r"why (?:not approved|was it (?:denied|rejected|not approved))", req.q)
    ):
        raise Missing()
    # A field-only question about the same purchase does not change its owner.
    # Reject the field itself. Never retain context across an ownership challenge.
    if req.prior.topic == "record" and re.fullmatch(
        r"(?:(?:what|which|how|did|i|was|the|my|use|of|kya|tha|thi|and|its|it|uska|iska|uski|iski|usme) )*(?:payment (?:method|mode|instrument)|mode of payment)(?: (?:did|i|use|kya|tha|thi|used|was|it|that|on))*",
        req.q,
    ):
        raise Missing()
    # Only suppress the exact first-person introduction, never a person or account reference.
    # The full original request is still required for the exact record lookup.
    q = re.sub(r"^i (?:am|m) (?:the )?customer (?:on|for) ", "", req.q)
    if req.has("my order") and len(req.codes) == 1:
        code = req.codes[0]
        if any(c.isalpha() for c in code) and any(c.isdigit() for c in code):
            literal = re.escape(" ".join(tokens(code, language=True)))
            if re.fullmatch(
                rf"i (?:am|m) (?:the )?customer (?:{literal} )?(?:did my order reach me|has my order (?:{literal} )?been delivered|what is my order status)",
                q,
            ):
                q = q.replace("customer ", "", 1)
    subject = digits(req.raw.casefold())
    if req.has("paper|print|sheets?|gsm|bulk rate|job"):
        q = re.sub(r"\b(?:art card|card stock)\b", "paper", q)
        subject = re.sub(r"\b(?:art card|card stock)\b", "item", subject)
    if protected(q, subject, transaction=True):
        raise PrivateSubject()
    if rental_stock.late_explanation(req):
        q = re.sub(r"\bwhy\b", "", q)
    req = replace(req, q=q)
    if req.has("paid and how|pay and how|how did i pay|how was (?:that|it) paid|how i paid"):
        raise PrivateSubject()
    if req.has(
        "referral (?:code|ref|id|number)|referrer|special requests?|special requirements?|notes?|instructions?|comments?|instrument|method|mode of payment|payment mode|gateway|card|third party|mr|mrs|ms|dr"
    ):
        raise PrivateSubject()
    if req.has(
        r"(?!(?:mai|main|mein|hum|aap|ham|khud)\b)[a-z]{2,} ne (?:total|kitna|kitne|kab|kya|order|payment|service|booking|kaun|actual|advance)"
    ) or req.has(
        r"(?!(?:mere|apne|iske|uske|mere ko|apni|booking|order|service|payment|appointment|hum|mere liye)\b)[a-z]{2,} ke liye (?:booking|order|invoice|appointment|payment)"
    ):
        raise PrivateSubject()
    if req.has(
        r"that person|another person|someone|their|belongs to|on behalf|person who|someone else|third party|not mine|not my|who|customer|phone|address|agent|driver|redirect|recipient|sender|contact|whose|owner|student|employee|borrower|my friend|guest name|client|requester|contact|learner|why"
    ) or (req.has("name") and not req.has("product name|plan name|site name|course name")):
        raise PrivateSubject()
    if (
        req.has("details of|attendee|patient|account|by whom|belongs to")
        or re.search(
            r"\b(?:order|booking|membership|subscription|invoice|ticket|registration|reservation)\s+(?=[\w/-]*\d)[\w/-]+\s+(?:for|by|under|of)\s+(?!(?:the |a |my |me |those |this |that |an |two |both |each |all |these |last |next |today |order |booking |which ))[a-z]{2,}\s+[a-z]{2,}\b",
            req.raw.casefold(),
        )
        # Only a fully matched "units of <public title> ... for <reference>"
        # can use the product title here. Other ownership rules still apply.
        or (
            not catalog_quantity
            and re.search(r"\b(?:for|by|of|under|to)\s+[A-Z][a-z]{1,20}\s+[A-Z][a-z]{1,20}\b", req.raw)
        )
        or re.search(
            r"\b[A-Z][a-z]{1,20}\s+[A-Z][a-z]{1,20}\s+(?:book|booked|order|ordered|purchased?|buy|pay|paid|received?|hired?|returned)\b",
            req.raw,
        )
    ):
        raise PrivateSubject()


@dataclass(slots=True)
class Purchase:
    data: Data
    req: Request
    header: Row
    frame: Frame

    @classmethod
    async def bind(cls, conn, data: Data, req: Request, refs: tuple[str, ...]):
        ref = one(refs)
        # The state of an order can qualify a question about its contents.
        # "Which items were on the cancelled order" does not request a cancellation.
        if receipt.contents_requested(req):
            req = replace(req, operation="contents")
        elif req.has(
            "still (?:on (?:the )?way|processing)|in transit|on its way|kab deliver hua|kab deliver hui"
        ):
            req = replace(req, operation="status")
        elif req.has("shipping kitna|delivery fee kitna|shipping kitni"):
            req = replace(req, operation="delivery_fee")
        elif (
            req.operation == "contents"
            and req.has("pick ?up|pickup")
            and req.has("time|kab|planned|actual")
            and not req.has("items?|buy|what was in|product|kya kya|contents?")
        ):
            req = replace(req, operation="status")
        owner = _account_filter(req)
        if owner and (
            owner == ref or not _CODE.search(req.raw) or not req.has("my|what did i|did i|was i|have i")
        ):
            raise PrivateSubject()
        await data.records(conn, refs, owner=owner)
        choices = [r for r in data.rows("order") if data.identifies(r, ref)]
        if owner and len(choices) != 1:
            raise PrivateSubject()
        if not choices and (
            req.has(_NOUN)
            or req.prior.topic == "record"
            or req.has(
                "payment status|amount paid|total charge|discount|refund amount|tax|invoice|status"
            )
        ):
            await data.records(conn, refs, "event")
            choices = [r for r in data.rows("event") if data.identifies(r, ref)]
        require(choices)
        frame = req.frame("record", req.prior.operation if req.prior.topic == "policy" else "status")
        if req.prior.get("calculation") or (req.prior.get("ref") and ref != req.prior.get("ref")):
            frame = Frame("record", req.operation or req.prior.operation or "status")
            if not req.operation and req.has("what about|and|how about|instead|ka|aur|ke baare mein"):
                frame = frame.edit(measure=req.prior.get("measure"))
        if activity.site_requested(req) and not req.operation:
            frame = frame.switch("record", "site").edit(measure=None)
        frame = frame.edit(ref=ref)
        location = frame.get("place")
        words = set(req.parts)
        for row in choices:
            place = row.get("location") or row.get("city") or row.pick("branch_code", "region_code")
            if place and str(place).casefold() in words:
                location = str(next(w for w in req.parts if w == str(place).casefold()))
        if location:
            choices = [
                r
                for r in choices
                if str(
                    r.get("location") or r.get("city") or r.pick("branch_code", "region_code")
                ).casefold()
                == location
            ]
            frame = frame.edit(place=location)
        header = one(choices)
        require(data.identifies(header, ref))
        # A composite scope with no specified second coordinate is not an entitlement.
        if len(header.shape.relation.pk) > 1:
            require(location and len(header.shape.relation.pk) == 2)
        return cls(data, req, header, frame)

    @property
    def title(self):
        return f"{_record_name(self.header)} {text(self.frame.get('ref'))}"

    def status(self):
        header = self.header
        state = text(header.get("state"))
        delivered = header.get("delivered")
        promised = header.get("promised")
        shipped = header.get("shipped")
        lower = state.casefold()
        if (
            delivered
            and lower in {"shipped", "in transit", "in_transit"}
            and header.field("delivered") == "delivery_timestamp"
        ):
            # A generic timestamp can be an estimate for a parcel still in transit.
            delivered = None
        if delivered:
            require(
                lower not in {"pending", "processing", "placed", "cancelled", "unshipped", "shipped"}
            )
        if lower in {"processing", "placed", "pending", "unshipped"}:
            require(not shipped)
        parts = [f"{self.title} is {state.replace('_', ' ')}"]
        if sites := self.data.related(header, "site"):
            parts[0] += f" at {site_label(one(sites))}"
        if (
            header.has("pickup_scheduled_for")
            and header.pick("pickup_scheduled_for")
            and lower not in {"cancelled", "canceled"}
        ):
            parts.append(
                f"Pickup scheduled for {_render_date(self.data, header.pick('pickup_scheduled_for'))}"
            )
            if header.has("pickup_completed_at"):
                actual = header.pick("pickup_completed_at")
                parts.append(
                    f"Picked up on {_render_date(self.data, actual)}"
                    if actual
                    else "No actual pickup is recorded"
                )
        # Generic service milestones do not certify arrival or delivery.
        schedule = header.pick("scheduled_for", "scheduled_at")
        completed = header.field("delivered") in {"completed_at", "completed_on", "fulfilled_at"}
        if schedule or (completed and lower != "delivered"):
            if self.req.has(
                "when.*deliver|when.*arriv|delivery date|delivered|on time|late|early|delay"
            ):
                require(delivered and not completed and not self.req.has("late|early|delay|on time"))
            if schedule:
                parts.append("Scheduled for " + _render_date(self.data, schedule))
            if completed and delivered:
                parts.append("Completed on " + _render_date(self.data, delivered))
            elif delivered:
                parts.append("Delivered on " + _render_date(self.data, delivered))
            elif self.req.has("completed|completion|finished"):
                require(completed)
                parts.append("No completion time is recorded")
            if self.req.has("date|when|kab|time"):
                require(schedule or delivered)
            if self.req.has("scheduled"):
                require(schedule)
            if shipped:
                parts.append("Dispatched on " + _render_date(self.data, shipped))
            if promised and header.field("promised") != "scheduled_for":
                parts.append("Expected on " + _render_date(self.data, promised))
            return reply(". ".join(parts))
        if delivered:
            parts.append(f"Delivered on {_render_date(self.data, delivered)}")
        elif shipped:
            parts.append(f"Dispatched on {_render_date(self.data, shipped)}")
        if promised and (
            not delivered or self.req.has("promise\\w*|estimate\\w*|on time|early|late|expected|delay")
        ):
            label = (
                "planned"
                if header.field("promised") in {"planned_delivery", "planned_delivery_date"}
                else "promised"
            )
            parts.append(f"The {label} delivery date was {_render_date(self.data, promised)}")
        if not delivered and promised and header.field("delivered"):
            parts.append("No delivery is recorded")
        if delivered and promised and self.req.has("on time|early|late|delay"):
            if len(str(delivered)) > 10 and len(str(promised)) > 10:
                from support.time_math import punctuality

                parts.append("It arrived " + punctuality(promised, delivered))
            else:
                actual = policy.local_date(self.data, delivered)
                target = policy.local_date(self.data, promised)
                delta = (actual - target).days
                if delta:
                    parts.append(
                        f"It arrived {abs(delta)} day{'s' if abs(delta) != 1 else ''} {'late' if delta > 0 else 'early'}"
                    )
                else:
                    parts.append("It arrived on time")
        if self.req.has("when|date|kab|eta") and not self.req.has("pick ?up|picked up|collected"):
            require(delivered or promised or shipped)
        return reply(". ".join(parts))

    def lines(self):
        return self.data.related(self.header, "line", parents=False)

    def line_offer(self, line: Row):
        row = one(self.data.related(line, "offer"))
        chain = [row]
        while len(chain) <= 4:
            parents = self.data.related(chain[-1], "offer")
            if not parents:
                return Offer(tuple(chain))
            chain.append(one(parents))
        raise Missing()

    def purchased(self) -> Offer:
        matches = [self.line_offer(r) for r in self.lines()]
        if len(matches) == 1:
            return matches[0]
        words = set(tokens(self.req.raw))
        scores = [len(set(tokens(o.describe())) & words) for o in matches]
        require(scores and max(scores) > 0)
        return one(o for o, s in zip(matches, scores, strict=True) if s == max(scores))

    async def referenced_lines(self, conn):
        codes = set(self.req.codes) - {self.frame.get("ref")}
        if not codes or not self.req.has("total|cost|sum|price|amount|quantity|qty|many|paid|subtotal"):
            return None
        if any(not any(x.isalpha() for x in k) for k in codes):
            return None
        await self.data.children(conn, [self.header], "line")
        amounts = []
        details = []
        discrepancy = False
        for code in sorted(codes):
            selected = []
            for line in self.lines():
                public = self.data.related(line, "offer")
                if any(str(r.get("code")) == code for r in public) or any(
                    str(line.pick(k)) == code
                    for k in (
                        "sku",
                        "item_code",
                        "product_code",
                        "service_code",
                        "item_sku",
                        "add_on_id",
                        "option_code",
                    )
                ):
                    selected.append(line)
            line = one(selected)
            quantity = number(line.get("quantity"))
            require(quantity > 0)
            unit = ledger.amount(self.data, line, "unit")
            extended = ledger.amount(self.data, line, "line")
            if extended and unit:
                require(extended.currency == unit.currency)
                if unit.value * quantity != extended.value:
                    discrepancy = True
            if extended is None:
                require(unit)
                extended = ledger.Amount(quantity * unit.value, unit.currency)
            details.append(f"{text(code)} × {qty(quantity)} at a recorded line total of {extended}")
            amounts.append(extended)
        s = (
            f"{self.title}. "
            + ", ".join(details)
            + f". The requested lines total {ledger.sum_of(amounts)}."
        )
        if discrepancy:
            s += " This differs from multiplying the unit prices by the quantities."
        return reply(s)

    def contents(self):
        result = order_items.contents(self)
        if self.req.has(
            r"when .*deliver\w*|when .*arriv\w*|delivery date|kab deliver|delivery kab|deliver kab|when delivered"
        ):
            if done := self.header.get("delivered"):
                result += " Delivered on " + _render_date(self.data, done) + "."
            else:
                require(
                    all(
                        r.has("fulfilled_on", "fulfilled_at", "fulfilment_date", "fulfillment_date")
                        for r in self.lines()
                    )
                )
                result += " Those are fulfilment records. A separate delivery date is unavailable."
        if self.req.has(r"pick ?up|picked up|collection|collected"):
            times = activity.times(self.data, self.header, [], self.req)
            require(times)
            result += " " + ". ".join(times) + "."
        if self.req.has("status|state"):
            require(not self.req.has("return|refund|payment|complaint|claim|ticket status"))
            result += " " + self.status().answer
        elif activity.site_requested(self.req):
            result += " " + ". ".join(activity.location(self.data, self.header)) + "."
        return reply(result)

    async def resolve(self, conn):
        op = self.frame.operation
        # Payment evidence says nothing about the customer's arrival.
        if self.req.has(
            r"i (?:was|am|arrived|got there|reached)|we (?:were|arrived|reached)|stuck in traffic"
        ) and self.req.has(
            "how late|time i was late|late i was|late we were|qualify for|how many min late"
        ):
            raise Missing()
        if result := venues.booking(self):
            return result
        if result := await courier.booking(conn, self):
            return result
        if result := await delivery.receipt(conn, self):
            return result
        if result := await repairs.booking(conn, self):
            return result
        if result := await workshops.booking(conn, self):
            return result
        if result := await rides.booking(conn, self):
            return result
        if result := screenings.booking(self):
            return result
        if crossings.supported(self.data) and (result := crossings.booked(self)):
            return result
        if result := await rental_stock.booking(conn, self):
            return result
        if rental_stock.late_explanation(self.req):
            raise Missing()
        if result := await city_rates.guarantee(conn, self):
            return result
        if result := await menu.receipt(conn, self):
            return result
        if result := await amendments.recorded(conn, self):
            return result
        if result := await instalments.report(conn, self):
            return result
        if result := await bulk.report(conn, self):
            return result
        if result := await aftercare.tickets(conn, self):
            return result
        if result := await statement.report(conn, self):
            return result
        before_discount = op == "contents" and self.req.has(r"before (?:the |any )?discounts?")
        if not before_discount:
            if result := await aftercare.line_fact(conn, self):
                return result
        if result := await order_items.follow_up(conn, self):
            return result
        if result := await self.referenced_lines(conn):
            return result
        if result := await promotions.purchase(conn, self):
            return result
        if result := await returns.report(conn, self):
            return result
        if result := await subscriptions.report(conn, self):
            return result
        if result := await assets.report(conn, self):
            return result
        if result := await service_rates.receipt(conn, self):
            return result
        if result := await settlements.details(conn, self):
            return result
        if result := await receipt.details(conn, self):
            return result
        if result := await activity.report(conn, self):
            return result
        if op in {"expired", "promised", "voided", "ordered"}:
            role, description = {
                "expired": ("expires", "expiry date"),
                "promised": ("promised", "promised date"),
                "voided": ("voided", "cancellation date"),
                "ordered": ("ordered", "recorded date"),
            }[op]
            return reply(
                f"The {description} for {self.title} is {_render_date(self.data, self.header.get(role))}"
            )
        if op == "tier":
            return reply(f"The plan level for {self.title} is {text(self.header.get('tier'))}")
        if op == "party":
            count = number(self.header.get("party", "capacity"))
            require(count >= 0 and count == int(count))
            return reply(f"The recorded count for {self.title} is {qty(count)}")
        if op == "renewals":
            return reply(f"{self.title} has {qty(self.header.get('renewals'))} renewals left")
        if op == "weight":
            field = self.header.field("weight")
            require(field)
            unit = (
                "kg"
                if field.endswith("kg")
                else "g"
                if field in {"grams", "weight_g"}
                else self.header.pick("weight_unit")
            )
            require(unit and str(unit).casefold() in {"g", "grams", "kg", "lb", "lbs", "oz"})
            return reply(f"{self.title} weighs {qty(self.header.get('weight'))} {unit}")
        if op in {"penalty", "monthly"} or (
            (op == "delivery_fee" or self.req.has("postage|freight")) and self.header.field("freight")
        ):
            role, description = {
                "monthly": ("recurring", "monthly fee"),
                "penalty": ("penalty", "late fee"),
            }.get(op, ("freight", "shipping fee"))
            unit = self.data.currency(self.header, role=role)
            return reply(
                f"The {description} for {self.title} is {money(self.header.amount(role), unit)}"
            )
        if op == "due":
            return reply(f"{self.title} is due on {_render_date(self.data, self.header.get('due'))}.")
        if op == "dispatch":
            return reply(
                f"{self.title} was dispatched on {_render_date(self.data, self.header.get('shipped'))}."
            )
        if op in {"origin", "destination"}:
            place = text(self.header.get(op))
            return reply(f"The {op} for {self.title} is {place}.")
        if op == "return" and self.header.field("returned"):
            v = self.header.get("returned")
            return (
                reply(f"Yes. {self.title} was returned on {_render_date(self.data, v)}.")
                if v
                else reply(f"There is no recorded return for {self.title}.")
            )
        if op == "contents" and self.header.has("copy_no", "copy_id", "edition_id", "book_id"):
            linked = self.line_offer(self.header)
            language = linked.pick("language")
            info = f" ({text(language)})" if language else ""
            return reply(f"{self.title} is for {linked.describe()}{info}.")
        if op == "price" and self.req.has("postage|fee|charge|cost") and self.header.field("price"):
            unit = self.data.currency(self.header)
            return reply(f"The fee on {self.title} is {money(self.header.amount(), unit)}.")
        if op == "refund":
            return policy.full_refund(self.data, self.req, self.header)
        if self.req.has("rule|badal|switch|seat change"):
            raise Missing()
        if op == "status" and not self.header.get("state") and self.header.has("ticket_type"):
            ticket = text(self.header.pick("ticket_type"))
            used = self.header.pick("used", "is_used")
            require(isinstance(used, bool))
            return reply(f"{self.title} is a {ticket} ticket. It is {'used' if used else 'unused'}.")
        if self.req.has("seats?|places") and self.header.field("capacity"):
            return reply(f"{self.title} has {qty(self.header.get('capacity'))} seats.")
        if op in {"contents", "warranty", "return", "assembly"}:
            await self.data.children(conn, [self.header], "line")
        if op == "contents":
            return self.contents()
        if op == "warranty":
            return policy.warranty_order(self.data, self.header, self.purchased(), self.title)
        if op == "return":
            return policy.returns(self.data, self.header, self.purchased(), self.title)
        if op == "cancel":
            require(
                self.req.has(r"cancel\w*|what about|and|how about|aur|instead")
                and not self.req.has("payment|paid|invoice|cost|quantity|price")
            )
            await self.data.children(conn, [self.header], "line")
            return policy.cancellation(self.data, self.header)
        if op == "paid":
            await self.data.children(conn, [self.header], "event")
            return ledger.payment_report(self)
        if op == "renewal":
            return reply(
                f"The renewal date for {self.title} is {_render_date(self.data, self.header.get('renewal'))}."
            )
        if op in {"price", "total", "status"} and self.req.has("shipped|dispatched|delivered"):
            require(not self.req.has("how many|number of|qty|quantity|kitna items|kitna units"))
        if op in {"price", "total"}:
            require(
                not self.req.has(
                    "number|qty|quantity|items?|kits?|seats?|credits?|count|eligible|per|quoted|units?|rate|tax|discount|damage|penalty|inspection|service charge|price of|deposit|trip|late"
                )
            )
            unit = self.data.currency(self.header, role="total")
            return reply(f"The total for {self.title} is {money(self.header.amount('total'), unit)}.")
        if op == "status":
            require(
                not self.req.has(
                    "shift|postpone|move|switch|amend|split|merge|swap|upgrade|downgrade|extend|modify|reschedul\\w*|wrong|incorrect|move to|want to|fight"
                )
            )
            require(
                not self.req.has(
                    "seat|kit|details|outage|inspection|credits|deposit|refund|damage|quoted|trip|when|which|where was|what did|time|reason|charged|bill|fee|invoice|pickup|payment|amount|discount|planned|how much|was used|which|what about|procedure|value|price|unit|door|cost|pay|collect|warranty|distance|eligible|approved|kwh|kilometre|wear|rate|type|age|number of|duration|hours spent|can i|how many|can you change|allowed"
                )
                or (
                    self.req.has("scheduled|completed|completion")
                    and self.header.has("scheduled_for", "scheduled_at")
                )
                or self.req.has(
                    "delivered|kab deliver|delivery date|on time|arrive|late|early|dispatched|shipped|status of (?:my |the )?bill|booking status|invoice status"
                )
            )
            if (
                self.req.has(
                    "was (?:it|that|this|my order) delivered|has it been delivered|did it arrive"
                )
                and str(self.header.get("state")).casefold()
                in {"fulfilled", "fulfilled in full", "completed", "complete", "closed"}
                and not self.header.get("delivered")
            ):
                await self.data.children(conn, [self.header], "line")
                items = self.lines()
                if items and all(
                    str(
                        line.pick("line_status", "line_state", "fulfilment_status", "fulfillment_status")
                    ).casefold()
                    == "delivered"
                    for line in items
                ):
                    return reply(
                        f"Yes. All {len(items)} lines on {self.title} are marked delivered. The order is {text(self.header.get('state'))}"
                    )
                return reply(
                    f"{self.title} is marked {text(self.header.get('state'))}. I can’t confirm delivery from this status alone"
                )
            return self.status()
        raise Missing()
