"""Compare a public volume schedule to actual charges, keeping the two bases separate."""

import re
from dataclasses import dataclass

from support import ledger, relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import Search, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within
from support.thresholds import currency_check

_PRICE = ("base_rate", "base_price", "standard_rate", "regular_rate", "unit_price", "regular_price")
_CUTOFF = (
    "bulk_threshold",
    "bulk_min_quantity",
    "min_bulk_quantity",
    "bulk_minimum",
    "volume_threshold",
    "bulk_threshold_qty",
    "bulk_min_qty",
    "min_bulk_qty",
)
_BULK = ("bulk_rate", "bulk_price", "bulk_unit_price", "volume_rate", "volume_price")
_MATERIAL = (
    "paper_stock",
    "paper_type",
    "paper_name",
    "stock_name",
    "material_type",
    "material_name",
    "finish_name",
    "material",
)
_COLOUR = (
    "print_color",
    "print_colour",
    "print_mode",
    "color_mode",
    "colour_mode",
    "color_type",
    "ink_type",
)
_SIZE = ("sheet_size", "paper_size", "format_size", "print_size", "size_label", "size")
_UNIT = r"sheets?|units?|pieces?|copies|prints?|pages?"
_EXTRA = set(
    map(
        noun,
        """
per rate base standard normal printing print printed paper stock colour color format size sheet page copy bulk
unit threshold discount qty piece total combined below above least more less minimum price charge saving
s you pay costing starts paying usage bulk buying applies apply kaunsi kaun at sabse uska iska inme aur kitna
""".split(),
    )
)


def supported(data):
    return any(
        s.kind == "offer" and s.fields.keys() & set(_CUTOFF) and s.fields.keys() & set(_BULK)
        for s in data.shapes.values()
    )


def _parts(row):
    material = row.pick(*_MATERIAL) or row.get("name")
    require(material)
    return material, row.pick(*_COLOUR), row.pick(*_SIZE)


def _label(row):
    return " ".join(text(s) for s in _parts(row) if s)


def _unit(row):
    if row.has("sheet_size", "paper_stock", "paper_size"):
        return "sheet"
    return text(row.pick("price_unit", "billing_unit", "unit_label", "per_unit") or "unit", 24)


def _price(row, key):
    field = one(k for k in key if row.has(k))
    n = number(row.fields[field])
    require(n >= 0)
    return n


def _cut(row):
    n = number(row.pick(*_CUTOFF))
    require(n >= 1 and n == int(n))
    return n


def _rate(row, n):
    return _price(row, _BULK if n >= _cut(row) else _PRICE)


@dataclass(slots=True, frozen=True)
class Quantity:
    side: str
    n: int

    def pricing(self, row):
        if self.side == "bulk":
            return _price(row, _BULK)
        if self.side in {"base", "list"}:
            return _price(row, _PRICE)
        if self.side == "ge":
            require(self.n >= _cut(row))
        if self.side == "lt":
            require(self.n < _cut(row))
        return _rate(row, self.n)


def _quantity(req, selected):
    # A '+' following a count is an inclusive lower bound, not an addition.
    spans = bounds(req.q, _UNIT, equal=True)
    plus = re.search(
        r"(?<![\w.])(\d+)\+\s*(?:sheets?|units?|copies|pieces?|prints?|pages?|par|$)", req.raw, re.I
    )
    if plus:
        n = number(plus[1])
        require(n >= 1)
        return Quantity("ge", int(n))
    if spans:
        s = one(spans)
        n = s.limit.amount
        require(n >= 1 and int(n) == n and n <= 1000000)
        n = int(n)
        require(noun(s.unit) == _unit(selected[0]) or s.unit in {"unit", "units", "prints", "print"})
        if s.limit.op in {"gt", "ge"}:
            return Quantity("ge", n + int(s.limit.op == "gt"))
        if s.limit.op in {"le", "lt"}:
            n -= int(s.limit.op == "lt")
            require(n >= 1)
            return Quantity("lt", n)
        return Quantity("eq", n)
    if req.has("bulk|volume rate"):
        return Quantity("bulk", 0)
    if req.has("base|standard|normal"):
        return Quantity("base", 0)
    return Quantity("list", 0)


def _public_line(row, unit, amount):
    name = _label(row)
    u = _unit(row)
    n = _cut(row)
    price = money(amount.pricing(row), unit)
    if amount.side == "list":
        bulk = money(_price(row, _BULK), unit)
        return f"{name} costs {price} per {u} below {qty(n)} {u}s. The bulk rate for {qty(n)} or more is {bulk} per {u}"
    bulk = amount.side == "bulk" or amount.n >= n
    label = "bulk" if bulk else "base"
    bound = f"from {qty(n)} {u}s" if bulk else f"below {qty(n)} {u}s"
    s = f"{name} has a {label} rate of {price} per {u} {bound}"
    if amount.side == "eq":
        s += f". {qty(amount.n)} {u}s cost {money(amount.n * amount.pricing(row), unit)}"
    return s


