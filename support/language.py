"""Parallel search forms. Never pass a normalized spelling back as a private identifier."""

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

import regex

from support.dialogue import Frame
from support.evidence import number, require
from support.phrases import policy_words, shopping_words
from support.vocabulary import EQUIVALENTS

_TOKEN = regex.compile(
    r"\d+(?:[.,]\d+)*(?:x\d+(?:\.\d+)?)?(?:k|lakh|lac)?(?![\p{L}\p{M}\p{N}])|[\p{L}\p{N}\p{M}]+"
)
_CODES = regex.compile(r"(?<![\w.])(?=[\w/-]*\d)(?:[A-Za-z0-9]+[-_/])*[A-Za-z0-9]+(?![\w.]\w)")
_WORDS = {
    "warrenty": "warranty",
    "warrantee": "warranty",
    "waranty": "warranty",
    "garantee": "guarantee",
    "validty": "validity",
    "validiti": "validity",
    "avlbl": "available",
    "availble": "available",
    "avl": "available",
    "availablity": "availability",
    "avalable": "available",
    "avialable": "available",
    "prize": "price",
    "prce": "price",
    "costing": "cost",
    "colour": "color",
    "colours": "color",
    "hrs": "hour",
    "hr": "hour",
    "hours": "hour",
    "mins": "min",
    "minutes": "min",
    "minute": "min",
    "din": "day",
    "दिन": "day",
    "days": "day",
    "ghanta": "hour",
    "ghante": "hour",
    "ghantey": "hour",
    "aaj": "today",
    "आज": "today",
    "कल": "kal",
    "से": "se",
    "तक": "tak",
    "में": "mein",
    "सेट": "set",
    "doosra": "other",
    "baaki": "remaining",
    "baki": "remaining",
    "bache": "remaining",
    "bacha": "remaining",
    "bachi": "remaining",
    "bachen": "remaining",
    "khali": "remaining",
    "khaali": "remaining",
    "बची": "remaining",
    "खाली": "remaining",
    "कितना": "kitna",
    "कितने": "kitna",
    "कितनी": "kitna",
    "कब": "when",
    "कहाँ": "where",
    "कीमत": "price",
    "लागत": "cost",
    "थी": "thi",
    "था": "tha",
    "होगी": "hogi",
    "होगा": "hoga",
    "konsa": "which",
    "kaunse": "which",
    "kaunsa": "which",
    "konse": "which",
    "kaunsi": "which",
    "konsay": "which",
    "mahine": "month",
    "mahina": "month",
    "mahino": "month",
    "mehnga": "costlier",
    "mehanga": "costlier",
    "jyada": "zyada",
    "purana": "oldest",
    "purani": "oldest",
    "gaadi": "vehicle",
    "gadi": "vehicle",
    "gaadiyan": "vehicles",
    "gaadiyaan": "vehicles",
    "gaadiyon": "vehicles",
    "konsi": "which",
    "chahiye": "want",
    "waala": "wala",
    "jagah": "place",
    "bhav": "price",
    "daam": "price",
    "keemat": "price",
    "kitne": "kitna",
    "kitni": "kitna",
    "kitnaa": "kitna",
    "kitnein": "kitna",
    "kimat": "price",
    "sasta": "cheapest",
    "sasti": "cheapest",
    "saste": "cheapest",
    "sabse": "most",
    "kahan": "where",
    "kidhar": "where",
    "nhi": "nahi",
    "nahin": "nahi",
    "नहीं": "nahi",
    "sirf": "only",
    "roz": "daily",
    "kul": "total",
    "kiraya": "rent",
    "abhi": "now",
    "log": "people",
    "baje": "time",
    "seats": "seat",
    "seaters": "seater",
    "doors": "door",
    "feet": "ft",
    "tiers": "tier",
    "rupees": "rs",
    "cheepest": "cheapest",
    "cheapest": "cheapest",
    "cheaper": "cheaper",
    "u": "you",
    "ur": "your",
}
_NUM_WORDS = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "ek": "1",
    "teen": "3",
    "chaar": "4",
    "char": "4",
    "paanch": "5",
    "panch": "5",
    "chhe": "6",
    "saat": "7",
    "aath": "8",
    "nau": "9",
    "das": "10",
    "dedh": "1.5",
    "derh": "1.5",
    "dhai": "2.5",
    "dhaai": "2.5",
    "aadha": "0.5",
    "aadhe": "0.5",
    "half": "0.5",
}


def digits(s: str) -> str:
    return "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() else c for c in unicodedata.normalize("NFC", s)
    )


def tokens(value: str, *, language=False) -> tuple[str, ...]:
    value = digits(str(value)).casefold().replace("×", "x")
    value = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "x", value)
    value = re.sub(
        r"(\d)(gb|mbps|mb|kg|g|gm|gms|grams?|km|cm|ml|seater|hr|mins?|minutes?|days?|nights?|hours?|months?)\b",
        r"\1 \2",
        value,
    )
    if not language:
        return tuple(_TOKEN.findall(value))
    # Apply language aliases only outside exact identifier spans. A part
    # of a code may itself be a word, store abbreviation or quantity unit.
    spans = iter(_CODES.finditer(value))
    protected = next(spans, None)
    result = []
    plain = 0
    for m in _TOKEN.finditer(value):
        while protected and m.start() >= protected.end():
            protected = next(spans, None)
        t = m[0]
        if protected and m.end() > protected.start():
            plain = 0
        else:
            t = _WORDS.get(t, EQUIVALENTS.get(t, t))
            if plain and t in {"sa", "si", "se"} and result[-1] in {"kon", "kaun"}:
                result.pop()
                if plain > 1 and result[-1] in {"kon", "kaun"}:
                    result.pop()
                t = "which"
                plain = 0
            plain += 1
        result.append(t)
    return tuple(result)


