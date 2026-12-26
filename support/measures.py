"""Public scalar attributes and group comparisons at the table holding the fact."""

import re
from dataclasses import dataclass

from support import relevance
from support.evidence import clock, date_label, money, number, qty, reply, require, text
from support.language import as_number, noun
from support.market import Search
from support.matching import Hit


@dataclass(frozen=True)
class Attribute:
    request: str
    keys: str
    description: str
    kind: str = "number"
    unit: str = ""


_FACTS = {
    "credits": Attribute(
        r"credits?|class passes",
        "credits class_credits session_credits credit_count no_of_credits credits_included included_credits",
        "credit count",
    ),
    "slots": Attribute(
        r"daily slots?|slots? per day|maximum slots?",
        "max_daily_slots max_slots_per_day daily_slot_limit",
        "daily limit",
        unit="slot",
    ),
    "edition": Attribute(
        r"edition|which print|edition number",
        "edition edition_number book_edition edition_name print_edition",
        "edition",
        "text",
    ),
    "power": Attribute(
        r"kw|kilowatts?|maximum power|max power|power rating",
        "max_kw max_power_kw rated_kw rated_power_kw max_output_kw power_kw capacity_kw",
        "maximum power",
        unit="kW",
    ),
    "sessions": Attribute(
        r"(?:number of|how many|total|kitna) (?:class )?(?:sessions?|lessons?|classes|meetings?|lectures?)|session count",
        "session_count sessions number_of_sessions total_sessions num_sessions class_count lesson_count lecture_count classes_count total_classes no_of_sessions",
        "session count",
    ),
    "nights": Attribute(
        r"(?:how many|number of|total|of|kitna) nights?|nights? (?:long|included)|night count",
        "nights duration_nights no_of_nights tour_nights night_count total_nights length_nights",
        "duration",
        unit="night",
    ),
    "days": Attribute(
        r"(?:how many|number of|total|kitna) day(?: long)?|length in day",
        "duration_days total_days no_of_days days day_count trip_days days_count",
        "duration",
        unit="day",
    ),
    "min_adults": Attribute(
        r"min(?:imum)? (?:number of )?(?:requirement of (?:\w+) )?(?:\d+ )?adults?|how many adults (?:are )?required|at least how many adults",
        "min_adults minimum_adults min_adult_count min_adults_required minimum_adult_count",
        "minimum number of adults",
    ),
    "minimum": Attribute(
        r"minimum (?:group size|guests|people|participants)|minimum number of (?:people|guests|participants)",
        "minimum_guests min_guests min_people min_persons min_participants min_group_size",
        "minimum group size",
    ),
    "limit": Attribute(
        r"maximum declared value|max declared value|coverage limit|declared value limit|how much (?:does .*cover|coverage|is covered)|up to what value",
        "max_declared_value coverage_limit max_coverage coverage_amount insured_limit max_insured_amount insured_value_limit",
        "maximum covered value",
        "money",
    ),
    "kg": Attribute(
        r"(?:maximum|max|limit on|allowed|maximum permitted|highest) weight|weight limit|how (?:heavy can|many kg)|weight allowed",
        "max_weight_kg weight_limit_kg max_kg allowed_weight_kg maximum_weight_kg weight_capacity_kg",
        "weight limit",
        unit="kg",
    ),
    "km": Attribute(
        r"range in km|how far|distance|how many (?:km|kilomet\w*)",
        "distance_km range_km length_km max_distance_km route_length_km",
        "distance",
        unit="km",
    ),
    "delivery": Attribute(
        r"estimated delivery|delivery time|delivery day|how long .*deliver|how many day .*deliver",
        "estimated_delivery_days delivery_days delivery_time_days expected_days transit_days delivery_duration_days",
        "estimated delivery time",
        unit="day",
    ),
    "percentage": Attribute(
        r"surcharge|additional percentage",
        "surcharge_pct surcharge_percent surcharge_percentage",
        "surcharge",
        unit="%",
    ),
    "base": Attribute(
        r"base (?:rate|charge|fare|cost|fee|price)",
        "base_rate base_fee base_charge base_price base_cost base_fare base_tariff",
        "base rate",
        "money",
    ),
    "level": Attribute(
        r"(?:which|what) (?:is the )?(?:difficulty|level|skill level|language level)|difficulty level",
        "level level_band ability_level difficulty skill_level difficulty_level",
        "level",
        "text",
    ),
    "language": Attribute(
        r"(?:which|what) language|language of|in which language|language used",
        "language language_name language_code language_medium medium_of_instruction",
        "language",
        "text",
    ),
    "genre": Attribute(r"genre|type of movie", "genre genre_name movie_genre", "genre", "text"),
    "rating": Attribute(
        r"age rating|certification|rated|film rating",
        "certification age_rating classification movie_rating age_classification",
        "rating",
        "text",
    ),
    "region": Attribute(
        r"(?:which|what) (?:region|state|zone)|region of|state of",
        "region state region_name district province service_region",
        "region",
        "text",
    ),
    "returns": Attribute(
        r"return date|when .*return|return on|date of return",
        "return_date arrives_back return_on returns_on return_at",
        "return date",
        "date",
    ),
    "departs": Attribute(
        r"(?:time|when).*depart|departure time|what time.*leave|departs? at",
        "depart_time departure_time departure_at departs_at dep_time",
        "departure time",
        "time",
    ),
    "departure": Attribute(
        r"date.*depart|departure date|day .*leave",
        "depart_date departure_date departure_day leaves_on",
        "departure date",
        "date",
    ),
    "time": Attribute(
        r"(?:what|which) time|when.*class|timing|class time|session time",
        "class_time session_time lesson_time batch_time meeting_time",
        "class time",
        "time",
    ),
    "valid": Attribute(
        r"(?:when|how long).*valid|valid (?:until|through|till)|expir\w*",
        "valid_until valid_through valid_to expires_on expiry_date end_date",
        "valid through",
        "date",
    ),
    "released": Attribute(
        r"release date|released|when .*launched",
        "release_date released_on launch_date launched_on",
        "release date",
        "date",
    ),
    "wheel": Attribute(
        r"wheel size|what size (?:is the wheel|wheels)",
        "wheel_size_inch wheel_size_inches wheel_diameter_in",
        "wheel size",
        unit="inch",
    ),
    "pages": Attribute(
        r"how many pages|page count|number of pages",
        "pages page_count number_of_pages no_of_pages",
        "page count",
    ),
    "width": Attribute(r"how wide|width", "width_cm", "width", unit="cm"),
    "height": Attribute(r"how tall|height", "height_cm", "height", unit="cm"),
    "length": Attribute(r"(?:what|which) length|how long in cm", "length_cm", "length", unit="cm"),
    "replacement": Attribute(
        r"replacement (?:cost|value)|cost to replace",
        "replacement_value replacement_cost insured_replacement_value",
        "replacement value",
        "money",
    ),
    "deposit": Attribute(
        r"deposit|security fee",
        "deposit security_deposit refundable_deposit deposit_amount booking_deposit deposit_fee",
        "deposit",
        "money",
    ),
}


