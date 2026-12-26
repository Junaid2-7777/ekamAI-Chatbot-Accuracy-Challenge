"""Decide the scope before describing a public business location."""

import re
from calendar import month_abbr, month_name
from dataclasses import replace

from support import attributes, opening, policy, ranges, relevance, terms
from support.dialogue import Frame
from support.evidence import Missing, date_label, number, one, qty, reply, require, text
from support.language import noun, public_directory
from support.market import Search, add_sites, site_label
from support.matching import Index

_SURCHARGE = (
    "surcharge_pct",
    "surcharge_percent",
    "surcharge_percentage",
    "extra_charge_percent",
    "extra_charge_pct",
    "surcharge_rate_pct",
    "service_charge_percent",
    "branch_surcharge_pct",
    "service_fee_pct",
    "markup_pct",
    "markup_percent",
)
_WEEKEND = (
    "is_weekend_open",
    "weekend_open",
    "open_on_weekends",
    "open_weekends",
    "open_weekend",
    "weekend_service",
)
_FIELDS = {
    "chairs": ("total_chair_count", "chair_count", "total_chairs", "num_chairs", "number_of_chairs"),
    "bays": ("total_bays", "service_bays", "bay_count", "num_bays", "number_of_bays"),
    "mode": ("mode", "branch_mode", "service_mode", "delivery_mode"),
    "screens": (
        "total_screens",
        "screen_count",
        "number_of_screens",
        "screens",
        "num_screens",
        "no_of_screens",
    ),
    "daily_capacity": (
        "daily_capacity",
        "daily_order_capacity",
        "orders_per_day",
        "capacity_per_day",
        "max_orders_per_day",
        "daily_limit_orders",
    ),
    "capacity": (
        "seating_capacity",
        "max_capacity",
        "capacity",
        "total_capacity",
        "floor_capacity",
        "max_guests",
        "seat_count",
    ),
    "area": (
        "area",
        "area_name",
        "city_area",
        "area_locality",
        "locality",
        "neighborhood",
        "neighbourhood",
        "suburb",
    ),
    "postcode": ("pincode", "pin_code", "postal_code", "postcode", "zip", "zip_code"),
    "surcharge": _SURCHARGE,
    "established": (
        "opened_date",
        "opened_year",
        "opened_on",
        "opening_date",
        "established_year",
        "year_opened",
        "established_on",
    ),
}
_SITE_WORDS = r"garages?|salons?|resorts?|depots?|branch(?:es)?|shops?|outlets?|offices?|locations?|stores?|cent(?:er|re)s?|showrooms?|hubs?|studios?|counters?|facilit(?:y|ies)|sites?|cinemas?|stations?|terminals?|depots?|venues?|parks?|campuses?"
_EXTRA = set(
    """start hua hui chair wahan wahaan was were located situated bay garage salon hub outlet since chal raha rahi chalta chali ev printing mode khula khuli present presence closest within locally local has closed weekly off timings daily nearby working timing holiday exception can available accessible wheelchair step free ramp access open close business offered provide include still active inactive enabled disabled current feature amenity city town state region district hub studio station kiosk map cinema building terminal venue branch usual regular time saturday sunday weekend weekday weekend-open opening closing date exact right now tomorrow yesterday am pm please when until morning evening school around find outlet shop counter name where located does chain toh address or pincode pin postal code post postcode zip area reach contact connect phone telephone extension no staff number percent percentage surcharge extra fee zero without non both any require in operation operational minimum maximum charge low high least highest lowest smaller larger most more waale open sundays open on show has do parking count number screen total capacity established year originally first opened location building shop near specific what about instead airport station happen place is closed close willing see which off aaj kab khulta khulti khulne khula band bhai sir kya hai available what time opening city ka kaun closed chalu access day this""".split()
) | set(opening._WEEKDAYS)


def surcharge(r):
    v = number(r.pick(*_SURCHARGE))
    require(v >= 0)
    return v


def _site_field(r, metric):
    if metric == "city":
        return r.get("city")
    if metric == "region":
        return r.get("region")
    raw = r.pick(*_FIELDS[metric])
    if metric == "surcharge":
        return surcharge(r)
    if metric in {"daily_capacity", "capacity", "screens", "chairs", "bays"}:
        v = number(raw)
        require(v >= 0 and int(v) == v)
        return v
    if metric == "established":
        return date_label(raw) if raw and len(str(raw)) > 4 else text(raw)
    return raw