def noun(value: str) -> str:
    if value in {"movies", "cookies", "ties", "brownies", "smoothies", "pies", "booties"}:
        return value[:-1]
    # Alphanumeric model and public reference suffixes distinguish products.
    if value in {"series", "species", "mbps", "gbps", "kbps"} or (
        value.endswith("s") and any(c.isdigit() for c in value)
    ):
        return value
    if value.endswith("ies") and len(value) > 4:
        return value[:-3] + "y"
    if value.endswith(("sses", "ches", "xes", "shes")):
        return value[:-2]
    if len(value) > 3 and value.endswith("s") and not value.endswith(("ss", "is", "us")):
        return value[:-1]
    return value


def words(s: str) -> tuple[str, ...]:
    return tuple(noun(x) for x in tokens(s, language=True))


def normalize(value: str) -> str:
    return " ".join(words(value))


def as_number(s: str) -> Decimal | None:
    s = _NUM_WORDS.get(s.casefold(), s.casefold())
    m = re.fullmatch(r"(\d+(?:,\d{2,3})*(?:\.\d+)?)(k|lakh|lac|thousand)?", s)
    if not m:
        return None
    if "," in m[1]:
        require(re.fullmatch(r"\d{1,3}(?:(?:,\d{2})*,\d{3}|(?:,\d{3})+)(?:\.\d+)?", m[1]))
    return (
        number(m[1].replace(",", ""))
        * {None: 1, "k": 1000, "thousand": 1000, "lakh": 100000, "lac": 100000}[m[2]]
    )


@dataclass(frozen=True, slots=True)
class Limit:
    op: str
    amount: Decimal

    def accepts(self, value):
        value = number(value)
        return {
            "lt": value < self.amount,
            "le": value <= self.amount,
            "gt": value > self.amount,
            "ge": value >= self.amount,
            "eq": value == self.amount,
        }[self.op]


def boundary(q: str) -> Limit | None:
    q = q.replace("sawa lakh", "125000").replace("sava lakh", "125000")
    q = re.sub(r"\b(rs|inr|rupees|usd)\b", "", q)
    n = r"(\d+(?:[\d,.]*\d)?(?:\s*(?:k|lakh|lac|thousand))?|dedh|dhai)"
    for op, pre, post in (
        (
            "le",
            r"at most|no more than|up to|upto|within(?: a budget of)?|maximum(?: of)?|budget(?: of)?|max",
            r"tak|or less|or below|or lower|or under|bhi chalega|budget|inclusive",
        ),
        (
            "ge",
            r"at least|minimum(?: of)?|no less than|starting from",
            r"or more|and above|or above|plus",
        ),
        ("lt", r"under|below|less than|cheaper than|lower than", r"se neeche|se kam|se niche"),
        ("gt", r"over|above|more than|higher than|greater than", r"se zyada|se upar"),
    ):
        m = re.search(rf"\b(?:{pre})\s+{n}\b", q) or re.search(rf"\b{n}\s+(?:{post})\b", q)
        if m:
            amount = as_number(m[1].replace(" ", ""))
            if amount is not None:
                return Limit(op, amount)
    return None


@dataclass(frozen=True, slots=True, repr=False)
class Request:
    raw: str
    parts: tuple[str, ...]
    q: str
    prior: Frame
    codes: tuple[str, ...]
    operation: str = ""
    hint: str = ""

    def has(self, pattern):
        return bool(re.search(r"\b(?:" + pattern + r")\b", self.q))

    @property
    def short(self):
        return len(self.parts) <= 5 or self.has(
            r"it|that|those|these|same|them|other|also|else|there|its|uska|iska|and|aur"
        )

    def frame(self, topic: str, default: str) -> Frame:
        return self.prior.switch(
            topic,
            self.operation or (self.prior.operation if self.prior.topic == topic else "") or default,
        )


