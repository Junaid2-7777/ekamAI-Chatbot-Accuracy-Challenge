"""Match whole applicable public clauses and preserve exceptions in the answer."""

import re
from dataclasses import dataclass
from itertools import pairwise

from support import policy, time_rules
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import Request, as_number, noun, tokens
from support.reader import Data, Row
from support.structure import label

# Keep distinctions such as cancellation vs refund, policy vs account status,
# fee vs cutoff, refund eligibility vs processing, and protection vs repair.
_GROUPS = {
    "damage": "damaged damages broken breakage compensation scratched defective",
    "pickup": "pick collect collection collecting",
    "document": "documents proof bring carry identification id",
    "transfer": "switch transferring transferred",
    "reschedule": "rescheduling postpone rescheduled",
    "late": "overdue delay delayed",
    "renew": "renewal renewals renewing extend extension",
    "pay": "payment paying payments",
    "delivery": "deliver shipping ship shipped courier",
    "replacement": "replace exchange",
    "refund": "refunded refunds refundable refunding",
    "return": "returned returning returns wapas",
    "dispatch": "dispatched dispatching",
    "parking": "park carpark",
    "bag": "luggage baggage suitcase",
    "add": "adds adding added",
    "loan": "loaned loans borrow borrowing lending",
    "duration": "period length",
    "release": "released releases releasing",
    "confirm": "confirmed confirmation",
    "change": "modify modification changing changed",
    "child": "children kid kids",
    "wifi": "internet",
    "cancel": "cancellation cancellations canceled cancelled cancelling",
    "discount": "discounts rebate",
    "deal": "coupon coupons deals promo voucher vouchers",
    "combine": "combined multiple stack stacking",
    "complete": "completed completion completes finished over ended",
    "vacate": "vacating leaving evacuate",
    "custom": "customised customized bespoke customization customisation",
    "limit": "max maximum exceeding exceed allowed",
    "restrict": "restricted prohibited ban banned forbidden",
    "fee": "charge fees charges charged",
    "book": "booking booked reservation reservations",
    "meal": "meals food khana khaana",
    "photography": "photos photograph photographs photo",
    "before": "prior advance",
    "start": "starts started starting",
    "show": "screening showtime",
    "process": "processing processed",
    "charge": "charging",
    "signup": "register registration enrolment enrollment joining",
    "membership": "memberships member members",
    "eligible": "eligibility qualifies qualify",
    "working": "business",
    "latefee": "penalty fine",
}
_LEXICON = {v: key for key, group in _GROUPS.items() for v in [key, *group.split()]}
_COMMON = set(
    "a the by for to an your i my our their is be are how can what when policy rule term do does on in it time have has me at and need free cost if this that you allow price one day customer of with or per please about tell any get there applies apply mandatory strict available information happen requirement required much more procedure know only system normal much even possible where will would should after for under may asked before regarding item currently extra want kitna hai ka kya hai tha kab agar tak toh milega mujhe when then order thing minute closure".split()
)
_WEAK = {
    "book",
    "fee",
    "limit",
    "pay",
    "late",
    "start",
    "complete",
    "return",
    "process",
    "charge",
    "available",
    "before",
    "approval",
    "working",
    "allow",
    "accepted",
    "allowed",
    "show",
}
SCOPED_FIELDS = {
    "branch_id",
    "service_id",
    "site_id",
    "store_id",
    "category_id",
    "location_id",
    "product_id",
    "plan_id",
    "region",
    "membership_type",
    "tier",
    "channel",
    "variant_id",
    "customer_type",
    "product_category",
    "product_type",
    "branch",
}


def concepts(value: str):
    value = re.sub(r"\bcash on delivery\b", "cod cash on delivery", value, flags=re.I)
    terms = {noun(t) for t in tokens(value, language=True)}
    return {_LEXICON.get(t, t) for t in terms - _COMMON if len(t) > 2 and not t.isdigit()}


def allowed(row: Row):
    return not any(
        str(row.fields[k]).strip().casefold() not in {"*", "all", "global", "any", "everyone", "general"}
        for k in row.fields.keys() & SCOPED_FIELDS
    )


