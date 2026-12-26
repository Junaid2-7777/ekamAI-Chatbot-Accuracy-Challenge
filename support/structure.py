"""Candidate roles inferred from authorized structural labels alone."""

import re
from dataclasses import dataclass

from support.catalog import Catalog, Column, Relation


def label(raw: str) -> str:
    snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw)
    snake = re.sub(r"([A-Z])([A-Z][a-z])", r"\1_\2", snake)
    normalized = re.sub(r"[^\w]+|_+", "_", snake.casefold()).strip("_")
    # Embedded dimension labels can be written 3D, 4DX, 4Dx or all lower-case.
    normalized = re.sub(r"(?<=\d)_(?=d(?:x)?(?:_|$))", "", normalized)
    return re.sub(r"^(is|has|includes|supports)(?=\d+d(?:x)?(?:_|$))", r"\1_", normalized)


def stem(word: str) -> str:
    if word in {"movies", "cookies", "ties", "brownies", "smoothies", "pies", "booties"}:
        return word[:-1]
    if word in {"series", "species"}:
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ches", "sses", "xes", "shes", "puses")) and not word.endswith(("bases", "ouses")):
        return word[:-2]
    return word[:-1] if word.endswith("s") and not word.endswith(("ss", "us")) else word


def parts(name: str) -> set[str]:
    return {stem(x) for x in name.split("_")}


