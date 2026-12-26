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