def matches(req):
    return [k for k, f in _FACTS.items() if req.has(f.request)]


def available(data, req):
    keys = {f for k in matches(req) for f in _FACTS[k].keys.split()}
    return keys and any(s.kind == "offer" and keys.intersection(s.fields) for s in data.shapes.values())


def _scope(search, *fields, extra=""):
    """Resolve qualifiers at the same grain as the measurement."""
    words = set(extra.split()) | {
        "tour",
        "trip",
        "tell",
        "does",
        "last",
        "accepted",
        "allow",
        "allows",
        "require",
        "requires",
        "time",
        "long",
        "permitted",
        "count",
        "requirement",
        "at",
        "least",
        "duration",
        "minimum",
        "maximum",
        "required",
        "total",
        "takes",
        "take",
        "listed",
    }
    for k in fields:
        fact = _FACTS[k]
        words.update(fact.description.split())
        words.update(fact.keys.replace("_", " ").split())
        words.update(re.findall(r"[a-z]{3,}", fact.request))
    relevance.check(search, {noun(v) for v in words})
    if search.hits.keys() & {"place", "city"}:
        require(all(search.at_sites(o) for o in search.select()))


def _key(o, fact):
    for row in o.rows:
        for k in fact.keys.split():
            suffixes = (
                ("", "_inr", "_paise", "_paisa", "_cents", "_usd", "_gbp", "_eur", "_rs")
                if fact.kind == "money"
                else ("",)
            )
            for suffix in suffixes:
                if k + suffix in row.fields:
                    return row, k + suffix
    return None