# Exact aliases are ordered by meaning. A due date and an actual event are separate roles.
ALIASES = {
    "name": (
        "name title label display_name public_name item product model service description "
        "public_title display_title short_name package_name menu_name model_name service_name "
        "service_title offering_name item_title activity_name product_title class_title"
    ),
    "code": (
        "code sku isbn short_code ref reference number identifier barcode catalogue_no "
        "catalog_no item_no product_no public_code product_sku service_code item_code "
        "plan_code part_no product_code part_number model_no model_number batch_code"
    ),
    "category": (
        "category category_name type class product_type item_type kind segment family "
        "group_name genre segment_name product_group service_type item_group discipline "
        "department cuisine category_label service_category main_category class_type "
        "sub_category subcategory gear_class"
    ),
    "colour": (
        "colour color finish shade hue colour_name color_name finish_name colourway "
        "exterior_color colour_option color_variant colour_primary color_primary primary_colour primary_color"
    ),
    "size": (
        "size dimension dimensions option variant variant_name configuration style pack_size "
        "size_label size_name listed_size size_tag volume_label pack_label variant_label model_variant serving_size "
        "option_label option_name portion portion_size size_option option_value"
    ),
    "material": "material fabric composition made_of fabric_type material_type fabric_name base_material",
    "brand": "brand manufacturer make maker brand_name brand_label",
    "price": (
        "sale_price selling_price effective_price offer_price discounted_price final_price "
        "current_price special_price price_now override_price markdown_price effective_rate price unit_price retail_price unit_cost tariff "
        "rate fare fee amount cost charge rent customer_price offer_amount final_amount "
        "charge_amount service_fee selling_rate sale_rate selling_amount sell_price unit_rate "
        "net_price now_price walk_in_price current_fee fee_amount unit_fee base_fare "
        "ticket_price ticket_fee admission_fee base_fee entry_fee base_rate standard_rate "
        "per_person_fee per_person_rate rate_per_person fare_per_person price_per_person "
        "rate_per_session price_per_session per_unit_price monthly_fee monthly_price "
        "monthly_charge cost_per_unit cost_per_person retail_rate rate_in_rupees listed_price "
        "menu_price listed_rate outlet_price branch_price local_price store_price site_price bundle_price package_price"
    ),
    "original": (
        "mrp list_price original_price retail_price_before_discount regular_price base_price "
        "full_price standard_price rrp face_value price_before_discount crossed_price "
        "normal_price advertised_price rack_rate retail_mrp nominal_price list_rate"
    ),
    "quantity": (
        "quantity qty units count pieces copies pax guests passengers piece_count "
        "units_ordered quantity_ordered ordered_quantity ordered_qty qty_ordered qty_value item_qty unit_count headcount party_size "
        "participants num_people pax_count amount_units"
    ),
    "stock": (
        "qty_available available_qty stock_qty quantity_available available_quantity stock_quantity "
        "available_units available_stock stock_available stock_on_hand on_hand in_stock remaining_qty "
        "units_left stock inventory seats_left remaining_seats seats_available available_seats "
        "slots_left open_slots slots_available free_slots remaining_capacity spots_left "
        "places_left balance_qty slots free_qty spare_seats remaining_slots slots_open "
        "remaining_units units_available available_count copies_available open_seats vacancies available_slots "
        "available_now units_in_stock in_stock_qty on_hand_qty qty_on_hand available_spots "
        "available_places stock_count stock_level available_balance places_available "
        "count_on_hand quantity_on_hand inventory_count amount_available tickets_left "
        "tickets_available left_qty inventory_qty qty_in_stock quantity_remaining available"
    ),
    "capacity": (
        "capacity max_capacity max_people max_guests max_occupancy seats seat_capacity "
        "total_seats total_slots capacity_limit seat_limit max_enrolment max_enrollment fits "
        "accommodates occupancy_limit places max_size max_seats seat_count total_capacity "
        "max_participants maximum_attendees maximum_capacity total_places class_size max_pax "
        "max_group_size max_persons capacity_people total_spots maximum_people tickets_total "
        "max_attendees capacity_seats"
    ),
    "taken": (
        "taken booked seat_taken seats_taken seats_booked booked_seats occupied reserved enrolled filled "
        "used bookings_taken taken_seats spots_taken enrolled_count reserved_count held_count "
        "reserved_qty booked_count reserved_places seats_reserved seats_sold sold"
    ),
    "location": (
        "location branch outlet store facility centre center station desk venue depot "
        "branch_name campus_name site_name store_name outlet_name location_name branch_title "
        "service_centre center_name centre_name outlet_label branch_label hub_name "
        "airport_name showroom_name venue_name studio_name"
    ),
    "city": (
        "city town municipality city_name locality service_city area_name service_area location_city"
    ),
    "region": "region zone state province district area",
    "open": (
        "opens_at open_time opening_time opening_hour opens open opens_on opening_at "
        "opening_times open_hour start_hour open_from opens_time opening_hours operating_from "
        "service_start business_start"
    ),
    "close": (
        "closes_at close_time closing_time closing_hour closes close closes_on shutters_at "
        "closing_at end_hour close_hour closes_time closing_hours operating_until open_until "
        "open_till service_end business_end"
    ),
    "off": (
        "weekly_off weekly_off_day closed_on weekly_closure closed_day day_off weekly_holiday closure_day "
        "closed_on_day closed_weekday weekly_closed_day closed_days weekly_closed off_day "
        "weekly_closing_day"
    ),
    "state": (
        "status state stage current_status order_state shipment_status current_state milestone "
        "booking_status delivery_status order_status fulfillment_status fulfilment_state fulfillment_state job_status "
        "current_stage payment_status ticket_status booking_state status_name last_status "
        "progress repair_status payment_state reservation_status enrolment_status enrollment_status return_status"
    ),
    "enabled": (
        "is_active active is_available available sellable is_sellable sale_enabled enabled "
        "is_enabled bookable is_bookable is_listed listed is_published published in_service "
        "is_live live is_open_for_booking enabled_for_sale for_sale is_current is_offered "
        "current is_enabled_for_sale bookable_online is_visible on_menu is_on_menu on_sale_now "
        "is_orderable is_purchasable is_rentable is_currently_listed is_currently_offered"
    ),
    "disabled": (
        "discontinued is_discontinued cancelled is_cancelled archived is_archived disabled "
        "is_disabled deleted is_deleted has_ended is_canceled canceled archived_at "
        "is_out_of_service is_removed is_retired is_expired sold_out is_sold_out"
    ),
    "warranty": (
        "warranty_months warranty_period_months warranty_years warranty_days warranty "
        "guarantee_months guarantee_years warranty_period warranty_in_months "
        "warranty_duration_months warranty_in_years warranty_period_years warranty_in_days "
        "parts_warranty_months"
    ),
    "currency": "currency currency_code currency_iso ccy money_unit",
    "timezone": (
        "timezone time_zone business_timezone tz local_timezone zone_id tz_name iana_timezone tzid"
    ),
    "asof": (
        "as_of as_of_date as_of_time as_of_ts business_date snapshot_date current_date today "
        "snapshot_at clock now reference_date reference_time current_time current_timestamp "
        "now_at snapshot_on snapshot_datetime today_date as_of_datetime simulated_now "
        "local_now business_today business_time current_datetime as_at reference_timestamp "
        "now_ts"
    ),
    "basis": (
        "basis pricing_basis billing_unit rate_basis price_basis per_unit fare_basis charge_basis"
    ),
    "heading": (
        "policy_key heading topic subject title key policy_name rule_name policy_type "
        "rule_type question category name subject_line section topic_name intent category_key "
        "code label faq_title rule_key topic_key clause_name heading_text policy_title rule_title policy_topic question_text"
    ),
    "body": (
        "policy_text rule_text policy_body rule_statement policy_statement text body terms policy rule content details answer "
        "description instructions value policy_description rule_description faq_answer "
        "answer_text answer_body public_text public_answer response response_text clause_text "
        "description_text terms_text terms_conditions conditions_text conditions explanation "
        "copy guidance provision statement wording policy_details body_text policy_rule condition_text eligibility_text rule_body rules_text rule_note"
    ),
    "total": (
        "order_total grand_total total_amount total_due invoice_total amount_total "
        "booking_total bill_total total full_amount amount paid_total amount_due "
        "invoice_amount final_total total_price due_total total_charge net_amount net_total "
        "billed_amount payable order_value total_cost bill_amount quoted_total quoted_price"
    ),
    "paid": (
        "paid_amount amount_paid paid_paise paid_cents payment_amount amount_received paid "
        "settled_paise received_amount paid_value settled_amount payment_value paid_total "
        "amount_charged settled_cents collected_amount"
    ),
    "paid_time": (
        "paid_at paid_on payment_date payment_at payment_time received_payment_at settled_at "
        "paid_date cleared_at completed_at succeeded_at paid_ts settled_on processed_at "
        "transaction_time payment_timestamp collection_time collected_at"
    ),
    "ordered": (
        "order_date ordered_at ordered_on placed_on placed_at booked_at booking_date "
        "created_at created_on booked_on booked_date order_time order_datetime order_timestamp placed_date "
        "checked_out checkout_date checked_out_on issued_on admitted_on submitted_on opened_at "
        "created"
    ),
    "promised": (
        "promised_delivery promised_delivery_date promised_date expected_delivery "
        "estimated_delivery expected_arrival delivery_due estimated_arrival expected_by "
        "estimated_delivery_date eta scheduled_delivery promised_by delivery_eta due_delivery "
        "expected_on scheduled_arrival planned_arrival expected_date expected_at "
        "expected_delivery_on delivery_by estimated_completion scheduled_for estimate_due "
        "eta_date promised_at delivery_deadline promised_on promised_delivery_on target_date "
        "promise_date expected_completion_date planned_delivery planned_delivery_date"
    ),
    "delivered": (
        "delivered_on delivered_at delivered_date actual_delivery delivery_completed_at "
        "actual_delivery_at actual_delivery_date received_at received_on received_date delivery_date "
        "actual_delivery_on delivered_time delivery_at delivery_timestamp completed_at "
        "arrived_at completed_on fulfilled_at collected_at"
    ),
    "shipped": (
        "shipped_on shipped_at dispatched_on dispatched_at dispatch_date shipped_date sent_at "
        "departure_at dispatched_date dispatch_on ship_date shipment_date pickup_date "
        "picked_up_at"
    ),
    "due": (
        "due_date due_at due_on due return_by payment_due deadline due_back due_back_on "
        "due_back_at return_date_due expected_return expected_return_date return_due "
        "planned_return dropoff_date due_by"
    ),
    "renewal": (
        "renewal renewal_date renews_on next_renewal next_renewal_date expires_on expires_at "
        "expiry_date next_cycle next_due renew_on next_renewal_on valid_until expiry "
        "valid_through end_on next_billing_date"
    ),
    "start": (
        "departure_time departs_at departure_at departure leaves_at departure_ts dep_time "
        "departure_datetime planned_departure planned_departure_at scheduled_departure scheduled_departure_at start_at starts_at start_time starts scheduled_at event_at "
        "show_time curtain_at start_date curtain_up slot_start show_start schedule_start "
        "date_time starts_on start_datetime event_date begins_at start_ts check_in "
        "check_in_time checkin_at"
    ),
    "end": (
        "arrival_time arrives_at arrival_at arrival end_time ends_at end_at end_date ends "
        "slot_end end_datetime arrives_on ends_on check_out check_out_time checkout_at "
        "finish_time finishes_at"
    ),
    "origin": (
        "origin source start_location from_city from_stop origin_city departure_city "
        "from_station departure_station boarding_point start_point origin_name from start_city "
        "pickup_city pickup_location source_city from_location from_name sender_city "
        "departing_from"
    ),
    "destination": (
        "destination to_city dest_city to_stop arrival_city destination_city to_station arrival_station "
        "drop_point end_point destination_name dest to consignee_city delivery_city "
        "receiver_city to_location drop_location drop_city arriving_at to_name"
    ),
    "reference": (
        "tracking_number tracking_no tracking_code tracking_id order_no order_number order_id "
        "booking_ref confirmation_code booking_code booking_id ticket_no ticket_id "
        "reservation_id reference_number reference_no reference_code ref_no public_id ref "
        "reference code number id waybill awb awb_number docket_no tracking_ref tracking_key "
        "ticket_number reservation_code invoice_no order_code order_ref reference_id "
        "booking_number booking_no order_reference ref_id claim_no loan_no member_no member_id "
        "subscription_no request_no job_no job_id repair_ref ticket_ref sale_no"
    ),
    "tier": (
        "membership_tier tier tier_name plan_level member_tier level plan_name grade membership_level"
    ),
    "expires": (
        "valid_until valid_through expires_on expires_at expiry_date expiration_date expires "
        "expiry valid_to membership_end"
    ),
    "recurring": "monthly_fee monthly_rate recurring_fee monthly_price recurring_amount",
    "method": "payment_rail payment_method payment_mode pay_method tender method",
    "freight": (
        "freight_charge shipment_fee courier_fee delivery_fee shipping_fee delivery_charge "
        "postage postage_fee shipping_charge shipping_cost shipping_charges freight "
        "delivery_cost transport_fee delivery_fee_charged shipping_fee_charged"
    ),
    "weight": "weight_kg weight_in_kg shipment_weight_kg kg weight_g grams weight_grams weight",
    "party": (
        "party_size people_count pax guest_count attendees participants num_seats ticket_count "
        "passenger_count booked_seats number_of_guests num_guests headcount number_of_people guests "
        "persons"
    ),
    "voided": (
        "voided_on cancellation_date cancelled_at cancelled_on canceled_at canceled_on "
        "voided_at cancelled_date"
    ),
    "returned": (
        "checked_in checked_in_on checkin_date actual_return_date returned_on returned_at "
        "return_date actual_return"
    ),
    "penalty": "levy fine_amount late_fee overdue_fee late_fine fine penalty penalty_amount",
    "renewals": "renewals_left remaining_renewals extensions_remaining extensions_left",
    "shelf": "shelf shelf_mark shelf_no shelf_location rack shelf_code aisle location_code",
    "author": "author writer author_name author_fullname creator written_by",
    "publisher": "publisher imprint publishing_house published_by",
    "accessibility": (
        "step_free wheelchair_accessible wheelchair_access has_wheelchair_access is_accessible "
        "accessible"
    ),
    "admission": "admission_fee entrance_fee entry_fee ticket_price adult_price",
    "duration": (
        "duration_minutes duration_mins duration_min duration_hours duration_days "
        "length_minutes run_time_minutes turnaround_hours turnaround_days hours_required base_duration_minutes base_duration_mins "
        "service_duration_minutes standard_duration_min standard_duration_minutes default_duration_min default_duration_minutes class_duration_minutes class_length_minutes course_duration_hours duration"
    ),
    "description": "public_description description short_description summary overview",
    "availability": (
        "is_available available available_now in_stock bookable is_bookable is_sellable sellable"
    ),
    "updated": (
        "updated_at modified_at last_updated last_update recorded_at occurred_at event_time "
        "status_time changed_at logged_at scanned_at scan_time time_stamp timestamp event_at "
        "updated_on"
    ),
    "reference_price": (
        "historical_unit_price price_at_order price_at_booking unit_price_at_purchase "
        "unit_price_at_sale unit_price_at_order agreed_price sold_price purchase_price "
        "unit_sale_price sale_unit_price billed_unit_price paid_unit_price charged_price "
        "unit_price price_per_unit price_paid historic_price price_each price_at_sale"
    ),
}
_PRIVATE_TABLE = set(
    """customer client user memberprofile patron person patient contact address employee staff
    credential admin password confidential privileged session auth secret audit log internal
    private payroll owner supplier vendor review feedback message raw driver courier profile token
    account card""".split()
)
_PRIVATE_FIELD = set(
    """customer user person passengername employee agent student borrower recipient sender card cvv
    iban account email mail phone telephone fax mobile cell whatsapp address street postcode zip
    postal resident contact birth dob gender salary commission margin profit password token secret
    ip hash salt credential auth login keyfile internal private note remark comment personal
    confidential secretkey manager bank pin debug admin metadata payload customername client owner
    patron staff buyer costprice learner pupil attendee passenger guestname contactname username visitor consumer""".split()
)
_SITES = set(
    """store shop branch location outlet site counter office hub lab centre center depot venue
    terminal station campus facility showroom kiosk studio gallery salon spa restaurant cafe
    garage hotel hostel property museum cinema theatre theater park pickup desk stall point""".split()
)
_ORDERS = set(
    """order reservation booking ticket membership subscription hire contract job repair purchase
    transaction shipment parcel delivery consignment loan rental appointment sale receipt request
    admission enrolment repairwork workorder voucher returnrequest stay dispatch waybill docket""".split()
)
_EVENTS = set(
    """payment bill invoice event enrollment enrolment hold registration return tracking history scan
    log entry movement allocation update progress installments instalment collection payout
    renewal""".split()
)
_TRIPS = set(
    """sailing departure bus train flight trip ride journey voyage service timetable ferry schedule""".split()
)
_OFFER = set(
    """product item offering variant option sku model plan pack package room equipment title edition
    book class course program session test service vehicle pass seat catalog menu material
    category genre activity fare rate tariff workshop event route price tier inventory listing
    attraction destination property addon facility copy unit movie film performance show dish
    beverage drink membership roomtype treatment rental machine tool bicycle instrument supply
    batch training membershiptype lesson locker catalogue bundle exhibit tour experience type good
    car bike access entry tickettype screening admission salon tarif food meal medical therapy
    subscriptiontype jobtype repairtype labtest charge rulebook deliveryzone grade size flavour
    excursion expedition outing trek cruise itinerary circuit fareclass adventure studio classpass attraction destination
    flavor ingredient tag amenity finish brand priceband pricelist""".split()
)