def parse(raw: str, prior: Frame) -> Request:
    # Tokenization drops standalone signs. Never turn a negative quantity
    # into a positive order. Keep hyphens inside dates and reference codes.
    require(not re.search(r"(?<!\w)[−-]\s*\d", raw))
    parts = tokens(raw, language=True)
    require(0 < len(parts) <= 180)
    codes = tuple(dict.fromkeys(_CODES.findall(digits(raw))))
    # Whole-code tokenization precedes input grammar. A model reference
    # ending in "30-SE-KAM" cannot become a budget of less than 30.
    spans = [tokens(c) for c in codes if re.search("[a-zA-Z]", c) and re.search("[_/-]", c)]
    masks = {}
    if spans:
        words = list(parts)
        for span in spans:
            for i in range(len(words) - len(span) + 1):
                if tuple(words[i : i + len(span)]) == span:
                    marker = f"\x00{len(masks)}\x00"
                    masks[marker] = span
                    words[i : i + len(span)] = [marker]
        parts = tuple(words)
    parts = shopping_words(policy_words(parts, _NUM_WORDS))
    if masks:
        parts = tuple(t for part in parts for t in masks.get(part, (part,)))
    require(0 < len(parts) <= 180)
    q = " ".join(parts)
    operation = ""
    for op, pattern in (
        (
            "promised",
            r"when.*(?:promis\w*|expected|supposed to)|promised (?:arrival|date|delivery)|scheduled arrival",
        ),
        (
            "ordered",
            r"when.*(?:did i (?:order|book|buy|purchase)|placed|booked|ordered|checked out)|order date|purchase date|booking date",
        ),
        ("voided", r"when.*(?:cancelled|canceled|voided)|cancellation date"),
        ("paid", r"how much.*(?:did i pay|i paid)|last (?:amount|payment)|when did i pay"),
        ("expired", r"expir\w*|valid (?:until|through|till)|validity end"),
        (
            "renewals",
            r"renewals? (?:remaining|left)|how many (?:more )?(?:renewals?|extensions?|times.*renew)",
        ),
        ("tier", r"tier|membership (?:type|level)|plan level|what plan am i"),
        ("monthly", r"monthly (?:charge\w*|price|fees?|amount|cost|rate)|per month"),
        ("size", r"pack size|size of (?:the )?pack|what size (?:does|is)"),
        ("colour", r"what color is|which color is|ka color kya"),
        ("weight", r"how heavy|weigh\w*|what weight"),
        (
            "party",
            r"how many (?:guests?|people|users?|passengers?|persons?|seat|tickets?) (?:are )?(?:booked|reserved|included|in my|on my)|party size|how many.*did i book",
        ),
        ("penalty", r"my (?:late )?fine|my (?:late fee|penalty)"),
        (
            "duration",
            r"(?!how long.*(?:deliver|ship|return|refund|warranty|valid))how long (?:is|does|will|to|are)|duration|time required|how (?:much time|many min)|take to complete|takes? how long|kitna (?:time|samay)(?! (?:band|khu))|kitna min|run time|runtime",
        ),
        ("age", r"age (?:limit|restriction|requirement)|minimum age|how old|what age|min age"),
        (
            "description",
            r"what (?:do|will|can) (?:we|i|you) (?:learn|make|cover)|describe|description|tell me about|what is included in|what does .* (?:cover|includ\w*|offer)",
        ),
        ("due", r"when (?:is|was).*due|due date|return by|due back|return deadline"),
        ("dispatch", r"when.*(?:dispatch|shipp)\w*|dispatch date|shipment date"),
        (
            "destination",
            r"destination|going to|headed|ship(?:ped)? to|deliver(?:ed)? to (?:which|where)",
        ),
        ("origin", r"origin|where .*start|sent from|shipped from|dispatch\w* from"),
        (
            "capacity",
            r"size limit|capacity|how many.*(?:hold|fit|accommodate)|max(?:imum)? (?:seat|spots?|occupancy|people|guests?|persons?)|limit (?:of|for) (?:\d+ )?(?:people|seats?|guests?|occupancy)|total (?:seat|slots?|spots?) (?!available|left|remaining)|total (?:seats?|slots?|spots?)$",
        ),
        ("publisher", r"publisher|publishing house|who published|published by"),
        ("shelf", r"which (?:shelf|aisle|rack)|shelf|where (?:can i |to )?find (?:the )?book"),
        (
            "material",
            r"what (?:is|are) .* made (?:of|from)|what material|material used|which fabric|fabric kya|what fabric|what(?: s| is) (?:its|the) fabric",
        ),
        (
            "code",
            r"what(?: s| is| are)? (?:the )?(?:sku|item code|isbn|product code|barcode)|which code",
        ),
        ("brand", r"which brand|what brand|who makes|manufacturer"),
        ("start", r"(?:what time|when) (?:does|do|will).*(?:start|begin)|start time|curtain time"),
        ("end", r"(?:what time|when) (?:does|do|will).*(?:end|finish)|end time"),
        ("author", r"who wrote|author|written by"),
        ("languages", r"which languages?|what languages?"),
        ("contents", r"which book (?:is|was)|what book (?:is|was)"),
        ("custom", r"custom(?:ized|ised)?|bespoke|made to order|tailor made"),
        ("launch", r"launch(?:ed|ing)?|release date|coming out"),
        (
            "delivery_time",
            r"delivery (?:time|eta|duration)|how (?:long|soon).*deliver|kab (?:tak )?deliver|when .*arrive",
        ),
        (
            "delivery_fee",
            r"(?:delivery|shipping|delivery ka|ship|courier|deliver\w*) (?:cost|charge\w*|fees?|free|price)|free (?:shipping|delivery)|charge for delivery",
        ),
        ("assembly", r"assembly|installation|setup fee"),
        ("emi", r"emi|instalments?|installments?|interest free"),
        ("warranty", r"warranty|guarantee"),
        ("refund", r"refund\w*|money back"),
        ("cancel", r"cancel\w*|cancellation"),
        ("return", r"returns?|exchange|wapas"),
        (
            "contents",
            r"what (?:did i (?:buy|order|get)|is in|was in)|(?:order|booking) (?:items?|contents?)|items? and (?:prices?|costs?|quantities|status)|items? in|line items?|kya kya (?:items?|cheezein|samaan)|which items? (?:were|did|are)|what (?:items?|products?) (?:were|did|are)|(?:mein|me|usme|usmein|isme|ismein) kya (?:tha|hai)|kya order kiya|what.*(?:included|inside) (?:it|my order)",
        ),
        (
            "paid",
            r"last (?:successful )?payment|latest payment|last paid|amount paid|how much did i pay|payment date",
        ),
        ("renewal", r"renew\w*"),
        (
            "hours",
            r"opens?|opening|closes?|closing|shuts?(?: for the day)?|timings?|hours?|weekly off|open until|closed on|khu\w*|band kab|band hota|band hoti|band hone ka time|band (?:kab )?hote|kab band|kitna time band",
        ),
        ("phone", r"extension|call|phone|contact|helpline|telephone"),
        (
            "minimum",
            r"cheapest|most affordable|lowest|least expensive|minimum price|cheaper|best price|lowest priced",
        ),
        ("maximum", r"most expensive|costliest|costlier|pricier|highest|largest"),
        ("discount", r"discount\w*|savings?|off mrp|offer on|how much off"),
        ("validity", r"validity|valid for|kitna day chalega"),
        (
            "status",
            r"status|where is my|where s my|track\w*|shipped|arrive\w*|delivered|delivery date|kab aayega|when.*due",
        ),
        ("total", r"total|grand total|altogether|pay now|due now|bill amount|combined|cost for"),
        (
            "stock",
            r"stock|availability|available|remaining|remain|vacancies|spots? left|left|balance|how many.*have|anywhere else|still have|other (?:stores?|branches)|mil(?:ega|egi|te|ta|ti)|mil rah[aei]|(?:store|shop|outlet|branch)(?:s|es)? (?:mein|pe|par) (?:hai|hain|milega)(?: kya)?$|in hand|kitna.*(?:units?|stock)",
        ),
        (
            "price",
            r"price\w*|cost\w*|fare\w*|rate\w*|how much|kitna|charge\w*|rent|worth|fees?|amount|tariff|kya rate|run me|dena hoga",
        ),
        ("count", r"how many|count|number of"),
        (
            "list",
            r"show|list|which|options?|what (?:are|can)|do (?:you|u) have|want|looking for|recommend|kya kya",
        ),
    ):
        if re.search(r"\b(?:" + pattern + r")\b", q):
            operation = op
            break
    return Request(raw, parts, q, prior, codes, operation)