def public(data, req):
    if not supported(data):
        return None
    rows = [r for r in data.rows("offer") if r.has(*_CUTOFF) and r.has(*_BULK)]
    ix = Index()
    for i, r in enumerate(rows):
        stock, color, size = _parts(r)
        ix.add(i, "subject", stock)
        ix.add(i, "colour", color, exact=True)
        ix.add(i, "size", size, exact=True)
        ix.add(i, "code", r.get("code"))
        if str(color).casefold() in {"b&w", "black and white", "bw", "black & white"}:
            for term in ["bw", "b w", "black white", "black and white"]:
                ix.add(i, "colour", term, exact=True)
    new, _ = ix.search(req, Frame())
    if not new and req.prior.topic != "bulk" and not req.has("bulk rate|print options?|printing rate"):
        return None
    require(
        not req.has(
            "not|without|except|excluding|with tax|including|urgent|approval|job|history|printed|before|yesterday|tomorrow|previous|last"
        )
    )
    frame = req.frame("bulk", "price")
    if new and not req.has("same|instead|what about|how about|uska|its|also"):
        frame = Frame("bulk", "price")
    hits, frame = ix.search(req, frame)
    require(
        hits and not list(relevance.leftover(Search(data, req, [], [], hits, frame, None, 1), _EXTRA))
    )
    matched = [r for i, r in enumerate(rows) if all(i in h.values for h in hits.values()) and r.active()]
    require(matched and len({_unit(r) for r in matched}) == 1)
    unit = one({data.currency(r) for r in matched})
    currency_check(req, unit)
    count = _quantity(req, matched)
    # The previous ranking and budget are a predicate over the price originally
    # requested. Resolve that choice again before answering "its bulk rate".
    body = req.q
    for span in reversed(bounds(body, _UNIT, equal=True)):
        body = body[: span.start] + " " + body[span.end :]
    money_bounds = bounds(body, bare=True)
    if money_bounds:
        frame = frame.edit(budget=pack(money_bounds))
    if (order := req.operation) in {"minimum", "maximum"}:
        frame = frame.edit(order=order)
    if not frame.get("basis") or money_bounds or (count.side == "eq" and not frame.get("order")):
        frame = frame.edit(basis=count.side, quantity=count.n)
    basis = Quantity(frame.get("basis"), int(frame.get("quantity")))
    if count.side == "list" and not new:
        count = basis
    if frame.get("budget"):
        limits = unpack(frame.get("budget"))
        matched = [r for r in matched if within(basis.pricing(r), limits)]
    require(matched)
    if frame.get("order"):
        choose = min if frame.get("order") == "minimum" else max
        extreme = choose(basis.pricing(r) for r in matched)
        matched = [r for r in matched if basis.pricing(r) == extreme]
    require(len({_label(r) for r in matched}) == len(matched))
    return reply(". ".join(sorted(_public_line(r, unit, count) for r in matched))), frame


def _work_quantity(req, ref):
    raw = re.sub(r"(?<![\w-])" + re.escape(ref) + r"(?![\w-])", " ", req.raw)
    counts = [
        as_number(m[1])
        for m in re.finditer(
            rf"\b(\d+(?:,\d{{3}})*|\w+) (?:{_UNIT})\b", " ".join(tokens(raw, language=True))
        )
    ]
    if not counts:
        return None
    amount = one(counts)
    require(amount is not None and 0 < amount <= 1000000 and amount == int(amount))
    return amount


def _proof_events(data, header):
    return [
        e
        for e in data.edges
        if e.parent == header.oid
        and data.shapes[e.child].kind == "event"
        and data.shapes[e.child].fields.keys()
        & {"proof_id", "proof_ref", "proof_code", "proof_version", "revision_no"}
    ]


async def proof(conn, purchase):
    data = purchase.data
    header = purchase.header
    edge = one(_proof_events(data, header))
    await data.children(conn, [header], "event")
    rows = [r for r in data.related(header, "event", parents=False) if r.oid == edge.child]
    if not rows:
        require(edge.declared and edge.validated)
        return reply(f"No proof entries are recorded for {purchase.title}")

    def version(r):
        v = number(r.pick("version", "proof_version", "version_no", "revision_no"))
        require(v >= 0 and int(v) == v)
        return v

    latest = max(map(version, rows))
    row = one(r for r in rows if version(r) == latest)
    approved = row.pick("is_approved", "approved")
    require(isinstance(approved, bool))
    stamp = row.pick("approved_at", "approval_time", "approval_date", "approved_on")
    require(approved or not stamp)
    s = f"{purchase.title}. The latest proof, version {qty(latest)}, is " + (
        "approved" if approved else "not approved"
    )
    if stamp:
        s += " as of " + ledger.render_date(data, stamp)
    elif purchase.req.has("when|kab|what time|date"):
        require(False)
    return reply(s)