def family(table: Relation) -> str:
    kind = _family(table)
    if kind in {"hidden", "order", "line", "event", "other"}:
        return kind
    # A class booking or service reservation can look like a public offering.
    # Do this check after the ordinary role inference so it covers every
    # public projection, including a calendar and a pricing table.
    names = {label(c.name) for c in table.columns}
    keys = {
        n
        for n in names
        if re.fullmatch(
            r"(?:order|booking|purchase|reservation|appointment|registration|transaction|invoice|claim|subscription|membership|repair|job|receipt|shipment|checkout)_(?:id|ref|no|number|code|reference|uuid|key)",
            n,
        )
    }
    if keys:
        words = parts(label(table.name))
        primary = {label(k) for k in table.pk}
        individual = bool(
            names
            & {
                "booked_at",
                "booked_on",
                "paid_at",
                "placed_at",
                "ordered_on",
                "invoiced_at",
                "requested_at",
                "booking_state",
                "order_state",
                "booking_status",
                "reservation_status",
                "order_status",
                "payment_status",
                "payment_method",
                "purchase_time",
                "customer_id",
                "client_ref",
                "user_ref",
                "member_id",
                "membership_status",
                "visits_used",
                "auto_renew",
            }
        ) or any(
            n.startswith(("amount_paid", "total_paid", "refund_amount", "order_total")) for n in names
        )
        if individual or words & {
            "order",
            "booking",
            "purchase",
            "reservation",
            "transaction",
            "appointment",
            "registration",
            "claim",
            "membership",
            "receipt",
            "shipment",
        }:
            return "order" if primary & keys or len(keys) == 1 else "hidden"
    return kind