@dataclass(frozen=True, slots=True)
class Clause:
    row: Row
    heading: set[str]
    body: set[str]
    score: int

    def render(self, req: Request):
        s = policy.clause_text(self.row)
        scope = self.row.pick("applies_to", "applicability", "applies_to_type", "applies_to_class")
        if scope and str(scope).strip().casefold() not in {
            "*",
            "all",
            "any",
            "global",
            "everyone",
            "general",
        }:
            s = f"For {text(scope, 75).replace('_', ' ')} — {s}"
        if req.has("mandatory|strict|optional|required") and self.row.has(
            "is_mandatory", "mandatory", "is_strict"
        ):
            v = self.row.pick("is_mandatory", "mandatory", "is_strict")
            require(isinstance(v, bool))
            term = "strict" if self.row.has("is_strict") else "mandatory"
            s = s.rstrip(".") + ". The rule is marked " + (term if v else "as not " + term) + "."
        for fields, unit, name in (
            (("limit_days", "max_days", "loan_period_days"), " days", "Limit"),
            (("grace_period_days", "grace_days"), " days", "Grace period"),
            (("refund_percentage", "refund_percent", "refund_pct"), "%", "Refund"),
            (("notice_hours", "notice_period_hours"), " hours", "Notice"),
        ):
            if self.row.has(*fields) and self.row.pick(*fields) is not None:
                n = number(self.row.pick(*fields))
                require(0 <= n and (unit != "%" or n <= 100))
                if (unit == "%" or n > 0) and f"{qty(n)}{unit}" not in s:
                    s = s.rstrip(".") + f". {name} is {qty(n)}{unit}."
        if (
            req.has("refundable|refund")
            and isinstance(self.row.pick("is_refundable"), bool)
            and not re.search(r"\b(?:non[- ]?)?refundable\b", s, re.I)
        ):
            if self.row.pick("is_refundable"):
                s = s.rstrip(".") + ". This rule is marked refundable."
            elif "refund" not in s.casefold():
                s = s.rstrip(".") + ". This rule is marked non-refundable."
        return s


def _threshold(req: Request, clause: str):
    # For an explicit relative cutoff only. Don't infer a booking's eligibility,
    # invent clock times or drop an independent condition on the ticket.
    if not req.has(r"if i|can i|do i|am i|will i|would i|would it|agar|karun|karu|karne"):
        return ""
    hours = re.search(r"\b(\d+(?:\.\d+)?|\w+) (hour|day|min) (?:before|prior|ahead)\b", req.q)
    if not hours or req.has("after|business|working"):
        return ""
    delta = as_number(hours[1])
    if delta is None:
        return ""
    body = " ".join(tokens(clause, language=True))
    free_window = bool(
        re.search(r"\b(?:free cancellation|cancelled free of charge|without penalty) up to\b", body)
    )
    if free_window and not req.has("refund|pay|deposit|advance"):
        body = body.replace("up to ", "at least ")
    match = re.search(
        r"\b(at least |more than |minimum of |no less than |must be made |minimum )?(\w+) (hour|day|min) (?:before|prior|ahead)\b",
        body,
    )
    if (
        not match
        or not match[1]
        or re.search(
            r"\b(?:unless|except|only if|provided|but|working|business|override|depending|exclud\w*|after|within|or|waiver|valid|emergency)\b",
            body,
        )
    ):
        return ""

    def anchor(tail):
        for name, form in (
            ("pickup", r"pick ?up|collection"),
            ("delivery", r"delivery|arrival"),
            ("dispatch", r"dispatch|shipment"),
            ("return", r"return|drop ?off"),
            ("purchase", r"order|purchase"),
            ("start", r"start|departure|session|event|showtime|show|check ?in|class|beginning"),
        ):
            if re.search(r"\b(?:" + form + r")\b", tail):
                return name
        return None

    given, rule = anchor(req.q[hours.end() :]), anchor(body[match.end() :])
    if given and rule and given != rule:
        raise Missing()
    threshold = as_number(match[2])
    if not threshold:
        return ""
    mins = {"day": 1440, "hour": 60, "min": 1}
    v = delta * mins[hours[2]]
    c = threshold * mins[match[3]]
    if free_window:
        return "That meets the free cancellation cutoff. " if v > c else ""
    meets = v > c if match[1].strip() == "more than" else v >= c
    if (
        re.search(r"\bfull refund", body)
        and req.has("full refund")
        and not re.search(r"\b(?:no|not|non|never)\b", body)
    ):
        if not meets:
            return "No. That is too late for the full refund cutoff. "
        if not re.search(
            r"\b(?:unused|regular|promo\w*|ticket type|qualifying|nonrefundable|confirmed|available|and|original|refundable booking)\b",
            body,
        ):
            return "Yes, that meets the full refund timing requirement. "
        return "That meets the timing requirement. "
    return "That meets the stated cutoff. " if meets else "That misses the stated cutoff. "


def extra_seats(req: Request):
    return (
        req.has("seat|capacity")
        and req.has(r"limit|capacity")
        and req.has("over|exceed|beyond|zyada|more .*than|extra")
    )


def _general_freight(req: Request):
    if req.prior.topic not in {"basket", "catalog", "checkout", "delivery_quote"} and re.fullmatch(
        r"(?:(?:what|how much|kitna)(?: (?:is|are|the|your|for)){0,3} )?(?:standard )?(?:delivery|shipping) (?:fees?|costs?|charges?)(?: (?:kitna|kya|hai|hain|how|much|please))*",
        req.q,
    ):
        return True
    if not req.has("free shipping|free delivery|shipping free|delivery free"):
        return False
    # A basket value, a product or a delivery zone calls for a scoped answer.
    return set(req.parts) <= set(
        "is it there available do does you your offer have provide can i we get any all on for orders order minimum value spend amount required to cost fee how much what s when the policy rules threshold limit free shipping delivery ship deliver kya milta milti mil sakta sakti hai hota hoti kab h kya kitna kitne pe par se bhi ka ki ke liye karna hoga".split()
    )