def _read(search, o, fact):
    row, k = _key(o, fact)
    v = row.fields[k]
    if fact.kind == "text":
        return text(v)
    if fact.kind == "date":
        from support.policy import local_date

        return date_label(local_date(search.db, v))
    if fact.kind == "time":
        return clock(v)
    x = number(v)
    require(x >= 0)
    if fact.kind == "money":
        from support.ledger import currency_of

        return money(
            x / 100 if k.endswith(("_paise", "_paisa", "_cents")) else x, currency_of(search.db, row, k)
        )
    unit = fact.unit
    if unit in {"night", "day", "inch", "slot"} and x != 1:
        unit += "es" if unit == "inch" else "s"
    return qty(x) + ((" " if unit != "%" else "") + unit if unit else "")


def filter_rows(search: Search, indices):
    search.hits["constraint"] = Hit("constraint", "", frozenset(indices))


def _narrow(search):
    req = search.req
    frame = search.frame
    found = re.search(
        r"\b(?:min(?:imum)? (?:requirement of |of )?|(?:require|requires|needs?) (?:at least )?)(\w+) (adults?|people|guests?|participants?)\b",
        req.q,
    )
    if found and (v := as_number(found[1])) is not None:
        frame = frame.edit(
            filter_key="min_adults" if found[2].startswith("adult") else "minimum",
            filter_value=v,
            quantity=None,
        )
        search.count = 1
    if req.has(
        "most (?:guests|people|users|participants|visitors)|highest capacity|largest capacity|fits the most|holds the most|maximum number of guests"
    ):
        frame = frame.edit(filter_key="largest", filter_value=None)
    if frame.get("filter_key") == "largest":
        _scope(
            search,
            extra="guests people users participants visitors highest largest capacity hold holds fits accommodates",
        )
        choices = search.select()
        if search.limit:
            choices = [o for o in choices if search.limit.accepts(o.price())]
        require(choices and all(o.get("capacity") is not None for o in choices))
        cap = max(number(o.get("capacity")) for o in choices)
        active = [o for o in choices if number(o.get("capacity")) == cap]
        filter_rows(search, [i for i, o in enumerate(search.offers) if o in active])
        search.frame = frame
        if req.has("guest|guests|people|capacity|visitors|users|participants|most"):
            return reply(
                ". ".join(f"{search.describe(o)} accommodates up to {qty(cap)} people" for o in active)
            )
    elif key := frame.get("filter_key"):
        fact = _FACTS[key]
        n = number(frame.get("filter_value"))
        selected = set(search.select())
        require(selected and all(_key(o, fact) for o in selected))
        indices = []
        for i, o in enumerate(search.offers):
            if o in selected:
                row, k = _key(o, fact)
                if number(row.fields[k]) == n:
                    indices.append(i)
        filter_rows(search, indices)
        if not indices:
            _scope(search, key)
            return reply(f"No matching option has a {fact.description} of {qty(n)}")
    search.frame = frame
    return None


def _booked(search):
    req = search.req
    if not req.has(
        r"seat (?:are )?(?:already )?(?:taken|filled|booked|occupied|reserved)|(?:taken|filled|booked|reserved|occupied) seat|how many.*enrolled"
    ):
        return None
    if not search.subjects and not req.has("all|total|every|scheduled|across"):
        return None
    if not any(o.for_role("taken") for o in search.offers):
        return None
    states = [k for k in ("scheduled", "open", "completed", "active", "cancelled", "full") if req.has(k)]
    require(len(states) <= 1)
    status = states[0] if states else None
    _scope(
        search,
        extra="booked taken reserved occupied already filled scheduled open active completed cancelled full enrolled altogether",
    )
    groups = {}
    for o in search.select(eligible=status in {None, "active"}):
        row = o.for_role("taken")
        if not row:
            require(not search.subjects)
            continue
        if status and status != "active":
            require(row.get("state"))
            if str(row.get("state")).strip().casefold() != status:
                continue
        n = number(row.get("taken"))
        require(n >= 0 and n == int(n))
        if row.get("capacity") is not None:
            require(n <= number(row.get("capacity")))
        groups[row] = n
    require(groups)
    if req.has("total|across|combined|altogether|all"):
        require(len({r.oid for r in groups}) == 1)
        return reply(
            f"{qty(sum(groups.values()))} seats are taken across {len(groups)} {status + ' ' if status else ''}entries"
        )
    return reply(
        ". ".join(
            f"{text(r.get('code') or r.get('name'))} has {qty(n)} seats taken" for r, n in groups.items()
        )
    )


