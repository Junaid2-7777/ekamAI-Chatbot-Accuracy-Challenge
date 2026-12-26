"""Turn coordinator. Only validated facts or explicit user constraints can affect follow-ups."""

from support import (
    activity,
    admissions,
    aftercare,
    allowances,
    amendments,
    assets,
    attributes,
    benefits,
    bulk,
    capacity,
    checkout,
    city_rates,
    comparison,
    compatibility,
    conditions,
    courier,
    crossings,
    delivery,
    dispatch,
    editions,
    enrolment,
    excursions,
    extras,
    faq,
    hire,
    labels,
    locations,
    measures,
    menu,
    merchandise,
    options,
    order_items,
    outlets,
    packs,
    policy,
    portions,
    pricebook,
    programs,
    promotions,
    qualifiers,
    rate_cards,
    rates,
    receipt,
    relevance,
    rental_stock,
    repairs,
    retail,
    rides,
    screenings,
    service_rates,
    settlements,
    showings,
    staffing,
    statement,
    stays,
    stock_filters,
    stockcells,
    subscriptions,
    terms,
    thresholds,
    tickets,
    timetable,
    units,
    venues,
    workshops,
)
from support.contracts import REFER, Reply
from support.dialogue import EMPTY, Frame, after_miss, unbound_follow_up
from support.evidence import Missing
from support.language import (
    Request,
    arithmetic_follow_up,
    blocked,
    guest_policy,
    mobile_product,
    parse,
    public_directory,
)
from support.market import Search
from support.reader import Data, Projection
from support.records import PrivateSubject, Purchase, check_subject, line_scope, references
from support.sources import Registry, Session, Source
from support.stock import availability, shop_offers, stock_required