def _shipping_scope(req: Request):
    return (
        req.has("shipped|delivered|ship|deliver")
        and req.has("normally|regularly|via|standard|normal|regular|by courier")
        and not req.has("where|status|when|what time|my order|my booking|how much|cost|fee|charge")
    )


def guest(data, req):
    keys = set(req.parts)
    tiers = {"basic", "standard", "premium", "gold", "silver", "bronze", "platinum"}
    options = []
    for row in data.rows("rule"):
        if (
            not row.get("body")
            or not allowed(row)
            or not policy.current_rule(data, row)
            or row.pick("is_enforced") is False
        ):
            continue
        terms = set(tokens(policy.clause_text(row), language=True))
        if not terms & {"guest", "guests"} or (keys & tiers) - terms:
            continue
        if keys & {"cost", "fee", "charge", "free", "complimentary"} and not terms & {
            "free",
            "complimentary",
            "pay",
            "fee",
            "charge",
            "cost",
            "charges",
        }:
            continue
        if keys & {"bring", "invite", "la"} and not terms & {
            "bring",
            "invite",
            "allowed",
            "entitled",
            "admit",
        }:
            continue
        options.append(Clause(row, set(), terms, 1))
    return reply(one(options).render(req))


def prioritized(req: Request):
    if (
        req.has("class|session|service|visit|booking")
        and req.has(r"cancel\w*|reschedul\w*")
        and req.has("fee|extra charge|refund|free|pehle|before|late|cost")
    ):
        return True
    if (
        req.has("group class|group classes")
        and req.has("pass|membership")
        and req.has("participate|access|can i|allowed|include|milega")
    ):
        return True
    if req.has("return|returns|exchange") and req.has("report|within|time|return window|how long"):
        return True
    if req.has("outside food|apna khana|apna khaana|drone|photography|tripods?|camera") and req.has(
        "allowed|can|bring|permitted|sakte|sakta|sakti|allow|banned"
    ):
        return True
    if (
        req.has("late|delay|der")
        and req.has("arrive|reach|arrival|slot|pahunche|pahunchu")
        and req.has("if|agar|what happens|what if|hoga")
    ):
        return True
    if req.has("how early|how long before|how far in advance") and req.has(
        "reach|arrive|check in|report|depart|boarding|gate"
    ):
        return True
    if req.has("luggage|baggage|pets?|guide dogs?") and req.has(
        "free|carry|permitted|allowed|what about|how much|how many|extra|allowance|can i|are there"
    ):
        return True
    if _general_freight(req) or _shipping_scope(req):
        return True
    if req.has("pick ?up|collect") and req.has("how long|how much time|window|within how"):
        return True
    if extra_seats(req):
        return True
    if req.has("lead time|urgent print|urgent printing|rush charge|rush fee"):
        return True
    if req.has("agar|what if|what happens") and req.has("pick nahi|miss.*pick|pick.*late|late.*pick"):
        return True
    if req.has("add ons?|addons?") and req.has("premium|prices?|under|cost|below|above|cheapest"):
        return False
    if req.has(r"cod|cash on delivery") and req.has(
        "allow\\w*|rules?|polic\\w*|available|can i|do you|kya"
    ):
        return True
    if req.has(r"deals?|coupons?|promo codes?|vouchers?") and req.has(
        "combin\\w*|multiple|two|together|stack\\w*|more than one"
    ):
        return True
    # "Start time" names the anchor in a cutoff question. It need not be the requested fact.
    if req.has("loans?|borrow|lending") and req.has("duration|period|how long|normal|standard|senior"):
        return True
    if req.has("institution|senior citizens?|add ons?|addons?|deposit") and req.has(
        "duration|allowed|can|when|how|kya|release|released|conditions?"
    ):
        return True
    if req.has("refund|refundable|money back") and req.has(
        "if i|can i|will i|how long before|if we|cutoff|before"
    ):
        return True
    return req.has(
        r"extra bed|polic\w*|rules?|terms?|conditions?|mandatory|allowed|prohibited|are .* permitted|restrictions?|documents?|(?:what|which) (?:happens|fees?|charges?|proof)|can i (?:bring|carry)|(?:minimum|maximum) (?:weight|charge) (?:for|accepted|allowed)|(?:max|maximum) weight (?:kitna )?(?:they )?accept(?:ed)?|how long can|what if|eligibility criteria|procedur\w*|which circumstances|is it necessary"
    ) or req.operation in {"refund", "cancel", "return"}


