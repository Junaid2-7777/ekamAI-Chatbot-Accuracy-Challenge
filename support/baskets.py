"""Read-only quotes. Rebind every customer-specified line, including on tax follow-ups."""

import json
import re
from dataclasses import replace

from support import terms
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require
from support.language import as_number

_TAX = r"tax|gst|vat"
_COST = "total|subtotal|price|amount|cost|how much|kitna|combined|together|pay|bill|milake|mila ke"
_SAVED = {"size", "dimension", "quantity", "limited", "rank", "budget"}


def prior_lines(frame):
    return [Frame().edit(**item) for item in json.loads(frame.get("choices", "[]"))]


def _write(previous, lines):
    """Store only normalized user constraints. No product IDs inferred from the catalog."""
    saved = []
    require(1 <= len(lines) <= 8)
    for line in lines:
        saved.append({k: v for k, v in line.slots if k.startswith("match_") or k in _SAVED})
    payload = json.dumps(saved, ensure_ascii=False, separators=(",", ":"))
    require(len(payload) <= 4096)
    return previous.edit(choices=payload)


def current(shelf, req, line):
    empty = replace(req, q="", parts=())
    items, _, _ = shelf.resolve(empty, line)
    return one(shelf.choose(items, req, line))


def _part(req, q):
    q = q.strip()
    return replace(req, q=q, parts=tuple(q.split()), prior=Frame())


def _operand(shelf, req):
    items, line, hits = shelf.resolve(req, Frame())
    require("place" not in hits and "city" not in hits)
    require(hits.keys() & {"code", "subject", "category"})
    require(len(items) == 1 or line.get("rank"))
    one(shelf.choose(items, req, line))
    return line


def _change(shelf, req, lines):
    """A partial name is safe only when it singles out one already requested line."""
    lead, trail = re.split(r"\binstead of\b", req.q, maxsplit=1)
    options, change, hits = shelf.resolve(_part(req, lead), Frame())
    require(hits.keys() & {"category", "code", "subject"} and change.get("quantity"))
    index = one(i for i, line in enumerate(lines) if current(shelf, req, line) in options)
    before = one([as_number(w) for w in trail.split() if as_number(w) is not None])
    require(
        all(
            as_number(w) is not None
            or w
            in {
                "total",
                "price",
                "cost",
                "kitna",
                "hoga",
                "final",
                "what",
                "amount",
                "is",
                "the",
                "now",
                "then",
                "how",
                "much",
            }
            for w in trail.split()
        )
    )
    require(before == number(lines[index].get("quantity", "1")))
    lines[index] = lines[index].edit(quantity=change.get("quantity"))


def tax_quote(data, req, frame, subtotal, unit):
    if req.has("before tax|before gst|before vat|pre tax|without tax|excluding tax"):
        return "", frame.edit(tax=None)
    if not req.has(_TAX) and not frame.get("tax"):
        return "", frame
    value = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:%|percent\b)", req.raw, re.I)
    if value:
        require(req.has(_TAX))
        frame = frame.edit(tax=number(one(value)))
    elif not frame.get("tax"):
        frame = frame.edit(tax="listed")
    explicit = frame.get("tax") != "listed"
    rate = number(frame.get("tax")) if explicit else terms.tax_rate(data)
    require(0 <= rate <= 100)
    tax = subtotal * rate / 100
    require(tax == round(tax, 2))
    total = money(subtotal + tax, unit)
    return f" Adding {qty(rate)}% tax ({money(tax, unit)}) gives a total of {total}.", frame


def quote(shelf, req, bindings, describe):
    prior = req.prior if req.prior.topic == "basket" else Frame("basket", "subtotal")
    lines = prior_lines(prior)
    new = bool(bindings.keys() & {"subject", "category", "code"})
    if req.has(
        "or|ya|buy now|place order|to my order|to the cart|to my cart|please add|instead of buying|shipping|delivery|refund|returned"
    ):
        if req.has("and|cost|price|total|add|buy"):
            require(False)
        return None
    if lines and req.has("instead of"):
        require(req.has(_COST))
        _change(shelf, req, lines)
    elif (
        lines
        and new
        and re.match(
            r"^(?:aur|and|plus|also) (?:\d+|two|three|four|five|six|do|teen|char) (?:pieces?|packs?|units?|packets?|bags?)\b",
            req.q,
        )
        and not req.has("instead|including|except|rather|only|replace|instead of")
    ):
        extra = _operand(shelf, req)
        lines.append(extra)
        if not req.has(_COST + "|" + _TAX):
            frame = _write(prior, lines)
            row = current(shelf, req, extra)
            n = number(extra.get("quantity", "1"))
            require(n > 0)
            unit = shelf.db.currency(row)
            return reply(
                f"{qty(n)} × {describe(row)} at {money(row.amount(), unit)} = {money(row.amount() * n, unit)}"
            ), frame
    elif (
        lines
        and new
        and req.has("add|also buy|another|plus")
        and (
            req.has("that|total|to it|also|final|pay")
            or re.match(r"^plus (?:one|two|three|four|five|\d+) ", req.q)
        )
    ):
        require(not req.has("add tax|add gst|add vat"))
        lines.append(_operand(shelf, req))
    elif lines and not new and req.has(_COST + "|" + _TAX) and not req.has("stock|list|budget|under"):
        require(
            all(
                re.fullmatch(
                    r"and|aur|dono|both|ke|mila|milake|together|combined|subtotal|what|about|how|much|the|it|that|final|total|on|now|current|including|is|s|add|at|plus|before|after|pre|excluding|without|with|price|cost|amount|would|i|pay|will|be|please|then|kitna|hoga|lagega|tax|gst|vat|percent|\d+(?:\.\d+)?",
                    w,
                )
                for w in req.parts
            )
        )
        require(not re.search(r"\d", req.q) or re.search(r"\d\s*(%|percent\b)", req.raw))
    elif (
        new
        and req.has(_COST)
        and not req.has(
            "under|below|above|less than|more than|greater than|at least|cheapest|difference|compare|versus|vs|price range|warranty|budget|which|lowest|cheaper|stock|available|rating|each"
        )
    ):
        pieces = re.split(r"\b(?:and|aur|plus|along with)\b(?! (?:tax|gst|vat|a half))", req.q)
        if len(pieces) == 1 and not req.has(
            r"total|subtotal|together|tax|gst|vat|units?|pieces?|for (?:two|three|four|five|\d+)|buy|packs? of"
        ):
            return None
        if len(pieces) == 1 and req.has("in|at") and ("place" in bindings or "city" in bindings):
            return None
        require(len(pieces) <= 8)
        lines = [_operand(shelf, _part(req, piece)) for piece in pieces]
        prior = Frame("basket", "subtotal")
    else:
        return None
    frame = _write(prior, lines)
    rows = [current(shelf, req, line) for line in lines]
    require(len(set(rows)) == len(rows))
    unit = one({shelf.db.currency(row) for row in rows})
    rendered = []
    total = number(0)
    for line, row in zip(lines, rows, strict=True):
        n = number(line.get("quantity", "1"))
        require(n >= 1 and n == int(n))
        extended = n * row.amount()
        total += extended
        suffix = f" = {money(extended, unit)}" if n > 1 else ""
        rendered.append(f"{qty(n)} × {describe(row)} at {money(row.amount(), unit)}{suffix}")
    tail, frame = tax_quote(shelf.db, req, frame, total, unit)
    return reply(". ".join(rendered) + f". Subtotal {money(total, unit)}." + tail), frame
