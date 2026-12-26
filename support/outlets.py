"""A service, the price at an outlet and the contents of a package have different keys."""

import re

from support import relevance
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, noun, tokens
from support.market import Search, add_sites, site_label
from support.matching import Index
from support.ranges import bounds, pack, unpack, within

_SCOPE = ("outlet", "branch", "local", "store", "site")
_PRICE = tuple(k + "_price" for k in _SCOPE)
_MINUTES = tuple(
    f"{k}_duration_{u}"
    for k in (*_SCOPE, "standard", "base", "default")
    for u in ("min", "minutes", "mins")
)
_CONTENTS = ("included_service_codes", "service_codes", "included_item_codes", "included_services")
_SESSIONS = ("total_sessions", "session_count", "num_sessions", "number_of_sessions")
_VALIDITY = ("validity_days", "valid_for_days", "valid_days")
_EXTRA = set(
    map(
        noun,
        """
    duration long take local standard base minutes lasts last timings session prepaid bundle includes included
    validity valid included contain contains package slot max schedule maximum weekday din savings saved percent
    wahan there each together combined plus s also status currently inactive enabled still offered include
    kitna kaun kaise kaha laga lagta time aur
""".split(),
    )
)
_SUBJECTS = {"subject", "category", "code"}
_PLACES = {"place", "city"}


def _indices(rows, hits, roles):
    keys = hits.keys() & roles
    return [r for i, r in enumerate(rows) if all(i in hits[k].values for k in keys)]


def _minutes(row, local):
    keys = (*_MINUTES, "duration_minutes", "duration_min", "duration_mins")
    value = row.pick(*keys)
    if value is not None:
        n = number(value)
        require(n > 0)
        return f"{qty(n)} min" + ("" if local else " standard duration")
    return ""


def _filter(search, rows):
    require(rows)
    require(len({search.db.currency(r) for r in rows}) == 1)
    spans = unpack(search.frame.get("constraints", ""))
    selected = [r for r in rows if within(r.amount(), spans)]
    if selected and (order := search.frame.get("order")):
        extreme = (min if order == "minimum" else max)(r.amount() for r in selected)
        selected = [r for r in selected if r.amount() == extreme]
    return sorted(selected, key=lambda r: r.amount())


def _contents(row, services):
    raw = text(row.pick(*_CONTENTS), 450)
    codes = [token.strip() for token in re.split("[,;|]", raw)]
    require(codes and all(codes))
    return [one(s for s in services if str(s.get("code")) == code) for code in codes]


def _package(search, bundles, services, matched):
    db, req = search.db, search.req
    sites = search.places()
    require(sites)
    eligible = []
    contents = {}
    places = {}
    scoped = _indices(bundles, search.hits, {"bundle"})
    require(scoped)
    for b in scoped:
        site = one(db.related(b, "site"))
        if site not in sites or not site.active():
            continue
        if not b.active():
            if "bundle" in search.hits and len(scoped) == 1:
                return reply(f"{text(b.get('name'))} is inactive at {site_label(site)}")
            continue
        included = _contents(b, services)
        if search.subjects & _SUBJECTS and not set(included).intersection(matched):
            continue
        eligible.append(b)
        contents[b] = included
        places[b] = site
    if not eligible:
        require("bundle" not in search.hits and not req.has("that|it|this|its"))
        scope = " at " + site_label(one(sites)) if len(sites) == 1 else ""
        return reply(f"No active bundle{scope} matches those requirements")
    lines = []
    for row in _filter(search, eligible):
        name = text(row.get("name"))
        cost = money(row.amount(), db.currency(row))
        site = site_label(places[row])
        details = []
        if row.has(*_SESSIONS) or req.has("sessions?"):
            n = number(row.pick(*_SESSIONS))
            require(n > 0 and n == int(n))
            details.append(f"{qty(n)} session" + ("s" if n != 1 else ""))
        if row.has(*_VALIDITY) or req.has("valid|validity"):
            days = number(row.pick(*_VALIDITY))
            require(days > 0 and days == int(days))
            details.append(f"valid for {qty(days)} day" + ("s" if days != 1 else ""))
        if req.has("save|savings?|discount|percent"):
            pct = number(row.pick("savings_percent", "savings_pct", "discount_pct", "discount_percent"))
            require(0 <= pct <= 100)
            details.append(qty(pct) + "% listed savings")
        labels = ", ".join(text(c.get("name")) for c in contents[row])
        lines.append(
            f"{name} at {site} is active. It costs {cost}"
            + (", " + ", ".join(details) if details else "")
            + f". Includes {labels}"
        )
    return reply(". ".join(sorted(lines)) or "No active bundle matches that price limit")


