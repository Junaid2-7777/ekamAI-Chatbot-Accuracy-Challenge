"""Structural diagnostic based on all four counterexample groups in docs/research/14.

No row samples or vector models are needed. The mapping alone does not authorize disclosure.
"""

import pytest

from support.catalog import Column, Relation
from support.structure import describe

FIELDS = {
    "membership": {
        "tier": "tier",
        "renewal": "next_cycle",
        "capacity": "seats",
        "expires": "valid_until",
        "recurring": "monthly_fee",
    },
    "receipt": {"paid_time": "cleared_at", "paid": "settled_paise", "method": "payment_rail"},
    "parcel": {
        "promised": "delivery_due",
        "delivered": "received_at",
        "reference": "waybill",
        "freight": "freight_charge",
        "destination": "consignee_city",
        "state": "milestone",
        "weight": "kg",
    },
    "depot": {"close": "shutters_at"},
    "performance": {"start": "curtain_up", "stock": "spare_seats", "original": "face_value"},
    "admission": {"total": "paid_total", "party": "party_size", "voided": "voided_on"},
    "venue": {"capacity": "capacity", "accessibility": "step_free"},
    "copy": {"code": "barcode", "shelf": "shelf"},
    "loan": {
        "due": "due_back",
        "returned": "checked_in",
        "penalty": "levy",
        "renewals": "renewals_left",
    },
    "edition": {"author": "writer", "publisher": "imprint"},
}
DISTRACTORS = {
    "membership": ["signed_up_on"],
    "receipt": ["deadline", "issued_at", "balance_due"],
    "depot": ["city", "opens_at"],
    "parcel": ["dispatched_at", "invoice_amount"],
    "venue": ["name"],
    "performance": ["doors_open", "ends_at"],
    "admission": ["booked_on"],
    "loan": ["checked_out"],
    "copy": ["loanable"],
    "edition": ["title", "published_on"],
}
NUMERIC = {
    "seats",
    "monthly_fee",
    "settled_paise",
    "balance_due",
    "freight_charge",
    "kg",
    "invoice_amount",
    "spare_seats",
    "face_value",
    "paid_total",
    "party_size",
    "capacity",
    "levy",
    "renewals_left",
}
STRINGS = {
    "tier",
    "payment_rail",
    "waybill",
    "consignee_city",
    "milestone",
    "city",
    "name",
    "barcode",
    "shelf",
    "writer",
    "imprint",
    "title",
}


@pytest.mark.parametrize("relation", FIELDS)
def test_typed_roles(relation):
    def col(i, name):
        kind = (
            "int4"
            if name in NUMERIC
            else "text"
            if name in STRINGS
            else "bool"
            if name in {"step_free", "loanable"}
            else "timestamp"
        )
        return Column(name, i, kind, kind, True)

    for reverse in [False, True]:
        names = [*FIELDS[relation].values(), *DISTRACTORS[relation]]
        if reverse:
            names.reverse()
        table = Relation(
            100,
            "public",
            relation,
            "r",
            tuple(col(i + 1, n) for i, n in enumerate(names)),
            (),
            (),
            False,
        )
        shape = describe(table)
        assert {k: next(iter(shape.candidates(k)), None) for k in FIELDS[relation]} == FIELDS[relation]


@pytest.mark.parametrize("label", ["product_name", "item_name", "product_title"])
def test_pack_labels_cannot_replace_product_titles(label):
    fields = ["product_id", "pack_label", label, "short_label", "unit_price", "other_name"]
    outputs = []
    for order in (fields, list(reversed(fields)), sorted(fields)):
        columns = []
        for i, n in enumerate(order, 1):
            kind = "numeric" if n == "unit_price" else "text"
            columns.append(Column(n, i, kind, kind, True))
        shape = describe(
            Relation(100, "public", "products_catalog", "r", tuple(columns), ("product_id",), (), False)
        )
        outputs.append(shape.candidates("name"))
    assert len(set(outputs)) == 1
    assert outputs[0][0] == label


def test_generic_full_name_stays_private():
    for personal in ([], ["agent_id"], ["customer_id"], ["employee_name"], ["email"], ["seller_phone"]):
        fields = ["sku_id", "unit_price", "full_name", "short_name", "pack_size_grams", *personal]
        columns = []
        for i, n in enumerate(fields, 1):
            kind = "numeric" if n in {"unit_price", "pack_size_grams"} else "text"
            columns.append(Column(n, i, kind, kind, True))
        for relation in (
            "product_catalog",
            "store_orders",
            "contact_list",
            "customers",
            "merchandise_agents",
        ):
            s = describe(Relation(100, "public", relation, "r", tuple(columns), ("sku_id",), (), False))
            assert ("full_name" in s.fields) == (not personal and relation == "product_catalog")


