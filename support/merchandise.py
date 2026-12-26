"""Match a public product before pricing a specific store or ranking its inventory."""

import re
from dataclasses import replace

from support import dated_slots, faq, packs, policy, pricebook, relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import Search, add_offers, add_sites, offerings, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within
from support.structure import label
from support.thresholds import currency_check

_NAMES = (
    "display_name",
    "public_name",
    "product_title",
    "product_name",
    "item_title",
    "full_title",
    "title",
    "short_title",
    "edition_title",
    "short_name",
    "short_label",
    "product_label",
    "item_label",
    "short_description_name",
    "common_name",
    "alternate_name",
    "alias",
    "friendly_name",
)
_FORMAT = ("format", "book_format", "edition_format", "binding", "binding_type")
_SITES = {"place", "city", "feature"}
_EXTRA = {
    noun(w)
    for w in """
 book copy edition branch store sale selling sold anywhere workshop class seat stock
 price total check buy buying pack piece packet unit quantity take pick calculate amount discounted current
 difference discount each sheet box jar bottle tub pencil title show list cheap how many selection please
 pay s m same there ones another cheaper where left among them remain given there other alternative
 aisle shelf locate actual retail base active available cost have still does it carry stocked outfit
 if add one more extra will be more both milake kitna hua koi wala leta hoon kitne milenge pe
 available delivery shipping free cross does that these their price alone much does fit total under currently
 """.split()
}


def _register(data, offers, sites, measured):
    ix = Index()
    add_offers(ix, offers, skip_label=packs.variant_field if measured else None)
    add_sites(ix, sites)
    fields = {
        word
        for shape in data.shapes.values()
        if shape.kind == "offer"
        for word in tokens(label(shape.relation.name))
    }
    fields.update(t for o in offers for t in tokens(o.get("category") or ""))
    ix.exclude_place_fragments(fields)
    for i, o in enumerate(offers):
        for r in o.rows:
            name = str(r.get("name") or "")
            if m := re.fullmatch(r"(case|cover|charger|adapter|stand|cable|strap) for (.+)", name, re.I):
                for suffix in ("ka", "ki", "ke"):
                    ix.add(i, "subject", f"{m[2]} {suffix} {m[1]}", exact=True)
            for k in _NAMES:
                if isinstance(v := r.pick(k), str):
                    ix.add(i, "subject", v)
            for k in _FORMAT:
                ix.add(i, "format", r.pick(k), exact=True)
    return ix


def _identity(hits):
    return hits.keys() - _SITES


def _visible(search):
    return [
        o
        for i, o in enumerate(search.offers)
        if all(i in search.hits[r].values for r in _identity(search.hits))
    ]


def _bare_count(req, positions, limits):
    """Keep a number inside 'Set of 12' out of 'three packs'."""
    count = []
    claimed = set()
    for i, m in enumerate(re.finditer(r"\S+", req.q)):
        if i in positions or any(s.start <= m.start() < s.end for s in limits):
            continue
        word = m[0]
        val = as_number(word)
        # "Do you have ...?" and "bata do" have no multiplier. Only
        # treat do as two in a Hindi quantity phrase, not an identifier.
        if (
            word == "do"
            and i + 1 < len(req.parts)
            and req.has("kitna|hoga|hogi|ke|ka|ki|loon|kya|agar")
            and req.has("total|kitna|cost|pay|price")
            and not req.has(
                "how much do|how many do|what do|why do|do i|do you|do they|do we|do u|bata do|dikha do|kar do"
            )
            and (
                noun(req.parts[i + 1])
                in packs.UNIT_WORDS
                | {"pack", "unit", "piece", "bottle", "jar", "box", "copy", "packet", "sheet", "tub"}
                or (i + 1 in positions and req.has("agar|kitna|kya|hoga|hogi"))
            )
        ):
            val = number(2)
        if val is None:
            continue
        if word in {"one", "ek"} and (
            not req.parts[i + 1 :]
            or (i and req.parts[i - 1] in {"that", "which", "this", "the", "each", "cheapest"})
        ):
            continue
        if i and req.parts[i - 1] in {"add", "plus"} and word == "one":
            continue
        if re.match(r"^(?:\d+)(?:[,.]\d+)*$", word) or word in {
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "twelve",
            "do",
            "teen",
            "ek",
        }:
            if word == "do" and req.parts[i + 1 : i + 2] in {("you",), ("we",), ("i",), ("they",)}:
                continue
            after = noun(req.parts[i + 1]) if i + 1 < len(req.parts) else ""
            if after in {
                "ml",
                "g",
                "kg",
                "cm",
                "inch",
                "litre",
                "hour",
                "day",
                "month",
                "year",
                "minute",
                "km",
                "rupee",
                "inr",
                "rs",
            }:
                require(False)
            require(
                after
                in {
                    "pack",
                    "unit",
                    "copy",
                    "piece",
                    "seat",
                    "of",
                    "bottle",
                    "jar",
                    "tub",
                    "sheet",
                    "box",
                    "item",
                    "packet",
                    *packs.UNIT_WORDS,
                    "x",
                }
                or (i + 1 in positions and req.has("total|cost|price|want|buy|how much"))
                or (
                    i
                    and req.parts[i - 1]
                    in {"pick", "take", "buy", "buying", "order", "for", "need", "want", "get", "add"}
                )
            )
            require(0 < val <= 100000 and int(val) == val)
            count.append(int(val))
            if after in {"copy", "seat", "sheet", "jar", "tub", "bottle", "box", "pack"}:
                claimed.add(after)
    return (one(count) if count else None), claimed