def _cancellation_bands(data, req):
    """A series of cancellation clauses can include a penalty with no word 'refund'."""
    if not req.has("cancel|cancelled|canceled|cancelling|canceling") or not req.has(
        "refund|money back|charge|penalty|deduction"
    ):
        return None
    rows = [
        r
        for r in data.rows("rule")
        if r.get("body")
        and allowed(r)
        and policy.current_rule(data, r)
        and re.fullmatch(
            r"(?:cancellation|cancellations)(?: policy| rules| charges)?", str(r.get("heading")), re.I
        )
    ]
    if len(rows) < 2 or not any(
        re.search(r"\bbetween \d+ and \d+ hours?\b", str(r.get("body")), re.I) for r in rows
    ):
        return None
    require(
        not req.has(
            "operator|company|provider|carrier|promo|weather|medical|waiver|emergency|if they|within|no more than|over|under|more than|less than|at least|approximately|about|before or after"
        )
    )
    m = one(re.findall(r"\b(\d+(?:\.\d+)?) (hour|day|min) (?:before|prior to|ahead)\b", req.q))
    hours = number(m[0]) * {"hour": 60, "min": 1, "day": 1440}[m[1]] / 60
    matches = []
    for row in rows:
        body = policy.clause_text(row)
        require(
            not re.search(
                r"\b(?:unless|only if|except|operator|company|weather|after|promo|additional|member|peak|special)\b",
                body,
                re.I,
            )
        )
        band = re.search(r"\bbetween (\d+) and (\d+) hours?\b", body, re.I)
        if band:
            low, high = map(number, band.groups())
            require(low < high and hours not in (low, high))
            active = low < hours < high
        else:
            rule = one(
                re.findall(
                    r"\b(?:(less than|more than|at least|at most|within|under|over) )?(\d+) hours? before\b",
                    body.casefold(),
                )
            )
            op, limit = rule[0], number(rule[1])
            active = {
                "less than": hours < limit,
                "under": hours < limit,
                "more than": hours > limit,
                "over": hours > limit,
                "at most": hours <= limit,
                "within": hours <= limit,
                "at least": hours >= limit,
                "": hours == limit,
            }[op]
        if active:
            matches.append(row)
    result = Clause(one(matches), set(), set(), 0).render(req)
    penalty = re.fullmatch(
        r"(\d+(?:\.\d+)?)% (?:charge|penalty) applies if cancelle?d between \d+ and \d+ hours?\.?",
        result,
        re.I,
    )
    if penalty and req.has("refund|money back"):
        pct = number(penalty[1])
        require(0 <= pct <= 100)
        result = (
            result.rstrip(".")
            + f". On a fully prepaid booking that leaves {qty(100 - pct)}% after this charge."
        )
    return reply(result)


_STATUS = ("applies_to_status", "applicable_status", "booking_status")
_REFUND_LIMIT = ("max_refund", "refund_cap", "max_refund_amount", "maximum_refund", "refund_cap_inr")
_CUTOFF = ("hours_before_departure", "hours_before_start", "min_hours_before")


def _quoted_refund(data, req, r):
    s = Clause(r, set(), set(), 0).render(req)
    require(not (re.search(r"\bAC\b", s) and req.has("non ac|without ac")))
    pct = number(r.pick("refund_percentage", "refund_percent", "refund_pct"))
    require(0 <= pct <= 100)
    raw = str(r.get("body")).casefold()
    for n in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", raw):
        require(pct == number(n))
    if re.search(r"\bfull refund\b", raw):
        require(pct == 100)
    if re.search(r"\bno refund\b", raw):
        require(pct == 0)
    if r.has(*_STATUS):
        s = f"For {text(r.pick(*_STATUS), 40).replace('_', ' ')} bookings — " + s
    cap = None
    unit = data.currency()
    if r.has(*_REFUND_LIMIT):
        cap = number(r.pick(*_REFUND_LIMIT))
        require(cap >= 0 and (cap > 0 or pct == 0))
        if r.has("refund_cap_inr"):
            require(unit in {None, "INR"})
            unit = "INR"
        if cap:
            s = s.rstrip(".") + f", capped at {money(cap, unit)}."
    paid = re.search(
        r"\b(?:cost|paid|fare|price|amount) (?:of |was |is )?(?:rs |inr )(\d[\d,]*(?:\.\d+)?)\b|\b(?:cost|paid|fare|price|amount) (?:of |was |is )?(\d[\d,]*(?:\.\d+)?) (?:rs|inr)\b",
        req.q,
    )
    if not paid:
        paid = re.search(
            r"\b(\d[\d,]*(?:\.\d+)?) (?:rs|inr) (?:wali|wala|ki|ka) (?:booking|tickets?|fare)\b"
            r"|\b(?:booking|ticket|fare) (?:ki|ka) (?:price |cost )?(\d[\d,]*(?:\.\d+)?) (?:rs|inr)\b",
            req.q,
        )
    if paid:
        require(len(re.findall(r"\b(?:rs|inr)\b", req.q)) == 1)
        value = as_number(paid[1] or paid[2])
        require(value is not None and unit in {None, "INR"})
        result = value * pct / 100
        if cap is not None:
            result = min(result, cap)
        require(result == round(result, 2))
        s += f" Under those conditions the refund on {money(value, 'INR')} would be {money(result, 'INR')}."
    return reply(s)