async def report(conn, purchase):
    data, req, header = purchase.data, purchase.req, purchase.header
    if header.kind != "order" or not supported(data):
        return None
    if not any(
        e.child == header.oid
        and data.shapes[e.parent].kind == "offer"
        and data.shapes[e.parent].fields.keys() & set(_CUTOFF)
        for e in data.edges
    ):
        return None
    if not req.has(
        "job|paper|print|sheets?|proof|approv\\w*|charg\\w*|was it|hota|hoti|hote|rate|how much|finish\\w*|complet\\w*|on time|late|early|save|saving|status|total|what if"
    ):
        return None
    require(
        not req.has(
            r"refund\w*|payment|tax|invoice|exact date|kab tak|will be|will it|guarantee|ready|kab hoga|kab hogi|when will|when can|finish by|change|rush|urgent|reprint|today|almost|delivery|tomorrow|rejected|confirm|cancel|send|email|copy of|my proof file|staff|discount code|please approve|approve (?:the|this|my|it)|mark|move|place|request|charge me|make it|reason"
        )
    )
    if req.has("proof|proofs|proofing"):
        require(
            not req.has(
                "previous|first|old|v\\d+|version \\d+|price|charged|amount|print cost|who|approve it"
            )
        )
        require(req.has("approved|approval|hua|tha|status|any|which|latest|last|version|when|is it"))
        return await proof(conn, purchase)
    from support.time_math import punctuality

    if req.has("completed|completion|actual|finish\\w*|on time|earl\\w*|late|delay|planned|actually"):
        actual = header.pick("actual_completion", "actual_completion_at", "completed_at", "actual_end")
        planned = header.pick(
            "planned_completion",
            "planned_completion_at",
            "promised_completion",
            "due_at",
            "scheduled_completion",
        )
        require(actual or planned)
        require(
            actual or not req.has("actual|actually|completed on time|when did|earlier|early|late|delay")
        )
        info = [f"{purchase.title} is {text(header.get('state')).replace('_', ' ')}"]
        if planned:
            info.append("Planned completion was " + ledger.render_date(data, planned))
        if actual:
            complete = "Completed on " + ledger.render_date(data, actual)
            if planned:
                complete += ", " + punctuality(planned, actual)
            info.append(complete)
        else:
            info.append("No completion time is recorded")
        return reply(". ".join(info))
    if req.has("status") and not req.has(
        "charge|charged|rate|price|save|cost|paper|total|amount|bulk|sheets?"
    ):
        return purchase.status()
    require(
        req.has(
            r"paper|material|charg\w*|price|rate|bulk|cost|save|saving\w*|hota|hoti|hote|base|how much|what if|if i|compare|total|kitna|amount"
        )
    )
    rows = data.related(header, "offer")
    row = one(r for r in rows if r.has(*_CUTOFF) and r.has(*_BULK))
    amount = ledger.amount(data, header, "total")
    require(amount)
    unit = amount.currency
    require(unit == data.currency(row, header))
    n = number(header.get("quantity"))
    require(n >= 1 and n == int(n))
    label = _label(row)
    quote = _work_quantity(req, purchase.frame.get("ref"))
    if quote is not None and req.has("agar|what if|if i|would it|how about"):
        require(row.active())
        rate = _rate(row, quote)
        term = "bulk" if quote >= _cut(row) else "base"
        return reply(
            f"For {qty(quote)} {_unit(row)}s of {label}, the current {term} rate is {money(rate, unit)} each. The quote is {money(rate * quote, unit)}. The recorded charge for {purchase.title} remains {amount}"
        )
    require(quote is None or quote == n)
    site = data.related(header, "site")
    at = " at " + site_label(one(site)) if site else ""
    result = f"{purchase.title}{at} was charged {amount} for {qty(n)} {_unit(row)}s of {label}"
    if req.has("saving\\w*|save|base|versus|comparison|compare|how much less"):
        base = _price(row, _PRICE)
        diff = base * n - amount.value
        result += f". At the listed base rate of {money(base, unit)}, the total would be {money(base * n, unit)}"
        if diff > 0:
            result += f". That is a saving of {money(diff, unit)}"
        elif diff < 0:
            result += f". The charge is {money(-diff, unit)} above that total"
        else:
            result += f". There is no saving ({money(0, unit)})"
    return reply(result)