def _compare_shipping(data, c, n):
    clauses = [
        r
        for r in data.rows("rule")
        if faq.allowed(r)
        and policy.current_rule(data, r)
        and re.fullmatch(
            r"orders? (?:(?:of )?(?:at least|above|over|more than) (?:inr |rs\.? |₹)?[\d,]+(?:\.\d+)?(?: inr| rupees?)? (?:qualify|qualifies|are eligible) for free (?:delivery|shipping)"
            r"|with a payable total of (?:inr |rs\.? |₹)?[\d,]+(?:\.\d+)? or more ship free(?:[;,] below that a flat (?:inr |rs\.? |₹)?[\d,]+(?:\.\d+)? delivery charge applies)?)\.?",
            str(r.get("body")),
            re.I,
        )
    ]
    rule = one(clauses)
    clause = text(rule.get("body"))
    require(not re.search(r"₹|inr|rupees?", clause, re.I) or c.currency == "INR")
    value = n * c.unit
    normalized = re.sub(r"([\d,]+(?:\.\d+)?) (?:inr|rupees?)", r"INR \1", clause, flags=re.I)
    ok, _, threshold = policy._guard(normalized, value)
    if rule.has("threshold_amount"):
        require(number(rule.pick("threshold_amount")) == threshold)
    label = "meets" if ok else "does not meet"
    return f"{qty(n)} × {money(c.unit, c.currency)} = {money(value, c.currency)}. This {label} the free shipping threshold. {clause}"


def _filters(req, frame, hits, offers):
    cost = bounds(req.q, bare=True)
    if cost:
        frame = frame.edit(cost=pack(cost))
    if req.has("no limit|any price|no budget"):
        frame = frame.edit(cost=None)
    positions = {i for h in hits.values() for i in h.positions}
    n, claimed = _bare_count(req, positions, cost)
    if claimed:
        u = one(claimed)
        for o in offers:
            if k := pricebook.unit_label(o):
                require(k == u)
            elif u == "copy":
                require(o.pick(*_FORMAT) or o.pick("edition_id", "isbn"))
    if n:
        frame = frame.edit(units=n)
    if req.has("(?:add|plus|buy) one more"):
        require(not n and req.prior.topic == "merchandise")
        frame = frame.edit(units=int(frame.get("units", 1)) + 1)
    if req.operation in {"minimum", "maximum"}:
        frame = frame.edit(rank=req.operation)
    if req.has(
        "available|in stock|stock|have it|has it|left|where|remain|find|aisle|shelf(?! price)|inventory|copies remaining|anywhere|ready"
    ) or (hits.keys() & _SITES and req.has("do (?:you|u) have|have you got")):
        frame = frame.edit(stock=1)
    if req.has("free delivery|free shipping"):
        frame = frame.edit(shipping=1)
    return frame