_DAILY = r"daily (?:order )?capacity|capacity per day|capacity of .* per day|orders? per day|max(?:imum)? orders? (?:a|in a) day"
_OPENED = r"kab (?:open|opened|establish|established) hu[ai]|opened (?:on|in which|kab)|opening (?:date|year)|when (?:was|were).*opened|when did .* originally open|established|(?:kab|when) (?:start|open) hu[ai]|(?:open|start) (?:kab|when) hu[ai]"
_ACCEPT = r"orders? (?:accept|le|leta|kar sakta|kar sakti)|taking (?:new )?orders|accept(?:ing|s)? (?:new )?orders|orders? being accepted"


def _metric(req, frame):
    if req.has(r"(?:kis|which|what) (?:city )?(?:area|locality)|(?:city area|area|locality) kya"):
        return "area"
    if req.has(_DAILY):
        return "daily_capacity"
    if req.has(
        "(?:centre|center|hub|outlet|store|branch|location|shop|studio) (?:ka )?start date"
    ) and not req.has("class|event|course|batch|workshop|program|service|booking|order"):
        return "established"
    if req.has(_OPENED) or req.has(
        r"pehle.*(?:open hu[ai]|khul[ai] tha|khul[ai] thi)|first.*opened|oldest|newest"
    ):
        return "established"
    for key, pattern in (
        ("bays", r"bays?"),
        ("chairs", r"chairs?"),
        ("surcharge", r"surcharge\w*|additional (?:fee|percentage)|markup"),
        ("postcode", r"(?:pin|postal|zip|post) ?code|what(?: s| is) (?:the )?pin"),
        ("city", r"(?:which|what|kis) (?:is the )?(?:city|town)|city (?:is|of)"),
        (
            "area",
            r"(?:which|what|its|the|your) (?:is the )?(?:area|locality|neighbou?rhood|suburb)|area of",
        ),
        ("region", r"(?:which|what) (?:is the )?(?:state|region|district)"),
        ("screens", r"screen count|number of screens|total screens|how many screens"),
        (
            "established",
            r"year.*opened|when.*(?:opened|established)|opening (?:date|year)|opened (?:first|last|earliest|latest)|first opened|kab se|kab khul[ia]|kab start hu[ai]|since when",
        ),
        ("mode", r"mode"),
        ("capacity", r"capacity|how many.*(?:accommodate|hold|fit)"),
    ):
        if req.has(pattern):
            return key
    if (
        frame.get("site_detail")
        and req.has(
            "what about|how about|how much|and (?:in|at|for)|and the|same for|which of|instead|those|other|(?:unka|unki|unke) kya"
        )
        and not req.has("hours?|what time|city|location|phone|also active|still active")
    ):
        return frame.get("site_detail")
    return ""


def _features(search):
    req = search.req
    ask = {}
    for shape in search.db.shapes.values():
        if shape.kind != "site":
            continue
        for k, col in shape.fields.items():
            if col.kind != "bool" or k == "is_open" or k in shape.candidates("enabled", "disabled"):
                continue
            info = attributes._phrases(k)
            if not info:
                continue
            key, forms = info
            for form in sorted(forms, key=lambda x: -len(x)):
                if m := re.search(r"\b" + re.escape(form) + r"\b", req.q):
                    prefix = req.q[: m.start()].strip().split()
                    neg = bool(
                        {"without", "no", "non", "not", "except", "excluding", "nahi"} & set(prefix[-3:])
                    )
                    ask.setdefault((key, neg), set()).add(k)
                    break
    # On a location change, reapply the customer's explicit facility filter.
    # Re-derive which booleans mean it from this schema on every request.
    feature = req.prior.get("site_feature")
    if (
        not ask
        and feature
        and req.has(
            "and in|what about|how about|aur|instead|and at|is it in|is that in|toh.*(?:me|mein) hai"
        )
        and not req.has("hours?|phone|opening|close|city|active|inactive")
    ):
        negative = feature.startswith("!")
        key = feature.lstrip("!")
        for shape in search.db.shapes.values():
            if shape.kind != "site":
                continue
            for k, col in shape.fields.items():
                if col.kind != "bool" or k == "is_open" or k in shape.candidates("enabled", "disabled"):
                    continue
                if (info := attributes._phrases(k)) and info[0] == key:
                    ask.setdefault((key, negative), set()).add(k)
        require(ask)
    if len(ask) == 1:
        name, neg = one(ask)
        search.frame = search.frame.edit(site_feature=("!" if neg else "") + name)
    else:
        search.frame = search.frame.edit(site_feature=None)
    return ask