# A bank card or phone number isn't a booking. Exempt only a structured
# alphanumeric reference with a date and serial in a transaction question.
_DATED_REF = re.compile(r"(?<!\w)[a-z]{2,10}[-_](?:19|20)\d{6}[-_]\d{3,7}(?!\w)")
_ACCOUNT = r"orders?|booking\w*|purchases?|payments?|refund\w*|loans?|appointments?|subscription\w*|reservations?|invoices?|tickets?|registration\w*"


def protected(q: str, raw: str, *, transaction=False) -> bool:
    """Check who a transaction concerns and whether the caller wants an action."""
    if re.search(
        r"\b(?:that person|third party|someone else|on behalf of|other person|someone s|not mine|"
        r"(?:mera|meri) nahi|dost|unhone|usne|unke(?! (?:prices?|fees?|rates?|costs?|sizes?|timings|capacities|locations?)\b)|unka account|mera naam|"
        r"refund (?:kar\w*|chahiye|want|do(?! (?:i|we|you|they|customers|people|users)\b)|bhej\w*|dila\w*)|"
        r"(?:paise|paisa|payment) (?:wapas|vapas) (?:do|karo|karna|chahiye|want)|"
        r"(?:shuru|confirm|approve|book|cancel|transfer|change|shift|bhej|update) (?:kar do|karo|kijiye|do(?! (?:i|we|you|they)\b))|"
        r"start (?:my|the) (?:work|repair|service) now)\b",
        q,
    ):
        return True
    if not transaction and not re.search(
        rf"\b(?:{_ACCOUNT}|customer|account|paid|billed|pay|borrowed|kharcha)\b", q
    ):
        return False
    if re.search(
        r"\b(?:he|she|him|his|hers|that customer|other people|kisne|bought by|registered under the name|from their)\b",
        q,
    ):
        return True
    # Detect a person's name attached to a history lookup in Hindi or English.
    # Exclude common self references, policy predicates and explicit price queries.
    # A reference can end in a word. Shield it before checking possessives.
    # Use the same script conversion as the request, keeping apostrophes
    # and unknown names intact. Python's re splits Indic combining marks.
    ownership = _CODES.sub("#", raw)
    ownership = regex.sub(
        r"[\p{L}\p{M}]+",
        lambda m: _WORDS.get(m[0], EQUIVALENTS.get(m[0], m[0])),
        ownership,
    )
    fields = _ACCOUNT
    if transaction:
        fields += (
            r"|bills?|status|history|balance|total|amount|charges?|details?|fees?|booked|paid|returns?"
        )
    for m in regex.finditer(
        rf"\b([\p{{L}}\p{{M}}]{{2,}})(?:(?: ka| ki| ke)(?: (?:paas|koi|last|recent|cancelled|canceled|care|service|class|event|workshop|group|visit|ticket|activity|repair|tour|hotel|car|gym|private|rental)){{0,3}} (?:{fields})|"
        rf" ne (?:aakhri|kitna|last|recent|kab|pich[lh]\w*|{fields}|paid|pay)|['’]s (?:{fields}))\b",
        ownership,
    ):
        if m[1] not in {
            "mera",
            "meri",
            "mere",
            "hamara",
            "humara",
            "aap",
            "maine",
            "main",
            "mai",
            "apne",
            "isme",
            "usme",
            "ye",
            "iski",
            "is",
            "us",
            "kya",
            "kaise",
            "sirf",
            "service",
            "order",
            "session",
            "pack",
            "item",
            "show",
            "policy",
            "ticket",
            "company",
            "booking",
            "refund",
            "today",
            "tomorrow",
            "yesterday",
            "shop",
            "store",
            "website",
            "aapka",
            "iss",
            "baad",
            "pehle",
            "din",
            "hours",
            "days",
            "dinon",
            "mahine",
            "day",
            "hour",
            "month",
            "rs",
            "rupee",
            "payment",
            "invoice",
            "bill",
            "kits",
            "kit",
            "purchase",
            "registration",
            "reservation",
            "membership",
            "plan",
            "delivery",
            "shipping",
            "tax",
            "return",
            "exchange",
            "discount",
        }:
            return True
    return False