def quote(data, req):
    calendar = dated_slots.applies(data, req)
    measured = packs.supports(data)
    local = pricebook.has_local_rates(data)
    if not (calendar or measured or local):
        return None
    if req.has("before (?:any )?(?:other |extra )?(?:charges|fees)") and req.has("pay|price|cost|total"):
        q = re.sub(r"\bbefore (?:any )?(?:other |extra )?(?:charges|fees)\b", "", req.q)
        q = " ".join(q.split())
        req = replace(req, q=q, parts=tuple(q.split()))
    offers = offerings(data)
    sites = data.rows("site")
    ix = _register(data, offers, sites, measured)
    req, spec = packs.split(req) if measured else (req, {})
    new, _ = ix.search(req, Frame())
    previous = req.prior.switch("merchandise")
    if not _identity(new) and not previous.get("priced"):
        if spec.get("pack_size") or spec.get("container"):
            require(False)
        return None
    if req.operation == "warranty" and previous.get("priced"):
        hits, frame = ix.search(req, previous)
        search = Search(data, req, offers, sites, hits, frame, None, 1)
        return policy.warranty_list(search), frame
    if not calendar and req.operation not in {
        "",
        "list",
        "price",
        "total",
        "stock",
        "minimum",
        "maximum",
        "discount",
        "delivery_fee",
        "shelf",
        "return",
    }:
        return None
    if calendar:
        hits, frame = ix.search(req, previous)
        search = Search(data, req, offers, sites, hits, frame, None, 1)
        return dated_slots.answer(search, _visible(search))
    if not previous.get("priced") and req.has(
        "delivery|shipping|refund|cancel|exchange|returns?|warranty|payment|process|condition|permitted|normally"
    ):
        return None
    require(
        not req.has("date|when|tomorrow|minimum age|age limit|time|duration|how long|schedule|what day")
    )
    require(
        not req.has(
            r"members?|staff|code for discount|coupons?|custom|employee|except|including|tax|gst|without|yesterday|past|last|before|after|reserve|book it|order it|order now|this year|would you|promise|per month|guaranteed|change|cancel|pickup|address|by tomorrow"
        )
    )
    if _identity(new) and not req.has("also|same|instead|what about|how about|and|aur|that|those|these"):
        previous = Frame("merchandise")
    location_test = bool(
        previous.get("rank")
        and new.keys() & _SITES
        and not _identity(new)
        and req.has("is it|wala|is the|is that|is this|is the cheapest")
        and not req.has("how much|what about|how about|instead")
    )
    hits, frame = ix.search(req, previous)
    require(_identity(hits))
    if req.has("anywhere|all stores|which stores|other locations|where else"):
        for k in ("place", "city"):
            if k in hits and not hits[k].positions:
                del hits[k]
                frame = frame.edit(**{"match_" + k: None})
    search = Search(data, req, offers, sites, hits, frame, None, 1)
    extra = (_EXTRA | packs.UNIT_WORDS | {"returnable", "care"}) if measured else set(_EXTRA)
    if req.has("some stock|stock available|with stock|in stock") and (
        req.has("color|colour") or req.has("some stock")
    ):
        extra.update({"some", "color", "colour"})
    if req.has("sab|sare") and req.has("list|show|which|dikhao|batao"):
        extra.add("sab")
    if req.has("ready") and req.has("how many|kitna"):
        extra.add("ready")
    relevance.check(search, extra)
    require(not list(relevance.leftover(search, extra)))
    # Every identifier, including an unrecognized model suffix, must have evidence.
    bound = {i for h in hits.values() for i in h.positions}
    require(
        all(
            i in bound or not any(c.isdigit() for c in v) or as_number(v) is not None
            for i, v in enumerate(req.parts)
        )
    )
    found = _visible(search)
    if measured:
        frame = frame.edit(**spec)
        found, alternative = packs.select(search, ix, found, frame)
        if alternative:
            return alternative, Frame()
    require(found)
    frame = _filters(req, frame, hits, found)
    old_n = int(previous.get("units", 1))
    n = int(frame.get("units", 1))
    require(0 < n <= 100000)
    where = req.has(
        "where|find|locate|aisle|shelf(?! price)|which (?:stores?|shops?|locations?|branches)|kis (?:dukan|store|shop)"
    ) or (previous.operation == "where" and not req.operation)
    active = req.has("is (?:it|this|that) active|is it still active")
    if where:
        frame = frame.switch("merchandise", "where")
    elif req.operation:
        frame = frame.switch("merchandise", req.operation)
    frame = frame.edit(priced=1)
    eligible = [o for o in found if (packs.current(data, o) if measured else o.active())]
    if not eligible:
        return packs.unavailable(data, found), frame
    if req.has("returnable") or (
        previous.operation == "returnable" and not req.operation and not req.has("stock|available|where")
    ):
        require(not req.has("if|once|within|once|when|price|cost|stock"))
        return packs.returnable(eligible), frame.switch("merchandise", "returnable")
    if active:
        return reply(", ".join(sorted({pricebook.caption(o) for o in eligible})) + " is active"), frame
    selected = search.places() if hits.keys() & _SITES else []
    if hits.keys() & _SITES:
        require(selected and all(r.active() for r in selected))
    target = selected
    if location_test:
        selected = []
        frame = previous
    book = pricebook.PriceBook(data)
    inventory = bool(frame.get("stock"))
    listing = bool(
        req.has("list|show|which|anywhere|where|all|options|available|in stock")
        or frame.get("rank")
        or len(eligible) > 1
    )
    cells = []
    for o in eligible:
        if inventory or selected:
            block = book.cells(
                o,
                selected,
                price=not (where and not frame.get("cost") and not frame.get("rank")),
                complete=len(eligible) == 1 and (not where or len(selected) == 1),
            )
            if not block and not listing:
                require(False)
            cells.extend(block)
        else:
            cells.append(
                book.base(o, listed=req.has("list price|listed price|before discount|mrp|base price"))
            )
    require(cells)
    unit = one({c.currency for c in cells})
    currency_check(req, unit)
    if frame.get("cost"):
        cells = [c for c in cells if within(c.unit, unpack(frame.get("cost")))]
        if not cells:
            return reply("No listed option meets that price limit"), frame
    if inventory:
        if listing and (len(cells) > 1 or where):
            stocked = [c for c in cells if c.count() > 0]
            if not stocked:
                require(all(c.count() == 0 for c in cells))
                return reply(
                    "No stock is recorded for " + ", ".join(sorted(c.title() for c in cells))
                ), frame
            cells = stocked
        else:
            require(all(c.count() >= 0 for c in cells))
    if rank := frame.get("rank"):
        extreme = min if rank == "minimum" else max
        rate = extreme(c.unit for c in cells)
        others = req.has(
            "koi aur|other options?|any other|any others|what else|alternatives?|next cheapest"
        )
        cells = [c for c in cells if (c.unit != rate) == others]
        if not cells and others:
            return reply("No other matching options are listed"), frame
        if location_test:
            require(len({c.product for c in cells}) == 1)
            winner = one({c.product for c in cells})
            here = [c for c in book.cells(winner) if c.place in target and c.count() > 0]
            if here:
                return reply("Yes. " + ". ".join(c.render(inventory=True) for c in here)), frame
            require(all(c.place for c in cells))
            return reply(
                f"No matching stock listed there for the {'lowest' if rank == 'minimum' else 'highest'} priced option. "
                + ". ".join(c.render(inventory=True) for c in cells)
            ), frame
        if where and previous.get("rank") and not _identity(new):
            winner = one({c.product for c in cells})
            cells = [c for c in book.cells(winner, price=False) if c.count() > 0]
    require(cells and (n == 1 or len(cells) == 1))
    if frame.get("shipping"):
        return reply(_compare_shipping(data, one(cells), n)), frame
    lines = []
    for c in sorted(cells, key=lambda x: (x.unit, x.title())):
        line = c.render(
            count=n,
            inventory=inventory,
            where=where and not req.has("price|cost"),
            show_base=not frame.get("cost"),
        )
        if (
            local
            and sites
            and not c.place
            and n == 1
            and not frame.get("cost")
            and len(cells) <= 4
            and not req.has("base|list price|regular")
        ):
            branches = [
                f"{site_label(other.place)} {money(other.unit, other.currency)}"
                for other in book.cells(c.product)
                if other.unit != c.unit
            ]
            if branches:
                line += (
                    ". Local prices include "
                    if pricebook.catalog_discount(c.product) is not None
                    else " at the base price. Local prices include "
                ) + ", ".join(sorted(branches))
        if n != old_n and req.has("be more|how much more|extra|less") and previous.get("priced"):
            delta = (n - old_n) * c.unit
            if delta:
                line += f". That is {money(abs(delta), unit)} {'more' if delta > 0 else 'less'} than for {qty(old_n)}"
        lines.append(line)
    require(len(lines) == len(set(lines)))
    return reply(". ".join(lines)), frame