def scalar(search: Search):
    if result := _narrow(search):
        return result
    if result := _booked(search):
        return result
    req = search.req
    fields = matches(req)
    if not fields or (not search.subjects and not req.has("which|all|list|show|how many")):
        return None
    if (
        "genre" in fields
        and "category" in search.hits
        and req.has("available|availability|borrow|stock")
    ):
        fields.remove("genre")
    if "base" in fields and req.has(
        "per|kg|g|surcharge|adult|child|screen|show|session|ticket|seat|guest|unit|including"
    ):
        fields.remove("base")
    if "delivery" in fields and "days" in fields:
        fields.remove("days")
    if "time" in fields and (len(fields) > 1 or req.operation in {"start", "end"}):
        fields.remove("time")
    if not fields:
        return None
    if not any(_key(o, _FACTS[k]) for k in fields for o in search.offers):
        return None
    _scope(search, *fields, extra="pass together plus" if "credits" in fields else "")
    options = search.select()
    if not options:
        return None
    if (
        search.limit
        and req.has("cost|fee|under|less than|price|budget|within")
        and not req.has("hour|minute|kg|year|adult|session|night|day")
    ):
        options = [o for o in options if search.limit.accepts(o.price())]
    if not search.subjects:
        options = [o for o in options if all(_key(o, _FACTS[k]) for k in fields)]
    require(options and len(fields) <= 3)
    require(all(_key(o, _FACTS[k]) for o in options for k in fields))
    # Do not answer a comparison or unsupported filter by listing unfiltered values.
    require(
        not req.has(
            "more than|over|above|under|below|between|apart from|without|except|less than|at least|at most"
        )
        or (search.limit and req.has("price|fee|cost|budget"))
    )
    if "base" in fields and search.count > 1:
        require(fields == ["base"] and len(options) == 1 and req.has("total|how much|cost"))
        item = options[0]
        row, key = _key(item, _FACTS["base"])
        from support.ledger import currency_of

        rate = number(row.pick(key))
        require(rate >= 0)
        if key.endswith(("_paise", "_paisa", "_cents")):
            rate /= 100
        cur = currency_of(search.db, row, key)
        return reply(
            f"{item.describe()}. {search.count} × {money(rate, cur)} = {money(rate * search.count, cur)} base cost"
        )
    if fields == ["credits"] and req.has("total|sum|combined|together|plus"):
        items = {}
        for o in options:
            r, key = _key(o, _FACTS["credits"])
            n = number(r.fields[key])
            require(n >= 0 and n == int(n))
            items[r] = (n, text(r.get("name")))
        require(
            search.count == 1
            and not any(
                (as_number(v) or 0) > 1
                for i, v in enumerate(req.parts)
                if not any(i in h.positions for h in search.hits.values())
            )
        )
        total = sum(n for n, _ in items.values())
        detail = " plus ".join(f"{name} ({qty(n)})" for n, name in sorted(items.values()))
        return reply(f"{detail} gives {qty(total)} credits in total")
    lines = set()
    for o in options:
        title = o.describe()
        if (
            (row := _key(o, _FACTS[fields[0]])[0])
            and row.get("code")
            and row is o.rows[0]
            and len(o.rows) > 1
        ):
            title += f" ({text(row.get('code'))})"
        details = []
        for k in fields:
            fact = _FACTS[k]
            val = _read(search, o, fact)
            if k == "min_adults":
                details.append(f"requires at least {val} adult" + ("" if val == "1" else "s"))
            elif k == "sessions":
                details.append(f"includes {val} session" + ("" if val == "1" else "s"))
            elif k in {"nights", "days"}:
                details.append(f"lasts {val}")
            elif k == "departs":
                details.append(f"departs at {val}")
            elif k in {"departure", "returns", "released", "valid"}:
                verb = {
                    "departure": "departs on",
                    "returns": "returns on",
                    "released": "has a release date of",
                    "valid": "is valid through",
                }[k]
                details.append(f"{verb} {val}")
            else:
                article = "an" if fact.description[0] in "aeiou" else "a"
                details.append(f"has {article} {fact.description} of {val}")
        lines.add(f"{title} " + " and ".join(details))
    return reply(". ".join(sorted(lines)))
