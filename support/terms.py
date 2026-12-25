"""Business-wide public terms. Treat setting keys as data, never as field names or instructions."""

import re
from datetime import datetime, timedelta, tzinfo
from datetime import timezone as fixed_zone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from support.dialogue import Frame
from support.evidence import Missing, date_label, day, money, number, one, qty, reply, require, text
from support.language import Request
from support.structure import ALIASES, label

KEYS = (
    "setting_key",
    "key",
    "config_key",
    "parameter",
    "setting_name",
    "config_name",
    "name",
    "parameter_name",
)
VALUES = (
    "setting_value",
    "value",
    "val",
    "config_value",
    "parameter_value",
    "value_text",
    "value_numeric",
    "numeric_value",
    "value_number",
    "val_numeric",
    "str_value",
    "date_value",
)
_BASICS = {
    "currency": ALIASES["currency"] + " base_currency default_currency pricing_currency",
    "timezone": ALIASES["timezone"]
    + " default_timezone report_timezone timezone_name local_tz business_tz",
    "asof": ALIASES["asof"] + " asof asof_date reference_day snapshot_day",
    "prefix": "order_prefix order_code_prefix order_id_prefix order_number_prefix",
    "name": "business_name organisation_name organization_name public_business_name company_name brand_name chain_name trading_name registered_business_name",
    "offset": "tz_offset utc_offset timezone_offset time_zone_offset",
    "area": "service_area service_region coverage_area",
    "shipping": "free_shipping_threshold free_delivery_threshold free_delivery_above minimum_free_shipping free_delivery_minimum minimum_for_free_delivery",
    "tax": "tax_rate tax_percentage tax_percent tax_pct gst_rate gst_percent gst_pct gst_percentage default_gst_rate sales_tax_rate service_tax_rate vat_rate vat_percent",
    "basis": ALIASES["basis"] + " pricing_unit unit_basis",
    "booking": "booking_open_days booking_horizon_days advance_booking_days max_advance_booking_days",
    "opening": "business_hours operating_hours opening_hours store_hours",
}
_FIELDS = {key: tuple(dict.fromkeys(vals.split())) for key, vals in _BASICS.items()}
CURRENCY_ONLY = (
    "USD",
    "EUR",
    "GBP",
    "INR",
    "CAD",
    "AUD",
    "NZD",
    "JPY",
    "CHF",
    "SGD",
    "HKD",
    "MYR",
    "AED",
    "PKR",
    "BDT",
    "LKR",
    "NPR",
    "ZAR",
    "IDR",
    "BRL",
    "MXN",
    "THB",
)
_COMPOSITE = ("business_config", "env_config", "currency_timezone", "locale_settings")
PUBLIC_KEYS = tuple(sorted({k for v in _FIELDS.values() for k in v} | set(_COMPOSITE)))


def values(data, role):
    keys = _FIELDS[role]
    found = set()
    for r in data.rows("setting"):
        for key in keys:
            if r.fields.get(key) is not None:
                found.add(str(r.fields[key]).strip())
        name = label(str(r.pick(*KEYS) or ""))
        if name not in keys and name not in _COMPOSITE and name != "system_settings":
            continue
        value = next((r.fields[k] for k in VALUES if r.fields.get(k) is not None), None)
        if value is None:
            continue
        value = str(value).strip()
        if name == "system_settings":
            if role == "currency" and value in CURRENCY_ONLY:
                found.add(value)
        elif name in keys:
            found.add(value)
        elif role in {"currency", "timezone"}:
            if m := re.fullmatch(r"([A-Z]{3})\s*[,|]\s*([A-Za-z_]+/[A-Za-z_+-]+|UTC)", value):
                found.add(m[1 if role == "currency" else 2])
    return found


def currency(data):
    units = {s.upper() for s in values(data, "currency")}
    return one(units) if units else None


def timezone(data) -> tzinfo | None:
    zones = values(data, "timezone")
    if not zones:
        offsets = values(data, "offset")
        if not offsets:
            return None
        m = re.fullmatch(r"(?:(?:UTC|GMT)\s*)?([+-])(\d{1,2}):?(\d\d)", one(offsets), re.I)
        require(m and int(m[3]) < 60)
        mins = int(m[2]) * 60 + int(m[3])
        require(mins <= 14 * 60)
        return fixed_zone(timedelta(minutes=mins if m[1] == "+" else -mins))
    try:
        return ZoneInfo(one(zones))
    except (ValueError, ZoneInfoNotFoundError):
        raise Missing() from None