def _family(table: Relation) -> str:
    table_name = label(table.name)
    names = {label(c.name) for c in table.columns}
    words = parts(table_name)
    # Keep transaction-like data out of the public search graph even for unconventional names.
    order_keys = {
        n
        for n in names
        if re.fullmatch(
            r"(?:order|booking|reservation|job|repair|claim|appointment|invoice|membership|subscription|ticket|admission|loan|ticket|sale|registration|transaction|shipment|parcel|hire|rental|session|return|request)_(?:id|ref|no|number|code|reference)",
            n,
        )
    }
    if "subscription" in words:
        order_keys.update(names & {"sub_id", "sub_ref"})
    public_facts = names & {
        "status",
        "state",
        "current_status",
        "booking_status",
        "job_status",
        "milestone",
        "order_total",
        "total_amount",
        "reference",
        "order_ref",
    }
    # An appointment owned by one member is distinct from a program's
    # advertised recurring sessions. Keep login sessions out of both paths.
    program_key = names & {
        "class_id",
        "class_code",
        "course_id",
        "course_code",
        "activity_code",
        "activity_id",
        "program_id",
        "program_code",
        "lesson_id",
        "experience_id",
    }
    schedule = (
        bool(program_key)
        and bool(words & {"event", "session", "calendar", "schedule", "slot"})
        and bool(
            names
            & {
                "session_start",
                "session_start_at",
                "event_date",
                "session_date",
                "session_day",
                "planned_start_time",
                "event_start",
                "event_start_at",
            }
        )
        and bool(
            names
            & {
                "session_state",
                "seats_booked",
                "seat_capacity",
                "room_label",
                "room_name",
                "event_status",
                "event_state",
                "planned_start_time",
                "max_capacity",
            }
        )
        and not (order_keys - {"session_id", "session_ref", "session_code"})
        and not any(
            parts(k)
            & (
                _PRIVATE_FIELD
                | {
                    "guest",
                    "learner",
                    "attendee",
                    "participant",
                    "member",
                    "client",
                    "registration",
                    "enrollment",
                    "enrolment",
                    "accesskey",
                    "signature",
                }
            )
            for k in names
        )
    )
    enrolled = (
        bool(words & {"enrolment", "enrollment", "registration"})
        and bool(
            names & {"booking_id", "booking_ref", "booking_code", "reservation_id", "reservation_ref"}
        )
        and bool(names & {"session_id", "session_code", "session_ref"})
        and bool(names & {"enrollment_fee", "enrolment_fee", "participant_count", "attendance_status"})
    )
    is_class_session = bool(
        words & {"session"}
        and names
        & {
            "course_id",
            "class_id",
            "workshop_id",
            "activity_id",
            "class_title",
            "venue_id",
            "fee_inr",
            "seat_limit",
        }
    )
    public_calendar = (
        "session" in words
        and bool(words & {"workshop", "course", "activity", "class", "event", "lesson", "training"})
        and bool(
            names
            & {"sku", "product_id", "item_id", "product_code", "product_sku", "offer_id", "item_code"}
        )
        and bool(names & {"starts_at", "start_time", "start_at", "event_date", "start_date"})
        and bool(names & {"seat_capacity", "max_participants", "capacity", "is_confirmed"})
        and not (order_keys - {"session_id", "session_ref", "session_code"})
        and not any(
            parts(k)
            & (
                _PRIVATE_FIELD
                | {
                    "guest",
                    "guestlist",
                    "buyer",
                    "client",
                    "person",
                    "name",
                    "token",
                    "password",
                    "instructor",
                    "student",
                    "email",
                    "user",
                }
            )
            for k in names
            # Excluded cost and staff annotation columns supply no public data.
            if not (
                k.startswith(("internal_", "staff_"))
                and parts(k)
                <= {"internal", "staff", "price", "cost", "note", "comment", "margin", "remark"}
            )
        )
    )
    excluded = set()
    # Some directories call the general public terms "customer policies".
    # Allow only an unscoped policy sheet. Any identifying or unexplained
    # column keeps a person-specific policy table out of public retrieval.
    if (
        words in ({"customer", "policy"}, {"customer", "faq"}, {"customer", "rule"})
        and names & {"policy_text", "rule_text", "faq_answer", "public_answer", "answer_text"}
        and names
        <= (
            {
                "id",
                "policy_id",
                "faq_id",
                "rule_id",
                "policy_code",
                "rule_code",
                "question",
                "policy_text",
                "rule_text",
                "faq_answer",
                "public_answer",
                "answer_text",
                "category",
                "title",
                "heading",
                "topic",
                "policy_name",
                "rule_name",
                "policy_title",
                "faq_title",
                "policy_type",
                "rule_type",
                "is_mandatory",
                "exception_clause",
                "conditions_text",
                "exceptions",
                "valid_from",
                "effective_from",
                "valid_until",
                "effective_until",
                "is_active",
                "active",
                "enabled",
                "is_enabled",
                "status",
            }
            | PUBLIC_FLAGS
            | RESTRICTED_FLAGS
            | ACCESS_FIELDS
        )
    ):
        excluded.add("customer")
    # "Rate card" can be a duration tariff. Retain the card exclusion
    # everywhere else, including any mixed table with personal columns.
    duration_tariff = (
        words in ({"rate", "card"}, {"price", "card"})
        and not order_keys
        and names & {"model_id", "service_id", "offering_code", "vehicle_model_id"}
        and names & {"plan_label", "plan_name", "rate_name"}
        and names & {"duration_minutes", "period_minutes", "duration_hours"}
        and any(
            re.fullmatch(
                r"(?:effective_|base_)?(?:fee|rate|price)(?:_inr|_usd|_eur|_cents|_paise)?",
                label(c.name),
            )
            and c.numeric
            for c in table.columns
        )
        and all(
            re.fullmatch(
                r"(?:model|vehicle_model|offering|service|plan|rate|tariff)_(?:id|code|label|name)"
                r"|(?:period|duration)_(?:minutes|hours)"
                r"|(?:(?:effective_|base_)?(?:fee|rate|price)|discount)(?:_inr|_usd|_eur|_cents|_paise)?"
                r"|currency(?:_code)?|is_(?:public|active|offered|listed|available)|id",
                k,
            )
            for k in names
        )
    )
    # A session rate catalogue is safe to read only with a strict public
    # column set. Login sessions and customer bookings remain private.
    hourly_catalog = (
        words in ({"session", "type"}, {"session", "catalog"}, {"session", "rate"})
        and names & {"label", "type_name", "session_type_name", "name", "title"}
        and names & {"base_rate_per_hour", "hourly_rate", "price_per_hour"}
        and names & {"is_available", "is_active"}
        and names
        <= {
            "label",
            "type_name",
            "session_type_name",
            "name",
            "title",
            "type_id",
            "type_code",
            "id",
            "code",
            "base_rate_per_hour",
            "hourly_rate",
            "price_per_hour",
            "is_available",
            "is_active",
            "currency",
            "currency_code",
            "is_public",
            "min_hours",
            "minimum_hours",
        }
    )
    if hourly_catalog:
        excluded.add("session")
    if duration_tariff:
        excluded.add("card")
    if (
        public_calendar
        or schedule
        or enrolled
        or is_class_session
        or (words & {"charging", "usage", "ride", "parking", "rental"} and order_keys)
    ):
        excluded.add("session")
    if order_keys and words & (_ORDERS | _EVENTS | {"workflow", "timeline", "activity", "billing"}):
        excluded.add("log")
        if public_facts:
            excluded.add("customer")
    if (
        words & (_PRIVATE_TABLE - excluded)
        or (
            order_keys
            and words & {"traveler", "traveller", "passenger", "attendee"}
            and not words & {"fee", "price", "fare", "rate"}
            and not (
                len(table.pk) == 1
                and label(table.pk[0]) in order_keys
                and words & {"ticket", "booking", "reservation", "order", "admission"}
                and names
                & {
                    "ticket_status",
                    "booking_status",
                    "status",
                    "booking_timestamp",
                    "booked_at",
                    "order_status",
                }
                and not names
                & {
                    "traveler_seq",
                    "traveller_seq",
                    "passenger_number",
                    "traveler_id",
                    "traveller_id",
                    "attendee_id",
                }
            )
        )
        or (
            "partner" in words
            and not (
                words & {"shop", "outlet", "store"}
                and names & {"shop_id", "store_id", "outlet_id"}
                and names & {"shop_name", "store_name", "outlet_name"}
                and not order_keys
            )
        )
        or (
            words
            & {
                "learner",
                "patient",
                "student",
                "pupil",
                "individual",
                "attendee",
                "guest",
                "consumer",
                "visitor",
                "passenger",
            }
            and not (
                words & {"rule", "policy", "price", "fee", "rate", "type", "plan", "ticket", "category"}
                or (
                    "faq" in words
                    and names & {"rule_text", "faq_answer", "policy_text", "answer"}
                    and names & {"topic", "faq_title", "heading", "question", "faq_question"}
                    and not any(
                        parts(n)
                        & (
                            _PRIVATE_FIELD
                            | {
                                "person",
                                "member",
                                "participant",
                                "attendee",
                                "individual",
                                "guest",
                                "registration",
                                "survey",
                            }
                        )
                        for n in names
                    )
                )
                or order_keys
            )
        )
        or parts(label(table.schema)) & {"private", "internal", "auth", "audit"}
    ):
        return "hidden"
    if (
        words & {"shipment", "dispatch", "delivery", "consignment"}
        and any(k.startswith(("order_", "purchase_")) for k in order_keys)
        and names & {"line_id", "line_code", "line_item_id", "order_line_id", "order_item_id"}
        and names
        & {
            "shipment_status",
            "dispatch_status",
            "delivery_status",
            "delivered_at",
            "actual_delivery_date",
        }
    ):
        return "event"
    if hourly_catalog:
        return "offer"
    if enrolled:
        return "event"
    if schedule:
        return "calendar"
    if "pass" in words and any(
        re.fullmatch(
            r"(?:user|member|person|owner|visitor|customer|student|passenger|client)_(?:id|code|ref|name)",
            k,
        )
        for k in names
    ):
        return "hidden"
    if (
        words & {"admission", "entry", "ticket"}
        and words & {"product", "option", "type", "plan", "pass"}
        and names & {"product_code", "product_id", "ticket_type_id", "pass_code", "sku"}
        and names & {"product_name", "ticket_type", "plan_name", "pass_name", "title"}
        and any(
            re.fullmatch(
                r"(?:price|unit_price|base_price|ticket_price|admission_fee|fee)(?:_inr|_eur|_usd|_paise|_cents)?",
                k,
            )
            for k in names
        )
        and not order_keys
        and not any(
            parts(n)
            & (
                _PRIVATE_FIELD
                | {"member", "subscriber", "booking", "registration", "transaction", "payment", "sold"}
            )
            for n in names
        )
    ):
        return "offer"
    if (
        words & {"repair", "service"}
        and words & {"product", "device", "model"}
        and names & {"is_serviced", "is_repairable", "service_supported"}
        and names & {"product_code", "model_code", "device_code", "model_id", "product_id"}
        and names & {"product_name", "model_name", "device_name", "display_name"}
        and not order_keys
        and not words & (_ORDERS - {"repair"})
        and not any(
            parts(n)
            & (
                _PRIVATE_FIELD
                | _PRIVATE_TABLE
                | {
                    "serial",
                    "technician",
                    "imei",
                    "claim",
                    "payment",
                    "purchase",
                    "individual",
                    "member",
                    "subscriber",
                    "registration",
                    "repair",
                    "warranty",
                    "assigned",
                    "log",
                }
            )
            for n in names
        )
    ):
        return "offer"
    if (
        "exchange" in words
        and order_keys
        and names & {"original_variant_id", "original_sku", "original_product_id"}
        and names & {"exchange_id", "exchange_ref", "exchange_code"}
        and names & {"status", "exchange_status", "request_status"}
    ):
        return "event"
    if (
        words & {"redirection", "rerouting", "diversion", "redirect"}
        and order_keys
        and names & {"redirection_fee", "rerouting_charge", "diversion_fee"}
        and names & {"is_approved", "approved", "approval_status"}
    ):
        return "event"
    if not order_keys and not any(parts(k) & (_PRIVATE_TABLE | _PRIVATE_FIELD) for k in names):
        if (
            words & {"restriction", "prohibition", "exclusion"}
            and names & {"is_prohibited", "prohibited", "is_banned"}
            and names & {"allowed_tiers", "eligible_tiers", "permitted_tiers"}
            and names & {"category_label", "category_name", "item_category"}
        ):
            return "rule"
        if (
            words & {"promise", "window", "sla"}
            and {"origin_city", "destination_city"} <= names
            and names & {"tier_code", "service_code", "tier_id"}
            and names & {"promised_days_min", "min_delivery_days"}
            and names & {"promised_days_max", "max_delivery_days"}
        ):
            return "calendar"
    if duration_tariff:
        return "tariff"
    if public_calendar:
        return "calendar"
    if (
        not order_keys
        and words & {"restriction", "exclusion", "limit"}
        and (
            words & {"branch", "site", "price", "destination", "drop", "delivery", "service", "safety"}
            or names
            & {
                "restriction_type",
                "restriction_note",
                "restriction_text",
                "limit_type",
                "rule_text",
                "max_weight_kg",
            }
        )
    ):
        return "rule"
    if words & {
        "policy",
        "rule",
        "faq",
        "guideline",
        "condition",
        "regulation",
        "procedure",
        "clause",
        "instruction",
        "guidance",
        "provision",
    }:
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
    if names & {
        "day_of_week",
        "weekday",
        "week_day",
        "day_name",
        "dow",
        "closed_date",
        "holiday_date",
        "special_date",
        "exception_date",
    } and (
        names
        & {
            "closed",
            "is_closed",
            "weekday",
            "opens_at",
            "open_time",
            "closed_date",
            "closed_on",
            "holiday_date",
            "opens",
            "closes",
            "open_at",
            "opening_time",
        }
        or words & {"hour", "holiday", "exception", "closure", "opening", "schedule", "timing"}
    ):
        return "hours"
    if (
        not order_keys
        and names
        & {
            "bulk_threshold",
            "bulk_min_quantity",
            "min_bulk_quantity",
            "bulk_minimum",
            "volume_threshold",
            "bulk_threshold_qty",
            "bulk_min_qty",
            "min_bulk_qty",
        }
        and names & {"bulk_rate", "bulk_price", "bulk_unit_price", "volume_rate", "volume_price"}
    ):
        return "offer"
    if (
        words & {"price", "pricing", "rate", "multiplier"}
        and not order_keys
        and names & {"city", "city_name", "service_city", "municipality", "city_code"}
        and names
        & {"multiplier", "price_multiplier", "regional_multiplier", "rate_multiplier", "city_multiplier"}
        and names
        & {
            "service_id",
            "product_id",
            "service_code",
            "offer_id",
            "sku",
            "sku_id",
            "item_code",
            "job_type_id",
            "service_type_id",
        }
    ):
        return "local_price"
    if (
        words & {"override", "markdown", "special"}
        and words & {"price", "pricing", "rate", "offer"}
        and names
        & {
            "store_id",
            "branch_id",
            "shop_id",
            "location_id",
            "site_id",
            "outlet_id",
            "store_code",
            "branch_code",
            "site_code",
            "shop_code",
            "location_code",
            "outlet_code",
        }
        and not order_keys
    ):
        return "local_price"
    if (
        words & {"promo", "promotion", "coupon", "voucher", "offer", "discount"}
        and names
        & {"promo_id", "coupon_id", "promotion_id", "promo_code", "voucher_code", "coupon_code"}
        and names & {"discount_percent", "discount_percentage", "discount_pct", "discount_amount"}
        and names & {"promo_code", "coupon_code", "voucher_code", "promotion_code", "code"}
        and not order_keys
    ):
        return "adjustment"
    if (
        words & {"adjustment", "surcharge", "markup"}
        and names & {"extra_charge", "price_delta", "extra_cost", "surcharge", "price_adjustment"}
        and names
        & {
            "product_code",
            "product_id",
            "sku",
            "product_sku",
            "menu_item_id",
            "item_code",
            "dish_id",
            "portion_id",
        }
        and not order_keys
    ):
        return "adjustment"
    if (
        not order_keys
        and "accessory" in words
        and names & {"accessory_name", "accessory_title"}
        and names
        & {
            "fits_family_code",
            "fits_family_id",
            "fits_product_id",
            "compatible_family_code",
            "compatible_model_id",
        }
        and names
        & {
            "unit_charge",
            "unit_charge_inr",
            "price",
            "unit_price",
            "unit_price_inr",
            "accessory_price",
            "price_inr",
        }
    ):
        return "component"
    if "deal" in words and {"deal_code", "deal_label"} <= names and not order_keys:
        return "adjustment"
    if words & {"holiday", "closure", "exception", "timing", "hours", "hour"} and names & {
        "day",
        "date",
        "day_of_week",
        "holiday_on",
        "closed_on",
        "weekday_name",
        "closed_date",
        "on_date",
    }:
        return "hours"
    if (
        words & {"price", "pricing", "tariff", "rate"}
        and words & {"history", "period", "revision", "version", "change"}
        and not order_keys
    ):
        return "tariff"
    if (
        words & {"bundle", "package", "kit", "offer"}
        and words & {"item", "component", "part", "content", "inclusion", "mapping", "detail"}
        and not order_keys
    ):
        return "component"
    if (
        names & {"price_delta", "extra_cost", "price_adjustment", "surcharge", "additional_price"}
        and words & {"option", "addon", "choice", "extra"}
        and not order_keys
    ):
        return "adjustment"
    if words & {"schedule", "hour", "timing", "opening"} and names & {
        "opens_at",
        "open_time",
        "opening_time",
    }:
        return "hours"
    if (
        not order_keys
        and "zone" in words
        and names & {"zone_name", "location_name", "area_name"}
        and names & {"travel_surcharge", "same_day_allowed", "base_charge"}
    ):
        return "site"
    if (
        not order_keys
        and words & {"band", "tier", "slab"}
        and {"min_qty", "max_qty", "unit_rate"} <= names
        and names & {"item_code", "product_id", "sku", "material_id"}
        and not any(parts(k) & (_PRIVATE_FIELD | _PRIVATE_TABLE) for k in names)
    ):
        return "tariff"
    if words & {"session"} and "session" in excluded and not is_class_session:
        return "order"
    if (
        order_keys
        and words & {"booking", "appointment", "rental", "order", "reservation"}
        and words & {"service", "repair", "item", "work"}
        and not words & {"detail", "line", "part", "product", "component", "charge", "extra"}
        and names
        & {
            "status_code",
            "current_status",
            "booking_status",
            "status",
            "total_billed",
            "scheduled_start",
        }
        and (
            not names & {"quantity", "qty", "unit_price", "line_total"}
            or (
                words & {"booking", "appointment"}
                and len(table.pk) == 1
                and label(table.pk[0])
                in {"booking_ref", "booking_id", "appointment_id", "appointment_ref"}
            )
        )
    ):
        return "order"
    if (
        "zone" in words
        and not order_keys
        and names & {"city", "city_name"}
        and names & {"locality", "zone_name"}
        and words & {"coverage", "serviceable", "service"}
        and not names & {"base_fee", "price", "rate"}
    ):
        return "site"
    if "zone" in words and not order_keys and names & {"zone_name", "area_name", "locality"}:
        return "offer"
    if (
        "ticket" in words
        and order_keys
        and any(
            n.startswith(("order_", "purchase_", "booking_", "sale_", "reservation_"))
            for n in order_keys
        )
        and names & {"ticket_id", "ticket_number", "ticket_no", "ticket_ref", "ticket_code"}
        and names
        & {
            "scheduled_at",
            "scheduled_date",
            "scheduled_for",
            "planned_at",
            "scheduled_time",
            "planned_time",
        }
    ):
        return "event"
    if words & {"payment", "bill", "invoice", "billing", "refund", "return", "receipt"} and words & {
        "item",
        "line",
        "component",
    }:
        return "line"
    if (
        "return" in words
        and any(n.startswith(("order_", "purchase_", "invoice_")) for n in order_keys)
        and names
        & {
            "return_status",
            "request_status",
            "refund_amount",
            "return_qty",
            "requested_on",
            "requested_at",
        }
    ):
        return "event"
    if order_keys and (
        ("inspection" in words and names & {"inspected_at", "inspection_date", "inspection_ref"})
        or ("deposit" in words and names & {"held_amount", "released_amount"})
    ):
        return "event"
    # An award, incident or benefit recorded against an order doesn't share
    # the order's identity. A matching order reference is never a new header.
    if order_keys and (
        (
            words & {"guarantee", "warranty"}
            and names & {"coverage_type", "valid_until", "is_void", "expiry_date", "warranty_end"}
        )
        or (
            words & {"report", "damage", "incident"}
            and names & {"charge_inr", "damage_amount", "waiver_applied", "reported_at", "report_id"}
        )
        or (
            words & {"ledger", "reward", "loyalty", "credit"}
            and names
            & {
                "points_earned",
                "points_redeemed",
                "credited_on",
                "balance_after",
                "points_delta",
                "points_awarded",
            }
        )
    ):
        return "event"
    if order_keys and words & {
        "change",
        "adjustment",
        "tracking",
        "workflow",
        "timeline",
        "payment",
        "billing",
        "invoice",
        "receipt",
        "history",
        "log",
        "movement",
        "event",
        "milestone",
        "settlement",
        "refund",
        "update",
        "scan",
        "attempt",
    }:
        return "event"
    if (
        order_keys
        and words
        & {
            "return",
            "registration",
            "admission",
            "enrollment",
            "enrolment",
            "subscription",
            "claim",
            "signup",
            "hire",
            "rental",
        }
        and not words & {"item", "line", "component"}
        and not names & {"seats", "class_id", "course_id"}
    ):
        return "order"
    if (
        order_keys
        and words
        & {
            "addon",
            "extra",
            "detail",
            "component",
            "line",
            "item",
            "part",
            "service",
            "product",
            "option",
            "charge",
            "breakdown",
        }
        and ("on" in words or not words & {"service", "product"} or not public_facts)
    ):
        return "line"
    if order_keys and words & {"add", "on"} == {"add", "on"}:
        return "line"
    if words & {
        "line",
        "detail",
        "item",
        "content",
        "component",
        "product",
        "service",
        "part",
        "work",
    } and (
        (words & _ORDERS and "repair" not in words and ("service" not in words or "booking" in words))
        or words & _EVENTS
        or names & {"order_id", "booking_id", "invoice_id", "transaction_id"}
    ):
        return "line"
    if (
        not order_keys
        and words & {"port", "terminal", "airport", "station", "pier", "stop", "jetty", "landing"}
        and names & {"port_code", "terminal_code", "airport_code", "stop_code", "station_code"}
        and names & {"port_name", "terminal_name", "airport_name", "stop_name", "station_name"}
    ):
        return "terminal"
    if (
        not order_keys
        and words & {"vessel", "ship", "boat", "ferry", "aircraft", "fleet", "airplane"}
        and names
        & {"vessel_code", "ship_code", "boat_code", "aircraft_code", "vessel_id", "aircraft_id"}
        and names
        & {"vessel_class", "ship_class", "boat_class", "aircraft_class", "vessel_type", "aircraft_type"}
    ):
        return "craft"
    if (
        not order_keys
        and words & {"fleet", "bus", "coach", "vehicle"}
        and names & {"bus_id", "vehicle_id", "vehicle_code", "bus_code", "fleet_code"}
        and names & {"bus_type", "coach_type", "vehicle_type", "vehicle_class"}
        and names & {"capacity", "total_seats", "seating_capacity", "seats", "seat_capacity"}
    ):
        return "fleet"
    if (
        not order_keys
        and words & {"trip", "departure", "journey", "schedule"}
        and names & {"trip_id", "trip_code", "journey_ref", "service_no"}
        and names
        & {"planned_departure", "planned_departure_at", "scheduled_departure", "scheduled_departure_at"}
        and names & {"actual_departure", "actual_departure_at", "actual_arrival", "actual_arrival_at"}
    ):
        return "run"
    if (
        "inventory" in words
        and not order_keys
        and names & {"sku", "sku_code", "sku_id", "product_sku", "product_code"}
        and names
        & {"unit_price", "price_per_unit", "per_unit_price", "list_price", "price", "selling_price"}
        and names
        & {"product_type", "product_name", "item_name", "product_title", "item_title", "model_name"}
    ):
        return "offer"
    if words & {"inventory", "stock", "balance", "availability"} and not names & {
        "name",
        "title",
        "product_name",
        "item_name",
    }:
        return "stock"
    if (
        words & _TRIPS
        and (
            words
            & {"flight", "bus", "train", "sailing", "voyage", "journey", "trip", "ferry", "departure"}
            or names & set(ALIASES["origin"].split()) | names & set(ALIASES["destination"].split())
            or "route" in names
        )
        and (
            names & set(ALIASES["start"].split())
            or names & {"trip", "journey_date", "travel_date", "service_date", "departure_date"}
        )
    ):
        return "trip"
    if (
        words & {"charging", "service"}
        and words & {"point", "pointtype"}
        and names & {"plug_code", "plug_type", "service_type", "rate_per_unit", "service_id"}
    ):
        return "offer"
    if words & {
        "screen",
        "batch",
        "departure",
        "slot",
        "screening",
        "class",
        "tour",
        "performance",
    } and not (
        order_keys
        or words
        & {"hold", "enrollment", "enrolment", "event", "reservation", "inventory", "booking", "payment"}
    ):
        return "offer"
    if words & {"billing", "invoice", "receipt", "bill", "payment"} and not words & {
        "method",
        "policy",
        "plan",
        "type",
    }:
        return "event"
    if (
        words & _EVENTS
        and not words & {"ticket", "show", "performance"}
        and not names & {"title", "name", "start_time", "event_name"}
    ):
        return "event"
    if words & {
        "receipt",
        "transaction",
        "payment",
        "invoice",
        "status",
        "history",
        "log",
        "tracking",
    } and names & {
        "order_id",
        "booking_id",
        "job_id",
        "membership_id",
        "reservation_id",
        "loan_ref",
        "order_ref",
        "booking_ref",
        "membership_ref",
        "repair_id",
        "parcel_id",
        "subscription_id",
    }:
        return "event"
    if (
        words & {"branch", "outlet", "desk", "centre", "center", "location"}
        and "service" in words
        and not order_keys
        and not words
        & (_ORDERS | {"price", "rate", "offering", "fee", "product", "schedule", "appointment"})
        and names
        & {"branch_name", "desk_name", "outlet_name", "location_name", "centre_name", "center_name"}
        and names
        & {
            "branch_code",
            "desk_code",
            "outlet_code",
            "centre_id",
            "center_id",
            "branch_id",
            "location_id",
            "outlet_id",
            "desk_id",
        }
        and names & {"city", "city_name", "area", "area_label", "opens_at", "open_time", "zone"}
        and not any(
            parts(n)
            & {"employee", "agent", "staff", "customer", "client", "owner", "technician", "member"}
            for n in names
        )
    ):
        return "site"
    if words & {
        "plan",
        "tier",
        "rate",
        "tariff",
        "type",
        "price",
        "catalog",
        "catalogue",
        "service",
        "option",
        "package",
        "bundle",
        "menu",
        "class",
        "category",
    } and not names & {
        "order_id",
        "booking_id",
        "transaction_id",
        "job_id",
        "booking_ref",
        "job_ref",
        "ticket_no",
        "reservation_id",
        "appointment_id",
        "member_id",
        "order_ref",
    }:
        return "offer"
    if names & {
        "tracking_number",
        "waybill",
        "booking_ref",
        "job_ref",
        "order_ref",
        "order_total",
        "membership_no",
        "reservation_no",
        "booking_number",
        "job_number",
        "order_number",
        "ticket_number",
        "repair_code",
    }:
        return "order"
    # "Rental locations" and "sales outlets" describe places only when supported
    # by site fields without transaction keys or personal identifiers.
    if (
        words & {"sale", "rental", "hire"}
        and words & _SITES
        and not order_keys
        and not words & (_ORDERS - {"sale", "rental", "hire"})
        and names & {"branch_name", "outlet_name", "site_name", "store_name", "location_name"}
        and names & {"branch_id", "outlet_id", "location_id", "site_id", "store_id", "branch_code"}
        and names & {"city", "city_name", "district", "locality"}
        and not any(
            parts(k)
            & {
                "customer",
                "user",
                "account",
                "guest",
                "recipient",
                "owner",
                "customerid",
                "client",
                "order",
                "payment",
                "booking",
                "addressed",
            }
            for k in names
        )
    ):
        return "site"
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
        "dish",
        "membership",
        "seat",
        "pass",
        "workshop",
        "package",
        "treatment",
        "show",
        "event",
        "plan",
        "facility_type",
        "option",
        "class",
        "amenity",
        "activity",
        "batch",
        "exam",
        "screening",
        "performance",
        "vehicle",
        "slot",
    }:
        return "site"
    if names & {"policy_text", "rule_text", "faq_answer"} or {"heading", "body"} <= names:
        return "rule"
    if names & {"tracking_number", "promised_delivery", "delivered_at", "order_total", "booking_ref"}:
        return "order"
    if words & _OFFER or any(
        c.numeric
        and allowed(c, "offer")
        and (
            "price" in label(c.name)
            or label(c.name) in {"fare", "rate", "fee", "rent"}
            or label(c.name)
            in {
                "adult_rate",
                "adult_fare",
                "adult_fee",
                "child_rate",
                "child_fare",
                "child_fee",
                "regular_fee",
                "standard_rate",
            }
        )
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
        "team_lead",
        "staff_lead",
        "shift_lead",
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
    if kind == "order" and name in {"consignee_city", "sender_city", "recipient_city", "receiver_city"}:
        return True
    if column.numeric and (
        (
            kind == "order"
            and name
            in {
                "passenger_count",
                "number_of_passengers",
                "num_passengers",
                "fare_per_passenger",
                "price_per_passenger",
                "fare_per_passenger_inr",
            }
        )
        or (
            kind in {"trip", "offer", "run"}
            and name in {"min_passengers", "minimum_passengers", "maximum_passengers", "max_passengers"}
        )
    ):
        return True
    if kind == "site" and name in {"pin_code", "pincode", "postcode", "postal_code", "zip", "zip_code"}:
        return True
    if (
        kind == "adjustment"
        and name == "adjustment_note"
        and column.kind in {"text", "varchar", "bpchar"}
    ):
        # The projection reduces this to a fixed type. No prose leaves PostgreSQL.
        return True
    if kind == "rule" and name in {"exception_note", "exclusion_note", "exceptions_note"}:
        return True
    if (
        kind in {"offer", "tariff", "trip", "local_price"}
        and column.numeric
        and name
        in {
            "per_person_fee",
            "per_person_rate",
            "price_per_person",
            "fee_per_person",
            "rate_per_person",
            "fare_per_person",
            "cost_per_person",
            "per_person_price",
        }
    ):
        return True
    if name in {
        "guide_name",
        "guide_contact",
        "host_name",
        "driver_name",
        "captain_name",
        "instructor_name",
        "instructor_email",
        "teacher_name",
        "trainer_name",
    }:
        return False
    if kind == "offer" and name in {"flavour_note", "flavor_note"}:
        return True
    if (
        kind == "site"
        and column.numeric
        and name
        in {
            "total_staff",
            "staff_count",
            "num_staff",
            "number_of_staff",
            "employee_count",
            "total_employees",
            "number_of_employees",
            "staff_headcount",
        }
    ):
        return True
    if tokens & _PRIVATE_FIELD:
        return kind == "site" and name in {
            "public_phone",
            "public_contact",
            "public_extension",
            "business_phone",
            "support_phone",
        }
    if kind in {"order", "line", "event"} and (
        name
        in {
            "created_by",
            "logged_by",
            "updated_by",
            "handled_by",
            "approved_by",
            "collected_by",
            "signed_by",
            "assigned_to",
            "payment_details",
            "note",
            "instructions",
            "special_request",
            "special_requests",
            "transferred_from",
            "transferred_to",
            "referee",
            "referral_code",
            "referred_by",
            "special_instruction",
            "special_instructions",
            "metadata",
            "raw",
            "reason",
        }
        or tokens
        & {
            "learner",
            "customer",
            "agent",
            "sender",
            "recipient",
            "staff",
            "phone",
            "email",
            "emergency",
            "instrument",
            "notes",
            "patient",
            "comment",
            "contact",
            "commentary",
            "coach",
            "technician",
            "driver",
            "bank",
            "employer",
            "manager",
            "mechanic",
            "resident",
            "consignee",
        }
    ):
        return False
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
            "status_text",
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
    # On a product model this is a merchandise attribute. Never read customer demographics.
    product = (
        kind == "offer"
        and bool(parts(label(table.name)) & {"product", "model", "sku"})
        and (
            bool(
                {label(c.name) for c in table.columns}
                & {"model_sku", "sku", "product_sku", "product_code"}
            )
            or {"family_id", "family_name", "category"} <= {label(c.name) for c in table.columns}
        )
        and not any(
            parts(label(c.name)) & {"user", "customer", "client", "buyer", "person", "member"}
            for c in table.columns
        )
    )
    # Accept a long display title only for a demonstrably public packaged
    # product catalog with no personal or employee columns.
    names = {label(c.name) for c in table.columns}
    packaged = (
        kind == "offer"
        and parts(label(table.name)) & {"catalog", "catalogue", "merchandise", "product", "sku"}
        and names & {"sku", "sku_id", "product_sku", "sku_code"}
        and names & {"pack_size_g", "pack_size_grams", "pack_grams", "pack_size_ml", "pack_weight_grams"}
        and names & {"unit_price", "price_per_unit", "listed_price", "selling_price", "effective_price"}
        and names & {"item_name", "product_name", "short_name", "product_title"}
        and not any(
            parts(n)
            & (
                _PRIVATE_FIELD
                | _PRIVATE_TABLE
                | {
                    "author",
                    "artist",
                    "designer",
                    "farmer",
                    "instructor",
                    "first",
                    "surname",
                    "seller",
                    "barista",
                    "authorised",
                    "member",
                    "operator",
                    "employeeid",
                    "vendorname",
                }
            )
            for n in (names - {"full_name"}) | {label(table.name), label(table.schema)}
        )
    )
    # Street directions only for a named public storefront with a city and
    # inventory/opening evidence. No order delivery or contact fields.
    storefront = (
        kind == "site"
        and names & {"branch_name", "store_name", "outlet_name", "shop_name", "location_name"}
        and not names
        & {
            "full_name",
            "legal_name",
            "contact_name",
            "billing_address",
            "shipping_address",
            "home_address",
        }
        and names & {"city", "city_name", "locality"}
        and names
        & {
            "has_camera_inventory",
            "has_audio_inventory",
            "open_time",
            "opens_at",
            "opening_time",
            "store_hours",
            "daily_open",
        }
        and names
        & {
            "branch_id",
            "location_id",
            "outlet_code",
            "outlet_id",
            "store_code",
            "store_id",
            "branch_code",
            "shop_id",
        }
        and not any(
            parts(n)
            & {
                "buyer",
                "customer",
                "employee",
                "member",
                "user",
                "client",
                "billing",
                "shipping",
                "vendor",
                "contact",
                "personal",
                "private",
                "guest",
                "owner",
                "recipient",
                "passenger",
                "delivery",
            }
            for n in names
        )
    )
    fields = {}
    for c in table.columns:
        if (
            allowed(c, kind)
            or (
                kind == "rule"
                and label(c.name) == "rule_note"
                and c.kind in {"text", "varchar", "bpchar"}
                and names & {"refund_pct", "refund_percentage", "refund_percent"}
                and names & {"hours_before_departure", "hours_before_start", "min_hours_before"}
                and names & {"applies_to_status", "applicable_status", "booking_status"}
            )
            or (product and label(c.name) in {"gender", "target_gender"})
            or (packaged and label(c.name) == "full_name")
            # A public scheduled class can have an audience level. It is
            # reduced to a fixed vocabulary by the projection in reader.py.
            or (
                kind in {"offer", "calendar"}
                and label(c.name) == "attendee_group"
                and c.kind in {"text", "varchar", "bpchar", "enum"}
                and names & {"course_id", "workshop_id", "class_id", "programme_id"}
                and names & {"planned_start", "scheduled_start", "starts_at"}
                and names & {"session_id", "session_code", "class_code"}
                and not any(
                    parts(n)
                    & {
                        "customer",
                        "user",
                        "student",
                        "attendee",
                        "client",
                        "member",
                        "learner",
                        "participant",
                        "contact",
                        "group",
                    }
                    for n in names - {"attendee_group"}
                )
            )
            or (
                storefront
                and label(c.name)
                in {
                    "address_line",
                    "store_address",
                    "branch_address",
                    "outlet_address",
                    "street_address",
                    "address",
                }
            )
        ):
            key = label(c.name)
            if key in fields:
                # Do not silently bind a second spelling that normalizes to the same role.
                return Shape(table, "hidden", {}, {})
            fields[key] = c
    names = tuple(sorted(fields))
    noun = stem(label(table.name).split("_")[-1])
    roles = {}

    contextual = {
        "basis": "unit_type billing_basis pricing_unit charge_unit priced_per unit_of_measure selling_unit sales_uom uom",
        "weight": "actual_weight_kg weight_in_grams weight_gm",
        "currency": "base_currency default_currency",
        "timezone": "default_timezone report_timezone timezone_name local_tz business_tz base_timezone",
        "state": "status_code status_flag case_status batch_state batch_status show_status change_status request_status repair_status service_status delivery_state state_name",
        "total": "total_billed amount_billed fee_charged total_paid total_charge total_billed_amount total_fare total_charged",
        "paid": "total_paid amount net_amount collected_amount actual_amount net_paid charged_amount",
        "ordered": "booking_timestamp booking_datetime order_datetime booked_on registration_date registered_on created_date",
        "promised": "planned_delivery planned_delivery_date promised_delivery_time expected_delivery_at",
        "delivered": "actual_delivery actual_delivery_time",
        "capacity": "seats_total max_visitors pax_limit attendee_limit class_capacity",
        "party": "num_tickets tickets seats guests party_count",
        "start": "depart_time depart_date schedule_date show_date batch_start_date class_time",
        "end": "return_date return_time actual_end planned_end",
        "enabled": "is_functional is_operational functional operational is_enforced",
        "quantity": "units_count no_of_units ticket_qty",
        "heading": "topic_name",
        "reference": "sub_id sub_ref inv_id session_id session_ref request_code payment_code awb_no bill_id registration_id return_id return_code return_ref return_number invoice_id",
        "price": "base_charge base_price base_monthly_fee add_cost menu_price pass_fee monthly_cost selling_fee base_tariff ticket_cost entry_price charge_per_unit price_each list_price",
    }
    if kind == "offer":
        contextual["enabled"] += " is_supported is_currently_supported"
        contextual["state"] += " lifecycle_state availability_state"
    if kind == "site":
        contextual["city"] = "city_center city_centre"
    for role, spec in ALIASES.items():
        spec += " " + contextual.get(role, "")
        candidates = []
        for word in spec.split():
            candidates.extend(n for n in (word, f"{noun}_{word}") if n in fields)
        if role in {
            "price",
            "original",
            "paid",
            "total",
            "freight",
            "recurring",
            "reference_price",
            "penalty",
            "admission",
        }:
            for suffix in (
                "inr",
                "usd",
                "eur",
                "paise",
                "paisa",
                "rupees",
                "amount",
                "per_session",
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
        if (
            role == "original"
            and kind == "offer"
            and roles.get("price", ())[:1] == ("discounted_price",)
        ):
            candidates.extend(
                n for n in ("unit_price", "price_per_unit", "price") if n in fields and fields[n].numeric
            )
        if role == "name":
            candidates = [
                n for n in candidates if fields[n].kind in {"text", "varchar", "bpchar", "name", "enum"}
            ]
            # Table layout cannot choose a title. Prefer the product or
            # service over its pack, price-band or aisle label.
            fallback = [
                n
                for n in names
                if n.endswith(("_name", "_title", "_label"))
                and n not in {"city_name", "category_name", "colour_name", "color_name"}
                and fields[n].kind in {"text", "varchar", "bpchar", "name", "enum"}
            ]

            def title_rank(n):
                main = n in {
                    "product_name",
                    "item_name",
                    "service_name",
                    "offering_name",
                    "product_title",
                    "item_title",
                    "family_title",
                    "catalog_name",
                    "sku_name",
                    "variant_title",
                }
                return (not main, n.endswith("_label"), n.startswith(("short_", "display_")), n)

            candidates.extend(sorted(fallback, key=title_rank))
            if kind == "offer" and "family_name" in candidates and candidates[0] == "variant_label":
                candidates.insert(0, "family_name")
        if role == "name" and "description" in candidates and len(set(candidates)) > 1:
            candidates = [n for n in candidates if n != "description"]
        if role == "code" and kind in {"offer", "site", "adjustment"}:
            candidates.extend(
                label(k)
                for k in table.pk
                if len(table.pk) == 1
                and label(k) in fields
                and fields[label(k)].kind in {"text", "varchar", "bpchar"}
                and label(k) not in roles.get("name", ())
            )
        if role == "reference":
            candidates.extend(
                n for n in names if n.endswith(("_ref", "_reference", "_code", "_no", "_number"))
            )
            candidates.extend(
                label(n)
                for n in table.pk
                if label(n) in fields
                and (len(table.pk) == 1 or label(n) in {"id", "code", "ref", "number"})
            )
            if kind in {"order", "event"}:
                # An external reference supersedes an unrelated numeric surrogate.
                candidates = [
                    n
                    for n in candidates
                    if not n.startswith(
                        (
                            "asset_",
                            "outlet_",
                            "status_",
                            "site_",
                            "product_",
                            "item_",
                            "service_",
                            "receipt_item_",
                            "store_",
                            "branch_",
                            "category_",
                            "postal_",
                            "route_",
                            "variant_",
                            "sku_",
                            "region_",
                            "city_",
                            "location_",
                            "depot_",
                            "package_",
                            "discount_",
                            "promo_",
                            "payment_mode_",
                            "coupon_",
                            "referrer_",
                            "referral_",
                            "referred_",
                            "transferred_",
                            "external_customer_",
                            "student_",
                            "code_type_",
                            "plan_",
                            "bus_",
                            "flight_",
                            "copy_",
                            "department_",
                            "vehicle_",
                            "trip_",
                            "seat_",
                            "screen_",
                            "film_",
                            "session_type_",
                            "charge_type_",
                            "batch_",
                            "program_",
                            "tour_",
                            "learner_",
                            "departure_",
                            "country_",
                            "area_",
                            "shop_",
                            "zone_",
                            "hub_",
                            "point_",
                            "class_",
                            "course_",
                            "standard_",
                        )
                    )
                ]
                if any(
                    n.endswith(("_ref", "_number", "_no", "_code", "_reference"))
                    or n in {"waybill", "ref", "code", "number", "awb", "reference"}
                    for n in candidates
                ):
                    candidates = [
                        n
                        for n in candidates
                        if n not in {"id", "serial_id", "row_id"}
                        and (
                            not n.endswith("_id")
                            or (
                                len(table.pk) == 1
                                and n == label(table.pk[0])
                                and fields[n].kind in {"text", "varchar", "bpchar"}
                            )
                        )
                    ]
        if role in {"stock", "quantity", "capacity", "taken", "renewals", "party"}:
            candidates = [n for n in candidates if fields[n].numeric]
        if role in {"enabled", "disabled", "accessibility", "availability"}:
            candidates = [n for n in candidates if fields[n].kind == "bool"]
        roles[role] = tuple(dict.fromkeys(candidates))
    return Shape(table, kind, fields, roles)


def layout(cat: Catalog) -> dict[int, Shape]:
    return {t.oid: s for t in cat.relations if (s := describe(t)).fields and s.kind != "hidden"}