async def answer(conn, cat, req: Request) -> tuple[Reply, Frame]:
    if unbound_follow_up(req):
        raise Missing()
    data = Data(cat)
    if arithmetic_follow_up(req.raw):
        if req.prior.topic != "record":
            raise Missing()
        check_subject(req)
        expr = comparison.expression(req, references(req))
        if not expr:
            raise Missing()
        return await comparison.compare(conn, data, req, expr)
    if public_directory(req.q):
        await data.public(conn, offers=False)
        return locations.directory(data, req)
    if guest_policy(req.q):
        await data.public(conn, offers=False)
        return faq.guest(data, req), Frame("policy", "guest")
    if key := conditions.topic(req):
        await data.public(conn, offers=False)
        if general := conditions.general(data, req, key):
            return general
    refs = references(req)
    if mobile_product(req.q):
        # A model-price exception to the contact guard can read only a
        # positive match on the public product catalogue.
        if not repairs.supported(data):
            raise PrivateSubject()
        await data.public(conn)
        if result := repairs.handset(data, req):
            return result
        raise PrivateSubject()
    if repairs.supported(data):
        refs = repairs.references(req, refs)
    if refs and workshops.supported(data) and workshops.public_code(req):
        refs = ()
    if not refs and order_items.historical(req):
        raise Missing()
    # A promised date cannot certify arrival, an exact future date or the
    # cause of a delay. Generic returns rules do not establish restocking.
    if req.has(r"actually|for sure|guaranteed|definitely") and req.has(
        r"pahunchega|pahunchegi|aayega|milegi|reach karega|deliver hoga|will.*(?:reach|arrive|delivered)"
    ):
        raise Missing()
    if (
        req.has("why|kyun|kis wajah")
        and req.has(r"late|delayed?|delay|postponed|arrived|stuck|missing")
        and not req.has("late fee|late charge")
    ):
        raise Missing()
    if (
        req.has("stock|restock|restocked")
        and req.has("wapas|back|phir|dobara|again|restock|restocked")
        and req.has("next|when|kab|aayega|aayegi|jayega|will|ho jayega")
    ):
        raise Missing()
    # A closure or a refund clause cannot establish a future operating date.
    if not refs and (
        (
            req.has(
                r"reopens?|reopening|open again|back in service|running again|khulega phir|dobara khulega|phir kab"
            )
            and req.has("when|date|will|kab|next|expected")
        )
        or (
            req.has(
                r"be rescheduled|rescheduled for|be rebooked|resuming|resume again|reschedule(?:d)? (?:in|on|hogi|hoga)"
            )
            and req.has(r"when|will|date|kab|next|cancelled|canceled|hogi|hoga")
            and not req.has("how|policy|rule|can i|how long before")
        )
    ):
        raise Missing()
    if not refs and amendments.question(req):
        await data.public(conn, offers=False)
        if result := amendments.quoted_fee(data, req) or amendments.deadline(data, req):
            return result
        if req.has("was there|was it|has it|were there|did i|recorded|what fee|i paid"):
            raise Missing()
    if excursions.group_question(req):
        if refs:
            raise Missing()
        await data.public(conn, offers=False)
        return excursions.groups(data, req)
    if (
        not refs
        and req.has("install?ments?|emis?")
        and req.has(
            r"(?:first|second|third|fourth|last|next|pehl[ai]|doosr[ai]|teesr[ai]|\d+(?:st|nd|rd|th)) (?:install?ment|emi)|already paid|did i pay|kab due|pay ho gay[ai]"
        )
        and not req.has("can i|policy|when do i|do you|rule|typically|generally|how do")
    ):
        raise Missing()
    if not refs and (public_promo := await promotions.public(conn, data, req)):
        return public_promo
    if not refs and benefits.requested(req):
        await data.public(conn, offers=False)
        return benefits.match(data, req), Frame("policy", "discount")
    if not refs and (roles := terms.requested(req)):
        await data.load(conn, [Projection(s) for s in data.shapes.values() if s.kind == "setting"])
        if found := terms.answer(data, roles, req):
            return found
    if any(s.kind == "line" for s in data.shapes.values()) and (scope := line_scope(req, refs)):
        check_subject(req)
        await data.records(conn, (scope,))
        if data.rows("order"):
            refs = (scope,)
    if any(s.kind in {"order", "event"} for s in data.shapes.values()) and (
        expr := comparison.expression(req, refs)
    ):
        check_subject(req)
        return await comparison.compare(conn, data, req, expr)
    if refs and any(s.kind in {"order", "event"} for s in data.shapes.values()):
        if len(refs) == 1 and (line_query := receipt.named_units(req, refs[0])):
            await data.public(conn)
            if not receipt.public_product(data, line_query[1]):
                raise PrivateSubject()
            check_subject(req, catalog_quantity=True)
            order = await Purchase.bind(conn, data, req, refs)
            return await receipt.quantity_for_product(conn, order, *line_query), order.frame
        check_subject(req)
        order = await Purchase.bind(conn, data, req, refs)
        await data.public(
            conn,
            trip=crossings.supported(data),
            offers=extras.comparing(req)
            or len(req.codes) > 1
            or activity.needs_catalog(req)
            or order_items.requested(req)
            or receipt.counted_product(req) is not None
            or statement.requested(data, order.header, req)
            or promotions.requested(req)
            or req.has("batch|course|class|plan")
            or bulk.supported(data)
            or aftercare.line_request(data, req)
            or menu.supported(data)
            or delivery.supported(data)
            or courier.supported(data)
            or screenings.supported(data)
            or repairs.supported(data)
            or workshops.supported(data)
            or rental_stock.supported(data)
            or settlements.work(data, req)
            or (service_rates.supports(data) and req.has("itemi[zs]ed|breakdown"))
            or req.has("per day|daily rate")
            or order.frame.operation in {"contents", "warranty", "return", "assembly"},
        )
        if extras.comparing(req):
            return extras.compare(order), order.frame
        return await order.resolve(conn), order.frame
    if (
        req.has(r"vehicles?|cars?")
        and req.has("today|kal|tomorrow|on .*day|next week")
        and req.has("bring|book|available|slot")
    ):
        raise Missing()
    if (
        req.operation == "refund"
        and req.has(
            "and any refunds?|my refund|it refunded|was there|how much was refunded|refund process hua|refund kitna aaya|refund (?:mila|mili|aaya|hua|mil gaya)|refund amount|refund status|any refunds? on (?:it|that|this)"
        )
        and not req.has(r"polic\w*|rules?|conditions?|if i|can i|usually|general|what happens.*if")
    ):
        raise Missing()
    if not refs and rate_cards.supported(data):
        await data.public(conn)
        if result := rate_cards.resolve(data, req):
            return result
    if venues.supported(data):
        await data.public(conn)
        if found := venues.resolve(data, req):
            return found
    if courier.supported(data):
        await data.public(conn)
        if freight := courier.resolve(data, req):
            return freight
    if delivery.supported(data):
        await data.public(conn)
        if result := delivery.public(data, req):
            return result
    if repairs.supported(data):
        await data.public(conn)
        if repair := repairs.resolve(data, req):
            return repair
    if tickets.supported(data):
        await data.public(conn)
        if result := tickets.answer(data, req):
            return result
    if programs.supported(data) and programs.question(req):
        await data.public(conn)
        if result := programs.answer(data, req):
            return result
    if workshops.supported(data):
        await data.public(conn)
        if selected := workshops.resolve(data, req):
            return selected
    if rides.supported(data):
        await data.public(conn, stock=True, trip=True)
        if ride := rides.resolve(data, req):
            return ride
    if screenings.supported(data):
        await data.public(conn)
        if schedule := screenings.resolve(data, req):
            return schedule
    if rental_stock.supported(data):
        await data.public(conn, stock=True)
        if option := rental_stock.answer(data, req):
            return option
    if city_rates.supported(data) and not refs:
        await data.public(conn)
        if offer := city_rates.quote(data, req):
            return offer
    if menu.supported(data):
        await data.public(conn)
        if option := menu.quote(data, req):
            return option
    if admissions.supported(data):
        await data.public(conn, stock=True)
        if choices := admissions.resolve(data, req):
            return choices
    if (
        faq.prioritized(req) or (req.operation == "custom" and req.has("return|refund|exchange"))
    ) and not (
        stays.supported(data) and req.has("extra beds?") and req.has(r"\d+ (?:guests?|people|adults?)")
    ):
        await data.public(conn, offers=False)
        if found := faq.candidate(data, req):
            return found, Frame("policy", req.operation)
    public_field = req.operation in {"return", "launch", "delivery_time"} and measures.available(
        data, req
    )
    if not public_field and req.operation in {
        "custom",
        "launch",
        "delivery_time",
        "return",
        "refund",
        "cancel",
    }:
        await data.public(conn, offers=False)
        if req.operation == "refund":
            return policy.full_refund(data, req), Frame("policy", req.operation)
        return policy.general(data, req), Frame("policy", req.operation)
    if crossings.supported(data):
        await data.public(conn, trip=True)
        if sailing := crossings.resolve(data, req):
            return sailing
    if any(s.kind in {"fleet", "run"} for s in data.shapes.values()):
        await data.public(conn, trip=True)
        if transit := dispatch.answer(data, req):
            return transit
    if excursions.supported(data):
        await data.public(conn, trip=True)
        if result := excursions.resolve(data, req):
            return result
    if any(s.kind == "trip" for s in data.shapes.values()) and req.operation not in {"hours", "phone"}:
        await data.public(conn, offers=False, trip=True)
        return timetable.journey(data, req)
    quantities = stock_filters.requested(req)
    stock = (
        quantities
        or req.operation == "stock"
        or req.prior.operation == "stock"
        or req.prior.get("stock_filter")
        or req.has(
            "stock|inventory|remaining quantity|do (?:you|u) have|have you got|how many.*(?:there|units|pieces)"
        )
    )
    await data.public(
        conn,
        stock=stock
        or (editions.known(data) and req.prior.topic == "catalog" and req.has("it|there|available|in"))
        or stockcells.supports(data)
        or retail.supports(data)
        or packs.supports(data)
        or pricebook.has_local_rates(data),
    )
    if (
        (req.operation == "hours" or req.has("opens?|closes?|opening|closing|khulta|band hota"))
        and not data.rows("site")
        and (hours := terms.hours(data, req))
    ):
        return hours
    if quantities and any(
        s.kind == "stock" or (s.kind == "offer" and s.candidates("stock")) for s in data.shapes.values()
    ):
        search = Search.bind(data, req)
        return stock_filters.quantities(search), search.frame
    if calculation := service_rates.quote(data, req):
        return calculation
    if fee := thresholds.tier(data, req):
        return fee
    if accessory := compatibility.resolve(data, req):
        return accessory
    if discount := promotions.quote(data, req):
        return discount
    if estimate := checkout.quote(data, req):
        return estimate
    if count := staffing.answer(data, req):
        return count
    if offer := bulk.public(data, req):
        return offer
    if result := merchandise.quote(data, req):
        return result
    if retail_price := retail.answer(data, req):
        return retail_price
    if limit := locations.daily_limit(data, req):
        return limit
    if stay := stays.answer(data, req):
        return stay
    if service := outlets.quote(data, req):
        return service
    if quoted := portions.quote(data, req):
        return quoted
    if plans := subscriptions.plans(data, req):
        return plans
    if quote := extras.quote(data, req):
        return quote
    if showing := showings.resolve(data, req):
        return showing
    if scoped := locations.locate(data, req):
        return scoped
    if req.has(r"late fees?|fine|overdue") and req.has("cost|charge|fine|fee|fees|pay"):
        return faq.overdue(data, req), Frame("policy", "late_fee")
    if req.operation not in {
        "delivery_fee",
        "assembly",
        "warranty",
        "emi",
        "phone",
        "hours",
        "price",
        "minimum",
        "maximum",
        "stock",
    }:
        if found := faq.candidate(data, req):
            return found, Frame("policy", req.operation)
    if req.has("who|whose") and req.operation != "author":
        raise Missing()
    if allowances.supports(data):
        return allowances.allowance(data, req)
    if (hire.supports(data) and req.operation not in {"stock", "hours", "phone", "capacity"}) or (
        hire.supports(data) and req.has("hour|rate|rent|per day|per night")
    ):
        return hire.hire(data, req)
    if req.has(
        r"eligible|eligibility|qualif\w*|register|sign me|apply for|enroll?\w*|authorize|approve|payment failed|card declined"
    ):
        raise Missing()
    if (
        req.has(
            r"yesterday|in the past|previously|last (?:week|month|year)|tomorrow|kal|next (?:week|month|year)|was there|used to"
        )
        and req.operation not in {"hours"}
        and not (
            req.operation in {"price", "total"} and any(s.kind == "tariff" for s in data.shapes.values())
        )
    ):
        raise Missing()
    search = Search.bind(data, req)
    op = search.frame.operation
    if op == "assembly" and (info := compatibility.assembly(search)):
        return info, search.frame
    if op in {"delivery_fee", "emi", "assembly"} and search.subjects:
        return policy.priced_policy(search), search.frame
    if game := editions.answer(search):
        return game, search.frame
    if matches := enrolment.choices(search):
        return matches, search.frame
    if measured := qualifiers.measured_search(search):
        return measured, search.frame
    if op == "warranty" and search.subjects:
        return policy.warranty_list(search), search.frame
    for handler in (
        labels.sheet_count,
        assets.listing,
        stockcells.inspect,
        measures.scalar,
        rates.period_price,
        rates.resources,
        rates.participant_rates,
        units.quote,
    ):
        if special := handler(search):
            return special, search.frame
    if special := options.quote(search):
        return special, search.frame
    if special := attributes.details(search):
        return special, search.frame
    if special := await capacity.details(conn, search):
        return special, search.frame
    if special := shop_offers(search):
        return special, search.frame
    if not search.subjects and (
        search.hits
        or req.has(
            "branches|stores|any shop|any branch|which shop|which hub|(?:which|any|koi) (?:active |inactive )?(?:branch|shop|location|store|station|outlet)"
        )
        or not search.offers
        or (not search.limit and op not in {"minimum", "maximum", "count"})
    ):
        if op in {"warranty", "emi", "delivery_fee", "assembly"}:
            return policy.general(data, req), Frame("policy", op)
        return search.locations(), search.frame
    if "flag" not in search.hits:
        relevance.check(search, {"aata", "aati", "belong", "fall"} if req.has("category") else ())
    if (
        op == "stock"
        and req.has("how many")
        and req.has("classes|plans|types|products|services|courses|models|variants|options|flavou?rs")
        and not req.has("in stock|units|left|quantity")
    ):
        search.frame = search.frame.switch("catalog", "count")
        return search.catalog(), search.frame
    if op == "stock" or stock_required(search):
        return availability(search), search.frame
    return search.catalog(), search.frame


async def respond(
    registry: Registry, source: Source, session: Session, message: str, interpreter=None
) -> Reply:
    if blocked(message):
        session.frame = None
        return REFER
    request = None
    try:
        request = parse(message, session.frame or EMPTY)
        if interpreter is not None:
            from dataclasses import replace

            from support.adaption import proposal

            suggested = await interpreter.interpret(message)
            request = replace(request, operation=proposal(request.operation, suggested))
        response, frame = await registry.read(source, lambda c, cat: answer(c, cat, request))
        session.frame = frame
        return response
    except PrivateSubject:
        session.frame = None
        return REFER
    except Missing:
        session.frame = after_miss(request, references(request)) if request else None
        return REFER