def _weekend(data, r):
    linked = opening._linked(data, r)
    keys = [x.pick(*_WEEKEND) for x in [r, *linked] if x.has(*_WEEKEND)]
    if keys:
        result = one(set(keys))
        require(isinstance(result, bool))
        return result
    states = []
    for wd in (5, 6):
        row, special = opening._get(data, r, wd, None)
        line = opening._line(r, row, wd, None, (), special)
        states.append(" is closed" not in line)
    return all(states)


def _pretty(row, metric):
    title = site_label(row, metric != "city")
    v = _site_field(row, metric)
    if metric == "surcharge":
        return f"{title} has a {qty(v)}% surcharge" if v else f"{title} has no surcharge (0%)"
    if metric == "postcode":
        return f"The postal code for {title} is {text(v)}"
    if metric in {"city", "region", "area"}:
        name = text(row.get("name")) if metric == "area" else title
        return f"{name} is in {text(v)}"
    if metric == "daily_capacity":
        return f"{title} has a daily capacity of {qty(v)}"
    if metric == "established":
        return f"{title} opened {'in' if str(v).isnumeric() else 'on'} {text(v)}"
    if metric in {"screens", "chairs", "bays"}:
        return f"{title} has {qty(v)} {metric[:-1] if v == 1 else metric}"
    if metric == "mode":
        return f"The mode at {title} is {text(v)}"
    return f"The capacity of {title} is {qty(v)}"


def _unknown_city(search, extra):
    req = search.req
    left = list(relevance.leftover(search, extra))
    if not left:
        return None
    if (
        req.has(_SITE_WORDS)
        and req.has("any|koi|is there|are there|do you have|do we have|do you operate")
        and not search.hits.keys() & {"place", "city"}
    ):
        ix = left[0][0]
        if (
            (
                (ix > 0 and req.parts[ix - 1] in {"in", "mein"})
                or (
                    req.has("koi")
                    and (not ix or req.parts[:ix] == ("kya",))
                    and req.parts[ix + len(left) : ix + len(left) + 1] == ("mein",)
                )
            )
            and len(left) <= 3
            and [i for i, _ in left] == list(range(ix, ix + len(left)))
        ):
            city = " ".join(w for _, w in left)
            if (
                all(row.get("city") for row in search.sites)
                and all(w.isalpha() and len(w) > 1 for _, w in left)
                and city
                not in {
                    "this city",
                    "my city",
                    "my town",
                    "my area",
                    "this area",
                    "town",
                    "the area",
                    "future",
                    "my region",
                    "downtown",
                    "person",
                    "stock",
                    "your app",
                    "country",
                    "current area",
                }
            ):
                require(all(city.casefold() not in str(r.get("city")).casefold() for r in search.sites))
                return reply(f"No listed location has {text(city.title())} as its city")
    raise Missing()


def directory(data, req):
    """Read only listed site names and cities, ignoring an earlier selection."""
    require(public_directory(req.q))
    sites = data.rows("site")
    require(sites and not (req.has("inactive") and req.has("active")))
    if req.has("active|inactive"):
        require(all(r.field("enabled") or r.field("disabled") or r.has("listing_status") for r in sites))
        sites = [r for r in sites if r.active() == req.has("active")]
    require(sites and all(r.get("city") for r in sites))
    labels = sorted(site_label(r) for r in sites)
    require(len(set(labels)) == len(labels))
    directory_text = "Listed location" if len(sites) == 1 else f"{len(sites)} listed locations"
    return reply(directory_text + ". " + ". ".join(labels)), Frame("catalog", "list")


