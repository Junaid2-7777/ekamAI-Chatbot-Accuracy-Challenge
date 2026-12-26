"""Public offerings, including normalized and denormalized catalogs."""

import re
from dataclasses import dataclass
from datetime import date, datetime

from support import grain, labels, period
from support.dialogue import Frame
from support.evidence import Missing, money, number, one, qty, reply, require, text
from support.language import Limit, Request, as_number, boundary, language_name, noun
from support.matching import Hit, Index
from support.reader import Data, Row


@dataclass(eq=False, slots=True)
class Offer:
    rows: tuple[Row, ...]  # leaf first, then the actual parent(s)

    rates: tuple[Row, ...] = ()
    at: date | datetime | None = None

    def for_role(self, role: str) -> Row | None:
        if role == "price" and self.rates:
            return period.quote(self.rates, self.at, self.rows)
        return next((row for row in self.rows if row.field(role)), None)

    def get(self, role: str):
        row = self.for_role(role)
        return row.get(role) if row else None

    def pick(self, *fields):
        return next((r.pick(*fields) for r in self.rows if r.has(*fields)), None)

    def active(self):
        return all(r.active() and period.window(r, self.at) for r in self.rows)

    def names(self) -> list[str]:
        names = []
        for r in reversed(self.rows):
            if r is not self.rows[0] and r.field("name") == "brand_name":
                continue
            value = r.get("name")
            if value is None and len(self.rows) == 1:
                value = r.get("code") or r.get("category")
            if value is not None and value not in names:
                value = text(value)
                if names and value.casefold().startswith(names[-1].casefold() + " "):
                    names.pop()
                names.append(value)
        if self.pick("edition_label", "edition_name") and (
            language := self.pick("language_code", "language_name", "language")
        ):
            names.append(text(language_name(language)))
        return names

    def describe(self, material=False):
        values = self.names()
        for attr in ("size", "colour", "material") if material else ("size", "colour"):
            value = self.get(attr)
            if value and str(value).casefold() not in " ".join(values).casefold():
                values.append(
                    text(value).replace("_", " ")
                    if attr == "size" and value == "one_size"
                    else text(value)
                )
        require(values)
        return labels.supplement(self, " ".join(values))

    def price(self):
        row = self.for_role("price") or self.for_role("original")
        require(row)
        if row.field("price") == "discounted_price" and row.get("price") is None:
            require(row.field("original") in {"unit_price", "price_per_unit", "price"})
            return row.amount("original")
        return row.amount("price" if row.field("price") else "original")

    def currency(self, data: Data):
        rows = (*self.rows, *([self.for_role("price")] if self.rates else []))
        return data.currency(*rows, role="price" if self.for_role("price") else "original")


def offerings(data: Data) -> list[Offer]:
    rows = data.rows("offer")
    parents = {
        e.parent
        for e in data.edges
        if data.shapes[e.child].kind == "offer"
        and e.child != e.parent
        and not grain.independent(data.shapes[e.child])
    }
    result = []
    for row in rows:
        if row.oid in parents:
            if row.pick("is_discontinued", "discontinued") is True and not data.related(
                row, "offer", parents=False
            ):
                result.append(Offer((row,)))
            continue
        chain = [row]
        for current in chain:
            for parent in data.related(current, "offer"):
                require(parent is not row)
                if parent not in chain:
                    chain.append(parent)
                    require(len(chain) <= 8)
        result.append(Offer(tuple(chain)))
    return result


def site_label(row: Row, city=True) -> str:
    name = (
        row.get("name")
        or row.get("location")
        or row.get("code")
        or row.pick(
            "lab",
            "branch_code",
            "store_code",
            "area_locality",
            "area",
            "locality",
            "site_id",
            "branch_id",
        )
    )
    s = text(name)
    area = row.pick(
        "area", "area_label", "area_locality", "neighborhood", "neighbourhood", "suburb", "district_name"
    )
    if area and str(area).casefold() not in s.casefold() and area != row.get("city"):
        s += f", {text(area)}"
    if city and (loc := row.get("city")) and str(loc).casefold() not in s.casefold():
        s += f" ({text(loc)})"
    return s