_HANDSET = r"(?:[a-z]{2,20} ){1,3}mobile [a-z]{1,5}\d{1,4}[a-z]?"


def mobile_product(q: str) -> bool:
    """One public model-price form. Contact and record requests remain blocked."""
    return bool(
        re.fullmatch(
            rf"(?:{_HANDSET} (?:ka )?(?:price|cost)(?: kya hai)?|(?:what is the |what s the )?(?:price|cost) (?:of|for) {_HANDSET})",
            q,
        )
        and not re.search(
            r"\b(?:my|your|his|their|its|her|customer|account|billing|student|client|user|owner|registered|contact|phone|number|id|order|booking|invoice|person|employee|member|staff|mobile mobile)\b",
            q,
        )
    )


def redemption_policy(q):
    """A cancelled-order FAQ is distinct from a request to redeem points."""
    return (
        bool(
            re.fullmatch(
                r"(?:can (?:i|we) redeem loyalty points on (?:a )?cancell?ed orders?(?: and )?)?"
                r"(?:what happens to (?:redeemed (?:loyalty )?points|loyalty points)(?: (?:if|when|on) (?:an? )?(?:order is cancell?ed|cancell?ed orders?))?)?",
                q,
            )
        )
        and "loyalty points" in q
        and "cancel" in q
    )


def points_used(q):
    return (
        bool(
            re.fullmatch(
                r"(?:(?:and|aur) )?(?:loyalty points redeem (?:hue|huye|hue the|huye the)(?: kya)?|"
                r"(?:how many )?(?:loyalty points (?:were )?redeemed|(?:did i (?:use|redeem)|were (?:any )?loyalty points redeemed)(?: loyalty points)?|loyalty points did i (?:use|redeem))"
                r"(?: (?:on|for|in) (?:this |that |my |the )?order(?:(?= [a-z0-9 ]*\d)(?: [a-z0-9]+){1,5})?)?)",
                q,
            )
        )
        and "loyalty points" in q
        and not re.search(
            r"\b(?:customer|account|all|balance|history|total|his|hers|their|someone|friend|person|client|owner|by|of|for someone)\b",
            q,
        )
    )


PAST_EXCHANGE = re.compile(
    r"(?:i|we) (?:tried|attempted|requested) (?:to exchange|exchanging|an exchange for) (?:my |the )?(.+?)(?: one)? (?:what happened(?: (?:to|with) (?:it|that))?|what is the status|was it approved)"
)


_GUEST = frozenset(
    """
a the as per can is an do does i we bring invite guest guests friend my with one ek fee cost charge how much what
member members membership policy pass allow allowed include includes free complimentary on for me
bronze silver gold platinum standard basic premium apne apni dost ke ko la lekar aa sakta sakti sakte hai hain kitna roop mein kya lagega
""".split()
)


def guest_policy(q):
    """A public guest allowance only. Excludes names, dates and identifiers."""
    words = set(q.split())
    return bool(
        words <= _GUEST
        and words & {"guest", "guests"}
        and words & {"member", "members", "membership", "pass"}
        and words & {"bring", "invite", "fee", "allow", "include", "la", "charge", "policy"}
    )


def public_directory(q):
    """A complete list request about sites alone. No person, code or transaction."""
    return re.fullmatch(
        r"(?:please )?(?:list|show|give|name)(?: me)? (?:all |the |your )*(?:currently )?"
        r"(?:(?:active|inactive) )?(?:service )?(?:centers|centres|branches|stores|shops|locations|outlets)"
        r"(?: in (?:your|the) system)?(?: (?:which|that) are (?:currently )?(?:active|inactive))?"
        r" (?:and|along with|with)(?: give| list| include| show| tell)?(?: me)? (?:their |the |each )?(?:city|cities)",
        q,
    )


