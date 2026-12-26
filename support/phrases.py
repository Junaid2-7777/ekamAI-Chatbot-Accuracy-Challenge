"""Normalize short mixed-language policy expressions, keeping each constraint.

The raw request and identifiers remain separate. This is a closed grammar,
not deletion of unmatched words or a free-form translation of the request.
"""

import re

_EVENT = (
    r"(?:departure|show|showtime|movie|screening|class|session|appointment|visit|"
    r"check in|pickup|delivery|event|curtain|service|workshop|start|slot|boarding|"
    r"flight|train|sailing|tour|trip|dispatch|arrival)(?: date| start time| time)?"
)
_DURATION = re.compile(
    rf"\b(?:(?P<event>{_EVENT}) se )?"
    r"(?P<value>\d+(?:\.\d+)?|ek|do|teen|char|chaar|paanch|panch|chhe|saat|aath|nau|das|dedh|dhai|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve) "
    r"(?P<unit>hour|min|day) "
    r"(?:(?P<comparison>se kam nahi|se zyada nahi|se kam|se zyada|se adhik|se upar|ya zyada|ya kam|se bhi zyada) )?"
    rf"(?P<direction>pehle|pahle|baad)(?: (?P<post>{_EVENT}) se)?\b"
)
_COMPARE = {
    "se kam nahi": "at least ",
    "se zyada nahi": "at most ",
    "ya zyada": "at least ",
    "ya kam": "at most ",
    "se kam": "less than ",
    "se adhik": "more than ",
    "se upar": "more than ",
    "se zyada": "more than ",
    "se bhi zyada": "more than ",
    None: "",
}


def _interval(m, counts):
    if m["event"] and m["post"]:
        return m[0]
    anchor = m["event"] or m["post"]
    direction = "after" if m["direction"] == "baad" else "before"
    count = "2" if m["value"] == "do" else counts.get(m["value"], m["value"])
    return f"{_COMPARE[m['comparison']]}{count} {m['unit']} {direction}" + (
        f" {anchor}" if anchor else ""
    )


def _shopping_context(q, words):
    if "avail" in words and not re.search(r"\b(?:i|we|you|to|can|may|please|want) avail\b", q):
        q = re.sub(r"\bavail\b", "available", q)
    if {"stock", "available", "inventory", "copies", "milega", "milta"} & words:
        q = re.sub(r"\b(?:kahin|kahi)(?: na (?:kahin|kahi))?(?: bhi)?\b", "anywhere", q)
        q = re.sub(
            r"\b(?:copies|units|pieces) (?:bache|bachi|bacha)\b", lambda m: m[0].split()[0] + " left", q
        )
        q = re.sub(r"\b(?:abhi )?purchase ke liye available\b", "available for purchase", q)
        q = re.sub(r"\bbuying ke liye available\b", "available for purchase", q)
    if {"price", "prices", "cost", "total", "kitna", "pay", "much", "value", "lagega"} & words:
        q = re.sub(r"\b(tax|gst|vat) se pehle\b", r"before \1", q)
        q = re.sub(
            r"\b(?:(?:koi )?aur|baaki|baki|other|extra|additional) charges (?:lagne )?se pehle\b",
            "before other charges",
            q,
        )
        q = re.sub(r"\b(?:kitna dena |kitna pay (?:karna )?)padega\b", "kitna pay karna hoga", q)
        q = re.sub(r"\bkitna (?:ka )?padega\b", "kitna hoga", q)
        q = re.sub(r"\bmila kar\b", "milakar", q)
        q = re.sub(r"\bmila ke\b", "milake", q)
    # In a shop, "within" includes equality. Keep a strict "se kam" distinct.
    q = re.sub(
        r"\b((?:(?:rs|inr|usd|gbp|eur) )?\d[\d,.]*(?: (?:rs|inr|usd|gbp|eur|rupee))?) ke andar\b",
        r"within \1",
        q,
    )
    q = re.sub(r"\bkam se kam (?=\d)", "at least ", q)
    if "check" in words and {"price", "cost", "total", "stock", "rate", "available"} & words:
        q = re.sub(r"^(?:hey )?can you (?:please )?check (?=what |the price |how much )", "", q)
    q = re.sub(r"\bthat particular one\b", "that one", q)
    return q