def _brackets(data, req):
    rows = [
        r
        for r in data.rows("rule")
        if r.has("refund_percentage", "refund_percent", "refund_pct")
        and allowed(r)
        and policy.current_rule(data, r)
    ]
    if not rows or not req.has("refund|cancel|cancelled|canceled|cancels|money back"):
        return None
    require(len(rows) <= 256)
    if req.has("company|operator|provider|airline|carrier") and req.has(
        "cancelled|canceled|cancels|cancel"
    ):
        r = one(
            r
            for r in rows
            if re.search(
                r"\b(?:company|operator|airline|carrier|provider)\b", policy.clause_text(r), re.I
            )
        )
        require(
            not req.has(
                "weather|fog|medical|emergency|illness|instead|rebook|delay|if i cancel|if we cancel"
            )
        )
        return _quoted_refund(data, req, r)
    m = re.search(
        r"\b(?:(more than|less than|at least|at most|over|under|exactly) )?(\d+(?:\.\d+)?|\w+) (hour|day|min) (?:before|prior|ahead)\b",
        req.q,
    )
    if not m:
        # Do not turn an unrecognized time into an unqualified policy.
        # "6 hours after" is not the innermost pre-departure band.
        require(
            not (
                req.has("hour|day|min")
                and req.has("cancel|canceled|cancelled|before|pehle|after|baad|later|within")
            )
        )
        return None
    if not req.has("if|cancel|cancelling|request|before"):
        return None
    amount = as_number(m[2])
    require(amount is not None)
    require(
        not req.has(
            "up to|within|no more than|no less than|at or|roughly|approximately|about|or more|or less|later|after|baad|pehle|pahle|except|nahi|between|lagbhag|around|at the latest|at the earliest"
        )
    )
    require(len(re.findall(r"\b(?:hour|day|min)\b", req.q)) == 1)
    if any(r.has("hours_before_departure") for r in rows):
        require(
            not req.has(
                "arrival|delivery|boarding|check in|pickup|event|class|dispatch|show|session|appointment"
            )
        )
    hours = amount * {"day": 24, "hour": 1, "min": 1}[m[3]]
    if m[3] == "min":
        hours /= 60
    request_op = {
        "more than": ">",
        "less than": "<",
        "at least": ">=",
        "at most": "<=",
        "over": ">",
        "under": "<",
    }.get(m[1], "=")
    bands = []
    cutoffs = {number(0), hours}
    for r in rows:
        raw = str(r.get("body") or "").lower()
        if re.search(r"\b(?:company|operator|airline|carrier|provider)\b", raw):
            continue
        if r.has(*_STATUS):
            status = str(r.pick(*_STATUS) or "").casefold().replace("_", " ")
            require(
                not req.has(
                    "no show|miss|missed|medical|emergency|illness|proof|standby|pending|waitlist|unconfirmed|weather|flight delay"
                )
            )
            if status == "no show":
                continue
            require(status in {"booked", "confirmed", "active", "paid"})
            require(raw)
            if re.search(r"\bmedical emergency with proof\b", raw):
                continue
        edge = number(r.pick(*_CUTOFF)) if r.has(*_CUTOFF) else None
        if window := re.search(r"(?:between )?(\d+)\s*(?:-|–|to|and)\s*(\d+)\s*hours?\s*before", raw):
            a, b = number(window[1]), number(window[2])
            require(b > a and (edge is None or edge == a))
            cutoffs.update((a, b))
            bands.append((r, ((">=", a), ("<=", b))))
        elif limit := re.search(
            r"(>=|<=|>|<|more than|less than|at least|at most)\s*(\d+)\s*hours?\s*before", raw
        ):
            n = number(limit[2])
            require(edge is None or edge == n)
            op = {"more than": ">", "less than": "<", "at least": ">=", "at most": "<="}.get(
                limit[1], limit[1]
            )
            cutoffs.add(n)
            bands.append((r, ((op, n),)))
        elif close := re.search(r"\bwithin (\d+) hours? (?:of|before)\b", raw):
            n = number(close[1])
            require(edge is None or edge == 0)
            cutoffs.add(n)
            bands.append((r, (("<=", n),)))
        else:
            raise Missing()

    def within(h, op, bound):
        return {">": h > bound, "<": h < bound, ">=": h >= bound, "<=": h <= bound, "=": h == bound}[op]

    # Membership is constant between consecutive cutoffs. Prove every part
    # of an open-ended question maps to the same single rule, including ties.
    ordered = sorted(cutoffs)
    cutoffs.update((a + b) / 2 for a, b in pairwise(ordered))
    cutoffs.add(ordered[-1] + 1)
    choices = set()
    for h in cutoffs:
        if within(h, request_op, hours):
            choices.add(one(row for row, tests in bands if all(within(h, op, n) for op, n in tests)))
    r = one(choices)
    return _quoted_refund(data, req, r)