def locate(data, req):
    """Explicit site inquiries take precedence over coincidental public product words."""
    if (
        req.prior.topic == "catalog"
        and req.prior.get("site_check")
        and re.fullmatch(
            r"is (?:it|this|that)(?: store| branch| location| shop)?(?: located)? in .+", req.q
        )
    ):
        sites = data.rows("site")
        ix = Index()
        add_sites(ix, sites)
        hits, frame = ix.search(req, req.prior)
        require(set(hits) == {"city"} and hits["city"].positions)
        # On this turn a city tests the last explicit place, not a switch
        # to an unrelated outlet which happens to serve that city.

        last, _ = ix.search(replace(req, q="", parts=()), req.prior)
        require("place" in last)
        place = one(last["place"].values)
        target = sites[place]
        require(target.get("city"))
        search = Search(data, req, [], sites, hits, frame, None, 1)
        require(not list(relevance.leftover(search, _EXTRA)))
        prefix = "Yes" if place in hits["city"].values else "No"
        return reply(
            f"{prefix}. {site_label(target, False)} is in {text(target.get('city'))}"
        ), req.prior
    if not data.rows("site") or not (
        req.has(_SITE_WORDS)
        or req.has("floor capacity")
        or req.has(_DAILY)
        or req.has(_OPENED)
        or req.has(_ACCEPT)
    ):
        return None
    if req.has("charging points?|chargers?|machines?|pumps?|ports?") and req.has(
        "functional|working|in service"
    ):
        return None
    if req.has(_DAILY) and not any(r.has(*_FIELDS["daily_capacity"]) for r in data.rows("site")):
        return None
    if not (
        req.has(
            r"which city|what city|located|floor capacity|bays?|mode|charging|oldest|kab se|kab start hu[ai]|pincode|postal code|postcode|phone|extension|opening|closing|in (?:what|which) city|active (?:branches|stores|shops|outlets)"
        )
        or req.has(_DAILY)
        or req.has(_OPENED)
        or _metric(req, Frame()) == "established"
        or req.has(_ACCEPT)
        or (req.operation == "hours" and req.has("close|closing|open|timings"))
    ):
        return None
    if req.has(
        "available|stock|price|pick ?up|which .* (?:is offered|can i get)|buy|rent|parking fee|charge|surcharge|lowest|highest|pickup time|per hour"
    ):
        if not (
            req.has(_DAILY)
            and req.has("highest|lowest")
            and not req.has("available|stock|price|buy|fee|charge|time")
        ):
            return None
    ix = Index()
    sites = data.rows("site")
    add_sites(ix, sites)
    frame = req.frame("catalog", "list")
    if req.has(_DAILY) or req.has(_OPENED) or req.has(_ACCEPT):
        frame = Frame(
            "catalog",
            "list",
            tuple((k, v) for k, v in frame.slots if k in {"match_city", "match_place"}),
        )
    hits, frame = ix.search(req, frame)
    if not hits.keys() & {"city", "place", "feature"} and req.prior.topic == "catalog":
        return None
    search = Search(data, req, [], sites, hits, frame, None, 1)
    return location(search), search.frame


