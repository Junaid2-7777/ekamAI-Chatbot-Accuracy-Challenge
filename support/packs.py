"""Match the measurement on a retail label before selecting a variant or store.

A separate count buys multiple packs. Never use the count as the label, or
treat a partial match on "bottle" as evidence for an unavailable size.
"""

import re
from dataclasses import replace

from support import retail, terms
from support.dialogue import Frame
from support.evidence import date_label, day, number, one, reply, require, text
from support.language import noun, tokens
from support.pricebook import caption
from support.ranges import bounds, unpack, within

_SIZE_FIELDS = {
    "pack_size_ml": "ml",
    "pack_volume_ml": "ml",
    "volume_ml": "ml",
    "net_volume_ml": "ml",
    "net_content_ml": "ml",
    "size_ml": "ml",
    "variant_size_ml": "ml",
    "volume_litres": "l",
    "pack_size_l": "l",
    "pack_size_g": "g",
    "pack_size_grams": "g",
    "pack_weight_g": "g",
    "pack_grams": "g",
    "net_weight_grams": "g",
    "pack_weight_grams": "g",
    "net_weight_g": "g",
}
_LABELS = ("variant_label", "pack_label", "variant_name", "size_label", "option_label", "size_name")
UNIT_WORDS = frozenset(
    "bottle tin tube pump refill spray sachet jar tub canister pouch vial carton bar tablet capsule".split()
)
MEASURES = rf"(?<!\w)(\d+(?:\.\d+)?)\s*({retail._DIM})\b"
_EXCEPT = re.compile(
    r"\b(?:(?:that (?:is|are) |but )?not|excluding|except(?: for)?|other than) (?:a |an |the )?(.+?)(?= (?:what|which|do you|please|show me|under|above|up to|below|at|within|in|kya hai|batao|dikhao)(?: |$)|$)"
)


def supports(data):
    return any(
        s.kind == "offer"
        and s.candidates("price")
        and retail.standalone(data, s)
        and (
            s.fields.keys() & (_SIZE_FIELDS.keys() - set(retail._PACK))
            or (s.fields.keys() & _SIZE_FIELDS.keys() and s.fields.keys() & set(_LABELS))
        )
        for s in data.shapes.values()
    )


def variant_field(row, k):
    return k in _LABELS and bool(re.search(MEASURES, str(row.pick(k)), re.I))


def _label(o):
    return " ".join(
        str(o.pick(k) or "")
        for k in (*_LABELS, "pack_type", "packaging", "container_type", "package_type")
    ).lower()


def measure(o):
    stated = {retail._measure(number(m[1]), m[2]) for m in re.finditer(MEASURES, _label(o))}
    measured = {
        retail._measure(number(v), _SIZE_FIELDS[k])
        for r in o.rows
        for k in r.fields.keys() & _SIZE_FIELDS.keys()
        if (v := r.fields[k]) is not None
    }
    if stated:
        dim, amount = one(stated)
        # Some sources put grams and millilitres in the same numeric column.
        # Keep the label's actual unit. Do not convert mass into volume.
        require(all(n == amount for _, n in measured) and amount > 0)
        return dim, amount
    if measured:
        dim, value = one(measured)
        require(value > 0)
        return dim, value
    return None


def split(req):
    req = retail.normalize(req)
    q = req.q
    # Keep the excluded phrase for re-binding on follow-up. Do not
    # convert a negative feature, amount or quantity to a product.
    q = re.sub(r"\b(?:but )?it shouldn t be (?:a |an )?", "excluding ", q)
    q = re.sub(
        r"\bjo ([^\d]{2,70}?) (?:na|nahi) ho(?:$| (?=kya hai|batao|dikhao))",
        r"excluding \1 ",
        q,
    )
    q = re.sub(r"\b(?:looking for|show me) some\b", "show me", q)
    q = " ".join(q.split())
    spec = {}
    quantities = bounds(q, retail._DIM, equal=True)
    if quantities:
        unit = one({retail._measure(1, s.unit)[0] for s in quantities})
        spec["pack_dim"] = unit
        spec["pack_size"] = " ".join(
            s.limit.op + str(retail._measure(s.limit.amount, s.unit)[1]) for s in quantities
        )
        for s in reversed(quantities):
            q = q[: s.start] + " " + q[s.end :]
        # A size change does not silently retain a previous type of container.
        spec["container"] = None
    containers = {noun(w) for w in q.split()} & UNIT_WORDS
    if containers:
        spec["container"] = one(containers)
    if m := _EXCEPT.search(q):
        spec["exclude"] = m[1]
        q = q[: m.start()] + " " + q[m.end() :]
    q = " ".join(q.split())
    return replace(req, q=q, parts=tuple(q.split())), spec


def select(search, ix, found, frame):
    if phrase := frame.get("exclude"):
        parts = tuple(phrase.split())
        hits, _ = ix.search(replace(search.req, q=phrase, parts=parts), Frame())
        require(
            hits
            and hits.keys() <= {"category", "subject", "brand", "size", "colour", "material", "code"}
        )
        require({i for h in hits.values() for i in h.positions} == set(range(len(parts))))
        excluded = {o for i, o in enumerate(search.offers) if all(i in h.values for h in hits.values())}
        require(excluded)
        found = [o for o in found if o not in excluded]
    if size := frame.get("pack_size"):
        limits = unpack(size)
        found = [
            o
            for o in found
            if (m := measure(o)) and m[0] == frame.get("pack_dim") and within(m[1], limits)
        ]
        require(found)
    if kind := frame.get("container"):
        candidates = [o for o in found if kind in {noun(t) for t in tokens(_label(o))}]
        if (
            not candidates
            and frame.get("pack_size")
            and search.req.has("in stock|available|do you have")
        ):
            choices = sorted({caption(o) for o in found if o.active()})
            require(choices and all(set(map(noun, tokens(_label(o)))) & UNIT_WORDS for o in found))
            return [], reply(
                f"No matching {kind} is listed at that size. The catalog lists " + ", ".join(choices)
            )
        found = candidates
    return found, None


def current(data, offer):
    if not offer.active():
        return False
    for r in offer.rows:
        start, end = (
            r.pick("launched_on", "launch_date", "introduced_on"),
            r.pick("retired_on", "retirement_date", "withdrawn_on"),
        )
        if start or end:
            at = terms.reference(data)
            require(at)
            if (start and day(start) > day(at)) or (end and day(end) <= day(at)):
                return False
    return True


def unavailable(data, offers):
    line = ", ".join(sorted({caption(o) for o in offers})) + " is currently unavailable"
    if len(offers) == 1 and (end := one(offers).pick("retired_on", "retirement_date", "withdrawn_on")):
        at = terms.reference(data)
        if at and day(end) <= day(at):
            line += ". The recorded retirement date is " + date_label(day(end))
    return reply(line)


def returnable(offers):
    o = one(offers)
    flag = o.pick("is_returnable", "returnable", "allows_returns", "can_return")
    require(type(flag) is bool)
    return reply(
        ("Yes. " if flag else "No. ")
        + text(caption(o))
        + " is marked "
        + ("returnable" if flag else "non-returnable")
    )