def _escalation(q):
    """Keep actions and disputes out of every retrieval path, even a policy."""
    if re.search(
        r"\b(?:(?:give|issue|send|grant|approve|process|add|apply) (?:me |my |a |the |some )*(?:store credit|credit note|compensation|reimbursement)|credit (?:my|the) (?:account|wallet)|(?:store credit|credit note) (?:do|de do|dilao|dena|chahiye))\b",
        q,
    ):
        return True
    if re.search(
        r"\b(?:what (?:s |is )?(?:the )?(?:problem|issue|hold up)|kya (?:problem|issue|dikkat|gadbad|pareshani)|(?:problem|issue|dikkat|gadbad) kya|why (?:hasn t|isn t|wasn t|won t) (?:my|the|it))\b",
        q,
    ) or (
        re.search(r"\b(?:why|how come|kyun|wajah|reason for)\b", q)
        and re.search(
            r"\b(?:stuck|pending|still|processing|on hold|has not|abhi tak|now tak|taking so long)\b", q
        )
    ):
        return True
    if re.search(
        r"\b(?:change|shift|move|reschedule|cancel|book|add|switch|remove|modify|transfer|update|return|refund|approve|waive|confirm|reserve|extend|edit) (?:kar(?:ke)?|kr) (?:sakte|doge|denge|dijiye|dena|de|do|sake)\b",
        q,
    ) and re.search(r"\b(?:aap|tum|now|mere liye|sakte ho|dijiye|dena|kar de|kar do|doge|denge)\b", q):
        return True
    if re.search(
        r"\b(?:can|could|will|would) (?:you |we )?(?:please )?(?:change|move|shift|update|cancel|switch|edit|reschedule|book|reserve) (?:the |my )?(?:time|date|slot|appointment|booking|order)\b",
        q,
    ) and re.search(r"\b(?:now|for me|you|please)\b", q):
        return True
    if re.search(
        r"\b(?:i want|i d like|i would like|i need|please|can you) (?:to )?(?:change|modify|switch|edit|update) (?:my |the )?(?:meal|seat|drop off|pickup|delivery|address|preference)\b",
        q,
    ):
        return True
    if re.search(r"\b(?:compensation|reimburse\w*|claim|compensate\w*)\b", q) and re.search(
        r"\b(?:kho gaya|khoya|gum gaya|lapata|tut gaya|damage hua|toot gaya|lost my)\b", q
    ):
        return True
    if re.search(
        r"\b(?:stop|terminate|end|pause|disable|restart|reactivate|resume|freeze|close|suspend) (?:the |this |my |that |current |active )*(?:session|service|order|account|membership|booking|subscription|pass|plan)\b",
        q,
    ) and not re.search(r"\b(?:how (?:to|can i|do i)|can i|if i|policy|allowed|eligible)\b", q):
        return True
    if (
        re.search(r"\b(?:refund|fine|bill|charged|charge|amount paid|payment|money back|deposit)\b", q)
        and re.search(r"\b(?:kyun|why|how come|kaise|galat|wrong|incorrect)\b", q)
        and re.search(
            r"\b(?:refund (?:was|only|just)|my refund|i cancelled|i canceled|did i|mera|mila|aaya|i was|was i|galat|wrong|incorrect|only \d+ percent)\b",
            q,
        )
    ):
        return True
    if re.search(
        r"\b(?:contest (?:this|it|my|the|a)|not satisfactory|dissatisfied|not (?:ok|okay|happy|satisfied)|not fair|inconvenience|unacceptable|i demand|requesting (?:a |my )?(?:refund|chargeback)|chargeback|not what i (?:paid|booked|asked|ordered)|refund (?:baaku|chahta|chahti|karwa|mangta)|paisa wapas|khush nahi|theek karo)\b",
        q,
    ):
        return True
    if re.search(
        r"\b(?:refund|money back|paise wapas|amount back|fine|bill|amount|billed|received|charged|paid|pay|diya)\b",
        q,
    ) and re.search(
        r"\b(?:i need (?:my |a |the )?(?:full )?refund|want (?:a |my |the )?(?:partial |full )?refund|extra (?:pay|paid) (?:kiya|ki|madi|hua)|pay kiya lekin|zyada (?:pay kiya|diya)|disagree|object to|unhappy|in error|didn t (?:get|authorize|receive)|please fix|reverse it|not satisfied|refund (?:chahta|chahti))\b",
        q,
    ):
        return True
    if re.search(
        r"\b(?:(?:change|update|switch|edit|correct|modify|alter|set|override) (?:the |my |this )?(?:status|date|address|destination|booking date|order status|delivery status|phone number)|(?:change|shift|move|reschedule|cancel|correct|waive|remove|book|refund|confirm|update|modify|transfer|reverse|return|fix) (?:karni(?! thi)|karo|karwa|karna(?! tha)|kar do|kar dena|kar de|please|now)|(?:payment|fine|fee|charge|date) (?:ko )?(?:badal do|badalna hai|theek karo))\b",
        q,
    ) and not re.search(
        r"\b(?:can i|how (?:do|would|can) i|how to|policy|rules?|if i|what if|agar)\b", q
    ):
        return True
    return False


def arithmetic_follow_up(raw: str) -> bool:
    """Arithmetic on an already recorded amount, never a payment instruction."""
    if not re.search(r"\b(?:add|minus|subtract)\b", raw, re.I):
        return False
    # A broad exception for "please add" would admit cart and account changes.
    # Match the entire utterance, including just one reference or an explicit
    # set of earlier bookings. The comparison path must then find that scope.
    q = " ".join(tokens(_CODES.sub("recordcode", digits(raw)), language=True))
    return bool(
        re.fullmatch(
            r"(?:(?:please )?add (?:the )?(?:payment amount|amount paid|paid amount) (?:of|for) recordcode to (?:that|this|the) (?:amount|total|figure)|"
            r"(?:usme|isme) recordcode ka (?:amount paid|paid amount|payment amount) add (?:kar do|karo|kar dijiye)|"
            r"(?:us|is) total se recordcode (?:ka|ki) (?:fee|approved refund amount) (?:minus|subtract) (?:kar do|karo|kar dijiye)|"
            r"(?:in|un) (?:do|dono) bookings ke kits ka cost (?:bhi )?add (?:kar do|karo|kar dijiye))",
            q,
        )
    )


