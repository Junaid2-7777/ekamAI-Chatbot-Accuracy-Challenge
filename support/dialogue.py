"""Only user-specified constraints can persist past the active request."""

import re
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from support.language import Request


@dataclass(frozen=True, slots=True, repr=False)
class Frame:
    topic: str = ""
    operation: str = ""
    slots: tuple[tuple[str, str], ...] = ()

    def get(self, key: str, default=None):
        return dict(self.slots).get(key, default)

    def edit(self, **changes) -> "Frame":
        slots = dict(self.slots)
        for key, value in changes.items():
            if value is None:
                slots.pop(key, None)
            else:
                slots[key] = str(value)
        return replace(self, slots=tuple(slots.items()))

    def switch(self, topic: str, operation: str | None = None) -> "Frame":
        if self.topic != topic:
            return Frame(topic, operation or "")
        return replace(self, operation=operation or self.operation)


EMPTY = Frame()
UNRESOLVED = Frame("unresolved")


def after_miss(req: "Request", refs: tuple[str, ...]) -> Frame:
    """Keep a known target on a failed attribute, never on a failed replacement.

    No failed identifier, item name, predicate or answer is saved. A single
    marker prevents a dependent turn being mistaken for a fresh global query.
    """
    old = req.prior
    if old.topic == "record" and (ref := old.get("ref")):
        if any(k != ref for k in (*refs, *req.codes)):
            return UNRESOLVED
        if (
            ref in req.codes
            or (old.get("returned") and req.has("why"))
            or req.has(
                "method|mode of payment|payment mode|paid|pay|credited|credit|invoice|deal|complete|cancelled|delivered|on the way|arrive|shipped|approval|booking|that order|us order"
            )
            or req.has(
                "it|its|same|isme|usme|usmein|ismein|uske|iske|iska|uska|uski|iski|us|woh|wo|that one|this one|that purchase|status"
            )
            or (ref in refs and req.has("kitna|when|date|what did i|did i|was it|agar|if|kab"))
            or req.has("wala kab|wali kab|wale kab")
        ):
            return old
    if (
        not req.codes
        and old.topic
        and re.fullmatch(
            r"(?:(?:kuch|कुछ|anything|koi) (?:aur |else )?(?:cheaper|less expensive|sasta|cheapest)(?: hai)?(?: kya)?|"
            r"(?:isse|us se|is se|isse bhi) kam (?:price|cost|rate) wala koi hai|"
            r"what (?:fabric|material) is it made (?:of|from)|"
            r"how many (?:seats?|places?|slots?) (?:are )?(?:left|available) (?:in|for) (?:that one|it|this one)(?: right now)?|"
            r"what(?: is| s) its (?:colour|color|size|weight|brand|price|duration|name|capacity)|"
            r"(?:what )?(?:is it|does it have|can it be) (?:still )?(?:available|open|closed|booked|reserved|delivered|in stock))",
            req.q,
        )
    ):
        return old
    return UNRESOLVED


def unbound_follow_up(req: "Request") -> bool:
    """Do not turn an unresolved subset into every item in a business."""
    if req.prior.topic and req.prior != UNRESOLVED:
        return False
    if (
        req.has(
            r"out of (?:these|those|them)|of (?:those|them|these)|among (?:those|these|them)|from that list|"
            r"of the two|across (?:both|the two)|which of (?:these|those)|the (?:second|first|other) one|"
            r"(?:inme|isme|unme|usme|inmein|unmein) se|dono me se"
        )
        and not req.codes
        and not req.has("and|aur|versus|vs|ya|or")
    ):
        return True
    if req.prior != UNRESOLVED or req.codes:
        return False
    if re.search(r"\b(?:and|aur) .+\b(?:of them|of those|of these|unme se|inme se)\b", req.q) or req.has(
        r"both .+ and .+"
    ):
        return False
    if req.has(
        r"uska|iska|uski|iski|uske|iske|usmein|ismein|usme|isme|uspe|inme|inmein|unme|unmein|"
        r"unke|unki|unka|wahan|woh|wo|other wala|other bhi|doosra|dusra|doosre|dusre|isi|usi|dono|"
        r"us (?:order|subscription|branch|job|batch|item|point)|is (?:item|order|branch) ka|"
        r"same|both|those|them|these|its|their|they|the other|that (?:one|total|figure|order|branch|amount|rate|item)|"
        r"this (?:one|total|order|booking|price|item|amount|branch|service)|from which (?:outlet|store|branch)|"
        r"it (?:costs?|ends?|starts?|finishes|finish|closes?|available|delivered|deliver|arrive|weighs?|lasts?|ordered|booked|placed|paid|shipped)|for it|to it|about it|on it|it$"
    ):
        return True
    return bool(
        re.fullmatch(
            r"(?:(?:and|then|now|aur|toh|also|what about|how about|what is|the|please) )*"
            r"(?:how many (?:items|units|pieces)|(?:total )?(?:cost|price|amount|stock|status|date|weight|duration)|"
            r"(?:where|when) (?:can i get|did|is|was) it|(?:from )?which (?:store|branch|outlet|one)|"
            r"(?:sabse )?(?:sasta|mehnga|cheapest|costliest)(?: which)?(?: hai)?|"
            r"(?:aur )?[\w]+ wala|other one(?: also active)?)(?: please| now)?",
            req.q,
        )
    )