def shopping_words(parts: tuple[str, ...]) -> tuple[str, ...]:
    """Normalize comparisons before quantities or price limits are read."""
    words = set(parts)
    q = _shopping_context(" ".join(parts), words)
    if not words.intersection(
        {"most", "kam", "zyada", "se", "ke", "ki", "koi", "thoda", "kitna", "kuch", "isse"}
    ):
        return tuple(q.split())
    # Keep a previous selection when "se" means "among", not "from".
    q = re.sub(r"\b(in|un) sab (?:me|mein) se\b", r"\1me se", q)
    q = re.sub(r"\b(inme|unme) sab se\b", r"\1 se", q)
    q = re.sub(r"\bmost short\b", "shortest", q)
    q = re.sub(r"\bmost (?:kam|low)\b", "lowest", q)
    q = re.sub(r"\b(?:kuch aur|aur kuch) (?:cheaper|sasta|cheapest)\b", "anything cheaper", q)
    q = re.sub(r"\bisse (?:bhi )?kam (?:price|rate|cost) wala koi hai\b", "anything cheaper", q)
    q = re.sub(r"\bmost costlier\b", "most expensive", q)
    q = re.sub(r"\bmost (?:cheap|affordable)\b", "cheapest", q)
    q = re.sub(r"\bmost (?:zyada|high)\b", "highest", q)
    q = re.sub(r"\bzyada expensive\b", "costlier", q)
    q = re.sub(
        r"\b(?:koi aur|aur koi) (?=flavou?rs?|sizes?|colors?|options?|alternatives?)\b", "other ", q
    )
    q = re.sub(r"\bthoda stock\b", "some stock", q)
    if "total" in parts:
        q = re.sub(r"\bkitna (?:aayega|aayegi)\b", "kitna hoga", q)
    # The numeral is a bound, never an item count. Keep any named
    # dimension alongside it, including a price per physical unit.
    q = re.sub(
        r"(\d[\d,.]* (?:rs|inr|usd|gbp|eur)) (base fee|price|cost) se (kam|zyada)\b", r"\2 \1 se \3", q
    )
    q = re.sub(r"(?<=\d) (rs |inr )?(?:se|ke|ki) (?:under|below|neeche|niche)\b", r" \1se kam", q)
    q = re.sub(r"(?<=\d) (rs |inr )?(?:se|ke|ki) (?:above|over|upar|adhik)\b", r" \1se zyada", q)
    q = re.sub(
        r"\b((?:(?:inr|rs|usd|gbp|eur) )?\d[\d,.]*(?: (?:inr|rs|usd|gbp|eur))?)( (?:per|a|an) (?:day|night|piece|item|kg|sheet|page|person|unit|hour|pack))? se (kam nahi|zyada nahi|kam ya barabar|zyada ya barabar|kam|zyada|niche|neeche|upar)\b",
        lambda m: (
            {
                "kam": "under",
                "niche": "under",
                "neeche": "under",
                "upar": "over",
                "zyada": "over",
                "kam nahi": "at least",
                "zyada nahi": "at most",
                "kam ya barabar": "at most",
                "zyada ya barabar": "at least",
            }[m[3]]
            + " "
            + m[1]
            + (m[2] or "")
        ),
        q,
    )
    return tuple(q.split())


def policy_words(parts: tuple[str, ...], counts: dict[str, str]) -> tuple[str, ...]:
    if not set(parts).intersection(
        {
            "cancellation",
            "cancel",
            "cancelled",
            "canceled",
            "refund",
            "refunds",
            "penalty",
            "reschedule",
            "return",
            "exchange",
            "refundable",
            "fee",
        }
    ):
        return parts
    q = _DURATION.sub(lambda m: _interval(m, counts), " ".join(parts))
    q = re.sub(r"\b(?:poora|pura|poori|puri) refund\b", "full refund", q)
    if re.search(r"\b(?:return|exchange|refund)\b", q):
        if re.search(r"\b(?:nahi|na|mat|not|never|unopened|haven t|didn t)\b", q) is None:
            q = re.sub(r"\b(?:khol|open kar) (?:liya|diya|chuka|chuki)\b", "opened", q)
        q = re.sub(r"\bshow khatam ho (?:gaya|chuka)\b", "show is already over", q)
        q = re.sub(r"\bmiss kar (?:gaya|gayi|diya)\b", "missed", q)
    return tuple(q.split())