def candidate(data: Data, req: Request):
    explicit = prioritized(req)
    if (
        req.prior.operation in {"shipping", "delivery_fee"}
        and req.has(r"\d[\d,.]*")
        and req.has("if|instead|aur|what about")
        and not req.has("return|exchange|refund|cancel")
    ):
        return None
    if req.operation == "return" and not req.codes:
        replacement = (
            req.has("replacement|exchange")
            and req.has("out of stock|unavailable")
            and req.has("what happens|what if")
        )
        customized = (
            req.has("personali[sz]ed|customi[sz]ed")
            and req.has("return|exchange")
            and req.has("name|printed|printing")
            and req.has("policy|can i|allowed|may i")
        )
        if replacement or customized:
            keys = concepts(req.q) - {
                "name",
                "printed",
                "stock",
                "store",
                "out",
                "replacement",
                "return",
            }
            clauses = []
            for r in data.rows("rule"):
                body = str(r.get("body") or "")
                if not body or not allowed(r) or not policy.current_rule(data, r):
                    continue
                if (
                    replacement
                    and re.search(r"\b(?:exchange|replacement)\b", body, re.I)
                    and re.search(r"\b(?:out of stock|unavailable)\b", body, re.I)
                ):
                    clauses.append(r)
                if (
                    customized
                    and re.search(r"\b(?:customi[sz]ed|personali[sz]ed)\b", body, re.I)
                    and re.search(r"\b(?:return\w*|exchange\w*)\b", body, re.I)
                    and re.search(r"\b(?:name|print\w*)\b", body, re.I)
                    and len(keys & concepts(body)) >= 2
                ):
                    clauses.append(r)
            if clauses:
                return reply(Clause(one(clauses), set(), set(), 1).render(req))
    if (
        req.has("pick ?up|collect")
        and req.has("how long|how much time|window|within how")
        and not req.codes
        and not req.has(
            "late|missed|address|refund|when|actual|changed|cancel|return|payment|processed|compensation"
        )
    ):
        clauses = [
            r
            for r in data.rows("rule")
            if r.get("body")
            and allowed(r)
            and policy.current_rule(data, r)
            and re.search(r"\b(?:collect(?:ed|ion)?|pick(?:ed)? ?up)\b", str(r.get("body")), re.I)
            and re.search(
                r"\bwithin (?:[\d.]+|\w+) (?:hours?|days?|minutes?)\b", str(r.get("body")), re.I
            )
            and not re.search(
                r"\b(?:refund\w*|credit|mastercard|chargeback|incorrect|compensat\w*|payment|discount|approval|return\w*|replacement|inspection)\b",
                str(r.get("body")),
                re.I,
            )
        ]
        if clauses:
            return reply(Clause(one(clauses), set(), set(), 1).render(req))
    if (
        req.has("limit|capacity")
        and req.has(r"\d+ (?:seat|person|people|guest|ticket|spot)s?")
        and not req.has("rules?|policy|over|exceed|beyond|more than")
    ):
        return None
    if (
        req.has("when|what time|what date|kab")
        and req.has("next|upcoming|new|future")
        and not req.has("rules?|policy|deadline")
    ):
        return None
    if req.has(
        r"my order|my booking|can you|can we|should i pay|i received|why|approved?|approval status|got|pending|status|was my|when.*my refund|i was|i want|file a claim|make a claim|where is my|account"
    ) or any(
        any(c.isalpha() for c in code)
        and not (req.has("lead time") and re.fullmatch(r"[A-Ca-c]\d", code))
        for code in req.codes
    ):
        return None
    if result := _brackets(data, req) or _cancellation_bands(data, req):
        return result
    if not explicit and not req.has(
        r"how|what|when|polic\w*|rules?|terms?|documents?|bring|require\w*|conditions?|need|do i|can i|allowed"
    ):
        return None
    if not explicit and (
        req.operation
        in {
            "count",
            "stock",
            "total",
            "price",
            "minimum",
            "maximum",
            "capacity",
            "age",
            "monthly",
            "discount",
            "status",
            "start",
            "end",
            "weight",
            "tier",
        }
        or req.has("percentage|surcharge|which of|how many|how much.*cost|total|maximum declared")
    ):
        return None
    if req.has(r"custom\w*") and not req.has(r"return\w*|refund\w*|exchang\w*|policy|rules?"):
        return None
    if req.has(
        "launch|release|which .* cheapest|phone|email|address|medical|ingredient|hours today|this ticket|that ticket|my ticket"
    ):
        return None
    keys = concepts(req.q)
    if (
        req.has("park")
        and not req.has("parking|car|bike|vehicle|park my")
        and keys & {"photography", "meal", "drone"}
    ):
        keys.discard("parking")
    generic_shipping = _general_freight(req)
    shipping_scope = _shipping_scope(req)
    if "deal" in keys and req.has("two|together|more than one|multiple|stack"):
        keys.add("combine")
    if req.has("money back"):
        keys.add("refund")
    if not keys:
        return None
    # A listing or an attribute question is not answered by an unrelated
    # policy about the same item. Full terms also need a matching topic.
    if (
        req.has("which|list|show me")
        and req.has("items|products|events|sessions|classes")
        and not req.has(
            "polic\\w*|rules?|terms?|conditions?|eligib\\w*|exempt|allowed|covered|can i|can be"
        )
    ):
        return None
    requested = keys & {
        "refund",
        "return",
        "cancel",
        "warranty",
        "custom",
        "reschedule",
        "discount",
        "eligible",
        "damage",
        "renew",
    }
    matches = []
    for r in data.rows("rule"):
        body = r.get("body")
        if not body or not allowed(r):
            continue
        title = concepts(label(str(r.get("heading") or "")).replace("_", " "))
        if prompt := r.pick("question_text", "faq_question", "question"):
            title.update(concepts(str(prompt)))
        words = concepts(str(body))
        if generic_shipping:
            if "partial" in title and "delivery" not in title:
                continue
            if "delivery" not in title | words or not re.search(
                r"\b(?:free|fees?|charges?|costs?|waiv\w*)\b", str(body), re.I
            ):
                continue
            if not policy.current_rule(data, r):
                continue
            matches.append(Clause(r, title, words, 1))
            continue
        if shipping_scope:
            targets = keys - {
                "delivery",
                "normally",
                "normal",
                "regularly",
                "standard",
                "regular",
                "via",
                "using",
                "offer",
                "possible",
                "send",
                "sent",
            }
            if not targets or targets - (title | words) or "delivery" not in words:
                continue
            if not re.search(r"\b(?:normal|standard|regular|courier|post)\b", str(body), re.I):
                continue
        if extra_seats(req) and not (
            {"capacity", "limit"} & (title | words) and {"seat", "batch"} & (title | words)
        ):
            continue
        if req.has("lead time") and any(
            code.casefold() not in tokens(str(body))
            for code in req.codes
            if any(c.isalpha() for c in code)
        ):
            continue
        if req.has("urgent|rush") and not ({"urgent", "rush"} & (title | words)):
            continue
        if r.has("limit_days", "loan_period_days"):
            words.add("duration")
        if r.has("grace_period_days", "grace_days"):
            words.add("grace")
        if r.pick("is_refundable") is True:
            words.add("refund")
        if "discount" in keys and not {
            "discount",
            "deal",
            "concession",
            "off",
            "waive",
            "waived",
            "reduction",
            "save",
        } & (title | words):
            continue
        if keys & {"cod", "deal"} - (title | words):
            continue
        overlap = (title | words) & keys
        scope = keys & {
            "pet",
            "smoking",
            "alcohol",
            "photography",
            "camera",
            "bag",
            "allergen",
            "wheelchair",
            "accessibility",
            "parking",
            "allergy",
            "gluten",
            "drone",
            "bicycle",
        }
        if keys & {"drone", "photography", "camera"} and "meal" in keys:
            scope.add("meal")
        if scope - overlap:
            continue
        if not overlap or (requested and not overlap & requested and len(overlap - _WEAK) < 2):
            continue
        if not explicit and not (keys & title or len(words & keys) >= 2):
            continue
        if not (overlap - _WEAK or keys & title or len(overlap) > 1):
            continue
        if not explicit and not (keys & title - _WEAK or len(overlap - _WEAK) >= 2):
            continue
        if "custom" in keys and "custom" not in overlap:
            continue
        if (
            req.has(r"partial|full")
            and not ({"partial", "full"} & overlap)
            and not ({"refund", "cancel"} & overlap and "refund" in words)
        ):
            continue
        if not policy.current_rule(data, r):
            continue
        score = (
            3 * len(title & keys)
            + 2 * len(words & keys)
            + 3 * len((overlap - _WEAK) - requested - {"delivery"})
            + len(requested & overlap)
        )
        if (
            req.has("kitna day|processing time|how long|working day|when.*refund")
            and "refund" in overlap
            and re.search("working days|business days|after approval|after processing", str(body), re.I)
        ):
            score += 8
        if req.has("normal|standard|general") and re.search(
            r"\bstandard|general|normal\b", str(body), re.I
        ):
            score += 3
        if "refund" in keys and "refund" not in words | title:
            score -= 3
        matches.append(Clause(r, title, words, score))
    if not matches:
        if shipping_scope:
            raise Missing()
        return None
    if req.has("miss|missed") and req.has("show|screening|showtime|movie") and req.has("refund"):
        # Missing a performance and a cancellation by the venue have
        # opposite implications. Do not decide by word overlap alone.
        applicable = [
            c
            for c in matches
            if re.search(
                r"\b(?:miss(?:ed)?|no[ -]show|already (?:started|over|ended)|after (?:the )?show (?:has )?start\w*)\b",
                str(c.row.get("body") or ""),
                re.I,
            )
            and "refund" in c.body | c.heading
        ]
        require(applicable and not req.has("cancelled|canceled|because|operator"))
        return reply(one(applicable).render(req))
    if {"cancel", "refund"} <= keys and req.has("before|ahead|pehle|pahle|prior"):
        paired = [m for m in matches if {"refund", "cancel"} <= (m.heading | m.body)]
        if result := time_rules.refund(req, paired):
            return result
    if generic_shipping and req.has("free"):
        require(any(re.search(r"\b(?:free|waiv\w*)\b", str(c.row.get("body")), re.I) for c in matches))
    best = max(c.score for c in matches)
    winners = [c for c in matches if c.score == best]
    if (
        {"cancel", "refund"} <= keys
        and req.has("pehle|before|late|timing|deadline|cutoff")
        and not req.has("pack|pass|subscription|fee|deposit|advance|refund time")
    ):
        # A general refund on a membership product is not a cancellation
        # deadline for a class booked with that product.
        scoped = [w for w in winners if {"refund", "cancel"} <= (w.heading | w.body)]
        if scoped:
            winners = scoped
    if req.has(
        "time (?:is )?left|hours? left|time remaining|how much.*(?:back|receive|in my|will i get)"
    ) and req.has(r"refund\w*|cancel\w*"):
        raise Missing()
    if (
        "cancel" in keys
        and req.has("terms?|conditions?|shart|what happens|refund|advance payment")
        and req.has("advance payment|deposit|booking fee|without penalty")
    ):
        # A forfeit clause alone omits the corresponding fee-free window.
        winners = [
            x
            for x in matches
            if "cancel" in x.heading
            and re.search(
                r"\b(free|penalt\w*|forfeit\w*|hours?|days?|advance|deposit|refun\w*)\b",
                policy.clause_text(x.row),
                re.I,
            )
        ] or winners
    if "warranty" in keys and req.has("polic\\w*|rules?|terms?|coverage|conditions?|exclusions?"):
        # Include common exclusions beside a more specific product term.
        winners.extend(
            x
            for x in matches
            if x not in winners
            and re.match(
                r"^(?:the |all |our |standard )?warrant(?:y|ies) (?:exclud\w*|does not cover|will not cover|do not cover|is void|are void)",
                policy.clause_text(x.row),
                re.I,
            )
        )
    if not explicit and len(winners) != 1:
        return None
    # A general question may need the exception as much as the headline.
    general = not (
        keys
        - {
            "return",
            "refund",
            "cancel",
            "exchange",
            "item",
            "give",
            "store",
            "your",
            "allowed",
            "procedure",
            "process",
            "policy",
            "usual",
            "standard",
            "detail",
            "eligibility",
            "work",
            "explain",
            "request",
            "accept",
        }
    )
    if (
        general
        and req.has("polic\\w*|rule\\w*|terms?|conditions?|general|explain")
        and not req.has("process\\w*")
    ):
        winners = [c for c in matches if requested & (c.heading | c.body)]
    require(1 <= len(winners) <= 5)
    if len(winners) > 1:
        common = set.intersection(*(c.body | c.heading for c in winners))
        require(common & keys)
    lines = sorted(set(c.render(req) for c in winners))
    if (
        req.operation == "return"
        and req.has("opened|unsealed|already open")
        and not req.has("not|haven t|never")
        and len(lines) == 1
        and re.search(r"\bunopened\b.*\b(?:may|can) be returned\b", lines[0], re.I)
        and not re.search(r"\b(?:unless|except|opened|or|but)\b", lines[0], re.I)
    ):
        return reply("An opened item does not meet the unopened condition in this rule. " + lines[0])
    if len(lines) > 1:
        lines = [v if v.endswith((".", "!", "?")) else v + "." for v in lines]
    # Contradictory versions of the same term are unresolved.
    for clause in lines:
        pattern = re.sub(r"\d+(?:\.\d+)?", "#", clause.casefold())
        require(sum(re.sub(r"\d+(?:\.\d+)?", "#", v.casefold()) == pattern for v in lines) == 1)
    exception = any(
        r.row.pick(
            "exception_clause",
            "exception_note",
            "exception_text",
            "exceptions",
            "exclusion_note",
            "special_conditions",
        )
        for r in winners
    )
    if not exception and (evaluated := time_rules.late(req, winners)):
        return evaluated
    return reply(
        (_threshold(req, lines[0]) if len(lines) == 1 and not exception else "") + " ".join(lines)
    )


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