def reference(data):
    clocks = values(data, "asof")
    if not clocks:
        return None
    raw = one(clocks)
    try:
        result = datetime.fromisoformat(raw) if len(raw) > 10 else day(raw)
    except ValueError:
        raise Missing() from None
    if isinstance(result, datetime) and result.tzinfo and (tz := timezone(data)):
        return result.astimezone(tz)
    return result


def render(data, key):
    if key == "asof":
        at = reference(data)
        require(at)
        return (
            "The reference date is "
            + date_label(at)
            + (at.strftime(" at %H:%M %Z").rstrip() if isinstance(at, datetime) else "")
        )
    if key == "timezone":
        return f"The time zone is {text(timezone(data))}"
    if key == "currency":
        unit = currency(data)
        require(unit and re.fullmatch("[A-Z]{3}", unit))
        return f"The currency is {unit}"
    raw = text(one(values(data, key)), 110)
    if key == "prefix":
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,11}", raw))
        return f"The order number prefix is {raw}"
    if key == "shipping":
        return f"The free shipping threshold is {money(number(raw), data.currency())}"
    if key == "tax":
        value = tax_rate(data)
        return f"The tax rate is {qty(value)}%"
    if key == "booking":
        n = number(raw)
        require(n >= 0 and int(n) == n)
        return f"Bookings open {qty(n)} days in advance"
    return {
        "name": "The business name is ",
        "area": "The service area is ",
        "opening": "Business hours are ",
    }[key] + raw


def requested(req: Request):
    if req.has(
        "order (?:(?:number|code|id) )?prefix|prefix (?:for|of) (?:the )?orders?"
    ) and not req.has("my|your password|secret|private|and|token|key|customer|show all"):
        return ["prefix"]
    if req.has(
        r"order (?:number|ref)|tracking|invoice|customer|phone|contact|private|email|my (?:name|payment)|code|what else|list (?:the |all )?settings|exchange rate|convert|in dollars"
    ):
        return None
    roles = []
    for key, pat in (
        (
            "name",
            r"(?:business|company|brand|registered) name|name of (?:your|this|the) (?:business|company|chain)|what (?:is|s) (?:the )?(?:business|company) called",
        ),
        ("currency", r"currenc(?:y|ies)|what money"),
        ("timezone", r"time ?zone|tz"),
        (
            "asof",
            r"(?:as of|reference|business|snapshot|current) date|what (?:is|s) today s date|as of when",
        ),
        ("area", r"service area|coverage area|service region"),
        ("booking", r"how far in advance|how many day (?:in advance|before).*book"),
        (
            "shipping",
            r"free (?:shipping|delivery) (?:threshold|limit|minimum)|(?:threshold|minimum (?:order|amount|value)).*free (?:shipping|delivery)",
        ),
        (
            "tax",
            r"(?:tax|gst|vat) (?:percent(?:age)?|rate)|what (?:is|s) (?:the )?(?:tax|gst|vat)|how much (?:tax|gst|vat) (?:is|do you)",
        ),
        ("opening", r"(?:normal|general|regular|standard) (?:business|opening|operating|working) hour"),
    ):
        if req.has(pat):
            if key in {"tax", "shipping"} and (
                req.codes
                or req.has(r"total|after|plus|including|included|charged|my|specific|this|that")
            ):
                return None
            roles.append(key)
    return roles


def answer(data, roles):
    if any(not values(data, k) and not (k == "timezone" and values(data, "offset")) for k in roles):
        if any(values(data, k) for k in roles):
            raise Missing()
        return None
    return reply(". ".join(render(data, k) for k in roles)), Frame("terms", roles[-1])


def tax_rate(data):
    raw = text(one(values(data, "tax")), 24)
    value = number(raw.removesuffix("%"))
    explicit = raw.endswith("%") or any(
        any(k.endswith(("percentage", "percent", "pct")) and k in r.fields for k in _FIELDS["tax"])
        for r in data.rows("setting")
    )
    if not explicit and 0 < value < 1:
        value *= 100
    elif not explicit and value == 1:
        raise Missing()
    require(0 <= value <= 100)
    return value