def add_sites(index: Index, sites: list[Row]):
    for i, r in enumerate(sites):
        for v in (
            r.get("name"),
            r.get("location"),
            r.get("code"),
            r.pick("lab", "branch_code", "store_code"),
        ):
            index.add(i, "place", v)
        index.add(i, "city", r.get("city"))
        for key in (
            "area",
            "area_label",
            "city_area",
            "area_locality",
            "locality",
            "neighborhood",
            "neighbourhood",
            "suburb",
            "district_name",
        ):
            if k := r.pick(key):
                index.add(i, "place", k)
                if r.get("name"):
                    index.add(i, "place", str(r.get("name")) + " " + str(k))
        for k, v in r.fields.items():
            if isinstance(v, bool) and k not in r.shape.candidates("enabled", "disabled"):
                index.add(i, "feature", k.removeprefix("has_").removeprefix("is_").replace("_", " "))


def add_offers(index: Index, offers: list[Offer], *, skip_label=None):
    from support.enrolment import LANGUAGE, MODE

    dog_beds = {
        o.for_role("name")
        for o in offers
        if o.for_role("name")
        and "bed" in str(o.get("name")).lower().split()
        and str(o.get("size")).casefold() in {"puppy", "dog"}
    }
    for i, o in enumerate(offers):
        if o.for_role("name") in dog_beds:
            index.add(i, "category", "dog bed", exact=True)
        for r in o.rows:
            # Only map explicit culinary names. Other oils may be sold for
            # hair, light, skin care or machines.
            if (
                r.has("sell_unit", "food_category", "food_type")
                and any(
                    name in " " + str(r.get("name") or "").casefold() + " "
                    for name in (
                        " sunflower oil ",
                        " edible oil ",
                        " refined vegetable oil ",
                        " canola oil ",
                        " rice bran oil ",
                    )
                )
                and not set(str(r.get("name")).casefold().split())
                & {"cosmetic", "hair", "lamp", "body", "massage", "skin"}
            ):
                index.add(i, "subject", "cooking oil", exact=True)
            if gender := r.pick("gender", "target_gender"):
                name = str(gender).casefold()
                if name in {"male", "men", "men's", "mens", "m"}:
                    for v in ("men", "male", "mens"):
                        index.add(i, "audience", v)
                elif name in {"female", "women", "women's", "womens", "f"}:
                    for v in ("women", "female", "womens"):
                        index.add(i, "audience", v)
            if r.has("variant_label") and (unit := r.pick("unit_name")):
                index.add(i, "pack_unit", unit, exact=True)
            if fit := r.pick("fit_type", "fit_name"):
                index.add(i, "fit", fit)
                index.add(i, "fit", f"{fit} fit")
            if rating := r.pick("season_rating"):
                index.add(i, "season", rating, exact=True)
            if r.pick("edition", "edition_number") is not None:
                index.add(i, "edition", f"edition {r.pick('edition', 'edition_number')}")
            for role in ("name", "code", "category", "brand", "size", "colour", "material"):
                if skip_label and skip_label(r, r.field(role)):
                    continue
                v = r.get(role)
                if v is not None:
                    if (
                        role == "name"
                        and r.field(role) in {"edition_label", "edition_name"}
                        and r.has("language_code", "pack_type", "is_supported")
                    ):
                        index.add(i, "edition", v, exact=True)
                        index.add(i, "edition", f"{v} edition", exact=True)
                        index.add(i, "format", r.pick("pack_type"), exact=True)
                    else:
                        index.add(i, "subject" if role == "name" else role, v)
                    if role == "size" and isinstance(v, str):
                        # An explicit size label may also carry a parenthesized weight.
                        # A bare "Medium" should match all such labels across families.
                        if m := re.fullmatch(
                            r"([a-zA-Z][a-zA-Z -]*)\s*[(]\s*\d+(?:\.\d+)?\s*(?:kg|g|ml|l|cm|inch)\s*[)]",
                            v,
                            re.I,
                        ):
                            index.add(i, "size", m[1].strip(), exact=True)
                    if role == "category" and str(v).casefold().endswith((" bag", " bags")):
                        index.add(i, "category", "bag")
            if r.field("capacity") and r.field("taken"):
                index.add(i, "mode", r.pick(*MODE), exact=True)
            for role, columns in {
                "level": (
                    "level",
                    "level_band",
                    "proficiency",
                    "skill_level",
                    "language_level",
                    "difficulty_level",
                    "course_level",
                    "experience_level",
                    "difficulty",
                ),
                "language": (*LANGUAGE, "language_code"),
                "region": (
                    "region",
                    "region_name",
                    "state_name",
                    "service_region",
                    "country",
                    "suburb",
                    "district_name",
                ),
            }.items():
                for key in columns:
                    if key in r.fields and isinstance(r.fields[key], str):
                        value = r.fields[key]
                        if key == "language_code" and language_name(value) != value:
                            index.add(i, role, language_name(value), exact=True)
                            if value.casefold() in {
                                "hi",
                                "or",
                                "as",
                                "it",
                                "de",
                                "is",
                                "no",
                                "me",
                                "at",
                            }:
                                continue
                        index.add(i, role, value)
            for key in (
                "flavour",
                "flavor",
                "style_name",
                "model_name",
                "capacity_label",
                "grade",
                "type_name",
            ):
                if key in r.fields:
                    index.add(i, "extra", r.fields[key])