def _service(search, local, matched, prices):
    db, req = search.db, search.req
    require(matched)
    has_union = any(" | " in hit.utterance for hit in search.hits.values())
    if has_union:
        require(any(len(h.utterance.split(" | ")) == len(matched) for h in search.hits.values()))
    if not local and len(matched) == 1 and not matched[0].active():
        return reply(f"{text(one(matched).get('name'))} is inactive")
    active = {s for s in matched if s.active()}
    require(active and (not has_union or len(active) == len(matched)))
    items = {}
    places = {}
    if local:
        sites = set(search.places())
        for p in prices:
            parent = one(db.related(p, "offer"))
            if parent not in active or not p.active():
                continue
            site = one(db.related(p, "site"))
            if site not in sites or not site.active():
                continue
            places[p] = site
            items[p] = parent
        require(len({(p, places[r]) for r, p in items.items()}) == len(items))
        if has_union:
            require(set(items.values()) == active)
    else:
        items = {s: s for s in active}
    choices = _filter(search, items)
    if not choices:
        return reply("No matching service meets that price limit")
    n = 1
    if not search.frame.get("constraints"):
        bound = set().union(*(h.positions for h in search.hits.values()))
        amounts = [
            v for i, w in enumerate(req.parts) if i not in bound and (v := as_number(w)) is not None
        ]
        if amounts:
            require(len(amounts) == 1 or (has_union and all(a == 1 for a in amounts)))
            n = amounts[0]
            require(n == int(n) and 1 <= n <= 1000 and (n == 1 or len(choices) == 1))
    lines = []
    for row in choices:
        s = items[row]
        label = text(s.get("name"))
        if local:
            line = f"{label} at {site_label(places[row])} costs "
        else:
            if s.field("enabled", "disabled") or s.has("status", "listing_status"):
                line = f"{label} is active. The base price is "
            else:
                require(not req.has("active|inactive|enabled"))
                line = f"The base price of {label} is "
        unit = db.currency(row)
        line += money(row.amount(), unit)
        if n > 1:
            line += f" each, {money(n * row.amount(), unit)} for {qty(n)}"
        mins = _minutes(row, local)
        require(mins or not req.has("duration|how long|minutes?|time|lasts?"))
        if mins:
            line += ", " + mins
        if req.has("days?|weekday|schedule") and not req.has("per day"):
            line += ", listed days " + text(row.pick("available_days", "days_available", "service_days"))
        if req.has("slots?"):
            slots = number(row.pick("max_slots_per_day", "daily_slots", "slots_per_day"))
            require(slots >= 0 and slots == int(slots))
            line += f", up to {qty(slots)} slots per day"
        lines.append(line)
    if len(choices) > 1 and req.has("combined|total|together|difference"):
        require(has_union and len(choices) == len(active) and len(set(places.values())) <= 1)
        unit = db.currency(*choices)
        if req.has("difference"):
            require(len(choices) == 2)
            lines.append(
                "The price difference is " + money(abs(choices[0].amount() - choices[1].amount()), unit)
            )
        else:
            lines.append("The combined price is " + money(sum(r.amount() for r in choices), unit))
    return reply(". ".join(lines))


def rate_tables(data):
    return {
        s.oid
        for s in data.shapes.values()
        if s.kind == "offer" and any(k.startswith(_PRICE) for k in s.candidates("price"))
    }


def quote(data, req):
    """Never substitute a catalog rate for a missing outlet rate."""
    sources = rate_tables(data)
    if not sources:
        return None
    parents = {
        e.parent for e in data.edges if e.child in sources and data.shapes[e.parent].kind == "offer"
    }
    if not parents:
        return None
    rows = data.rows("offer")
    prices = [r for r in rows if r.oid in sources]
    services = [r for r in rows if r.oid in parents]
    bundles = [r for r in rows if r.has(*_CONTENTS)]
    sites = data.rows("site")
    ix = Index()
    add_sites(ix, sites)
    for i, s in enumerate(services):
        ix.add(i, "subject", s.get("name"))
        if s.get("name"):
            ix.add(i, "subject", " ".join(tokens(s.get("name"), language=True)))
        ix.add(i, "category", s.get("category"))
        ix.add(i, "code", s.get("code"))
    for i, b in enumerate(bundles):
        ix.add(i, "bundle", b.get("name"))
        ix.add(i, "bundle", b.get("code"), exact=True)
    new, _ = ix.search(req, Frame())
    package = (
        "bundle" in new
        or req.has("bundles?|prepaid packages?")
        or (req.prior.topic == "bundle" and not new.keys() & _SUBJECTS and req.short)
    )
    if (
        not package
        and not new.keys() & _SUBJECTS
        and (
            req.prior.topic != "service"
            or req.has("hours?|weekly off|chairs?|opens?|closes?|closing|opening|phone")
        )
    ):
        require(
            not (
                req.has("sessions?")
                and req.has("in that|in it|does it|this one")
                and req.prior.topic != "service"
            )
        )
        return None
    topic = "bundle" if package else "service"
    frame = req.frame(topic, "list")
    if new.keys() & (_SUBJECTS | {"bundle"}) and not req.has(
        "what about|how about|there|same|instead|aur"
    ):
        frame = Frame(topic, frame.operation)
    if req.has("anywhere|which outlet|all outlets|any branch|base price|base rate"):
        frame = frame.edit(match_place=None, match_city=None, local=None)
    hits, frame = ix.search(req, frame)
    require(
        not req.has(
            r"tomorrow|book|reserve|cancellation|order|refund|remaining|left|free|appointment|slots? available|not|except|without|excluding|in the past|yesterday|today|last week"
        )
    )
    require(not req.has(r"\d+ (?:days?|min|sessions?|slots?|weeks?|hours?)"))
    if spans := bounds(req.q, bare=True):
        frame = frame.edit(constraints=pack(spans))
    if req.operation in {"minimum", "maximum"}:
        frame = frame.edit(order=req.operation)
    search = Search(data, req, [], sites, hits, frame, None, 1)
    require(not list(relevance.leftover(search, _EXTRA)))
    matched = _indices(services, hits, _SUBJECTS)
    if package:
        require(bundles and not any(" | " in h.utterance for h in hits.values()))
        return _package(search, bundles, services, matched), frame
    require(search.subjects & _SUBJECTS)
    local = bool(
        hits.keys() & _PLACES
        or frame.get("local")
        or req.has("outlets?|branches|stores?|where|slots?|locations?|local|available days")
    )
    require(not local or not req.has("base|standard"))
    return _service(search, local, matched, prices), frame.edit(local="1" if local else None)