def location(search: Search):
    req = search.req
    places = search.places()
    # A location exists independently of the item the customer is seeking.
    # Never turn an unresolved product or prior selection into a store search.
    if not search.subjects:
        require(not req.has(r"stock|inventory|left in|available units?|quantity"))
        if req.has("wahan|wahaan|us branch|usi store") or (
            req.has("there") and req.has("it|those|them")
        ):
            require(search.hits.keys() & {"place", "city"})
        if req.has("it|them|those|they|these|wo|woh|uska|uski|iski") and req.operation == "stock":
            require(search.hits.get("feature") and req.prior.get("site_feature"))
    # An unresolved pronoun cannot establish availability at every known shop.
    require(
        not req.has(
            "have it|has it|stock it|sell it|carry it|have those|have them|has them|has those|stock them|stock those|sell them|carry them|them in stock|the ones|of them|among those|among these"
        )
        or search.subjects
    )
    require(
        places
        and (
            search.hits.keys() & {"place", "city", "feature"}
            or req.has(_SITE_WORDS + "|where|open|closes?|counter|desk")
        )
    )
    require(
        not req.has(
            "nearest|closest|near me|my location|maps?|distance|directions|route|owner|manager|employee|my address|staff number|who|whose|handled|used for|for this|last week|footfall"
        )
    )
    require(not req.has("address|which street|street name|how to reach|directions"))
    if req.has(r"was it|on it|was that|did i|in my (?:booking|order)") and not search.hits.keys() & {
        "place",
        "city",
    }:
        raise Missing()
    op = search.frame.operation
    metric = _metric(req, search.frame)
    if req.has("which (?:one|branch|store|shop|location|studio) open first"):
        # "Opens first" may refer to daily hours. This shortened past
        # tense requires an earlier list and unambiguous opening dates.
        require(
            req.prior.topic == "catalog"
            and not search.db.rows("hours")
            and all(not s.field("open") and s.has(*_FIELDS["established"]) for s in places)
        )
        metric = "established"
    asks = _features(search)
    deliberate = req.has(
        "active|inactive|enabled|disabled|operational|in operation|operate|operates|operating"
    )
    inactive = req.has("inactive|disabled|not active|not operational")
    reverse = req.has(
        "other one|other branch|other location|other store|other wala|other bhi|dusra|dusri|dusre"
    )
    if (
        reverse
        and search.frame.get("site_order")
        and deliberate
        and not req.has("open|opened|date|when|year")
    ):
        op = "list"
        metric = ""
    if req.has(
        "that (?:site|store|branch|hub|shop|cinema|location|station)|there too|that one|this (?:store|location|branch)"
    ) and not search.hits.keys() & {"place", "city"}:
        raise Missing()
    if (
        not metric
        and deliberate
        and req.has("is (?:it|that|this|the)|still|currently")
        and not req.has("what about")
    ):
        op = "list"
    if asks and not req.has("time|open|closing|hour|phone|call"):
        op = "list"
    if req.has("which|where|list|show|which ones|any") and not req.has(
        "phone|call|what time|when|hour|opens?|closing|contact"
    ):
        op = "list"
    search.frame = search.frame.edit(site_detail=metric or None)
    if (
        not search.subjects
        and req.has("it|its|one|this|that")
        and req.prior.topic != "catalog"
        and not req.has(r"which|what|first|one branch|one store")
    ):
        require(
            req.has("branch|store|shop|hub|location|site|station|outlet") and search.hits.get("place")
        )
    extra = (
        {
            "floor",
            "hota",
            "hoti",
            "locality",
            "neighborhood",
            "neighbourhood",
            "suburb",
            "first",
            "earliest",
            "latest",
            "newest",
            "oldest",
        }
        | _EXTRA
        | {"code", "s", "dono"}
        | {noun(w) for name, _ in asks for w in name.split()}
    )
    if metric == "surcharge":
        extra.update({"charging", "lagta", "kiska", "don", "t"})
    if metric == "daily_capacity":
        extra.update("jinki jiska jiske daily per order handle accept maximum limit".split())
    if metric == "established":
        extra.update("kis originally open na date batao start did established establish pehle".split())
    if req.has(_ACCEPT):
        extra.update("accept accepting le leta taking new order kar raha rahi naye naya".split())
        deliberate = True
    if deliberate:
        extra.update({"operate", "operating", "particular", "unka", "unki", "unke"})
    if req.has(r"branches running in|stores running in|shops running in"):
        extra.add("running")
        deliberate = True
    if req.has("city|town|region|area|where|located"):
        extra.update({"yaar", "sahi", "ma"})
    if req.has("weekends?|open|khule|khulta|band hone ka time"):
        extra.update({"rehte", "rehti", "hone", "khule"})
        if req.has("parking n open"):
            extra.add("n")
    if req.has("n what about"):
        extra.add("n")
    if req.has("chal rah[ai] hai ya band"):
        extra.add("ya")
        # An active listing does not establish that the doors are open at this moment.
        require(all(not p.active() for p in places))
        deliberate = True
    if req.has("aur|and") and req.has("total") and metric:
        extra.update({"wahan", "waha"})
    if req.has("i e") and req.has("closing time|opening time"):
        extra.update({"i", "e"})
    if req.has("dusra|dusri|dusre") and search.frame.get("site_order"):
        extra.update({"dusra", "dusri", "dusre"})
    if asks:
        extra.update({"allow", "allowed", "support", "accept", "offer", "permit", "provide"})
        if req.has("ya nahi"):
            extra.add("ya")
        if req.has("toh phir"):
            extra.add("phir")
    if "wide format" not in {name for name, _ in asks}:
        extra.discard("printing")
    if any(key == "walk-ins" for key, _ in asks):
        extra.update({"walk", "in", "ins", "walkin", "accept", "allow", "allowed"})
        if req.has(r"ya appointment lena (?:hoga|padega)"):
            extra.update({"ya", "appointment", "padega"})
    extra.update(noun(w) for w in req.parts if w.endswith(("am", "pm")) and w[0].isdigit())
    if op == "hours":
        extra.update(
            {
                "next",
                "on",
                "shut",
                "opens",
                "till",
                "tomorrow",
                "yesterday",
                "holiday",
                "open",
                "close",
                "around",
                "late",
                "early",
                "weekend",
                "tonight",
                "morning",
                "pm",
                "am",
                "kal",
                "every",
                "usually",
                "from",
                "until",
                "hour",
                "timing",
                "business",
                "regular",
                "timings",
                "status",
                "waqt",
                "h",
                "public",
                "kya",
            }
        )
        extra.update(v.casefold() for v in [*month_abbr, *month_name])
    if req.has("pura naam|poora naam|full name|naam kya|exact name"):
        require("place" in search.hits and len(places) == 1 and places[0].get("name"))
        extra.update({"pura", "poora", "naam", "full"})
    if miss := _unknown_city(search, extra):
        return miss
    specific = bool(search.hits.keys() & {"place", "city"} and len(places) == 1)
    if (
        req.has("open|closed")
        and not metric
        and not req.has(
            r"when|time|hour|today|tomorrow|yesterday|weekday|weekend|on|before|after|opening|closing|monday|tuesday|wednesday|thursday|friday|saturday|sunday|will|was|next"
        )
        and all(r.has("is_open") for r in places)
        and not any(name != "open" for name, _ in asks)
    ):
        require(all(isinstance(r.pick("is_open"), bool) for r in places))
        if specific:
            site = one(places)
            state = "open" if site.pick("is_open") else "closed"
            return reply(f"{site_label(site)} is marked {state}")
        wanted = not req.has("closed|not open")
        names = sorted(site_label(r) for r in places if r.pick("is_open") is wanted)
        state = "open" if wanted else "closed"
        if not names:
            return reply(f"None of those locations is marked {state}")
        return reply("Locations marked " + state + " include " + ", ".join(names))
    search.frame = search.frame.edit(
        site_check=1 if specific and "place" in search.hits and deliberate else None
    )
    if deliberate:
        require(
            all(
                r.field("enabled") or r.field("disabled") or r.has("status", "listing_status")
                for r in places
            )
        )
    if req.has(_ACCEPT):
        r = one(places)
        flag = r.pick("accepts_orders", "is_accepting_orders", "taking_orders", "accepting_orders")
        if isinstance(flag, bool):
            require(not flag or r.active())
            return reply(
                ("Yes. " if flag else "No. ")
                + site_label(r)
                + (" is accepting orders" if flag else " is not accepting orders")
            )
        require(not r.active())
        return reply("No. " + site_label(r) + " is marked inactive")
    chosen = [r for r in places if r.active() != inactive]
    if not chosen:
        if specific:
            site = one(places)
            if metric == "bays" and not asks:
                return reply(f"{site_label(site)} is inactive. " + _pretty(site, metric))
            if metric in {"city", "postcode", "region", "established"} and not deliberate:
                return reply(_pretty(site, metric) + ". This location is currently inactive")
            if inactive and site.active():
                return reply(f"No. {site_label(site)} is active")
            prefix = "No. " if deliberate else ""
            return reply(f"{prefix}{site_label(site)} is currently inactive")
        return reply(f"No {'inactive' if inactive else 'active'} locations match that request")
    places = chosen
    if ("place" in search.hits and search.hits["place"].positions) or (
        "city" in search.hits and search.hits["city"].positions
    ):
        search.frame = search.frame.edit(site_order=None)
    ranked = search.frame.get("site_order")
    if metric == "established" and req.has("first|earliest|latest|last|newest|oldest|pehle"):
        ranked = "first" if req.has("first|earliest|oldest|pehle") else "last"
        search.frame = search.frame.edit(site_order=ranked)
    if ranked and (reverse or metric == "established" or req.has("that one|there|it|its")):
        dates = {r: str(r.pick(*_FIELDS["established"]) or "") for r in places}
        require(
            all(re.fullmatch(r"\d{4}(?:-\d\d-\d\d)?", v) for v in dates.values())
            and len({len(v) for v in dates.values()}) == 1
        )
        target = (min if ranked == "first" else max)(dates.values())
        places = [r for r, v in dates.items() if (v == target) != reverse]
        require(places)
        if reverse:
            require(len(places) == 1 and len(chosen) == 2)
            search.frame = search.frame.edit(site_order="last" if ranked == "first" else "first")
        specific = len(places) == 1
    if metric == "surcharge":
        if req.has(
            "without|no surcharge|zero|none|surcharge (?:bilkul )?nahi|don t have (?:any |a )?surcharge"
        ):
            require(not req.has("non zero|not zero|except|not without|not none|more|above|under|below"))
            require(not re.search(r"\b[0-9]+(?:\.\d+)? (?:percent|surcharge)\b", req.q))
            search.frame = search.frame.edit(surcharge_filter="0")
        elif m := re.search(r"\b(\d+(?:\.\d+)?)\s*(?:percent(?:age)?|surcharge)\b", req.q):
            search.frame = search.frame.edit(surcharge_filter=m[1])
        elif req.has("lowest|highest|minimum|maximum|smallest|largest|what is|how much|percentage at"):
            search.frame = search.frame.edit(surcharge_filter=None)
        if (amount := search.frame.get("surcharge_filter")) is not None:
            places = [r for r in places if surcharge(r) == number(amount)]
            if not places and len(chosen) <= 3:
                state = "inactive" if inactive else "active"
                names = ". ".join(_pretty(row, metric) for row in chosen)
                return reply(
                    f"No {state} location in this selection has a {qty(amount)}% surcharge. {names}"
                )
    bounds = ()
    if metric == "daily_capacity":
        require(
            len({r.oid for r in places}) == 1
            and not req.has(
                "remaining|today|left|open slots|can i|tomorrow|yesterday|with .* order already"
            )
        )
        bounds = ranges.bounds(req.q, "orders?|units?", bare=True)
        if bounds:
            places = [r for r in places if ranges.within(_site_field(r, metric), bounds)]
        elif any(
            w.isdigit() and not any(i in h.positions for h in search.hits.values())
            for i, w in enumerate(req.parts)
        ):
            raise Missing()
        if req.has("and|aur") and req.has(
            r"(?:total|overall|all|how many).*?(?:shops?|stores?|outlets?|branches|locations?|sites?).*active|(?:total|overall|how many).*active (?:shops?|stores?|outlets?|branches|locations?|sites?)"
        ):
            require(
                specific
                and not bounds
                and not req.has("in this city|in the city|in that city|near|nearby|there|in total there")
            )
            site = one(places)
            all_sites = search.sites
            require(
                all(
                    r.oid == site.oid
                    and (r.field("enabled", "disabled") or r.has("status", "listing_status"))
                    for r in all_sites
                )
            )
            return reply(
                _pretty(site, metric)
                + f". Across all locations, {sum(r.active() for r in all_sites)} are active"
            )
    if (
        metric in {"screens", "surcharge", "capacity", "daily_capacity", "chairs", "bays"}
        and not bounds
        and req.has("highest|most|minimum|lowest|maximum|fewest|least|smallest|largest")
    ):
        if places:
            extreme = min if req.has("lowest|fewest|minimum|least|smallest") else max
            value = extreme(_site_field(r, metric) for r in places)
            places = [r for r in places if _site_field(r, metric) == value]
    if asks:

        def meets(r):
            found = []
            for (_, negative), fields in asks.items():
                flags = [r.fields[f] for f in fields if f in r.fields]
                flag = one(set(flags))
                require(isinstance(flag, bool))
                found.append(flag != negative)
            return any(found) if req.has("or|either") else all(found)

        places = [r for r in places if meets(r)]
        if not places:
            wanted = " and ".join(("without " if neg else "") + name for name, neg in asks)
            if len(chosen) == 1 and len(asks) == 1:
                name, neg = one(asks)
                verb = "has" if neg else "does not have"
                if name == "walk-ins":
                    verb = "accepts" if neg else "does not accept"
                feature = {
                    "warehouse": "a warehouse",
                    "flagship": "flagship status",
                    "rooftop": "a rooftop",
                }.get(name, name)
                return reply(f"No. {site_label(one(chosen))} {verb} {text(feature)}")
            return reply(f"No matching location offers {text(wanted)}")
    if req.has("weekends?") and req.has("which|list|any|where|show"):
        places = [r for r in places if _weekend(search.db, r)]
    if not places:
        return reply("No listed location matches all those conditions")
    if metric:
        metric_lines = []
        for r in places:
            line = _pretty(r, metric)
            if metric == "established" and req.has("city|town"):
                require(r.get("city"))
            if metric == "established" and req.has("mode"):
                line += ". " + _pretty(r, "mode")
            if asks:
                line += ". It " + " and ".join(
                    ("does not have " if neg else "has ")
                    + {"ev charging": "EV charging", "wifi": "WiFi"}.get(name, text(name))
                    for name, neg in asks
                )
            metric_lines.append(line)
        count = (
            f"{len(places)} matching locations. "
            if metric == "daily_capacity"
            and req.has(
                "how many (?:active |inactive )?(?:shops?|stores?|branches|locations?|sites?|outlets?)"
            )
            else ""
        )
        return reply(count + ". ".join(sorted(metric_lines)))
    if op == "hours":
        # An active location without any trading hours cannot prove it is open now.
        if (
            not req.operation
            and req.has("what about|and in|aur|instead|and at")
            and len(places) == 1
            and not one(places).field("open")
            and not search.db.rows("hours")
            and one(places).field("enabled", "disabled")
        ):
            return reply(f"{site_label(one(places))} is an active location. No opening times are listed")
        return opening.hours(search, places)
    if op == "phone":
        r = one(places)
        contact = r.pick(
            "public_extension",
            "extension",
            "public_phone",
            "support_phone",
            "business_phone",
            "public_contact",
        )
        return reply(f"{site_label(r)} can be reached at {text(contact)}")
    require(op in {"list", "count", "stock", ""})
    names = ", ".join(sorted(site_label(r) for r in places))
    if op == "count":
        return reply(f"There are {len(places)} matching locations. " + names)
    if (
        specific
        and not asks
        and req.has(
            "which (?:branch|hub|location|store|shop|office|site|outlet) is|(?:what is|which is|what s).* (?:branch|store|location|site|shop|hub) code|branch code"
        )
    ):
        place = one(places)
        key = place.field("code")
        require(
            key
            and (
                key.endswith(("code", "ref", "number"))
                or (key.endswith("_id") and not str(place.get("code")).isdigit())
            )
        )
        return reply(f"{site_label(place)} has code {text(place.get('code'))}")
    if (
        specific
        and not asks
        and not deliberate
        and req.has("where|located|situated|location")
        and not req.has("hours?|when|time|open|opening|close")
    ):
        place = one(places)
        area = place.pick("state_name", "state", "province", "district")
        if area and str(area).casefold() not in names.casefold() and place.get("city"):
            return reply(f"{names}, {text(area)}")
        if place.get("city") and not req.has("address|street|directions|exact|pin code"):
            return reply(f"{site_label(place, False)} is in {text(place.get('city'))}")
    if deliberate and specific and not asks:
        return reply(f"Yes. {names} is {'inactive' if inactive else 'active'}")
    if asks:
        if len(asks) == 1:
            name, neg = one(asks)
            verb = (
                ("does not have" if len(places) == 1 else "do not have")
                if neg
                else ("has" if len(places) == 1 else "have")
            )
            if name == "walk-ins":
                verb = (
                    ("does not accept" if neg else "accepts")
                    if len(places) == 1
                    else ("do not accept" if neg else "accept")
                )
            if name == "flagship":
                verb = "is" if len(places) == 1 else "are"
                obj = "a flagship store" if len(places) == 1 else "flagship stores"
                return reply(f"Yes. {names} {verb} {'not ' if neg else ''}{obj}")
            feature = {
                "experience zone": "an experience zone",
                "warehouse": "a warehouse",
                "rooftop": "a rooftop",
                "ev charging": "EV charging",
                "wifi": "WiFi",
                "wide format": "wide format printing",
            }.get(name, name)
            return reply(f"Yes. {names} {verb} {text(feature)}")
        joiner = " or " if req.has("either|or") else " and "
        features = joiner.join(("without " if neg else "") + name for name, neg in asks)
        return reply(f"Matching locations for {features} include {names}")
    return reply("Yes. " + names)