@dataclass(slots=True)
class Search:
    db: Data
    req: Request
    offers: list[Offer]
    sites: list[Row]
    hits: dict[str, Hit]
    frame: Frame
    limit: Limit | None
    count: int

    @classmethod
    def bind(cls, data: Data, req: Request):
        offers = offerings(data)
        sites = data.rows("site")
        index = Index()
        add_sites(index, sites)
        add_offers(index, offers)
        # Explicit Boolean labels may overlap a product or category fragment.
        # Keep whole product titles viable, even when they contain the word.
        if req.has("care required|require care|requires care|need care|needs care") and any(
            o.rows[0].has("care_required", "requires_care", "needs_care") for o in offers
        ):
            for role in ("subject", "category"):
                index.exclude_fragments(role, ("care",))
        frame = req.frame("catalog", "list")
        if req.has(r"all (?:active |available )?(?:services|plans|memberships)") and not req.has(
            r"there|at that|at this|same|those|these|them|us (?:center|centre)|wahan"
        ):
            frame = Frame("catalog", req.operation or "list")
        # Starting a new list at a shop should not inherit the last product.
        # Keep explicit references to the earlier selection or an outlet.
        if (
            req.has("products|items|models")
            and req.has("which|what|list|show|how many")
            and not req.has(
                "those|these|them|such|same|other|similar|its|match|matching|of the|in this category|ones|instead"
            )
        ):
            slots = tuple((k, v) for k, v in frame.slots if k in {"match_city", "match_place"})
            frame = Frame("catalog", req.operation or "list", slots)
        expand = req.has(
            r"other (?:store\w*|branches|locations?|places?)|anywhere|where else|all (?:branches|stores)|aur kaha\w*|aur where"
        )
        previous = frame.get("match_place") or frame.get("match_city")
        drop = {"place", "city"} if expand else set()
        if (
            req.has(r"which (?:active )?(?:stores?|branches|shops?|locations?|outlets?)")
            and req.has("stock|available|carry|sell|have it|has it")
            and not req.has("among these|of these|of those")
        ):
            drop.add("place")
        hits, frame = index.search(req, frame, drop)
        frame = labels.constrain(offers, req, hits, frame)
        if (
            (
                (req.operation == "list" and req.has("do (?:you|u) have|have you got"))
                or (
                    req.operation == "count"
                    and req.has("how many.*(?:there|units|pieces)")
                    and not req.has("different|types|variants|products|models|categories|styles")
                )
            )
            and hits.keys() & {"city", "place"}
            and hits.keys() - {"city", "place", "feature"}
            and (data.rows("stock") or any(o.for_role("stock") for o in offers))
        ):
            frame = frame.switch("catalog", "stock")
        if (
            frame.operation == "stock"
            and previous
            and (current := hits.get("place") or hits.get("city"))
            and current.positions
            and current.utterance != previous
        ):
            frame = frame.edit(previous_place=previous)
        if (
            req.has("both|those two|dono")
            and req.has("stock|inventory|quantity|units|pieces|available|total")
            and (req.has("stock|inventory|quantity|units|pieces") or req.prior.operation == "stock")
            and not any(" | " in h.utterance for k, h in hits.items() if k not in {"place", "city"})
        ):
            # "Both" cannot be the last single store, or an implicit sum
            # across the entire database. Rebind exactly two user selectors.
            place = hits.get("place") or hits.get("city")
            if place and " | " in place.utterance:
                require(len(place.values) == 2)
            else:
                require(place and not place.positions and frame.get("previous_place") and previous)
                groups = []
                for v in [frame.get("previous_place"), previous]:
                    key = tuple(noun(t) for t in v.split())
                    matched = [m for role in ("place", "city") if (m := index._lookup(key, role))]
                    require(matched)
                    groups.append(one(set().union(*(m[3] for m in matched))))
                require(len(set(groups)) == 2)
                hits.pop("city", None)
                hits["place"] = Hit(
                    "place", previous + " | " + frame.get("previous_place"), frozenset(groups)
                )
            frame = frame.switch("catalog", "stock")
        if req.has(
            "total stock|total inventory|stock across|combined stock|total quantity|how many.*in stock"
        ):
            frame = frame.switch("catalog", "stock")
        if (
            req.operation == "stock"
            and req.has(
                "their prices|their rates|unke prices|unke rates|with prices|show prices|and prices|and the price|available .* prices"
            )
            and not req.has("how many|units left|how much stock")
        ):
            frame = frame.switch("catalog", "price")
        when = None
        if any(s.kind == "tariff" for s in data.shapes.values()):
            from support.timetable import date_expression, requested_date

            if req.has("now|current|currently|normal|today") or (
                any(h.positions for k, h in hits.items() if k in {"subject", "code", "category"})
                and not req.has("same|also|and|what about|how about")
            ):
                frame = frame.edit(rate_date=None)
            if expression := date_expression(req):
                frame = frame.edit(rate_date=expression)
            if frame.get("rate_date"):
                when = requested_date(req, Frame().edit(date=frame.get("rate_date")), data)
        period.attach(data, offers, when)
        limit = boundary(req.q)
        if req.has(
            r"\d+ (?:min|hour|weeks?|day|months?|kg|g|cm|years?|people|seat|passengers?|visitors?)"
        ):
            limit = None
        if limit:
            frame = frame.edit(comparison=limit.op, budget=limit.amount)
        elif frame.get("budget") and not req.has("any price|no budget|regardless"):
            limit = Limit(frame.get("comparison"), number(frame.get("budget")))
        positions = set().union(*(hit.positions for hit in hits.values()))
        count = 1
        for i, word in enumerate(req.parts):
            if i in positions or limit:
                continue
            if i + 1 < len(req.parts) and req.parts[i + 1] in {
                "kg",
                "g",
                "gb",
                "gsm",
                "mb",
                "inch",
                "inches",
                "cm",
                "rupee",
                "rs",
                "inr",
                "usd",
                "eur",
                "gbp",
                "kilo",
                "kilos",
                "litre",
                "litres",
                "liter",
                "liters",
                "meter",
                "metre",
                "km",
                "kwh",
                "min",
                "month",
                "months",
                "year",
                "years",
                "hour",
                "day",
                "week",
                "weeks",
            }:
                continue
            after = req.parts[i + 1] if i + 1 < len(req.parts) else ""
            before = req.parts[i - 1] if i else ""
            # Prices and measurements must not become multipliers. A new
            # quantity requires a purchase cue, not simply a nearby numeral.
            if before in {"rs", "rupee", "usd", "inr", "eur", "gbp"}:
                continue
            unit = after in {"copies", "packs", "pieces", "units", "bottles", "packets", "pcs"}
            buying = req.has("loon|le|leta|leti|lena|lene|kharidna|kharidta|buying")
            ordering = after == "order" and req.has("agar|if i") and req.has("total|kitna|price")
            intent = req.has("total|price|cost|kitna|amount|how much|pay") or buying
            value = as_number(word)
            if (
                word == "do"
                and (unit or ordering or i + 1 in positions or (buying and after in {"le", "loon"}))
                and intent
                and req.has("kitna|ka|ki|ke|loon|lena|hoga|hogi|hai")
            ):
                value = number(2)
            if value is not None and (
                (unit and intent)
                or ordering
                or (before in {"ke", "ki", "ka"} and after == "want" and intent)
                or (buying and after in {"le", "loon", "leta", "leti", "lena", "lene"})
                or (
                    i + 1 in positions
                    and intent
                    and before in {"main", "mujhe", "agar", "aur", "and", "need", "getting", "buying"}
                )
                or i == 0
                or req.parts[i - 1]
                in {"for", "buy", "buying", "want", "need", "of", "get", "order", "take"}
                or (before == "book" and intent and req.has("if i|if we"))
                or (
                    req.parts[i - 1] in {"aur", "and", "instead"}
                    and "size" in hits
                    and i + 1 in hits["size"].positions
                )
                or req.parts[max(0, i - 2) : i] == ("pick", "up")
                or (
                    i + 1 < len(req.parts)
                    and req.parts[i + 1] in {"units", "pieces", "pcs", "of", "items", "x", "quantity"}
                )
            ):
                require(1 <= value <= 100000 and value == int(value))
                require(not re.search(r"[₹$€£]\s*" + re.escape(word) + r"(?![\d,])", req.raw))
                count = int(value)
                frame = frame.edit(quantity=count)
                if (
                    frame.operation == "delivery_fee"
                    and not req.operation
                    and not req.has("shipping|delivery|freight|free")
                    and "size" in hits
                ):
                    frame = frame.switch("catalog", "total")
                break
        if frame.get("quantity"):
            count = int(frame.get("quantity"))
        if expand or (
            req.prior.operation == "stock"
            and hits.keys() & {"city", "place"}
            and req.has("kitna|in|mein|pe")
            and not req.has("price|rate|cost|how much|charge|fare|total|fee|which|where")
            and not any(h.positions for k, h in hits.items() if k not in {"city", "place"})
        ):
            frame = frame.switch("catalog", "stock")
        if (
            req.operation in {"phone", "hours"}
            and req.has("cost|prices?|how much|per day|fees?|cheapest|less than|budget")
            and not req.has("phone|telephone|contact|extension|opening|hours?|shut|close")
        ):
            frame = frame.switch("catalog", "minimum" if req.has("cheapest") else "price")
        if any(
            k in {"category", "subject", "code", "size", "extra", "level", "language", "region"}
            and h.positions
            for k, h in hits.items()
        ) and not req.has("those|these|them|same|that one|this one|there"):
            frame = frame.edit(
                ranked=None,
                filter_key=None,
                filter_value=None,
                flag_requirements=None,
                stock_bounds=None,
                stock_prices=None,
                stock_currency=None,
            )
        if frame.operation in {"minimum", "maximum"} and not req.has(
            "most guests|maximum capacity|highest capacity|maximum weight|longest|maximum kw|most seat"
        ):
            frame = frame.edit(ranked=frame.operation)
        if (
            frame.operation == "stock"
            and limit
            and not (hits.keys() & {"city", "place"})
            and req.has("available|availability")
            and not req.has("stock|inventory|qty|quantity|left|pair|units")
            and not req.has("is it|is that|does it")
        ):
            frame = frame.switch("catalog", "list")
        if frame.operation in {"duration", "weight", "size", "colour", "description", "age"}:
            if req.has("costlier|most expensive|pricier|costliest"):
                frame = frame.edit(ranked="maximum")
            if req.has("cheapest|cheaper|least expensive"):
                frame = frame.edit(ranked="minimum")
        if req.has(
            r"how many (?:total |different )?items|total (?:number|count) of items"
        ) and not req.has(r"in stock|units|left|available quantity|quantity|order|purchase"):
            frame = frame.switch("catalog", "count")
        elif frame.operation == "contents" and req.has("in stock") and req.has("which items|what items"):
            frame = frame.switch("catalog", "stock")
        search = cls(data, req, offers, sites, hits, frame, limit, count)
        grain.constrain(search)
        return search

    @property
    def subjects(self):
        return self.hits.keys() - {"place", "city", "feature"}

    def at_sites(self, offer):
        return list(dict.fromkeys(s for row in offer.rows for s in self.db.related(row, "site")))

    def describe(self, offer, *, material=False):
        title = offer.describe(material=material)
        if attached := self.at_sites(offer):
            site = one(attached)
            title += " at " + site_label(site)
            if not site.active():
                title += " (location inactive)"
        return title

    def select(self, *, omit=(), eligible=True, ordered=True):
        keys = self.subjects - set(omit)
        choices = [
            o
            for i, o in enumerate(self.offers)
            if all(i in self.hits[k].values for k in keys) and (not eligible or o.active())
        ]
        if self.hits.keys() & {"place", "city"}:
            sites = self.places()
            require(sites)
            if any(self.at_sites(o) for o in choices):
                require(all(self.at_sites(o) for o in choices))
                choices = [o for o in choices if one(self.at_sites(o)) in sites]
        # Repeat the user's previous ordering for references such as "its price".
        # Never promote the database row that won the last comparison to a saved slot.
        if (
            eligible
            and ordered
            and choices
            and self.frame.get("ranked") in {"minimum", "maximum"}
            and self.frame.operation not in {"minimum", "maximum"}
            and not self.req.has("all|each|every|other|instead|no budget|both")
            and self.req.has(
                "it|its|that|that one|this|the cheapest|least expensive|same|the most expensive|the costlier|the cheaper|uska|iska|those|price|how many|what about"
            )
        ):
            if self.limit:
                choices = [o for o in choices if self.limit.accepts(o.price())]
            require(choices and len({o.currency(self.db) for o in choices}) == 1)
            grain.comparable(choices)
            target = (min if self.frame.get("ranked") == "minimum" else max)(o.price() for o in choices)
            choices = [o for o in choices if o.price() == target]
        return choices

    def places(self):
        keys = self.hits.keys() & {"place", "city"}
        return [r for i, r in enumerate(self.sites) if all(i in self.hits[k].values for k in keys)]

    def ranked(self, choices: list[Offer]):
        require(choices)
        if self.limit or self.frame.operation in {"minimum", "maximum"}:
            require(len({o.currency(self.db) for o in choices}) == 1)
            grain.comparable(choices)
        if self.limit:
            choices = [o for o in choices if self.limit.accepts(o.price())]
        choices = sorted(choices, key=lambda o: (o.price(), o.describe()))
        if choices and self.frame.operation in {"minimum", "maximum"}:
            target = choices[-1 if self.frame.operation == "maximum" else 0].price()
            choices = [o for o in choices if o.price() == target]
        return choices

    def card(self, o: Offer, *, details=False):
        price = o.price()
        unit = o.currency(self.db)
        title = self.describe(
            o,
            material=(self.frame.operation == "list" or "material" in self.hits)
            and bool(o.get("material")),
        )
        value = f"{title} costs {money(price, unit)}"
        if period_unit := grain.billing_period(o):
            value += f" per {period_unit}"
        if self.req.has("category") and self.subjects & {"subject", "code"}:
            category = text(o.get("category")).replace("_", " ")
            value += f". Category {category}"
        if self.count > 1:
            quote = f"{title} costs {money(price, unit)} each. {self.count} × {money(price, unit)} = {money(price * self.count, unit)}"
            if o.rows[0].pick("stock_level") is not None:
                available = number(o.rows[0].pick("stock_level"))
                require(available >= 0)
                if available < self.count:
                    quote += (
                        f". Only {qty(available)} in stock, so that quantity is unavailable"
                        if available
                        else ". Currently unavailable (0 in stock)"
                    )
            return quote
        if details and o.for_role("original"):
            r = o.for_role("original")
            if o.for_role("price") and o.for_role("price") is not r:
                # A family-level base price is not a previous selling price
                # for a specific child size, edition or accessory.
                require(self.frame.operation != "discount")
                return value
            original = r.amount("original")
            require(r.currency("original") in {None, unit})
            if original > price:
                diff = original - price
                percentage = qty(round(diff * 100 / original, 1))
                value += f" (originally {money(original, unit)}, save {money(diff, unit)}, about {percentage}%)"
            elif self.frame.operation == "discount":
                # A base price may fill both roles. Equality then says
                # nothing about discounts, membership or other promotions.
                require(
                    original == price
                    and r.field("price")
                    and r.get("price") is not None
                    and r.field("price") != r.field("original")
                )
                value += " (no discount)"
        elif self.frame.operation == "discount":
            raise Missing()
        return value

    def catalog(self):
        if self.req.has("can i book|can i reserve|can you book|book for me|can we book|book now"):
            raise Missing()
        if self.req.has("on sale|sale price|discounted") and self.frame.operation != "discount":
            require(
                all(
                    o.for_role("original") and o.price() < o.for_role("original").amount("original")
                    for o in self.select()
                )
            )
        require(
            self.subjects
            or (
                self.req.has(
                    r"courses?|products?|classes|items?|plans?|packages?|services?|options?|choices?|everything"
                )
                and (self.limit or self.frame.operation in {"minimum", "maximum", "list", "count"})
            )
        )
        all_matches = self.select(eligible=False)
        eligible = self.select()
        if all_matches and not eligible:
            categories = {o.get("category") for o in all_matches}
            materials = {o.get("material") for o in all_matches}
            names = sorted(set(" ".join(o.names()) for o in all_matches))
            require(1 <= len(names) <= 5)
            status = "currently unavailable"
            if all(
                any(
                    str(r.get("state")).casefold() == "discontinued"
                    or r.pick("is_discontinued", "discontinued") is True
                    for r in o.rows
                )
                for o in all_matches
            ):
                status = "discontinued"
            alternatives = sorted(
                {
                    " ".join(o.names())
                    for o in self.offers
                    if o.get("category") in categories and o.get("material") in materials and o.active()
                }
                - set(names)
            )
            result = f"{', '.join(names)} is {status}."
            if (
                len(all_matches) == 1
                and self.frame.operation == "price"
                and self.req.has("cost|price|rate|how much|kitna")
                and not self.req.has("future|when|will|tax|including|discount|after|before")
                and not self.limit
            ):
                option = one(all_matches)
                if (
                    option.for_role("price")
                    or option.rows[0].has("nominal_price", "list_price", "unit_price")
                ) and not option.rates:
                    result += f" Its listed price is {money(option.price(), option.currency(self.db))}."
            if (
                alternatives
                and len(alternatives) <= 5
                and None not in materials
                and None not in categories
            ):
                result += (
                    f" Similar {text(next(iter(materials)))} options include {', '.join(alternatives)}."
                )
            return reply(result)
        if not all_matches and "colour" in self.hits and len(self.subjects) > 1:
            other = self.select(omit={"colour"})
            require(other and all(o.get("colour") for o in other))
            cards = [self.card(o) for o in self.ranked(other)]
            require(cards)
            return reply(
                f"No matching option in {text(self.hits['colour'].utterance)}. " + ". ".join(cards)
            )
        require(eligible)
        choices = (
            eligible if self.frame.operation == "count" and not self.limit else self.ranked(eligible)
        )
        if not choices and self.limit:
            return reply("None of the matching options meets that price limit.")
        op = self.frame.operation
        if op == "count":
            if self.req.has(
                r"products?|classes|types?|dishes|services|workshops|plans|courses|titles|models|styles"
            ) and not self.req.has(r"variants?|options?|sizes?|prices?|flavou?rs?"):
                entities = {o.for_role("name") for o in choices}
                require(None not in entities)
                return reply(f"There are {len(entities)} matching options.")
            return reply(f"There are {len(choices)} matching options.")
        require(op in {"price", "total", "minimum", "maximum", "list", "discount", "stock"})
        cards = [
            self.card(o, details=op in {"price", "discount"} and len(choices) <= 5) for o in choices
        ]
        require(cards and len(set(cards)) == len(cards))
        prefix = {"minimum": "Lowest price. ", "maximum": "Highest price. "}.get(op, "")
        return reply(prefix + ". ".join(cards))

    def locations(self):
        from support.locations import location

        return location(self)
