"""Only subtract explicit holds from physical units at the same stock grain."""

from dataclasses import dataclass
from decimal import Decimal

from support.evidence import number, one, qty, require

_ON_HAND = {
    "stock_on_hand",
    "on_hand",
    "on_hand_qty",
    "qty_on_hand",
    "on_hand_quantity",
    "quantity_on_hand",
    "physical_stock",
}
_HELD = {
    "reserved",
    "reserved_qty",
    "qty_reserved",
    "reserved_units",
    "units_reserved",
    "reserved_quantity",
    "quantity_reserved",
    "stock_reserved",
    "committed_qty",
    "units_on_hold",
}


@dataclass(frozen=True, slots=True)
class Balance:
    free: Decimal
    held: Decimal | None = None

    def detail(self):
        if self.held is None:
            return ""
        return f" ({qty(self.free + self.held)} on hand, {qty(self.held)} reserved)"


def balance(row, *, fractional=False):
    require(row)
    field = row.field("stock", "quantity")
    raw = number(row.get("stock", "quantity"))
    require(raw >= 0 and (fractional or raw == int(raw)))
    holds = row.fields.keys() & _HELD
    # A field like available_qty is already a net number. A second
    # subtraction would be wrong even if there are also reservations.
    if not holds or field.startswith(("available", "remaining")) or field.endswith("_available"):
        return Balance(raw)
    require(field in _ON_HAND)
    held = number(row.fields[one(holds)])
    require(0 <= held <= raw and (fractional or held == int(held)))
    return Balance(raw - held, held)