@pytest.mark.parametrize(
    "names",
    [
        ("is_3d", "Is 3D", "is3D", "Is_3_D", "is_3D"),
        ("has_4dx", "Has 4Dx", "has4DX", "Has_4DX", "has_4dx"),
        ("plug_standards", "plugStandards", "Plug Standards", "plug_standards"),
    ],
)
def test_quoted_labels(names):
    from support.structure import label

    assert {label(n) for n in names} == {names[0]}


@pytest.mark.parametrize(
    "name,fields,kind",
    [
        ("chain_price_limits", "scope_id max_weight", "rule"),
        ("branch_restrictions", "rule_id branch_code maximum_kg", "rule"),
        ("sector_annotations", "scope_id max_weight", "other"),
        ("workshop_sessions", "session_ref sku starts_at seat_capacity", "calendar"),
        ("inventory_items", "product_sku product_type price_per_unit energy_rating", "offer"),
        ("partner_shops", "store_id shop_name area_locality", "site"),
    ],
)
def test_internal_columns_do_not_define_public_facts(name, fields, kind):
    for names in (fields, fields + " internal_price staff_comment"):
        cols = []
        for i, k in enumerate(names.split(), 1):
            t = (
                "numeric"
                if k in {"price_per_unit", "internal_price", "seat_capacity", "max_weight"}
                else "text"
            )
            cols.append(Column(k, i, t, t, True))
        table = describe(Relation(1, "public", name, "r", tuple(cols), (), (), False))
        assert table.kind == kind
        assert not table.fields.keys() & {"internal_price", "staff_comment"}


def test_party_roster_is_not_an_individual_booking():
    def make(name, fields, pk):
        columns = tuple(Column(n, i, "text", "text", True) for i, n in enumerate(fields.split(), 1))
        return describe(Relation(3, "public", name, "r", columns, tuple(pk.split()), (), False))

    ticket = make(
        "passenger_bookings",
        "booking_ref seat_number ticket_status trip_id passenger_name contact_address",
        "booking_ref",
    )
    assert ticket.kind == "order" and {"trip_id", "seat_number", "booking_ref"} <= ticket.fields.keys()
    assert not {"passenger_name", "contact_address"} & ticket.fields.keys()
    for name in [
        "booking_travelers",
        "traveller_reservations",
        "passenger_bookings",
        "booking_attendees",
    ]:
        assert (
            make(
                name,
                "booking_ref traveler_seq ticket_status age_at_travel insurance_added",
                "booking_ref traveler_seq",
            ).kind
            == "hidden"
        )
        assert (
            make(name, "booking_ref traveler_id booking_status age_at_travel", "booking_ref").kind
            == "hidden"
        )
        assert (
            make(name, "booking_ref attendee_id booking_status insurance_added", "attendee_id").kind
            == "hidden"
        )


@pytest.mark.parametrize(
    "name,key",
    [
        ("class_bookings", "booking_code"),
        ("tour_reservations", "reservation_number"),
        ("class_package_orders", "order_reference"),
        ("product_purchases", "purchase_ref"),
        ("service_appointments", "appointment_key"),
        ("catalog_list", "transaction_uuid"),
    ],
)
def test_an_individual_receipt_is_never_a_public_offer(name, key):
    fields = (key, "class_code", "order_code", "booked_at", "amount_paid_inr", "email", "customer_name")
    for pk in [(key,), ()]:
        for order in (fields, fields[::-1]):
            cols = tuple(
                Column(n, i, "text", "text", True) for i, n in enumerate(dict.fromkeys(order), 1)
            )
            shape = describe(Relation(80, "public", name, "r", cols, pk, (), False))
            assert shape.kind in {"hidden", "order", "other", "event", "line"}
            assert not {"email", "customer_name"} & shape.fields.keys()


@pytest.mark.parametrize(
    "name,extra",
    [
        ("rate_cards", ""),
        ("price_card", ""),
        ("credit_cards", ""),
        ("card", ""),
        ("rate_cards", "card_number"),
        ("rate_cards", "holder_name"),
        ("rate_cards", "transaction_id"),
        ("rate_cards", "staff_note"),
        ("customer_rate_cards", ""),
        ("rate_cards", "account_id"),
        ("rate_cards", "pan"),
    ],
)
def test_card_table_requires_an_unmixed_duration_tariff(name, extra):
    cols = [
        Column(n, i, "text", "text", True)
        for i, n in enumerate(("rate_id model_id plan_label duration_minutes " + extra).split(), 1)
    ]
    cols.append(Column("effective_fee", len(cols) + 1, "numeric", "numeric", True))
    shape = describe(Relation(70, "public", name, "r", tuple(cols), ("rate_id",), (), False))
    if not extra and name in {"rate_cards", "price_card"}:
        assert shape.kind == "tariff" and shape.fields["effective_fee"].numeric
    else:
        assert shape.kind == "hidden" and not shape.fields