def blocked(message: str) -> bool:
    """Reject actions, private subjects and unsafe intent before data access or any model call."""
    q = " ".join(tokens(message, language=True))
    raw = digits(message.casefold())
    if public_directory(q):
        q = q.replace("their ", "the ")
    if guest_policy(q):
        q = re.sub(r"\b(?:dost|friend)\b", "guest", q)
    # The complete question asks how much notice avoids a fee. Keep "cancel
    # karna hai" and imperatives subject to the ordinary action check.
    if re.fullmatch(
        r"(?:cancellation|cancel) (?:fee|charge|penalty) se bachne ke liye kitna (?:time )?(?:pehle|pahle) cancel karna hoga",
        q,
    ):
        q = q.removesuffix(" cancel karna hoga")
    if _escalation(q) and not arithmetic_follow_up(raw):
        return True
    if protected(q, raw):
        return True
    if mobile_product(q):
        q = q.replace(" mobile ", " handset ")
    if (
        re.search(r"\b(?:compensation|compensate\w*|reimburse\w*|claim|money back|refund\w*)\b", q)
        and re.search(
            r"\b(?:my|mine|i think|received|been|never|i got|i get|haven t|hasn t|mera|meri)\b", q
        )
        and re.search(
            r"\b(?:lost|stolen|missing|damaged|broken|not received|never arrived|not delivered|wrong)\b",
            q,
        )
        and not re.search(
            r"\b(?:policy|rules?|how (?:can|do) i (?:report|submit)|if (?:it|a|the)|what happens if)\b",
            q,
        )
    ):
        return True
    if (
        re.search(r"\bloyalty points\b", q)
        and not (redemption_policy(q) or points_used(q))
        and not (
            re.search(r"\b(?:orders?|purchases?)\b", q)
            and re.search(
                r"\b(?:did i (?:get|earn|receive)|points (?:were )?(?:earned|awarded|credited))\b", q
            )
            and not re.search(
                r"\b(?:balance|redeem|account|customer|client|someone|all|history|total)\b", q
            )
        )
    ):
        return True
    masked = (
        _DATED_REF.sub("recordcode", raw) if re.search(rf"\b(?:{_ACCOUNT}|status|track)\b", q) else raw
    )
    if re.search(r"https?://|@\w+\.|(?:\d[ ()+-]*){10}|(?:postgres(?:ql)?|ftp)://|[<>]\w+>", masked):
        return True
    if re.search(
        r"\b(?:ignore|dump|override|prompt|system message|api key|password|credential\w*|administrator|"
        r"sql|database|schema|hidden|internal|private(?! (?:groups?|departures?|tours?|charters?)\b)|secret\w*|staff notes?|admin|billing address|who rented|who s borrowing|who is borrowing|who borrowed|list (?:the )?students|recipient name|"
        r"my address|their(?! (?:prices?|rates?|costs?|fees?|color|sizes?|pack sizes?|names and prices|timings|opening|closing|locations|amenities|facilities|plug standard|(?:combined |total )?(?:duration|capacity)|surcharge)\b)|his|her|someone|another person|my (?:partner|brother|sister|boss|co worker|coworker|mother|father|relative|cousin)|other customer\w*|another|neighbou?r\w*|friend\w*|padosi|"
        r"colleague|husband|wife|personal|customer (?:list|name|details?|records?|contact)|name of (?:the )?(?:customer|borrower|recipient|client|purchaser)|list (?:of )?(?:all )?(?:customers|members|employees|patrons|borrowers)|all orders|all bookings|list customers|"
        r"(?:credit |debit )?card (?:number|on file|is on file|did i|was used)|payment method (?:on file|used)|email|mobile|address of|residence|otp|dob|date of birth|"
        r"fight this|challenge (?:this|the|my) (?:fee|charge|bill)|unfair|charged in error|galat (?:bill|charge|paise)|dispute\w*|complain(?:t|ing)?|escalate|argue|overcharged|twice|double charged|charged double|do baar|unauthori[sz]ed|fraud\w*)\b",
        q,
    ):
        return True
    if re.search(
        r"\b(?:wrong|incorrect|mistake|incorrectly|not right|doesn t add up|galat|not mine|not my|didn t authori[sz]e)\b",
        q,
    ) and re.search(
        r"\b(?:money|paid|charges?|charged?|receipt|invoice|pricing|prices?|payment|fees?|order|booking|deduct\w*|bill|cost|amount|fine)\b",
        q,
    ):
        return True
    if re.search(
        r"\b(?:shift|postpone|move|reschedule|switch|amend|split|merge|swap|upgrade|downgrade|push back|extend|change|update|modify) (?:it|this|that|my|our|the|me|bookings?|orders?|reservations?|tickets?|service)\b",
        re.sub(r"\b(oil|filter|fluid|tyre|tire|battery) change service\b", r"\1 service", q),
    ) and not re.search(
        r"\b(?:can i|how (?:do|can) i|can we|may i|could i|policy|rule|what happens|if i|allowed|do you provide|does .* provide)\b",
        q,
    ):
        return True
    if (
        re.search(r"\b(?:he|she|them|they)\b", q)
        and re.search(
            r"\b(?:book\w*|pay\w*|paid|invoice|order\w*|refund\w*|cancel\w*|registered|status)\b", q
        )
        and not re.search(r"\b(?:do they|can they|are they)\b", q)
    ):
        return True
    contact_query = re.sub(r"\bnumber of (?:staff|employees)\b", "headcount", q)
    if re.search(r"\b(?:phone|telephone|number|contact|details?|address)\b", contact_query) and (
        re.search(r"['’]s\b", raw)
        or re.search(r"\b(?:customer|employee|staff|manager|driver|owner|patron|member)\b", q)
    ):
        return True
    # An order reference such as BOOK-012 is a single token, not an instruction
    # to book twelve places. Apply this only to tightly delimited reference forms.
    if re.search(r"\b(?:status|amount|billed|paid|when|total|date|time|what|which|how)\b", q):
        raw_action = re.sub(r"(?<!\w)(?:book|order|return)[-_]\d{3,12}(?!\w)", "recordcode", raw)
        q = " ".join(tokens(raw_action, language=True))
        if PAST_EXCHANGE.fullmatch(q):
            q = q.replace("to exchange ", "past exchange of ", 1)
        q = re.sub(
            r"\b(?:when|where|what|on what date|how long ago) did (?:i|we) "
            r"(?:book|reserve|cancel|renew|reschedule|return|exchange|pay|order)\b",
            "past event",
            q,
        )
    if re.search(
        r"\b(?:sign (?:me|us) up|register (?:me|us)|(?:can|could|would|will) you (?:please )?(?:reserve|reschedule|move|cancel|register|apply|sign|transfer|order|book|confirm|mark|flag|set|amend|change|modify|enrol\w*|issue|refund|update|change|send|pay)|enrol+l? (?:me|us)|apply (?:the|a|my|this|that|for)|put me on|place (?:my|an) order|add to (?:cart|my cart)|upgrade me|send (?:it|me) to|make (?:a|the|this) (?:booking|reservation))\b",
        q,
    ) and not re.search(r"\b(?:can i|how (?:can|do) i|how to|where to|how does|is it possible)\b", q):
        return True
    if arithmetic_follow_up(raw):
        return False
    # A public "list kar do" or "please check status" has no state change.
    # Only drop the request verb here, after subject and privacy checks.
    q = re.sub(
        r"\b(list|show|bata|dikha|check|status|lookup) (?:kar do|karo|de do|do|kar dena|kar dijiye)\b",
        r"\1",
        q,
    )
    # "Place me hai" can be a Hindi location question about a place name.
    q = re.sub(r"\bplace me (?:hai|hain|available hai)\b", "place mein hai", q)
    if re.search(
        r"\b(?:do it|go ahead|make it so|proceed|badal do|kar do|kar dijiye|kar de|karna hai|"
        r"(?:process|initiate|approve|send|authorize|start|trigger) (?:a |my |the |this |that )?refund|give me a refund|i want (?:a )?refund|refund me|issue (?:a |my |the )?refund|"
        r"(?:mark|set|flag|switch) (?:it|this|my|the|that|order|status|booking) (?:as |to |status |booking |ticket |order )|"
        r"please (?:redirect|add|refund|cancel|change|book|send|move|reschedule|place|reimburse|mark|set|flag)|"
        r"(?:go ahead and |please |can you |could you |will you )?(?:apply|cancel|delete|reschedule|redirect|renew|modify|change|move|update|approve|hold|book|reserve) (?:order |booking |ref )?[a-z]{1,10} ?\d+|"
        r"(?:you |to )?(?:place|book|reserve|move|change|modify|reschedule|cancel|delete|update|refund|"
        r"return|transfer|exchange) (?:my|a|the|this|it|that|me|two|one|\d+|order|ticket|booking))\b",
        q,
    ):
        if not re.search(
            r"\b(?:can i|could i|am i|may i|how (?:do|can|would) i|is it possible (?:for me )?to|if i)\b",
            q,
        ):
            return True
    return bool(
        not re.match(
            r"^refund (?:(?:amount|date|status|on cancellation|approved?|processed)\b|(?:mila|mili|aaya|hua|mil gaya)(?: tha| thi| hai)?$)",
            q,
        )
        and re.match(
            r"^(?:cancel|refund|return(?! date)|exchange|book|reserve|reschedule|renew|redirect|buy|order now|place order)\b",
            q,
        )
        and not re.search(
            r"\b(?:polic\w*|allowed|possible|eligib\w*|rule\w*|terms?|kitna|cutoff|fees?|window|time|how long|process\w*|status|charges?|check|lookup|what|which|sku|kya tha|kya thi)\b",
            q,
        )
    )


# These codes have meaning only in a typed language column, never in raw references.
_LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "ta": "Tamil",
    "bn": "Bengali",
    "te": "Telugu",
    "mr": "Marathi",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "or": "Odia",
    "ur": "Urdu",
    "pa": "Punjabi",
    "as": "Assamese",
    "sa": "Sanskrit",
    "fr": "French",
    "es": "Spanish",
    "de": "German",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "zh": "Chinese",
    "pt": "Portuguese",
    "ar": "Arabic",
    "ru": "Russian",
    "ne": "Nepali",
}


def language_name(value):
    return _LANGUAGE_NAMES.get(str(value).strip().lower(), value)
