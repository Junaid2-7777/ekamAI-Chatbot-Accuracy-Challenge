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
