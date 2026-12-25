"""Combine independently priced packages and extras without mutating a booking."""

from dataclasses import replace

from support import attributes, grain, relevance
from support.dialogue import Frame
from support.evidence import money, one, reply, require
from support.language import Request, boundary, tokens
from support.market import Offer, Search
from support.matching import Hit

_EXTRA = r"add ons?|addons?|optional extras?"
_NEEDED = ("requires_premium", "premium_required", "requires_premium_package", "premium_only")
_NAME = ("package_name", "package_title")
_LINK = r"plus|with|including|add|added|also|aur|extra|together|combined|and|both|include"


def _inventory(data):
    sections = {"addon": [], "package": []}
    for s in data.shapes.values():
        if s.kind == "offer" and (role := grain.kind(s)) in sections and s.candidates("price"):
            if role == "package" and not s.fields.keys() & set(_NAME):
                continue
            sections[role].append(s)
    if not all(len(v) == 1 for v in sections.values()):
        return None
    addon = sections["addon"][0]
    if any(e.child == addon.oid for e in data.edges) or not addon.fields.keys() & set(_NEEDED):
        return None
    return {k: [Offer((r,)) for r in data.tables[s.oid] if r.active()] for k, (s,) in sections.items()}


def _names(offers):
    index = {}
    for o in offers:
        for v in (o.get("name"), o.get("code")):
            if v is not None:
                words = tokens(str(v), language=True)
                if words and any(t.isalpha() for t in words) and len(" ".join(words)) > 2:
                    index.setdefault(words, set()).add(o)
                elif len(words) == 1 and len(words[0]) >= 3 and not words[0].isdigit():
                    index.setdefault(words, set()).add(o)
    return index


def _stated(req, catalog):
    choices = {k: _names(v) for k, v in catalog.items()}
    items = []
    for k, ix in choices.items():
        for words in ix:
            for i in range(len(req.parts) - len(words) + 1):
                if req.parts[i : i + len(words)] == words:
                    items.append((len(words), i, k))
    recognized = {"addon": [], "package": []}
    used = set()
    for size, i, k in sorted(items, key=lambda x: -x[0]):
        positions = set(range(i, i + size))
        if positions & used:
            require(positions < used)
            continue
        used.update(positions)
        recognized[k].append(" ".join(req.parts[i : i + size]))
    return choices, recognized, used


def _needed(extra):
    flag = extra.pick(*_NEEDED)
    require(isinstance(flag, bool))
    return flag


def _get(index, name):
    return one(index.get(tuple(name.split()), ()))


def _describe(extras, req, selected, positions, data):
    search = Search(
        data,
        req,
        extras,
        [],
        {"addon": Hit("addon", "", frozenset(), frozenset(positions))},
        Frame(),
        None,
        1,
    )
    grammar = {
        "add",
        "on",
        "ons",
        "addon",
        "optional",
        "extra",
        "plan",
        "need",
        "require",
        "requiring",
        "required",
        "requires",
        "premium",
        "nothing",
        "free",
        "don",
        "t",
        "not",
        "non",
        "without",
        "no",
        "zero",
    }
    require(not list(relevance.leftover(search, grammar)))
    if req.has("premium"):
        if selected and not req.has("which|list|show|under|below"):
            require(req.has("need|needs|require|requires|required"))
            extra = one(extras)
            answer = ("Yes. " if _needed(extra) else "No. ") + extra.describe()
            return reply(
                answer + (" requires" if _needed(extra) else " does not require") + " a premium package"
            )
        negative = req.has("don t|doesn t|not|without|non|no")
        require(req.has("need|needs|require|requires|required|requiring|without|non"))
        extras = [o for o in extras if _needed(o) != negative]
    require(extras and len({o.currency(data) for o in extras}) == 1)
    if req.has("nothing|free|zero"):
        require(not req.has("under|below|over|more than|except"))
        lowest = min(o.price() for o in extras)
        if lowest:
            best = one(o for o in extras if o.price() == lowest)
            return reply(
                f"No. The lowest listed add-on price is {money(lowest, best.currency(data))} for {best.describe()}"
            )
        extras = [o for o in extras if not o.price()]
    elif limit := boundary(req.q):
        extras = [o for o in extras if limit.accepts(o.price())]
    if not extras:
        return reply("No listed add-ons meet those conditions")
    lines = []
    for o in extras:
        condition = "requires premium" if _needed(o) else "does not require premium"
        lines.append(f"{o.describe()} costs {money(o.price(), o.currency(data))} and {condition}")
    return reply(". ".join(sorted(lines)))


