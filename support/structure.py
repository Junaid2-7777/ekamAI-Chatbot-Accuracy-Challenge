"""Candidate roles inferred from authorized structural labels alone."""

import re
from dataclasses import dataclass

from support.catalog import Catalog, Column, Relation


def label(raw: str) -> str:
    snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw)
    snake = re.sub(r"([A-Z])([A-Z][a-z])", r"\1_\2", snake)
    return re.sub(r"[^\w]+|_+", "_", snake.casefold()).strip("_")


def stem(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ches", "sses", "xes", "shes", "puses")) and not word.endswith(("bases", "ouses")):
        return word[:-2]
    return word[:-1] if word.endswith("s") and not word.endswith(("ss", "us")) else word


def parts(name: str) -> set[str]:
    return {stem(x) for x in name.split("_")}


# Exact aliases are ordered by meaning. A due date and an actual event are separate roles.
ALIASES = {
    "name": "name title label display_name public_name item product model service description",
    "code": "code sku isbn short_code ref reference number identifier",
    "category": "category category_name type class product_type item_type kind segment family",
    "colour": "colour color finish shade hue colour_name color_name",
    "size": "size dimension dimensions option variant variant_name configuration style pack_size",
    "material": "material fabric composition made_of",
    "brand": "brand manufacturer make maker",
    "price": "sale_price selling_price effective_price offer_price discounted_price final_price current_price special_price price_now price unit_price retail_price unit_cost tariff rate fare fee amount cost charge rent",
    "original": "mrp list_price original_price retail_price_before_discount regular_price base_price full_price standard_price rrp",
    "quantity": "quantity qty units count pieces copies pax guests passengers",
    "stock": "qty_available available_qty stock_qty quantity_available available_quantity available_units available_stock stock_on_hand on_hand in_stock remaining_qty units_left stock inventory seats_left remaining_seats seats_available available_seats slots_left open_slots slots_available free_slots remaining_capacity spots_left places_left balance_qty slots",
    "capacity": "capacity max_capacity max_people max_guests max_occupancy seats seat_capacity total_seats total_slots capacity_limit seat_limit max_enrolment max_enrollment fits accommodates occupancy_limit places",
    "taken": "taken booked seats_taken seats_booked booked_seats occupied reserved enrolled filled used",
    "location": "location branch outlet store facility centre center station desk venue depot branch_name campus_name site_name store_name outlet_name location_name",
    "city": "city town municipality locality city_name",
    "region": "region zone state province district area",
    "open": "opens_at open_time opening_time opening_hour opens open opens_on",
    "close": "closes_at close_time closing_time closing_hour closes close closes_on",
    "off": "weekly_off closed_on weekly_closure closed_day day_off weekly_holiday closure_day",
    "state": "status state stage current_status order_state shipment_status current_state",
    "enabled": "is_active active is_available available sellable is_sellable sale_enabled enabled is_enabled bookable is_bookable is_listed listed is_published published in_service",
    "disabled": "discontinued is_discontinued cancelled is_cancelled archived is_archived disabled is_disabled deleted is_deleted",
    "warranty": "warranty_months warranty_period_months warranty_years warranty_days warranty guarantee_months guarantee_years warranty_period",
    "currency": "currency currency_code currency_iso ccy money_unit",
    "timezone": "timezone time_zone business_timezone tz local_timezone",
    "asof": "as_of as_of_date as_of_time as_of_ts business_date snapshot_date current_date today snapshot_at clock now reference_date reference_time current_time current_timestamp now_at",
    "basis": "basis pricing_basis billing_unit rate_basis price_basis per_unit fare_basis charge_basis",
    "heading": "policy_key heading topic subject title key policy_name rule_name policy_type rule_type question category name",
    "body": "policy_text rule_text policy_body text body terms policy rule content details answer description instructions value",
    "total": "order_total grand_total total_amount total_due invoice_total amount_total booking_total bill_total total full_amount amount",
    "paid": "paid_amount amount_paid paid_paise paid_cents payment_amount amount_received paid",
    "paid_time": "paid_at paid_on payment_date payment_at payment_time received_payment_at settled_at paid_date",
    "ordered": "order_date ordered_at ordered_on placed_on placed_at booked_at booking_date created_at created_on",
    "promised": "promised_delivery promised_delivery_date promised_date expected_delivery estimated_delivery expected_arrival delivery_due estimated_arrival expected_by estimated_delivery_date eta scheduled_delivery promised_by delivery_eta",
    "delivered": "delivered_on delivered_at delivered_date actual_delivery delivery_completed_at actual_delivery_date received_at received_on received_date",
    "shipped": "shipped_on shipped_at dispatched_on dispatched_at dispatch_date shipped_date",
    "due": "due_date due_at due_on due return_by payment_due deadline",
    "renewal": "renewal renewal_date renews_on next_renewal next_renewal_date expires_on expires_at expiry_date",
    "start": "departure_time departs_at departure_at departure leaves_at departure_ts dep_time departure_datetime start_at starts_at start_time starts scheduled_at event_at show_time curtain_at start_date",
    "end": "arrival_time arrives_at arrival_at arrival end_time ends_at end_at end_date ends",
    "origin": "origin source start_location from_city from_stop origin_city departure_city from_station departure_station boarding_point start_point origin_name from",
    "destination": "destination to_city to_stop arrival_city destination_city to_station arrival_station drop_point end_point destination_name dest to",
    "reference": "tracking_number tracking_no tracking_code tracking_id order_no order_number order_id booking_ref confirmation_code booking_code booking_id ticket_no ticket_id reservation_id reference_number reference_no reference_code ref_no public_id ref reference code number id",
}
_PRIVATE_TABLE = set(
    """customer client user memberprofile patron person patient contact address employee staff
                     credential admin password confidential privileged session auth secret audit log internal private payroll owner
                     supplier vendor review feedback message raw driver courier profile token account card""".split()
)
_PRIVATE_FIELD = set(
    """customer user person passengername employee agent student borrower recipient sender card cvv iban account
                    email mail phone telephone fax mobile cell whatsapp address street postcode zip postal
                    resident contact birth dob gender salary commission margin profit password token secret ip
                    hash salt credential auth login keyfile internal private note remark comment personal confidential secretkey manager bank pin
                    debug admin metadata payload customername client owner patron staff buyer costprice""".split()
)
_SITES = set(
    "store shop branch location outlet site counter office hub lab centre center depot venue terminal station campus facility showroom".split()
)
_ORDERS = set(
    """order reservation booking ticket membership subscription hire contract job repair purchase
             transaction shipment parcel delivery consignment loan rental appointment sale receipt request""".split()
)
_EVENTS = set(
    "payment bill invoice event enrollment enrolment hold registration return tracking history scan log entry movement allocation".split()
)
_TRIPS = set(
    "sailing departure bus train flight trip ride journey voyage service timetable ferry schedule".split()
)
_OFFER = set(
    """product item offering variant option sku model plan pack package room equipment title edition
             book class course program session test service vehicle pass seat catalog menu material category
             genre activity fare rate tariff package workshop class event route price tier inventory listing
             attraction destination property addon facility copy unit movie film performance show""".split()
)


def family(table: Relation) -> str:
    table_name = label(table.name)
    names = {label(c.name) for c in table.columns}
    words = parts(table_name)
    if words & _PRIVATE_TABLE or parts(label(table.schema)) & {"private", "internal", "auth", "audit"}:
        return "hidden"
    if words & {"policy", "rule", "faq", "guideline", "condition", "regulation", "procedure"}:
        return "rule"
    if words & {
        "setting",
        "config",
        "constant",
        "clock",
        "term",
        "configuration",
        "parameter",
        "preference",
    }:
        return (
            "setting" if not names & {"policy_text", "rule_text", "body", "content", "terms"} else "rule"
        )
    if words & {"line", "detail", "item", "content", "component"} and (
        words & _ORDERS
        or words & _EVENTS
        or names & {"order_id", "booking_id", "invoice_id", "transaction_id"}
    ):
        return "line"
    if words & {"inventory", "stock", "balance", "availability"} and not names & {
        "name",
        "title",
        "product_name",
        "item_name",
    }:
        return "stock"
    if words & _TRIPS and (
        names & set(ALIASES["start"].split())
        or names & {"trip", "journey_date", "travel_date", "service_date", "departure_date"}
    ):
        return "trip"
    if (
        words & _EVENTS
        and not words & {"ticket", "show", "performance"}
        and not names & {"title", "name", "start_time", "event_name"}
    ):
        return "event"
    if words & _ORDERS and not (
        words & {"rental", "hire", "service", "delivery"}
        and words & {"rate", "fee", "zone", "equipment", "item", "type", "option", "plan", "service"}
    ):
        return "order"
    if words & _SITES and not words & {
        "room",
        "price",
        "product",
        "variant",
        "item",
        "course",
        "schedule",
        "service",
        "rate",
        "test",
    }:
        return "site"
    if names & {"policy_text", "rule_text", "faq_answer"} or {"heading", "body"} <= names:
        return "rule"
    if names & {"tracking_number", "promised_delivery", "delivered_at", "order_total", "booking_ref"}:
        return "order"
    if words & _OFFER or any(
        c.numeric and ("price" in label(c.name) or label(c.name) in {"fare", "rate", "fee", "rent"})
        for c in table.columns
    ):
        return "offer"
    if names & {"city", "opens_at", "weekly_off", "opening_time"}:
        return "site"
    return "other"


# Visibility is evidence for filtering only. Never index or render access-control flags.
PUBLIC_FLAGS = frozenset(
    "public is_public customer_visible is_customer_visible published is_published publicly_visible visible_to_customers".split()
)
RESTRICTED_FLAGS = frozenset(
    "is_private private staff_only is_internal internal_only is_internal_only is_confidential confidential is_hidden hidden for_staff_only is_draft".split()
)
ACCESS_FIELDS = frozenset({"visibility", "audience", "access_level"})
PUBLIC_AUDIENCES = ("public", "everyone", "customer", "customers", "all", "external", "customer-facing")


def allowed(column: Column, kind: str) -> bool:
    name = label(column.name)
    tokens = parts(name)
    if name in PUBLIC_FLAGS | RESTRICTED_FLAGS | ACCESS_FIELDS:
        return False
    if kind == "hidden" or not name or not re.fullmatch(r"[a-z0-9_]+", name):
        return False
    if name in {
        "full_name",
        "first_name",
        "last_name",
        "given_name",
        "legal_name",
        "unit_cost_price",
        "cost_price",
        "supplier_cost",
        "cost_to_company",
    }:
        return False
    if tokens & _PRIVATE_FIELD:
        return kind == "site" and name in {
            "public_phone",
            "public_contact",
            "public_extension",
            "business_phone",
            "support_phone",
        }
    if kind in {"order", "line", "event"} and (
        tokens & {"name", "email", "description", "reason", "detail", "body", "text"}
    ):
        return name in {
            "item_name",
            "product_name",
            "service_name",
            "plan_name",
            "variant_name",
            "title_name",
        }
    if kind in {"order", "line", "event"} and name in {
        "payment_details",
        "pin",
        "pin_code",
        "key",
        "data",
        "memo",
    }:
        return False
    return True


@dataclass(frozen=True, slots=True)
class Shape:
    relation: Relation
    kind: str
    fields: dict[str, Column]
    roles: dict[str, tuple[str, ...]]

    @property
    def oid(self) -> int:
        return self.relation.oid

    def candidates(self, *roles: str) -> tuple[str, ...]:
        return tuple(dict.fromkeys(k for role in roles for k in self.roles.get(role, ())))


def describe(table: Relation) -> Shape:
    kind = family(table)
    if any(label(c.name) in PUBLIC_FLAGS | RESTRICTED_FLAGS and c.kind != "bool" for c in table.columns):
        return Shape(table, "hidden", {}, {})
    fields = {}
    for c in table.columns:
        if allowed(c, kind):
            key = label(c.name)
            if key in fields:
                # Do not silently bind a second spelling that normalizes to the same role.
                return Shape(table, "hidden", {}, {})
            fields[key] = c
    names = tuple(fields)
    noun = stem(label(table.name).split("_")[-1])
    roles = {}
    for role, spec in ALIASES.items():
        candidates = []
        for word in spec.split():
            candidates.extend(n for n in (word, f"{noun}_{word}") if n in fields)
        if role in {"price", "original", "paid", "total"}:
            for suffix in (
                "inr",
                "usd",
                "eur",
                "paise",
                "cents",
                "rs",
                "per_hour",
                "per_day",
                "per_person",
                "per_night",
                "per_unit",
                "per_passenger",
                "per_item",
            ):
                for word in spec.split():
                    if (n := f"{word}_{suffix}") in fields:
                        candidates.append(n)
            base = spec.split()[0]
            candidates = [n for n in candidates if fields[n].numeric]
            candidates.sort(key=lambda n: 0 if n == base or n.startswith(base + "_") else 1)
        if role == "name":
            candidates = [
                n for n in candidates if fields[n].kind in {"text", "varchar", "bpchar", "name", "enum"}
            ]
            candidates.extend(
                n
                for n in names
                if n.endswith(("_name", "_title", "_label"))
                and n not in {"city_name", "category_name", "colour_name", "color_name"}
            )
        if role == "reference":
            candidates.extend(
                n for n in names if n.endswith(("_ref", "_reference", "_code", "_no", "_number"))
            )
            candidates.extend(label(n) for n in table.pk if label(n) in fields)
        if role in {"enabled", "disabled"}:
            candidates = [n for n in candidates if fields[n].kind == "bool"]
        roles[role] = tuple(dict.fromkeys(candidates))
    return Shape(table, kind, fields, roles)


def layout(cat: Catalog) -> dict[int, Shape]:
    return {t.oid: s for t in cat.relations if (s := describe(t)).fields and s.kind != "hidden"}