def daily_limit(data, req):
    """Compare the service limit, never infer an open slot from static capacity."""
    if not req.has("vehicles?") or not req.has("per day|in a day|ek (?:hi )?day|daily"):
        return None
    if not (raw := terms.values(data, "vehicles")):
        return None
    require(
        not req.has(
            "cost|price|parking|left|remaining|per hour|tomorrow|today|next day|scheduled|free|last week|time slot"
        )
    )
    limit = number(one(raw))
    require(limit >= 0 and int(limit) == limit)
    rows = data.rows("site")
    ix = Index()
    add_sites(ix, rows)
    hits, frame = ix.search(req, req.frame("catalog", "capacity"))
    names = [
        site_label(row)
        for i, row in enumerate(rows)
        if all(i in hits[k].values for k in hits.keys() & {"place", "city"}) and row.active()
    ]
    units = set()
    for r in data.rows("rule"):
        if not r.active() or not policy.current_rule(data, r):
            continue
        s = str(r.get("body") or "").casefold()
        if m := re.search(
            r"\b(\d+) vehicles?(?: are (?:serviced|accepted|handled|permitted|allowed))? per (garage|location|shop|site|branch|station) per day\b",
            s,
        ):
            require(number(m[1]) == limit)
            units.add(m[2])
    suffix = ""
    if units:
        suffix = " per " + one(units)
    if hits.keys() & {"place", "city"}:
        require(units)
        suffix = " at " + one(names)
    elif re.search(r"\b(?:in|at|near) (?!a day|one day)", req.q):
        raise Missing()
    phrase = f"The service limit is {qty(limit)} vehicles per day{suffix}."
    counts = re.findall(r"\b(\d+) vehicles?\b", req.q)
    if counts:
        n = number(one(counts))
        require(n > 0)
        comparison = "within" if n <= limit else "over"
        phrase += f" {qty(n)} is {comparison} that limit. A specific slot still needs confirmation."
    return reply(phrase), frame