def _base(data, frame, ix):
    if frame.get("quote_package"):
        return _get(ix, frame.get("quote_package"))
    require(frame.get("grain") == "package" or frame.get("match_subject") or frame.get("match_code"))
    lookup = Request("it", ("it",), "it", replace(frame, topic="catalog", operation="list"), (), "list")
    search = Search.bind(data, lookup)
    require(attributes.features(search) is None)
    item = one(search.select())
    require(grain.kind(item.rows[0].shape) == "package")
    return item


def _evaluate(data, frame, index):
    service = _base(data, frame, index["package"])
    extras = [_get(index["addon"], name) for name in frame.get("quote_extras").split("|")]
    require(len(set(extras)) == len(extras) <= 6)
    premium = service.pick("is_premium", "premium")
    for item in extras:
        if _needed(item):
            require(isinstance(premium, bool))
            if not premium:
                return (
                    None,
                    None,
                    f"No. {item.describe()} requires a premium package. {service.describe()} is not premium",
                )
    options = [service, *extras]
    unit = one({o.currency(data) for o in options})
    total = sum(o.price() for o in options)
    prices = " + ".join(f"{o.describe()} ({money(o.price(), unit)})" for o in options)
    return total, unit, f"{prices} = {money(total, unit)}"


def quote(data, req):
    if (
        not req.has(_EXTRA + "|" + _LINK + "|premium")
        and req.prior.topic != "quote"
        and "+" not in req.raw
    ):
        return None
    if not (catalog := _inventory(data)):
        return None
    index, stated, positions = _stated(req, catalog)
    add = stated["addon"]
    base = stated["package"]
    if not base and not (
        req.prior.topic in {"catalog", "quote"} and req.has("it|that|this|with|also|plus|aur")
    ):
        if (req.has(_EXTRA) or add) and req.has("premium|nothing|zero|free|under|below"):
            if req.has("after|before|booked|confirmed|cutoff|deadline"):
                return None
            choices = [_get(index["addon"], item) for item in add] if add else catalog["addon"]
            return _describe(choices, req, add, positions, data), Frame("addon", "list")
    if not add:
        if req.prior.topic == "quote" and req.has("more|both|plus|add|extra|that|those"):
            require(False)
        return None
    if not req.has(_LINK) and not ("+" in req.raw and base):
        return None
    require(
        len(base) <= 1
        and not req.has(
            r"tax|gst|discount|surcharge|refund|bill|invoice|apply|already|book\w*|order|paid|payment|please add|can you|for me|but|without|instead|except|either|or|remove|free|change|cheapest"
        )
    )
    target = Search(
        data,
        req,
        [],
        [],
        {"quote": Hit("quote", "", frozenset(), frozenset(positions))},
        Frame(),
        None,
        1,
    )
    grammar = {
        "s",
        "agar",
        "add",
        "also",
        "plus",
        "include",
        "additional",
        "including",
        "karein",
        "kare",
        "karen",
        "additionally",
        "don",
        "would",
        "combined",
        "together",
    }
    require(not list(relevance.leftover(target, grammar)))
    require(
        not any(
            i not in positions
            and (
                t.isdigit()
                or t in {"both", "one", "two", "three", "four", "five", "double", "twice", "more"}
            )
            for i, t in enumerate(req.parts)
        )
    )
    if base:
        frame = Frame("quote", "total").edit(quote_package=one(base))
    else:
        require(req.prior.topic in {"catalog", "quote"})
        frame = replace(req.prior, topic="quote", operation="total")
        if frame.get("quote_extras"):
            add = frame.get("quote_extras").split("|") + add
    frame = frame.edit(quote_extras="|".join(add))
    total, _, answer = _evaluate(data, frame, index)
    if total is None:
        return reply(answer), req.prior
    return reply("Listed prices. " + answer), frame


def comparing(req):
    return req.prior.topic == "quote" and req.has("same|equal|match|matches|matching|compare|difference")


def compare(order):
    data = order.data
    req = order.req
    require(not req.has("why|who|tax|discount|when|status|what extra|items?|contents"))
    catalog = _inventory(data)
    require(catalog)
    total, unit, _ = _evaluate(data, req.prior, {k: _names(v) for k, v in catalog.items()})
    require(total is not None and unit == data.currency(order.header, role="total"))
    billed = order.header.amount("total")
    return reply(
        f"{'Yes' if billed == total else 'No'}. {order.title} was billed {money(billed, unit)}. The current listed combination totals {money(total, unit)}. The difference is {money(abs(total - billed), unit)}"
    )
