"""Business-wide public terms. Treat setting keys as data, never as field names or instructions."""

import re
from datetime import datetime, timedelta, tzinfo
from datetime import timezone as fixed_zone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from support.dialogue import Frame
from support.evidence import (
    Missing,
    clock,
    date_label,
    day,
    money,
    number,
    one,
    qty,
    reply,
    require,
    text,
)
from support.language import Request, tokens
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
    + " default_timezone report_timezone timezone_name base_timezone local_tz business_tz primary_timezone reporting_timezone",
    "asof": ALIASES["asof"] + " asof asof_date reference_day snapshot_day as_of_reference",
    "prefix": "order_prefix order_code_prefix order_id_prefix order_number_prefix",
    "name": "business_name organisation_name organization_name public_business_name company_name brand_name chain_name trading_name registered_business_name shop_name store_name",
    "offset": "tz_offset utc_offset timezone_offset time_zone_offset",
    "area": "service_area service_region coverage_area",
    "shipping": "free_ship_threshold free_shipping_threshold free_delivery_threshold free_delivery_above minimum_free_shipping free_delivery_minimum free_delivery_min minimum_for_free_delivery free_delivery_min_inr",
    "exchange_days": "exchange_window_days exchange_period_days",
    "return_days": "return_window_days sale_return_window_days return_period_days",
    "grace_hours": "late_fee_grace_hours return_grace_hours late_return_grace_hours grace_period_hours",
    "rental_days": "max_rental_days maximum_rental_days max_duration_days",
    "waiver_enabled": "damage_waiver_available offers_damage_waiver",
    "order_minimum": "min_order_amount minimum_order_amount min_pickup_amount pickup_min_order minimum_pickup_amount minimum_order_value",
    "group_limit": "max_group_size maximum_group_size max_people_per_group maximum_people_per_group",
    "basket_limit": "max_items_per_order maximum_items_per_order max_order_items",
    "point_value": "loyalty_point_value point_value loyalty_point_value_inr point_value_inr value_per_point value_per_loyalty_point loyalty_point_worth",
    "loyalty": "loyalty_threshold_inr loyalty_threshold loyalty_spend_threshold loyalty_minimum_spend",
    "tax": "tax_rate tax_percentage tax_percent tax_pct gst_rate gst_percent gst_pct gst_percentage default_gst_rate sales_tax_rate service_tax_rate vat_rate vat_percent gst_rate_percent gst_rate_pct vat_rate_percent tax_rate_percent",
    "basis": ALIASES["basis"] + " pricing_unit unit_basis fare_unit",
    "adult": "default_adult_rate default_adult_fee default_adult_price standard_adult_rate",
    "express": "express_delivery_enabled express_shipping_enabled express_delivery_available express_shipping_available",
    "cod_enabled": "cod_allowed cod_enabled allow_cod is_cod_allowed accepts_cod cash_on_delivery_enabled cash_on_delivery_allowed",
    "booking": "booking_window_days booking_open_days booking_horizon_days advance_booking_days max_advance_booking_days",
    "opening": "business_hours operating_hours opening_hours store_hours",
    "open": "open_time opening_time opens_at store_open_time business_open_time",
    "close": "close_time closing_time closes_at store_close_time business_close_time",
    "home": "home_service_enabled home_service_available offers_home_service home_service_supported",
    "preorder": "accepts_online_preorder accepts_online_preorders online_preorders_enabled online_preorder_enabled",
    "advance_hours": "max_advance_order_hours maximum_advance_order_hours preorder_window_hours max_preorder_hours",
    "minimum_deposit": "min_instalment_percent minimum_instalment_percent minimum_installment_percent min_installment_percent",
    "service_minimum": "free_service_threshold_inr free_service_threshold free_service_minimum",
    "service_price": "standard_service_fee_inr standard_service_fee standard_labour_fee standard_labor_fee",
    "service_duration": "default_service_duration_minutes default_duration_minutes",
    "vehicles": "max_vehicles_per_day maximum_vehicles_per_day vehicles_per_day_limit",
    "cutoff": "booking_cutoff_hours reservation_cutoff_hours",
    "fuel": "fuel_surcharge_pct fuel_surcharge_percent fuel_surcharge_percentage",
    "cod": "cod_handling_fee cod_fee cash_on_delivery_fee",
    "parcel_limit": "max_parcel_weight_kg maximum_parcel_weight_kg max_weight_per_parcel_kg",
    "redirections": "free_redirections free_redirection_attempts free_reroute_attempts free_replacement_attempts",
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
# A key/value settings row with an explicit public compound field. Refuse
# unknown keys in the projection before the composite can leave PostgreSQL.
_CONFIG_PART = r" *(currency *: *[a-z]{3}|timezone *: *[a-z_]+(/[a-z_+-]+){0,3}|asof *: *[0-9]{4}-[0-9]{2}-[0-9]{2}) *"
_LOCALE_TRIPLE = (
    "(" + "|".join(CURRENCY_ONLY) + ")"
    r"[|](UTC|[a-z_]+(/[a-z_+-]+){1,3})[|]([0-9]{4}-[0-9]{2}-[0-9]{2})"
)
CONFIG_PATTERN = "^(" + _CONFIG_PART + "(;" + _CONFIG_PART + "){1,2}|" + _LOCALE_TRIPLE + ")$"
_COMPOSITE = ("business_config", "env_config", "currency_timezone", "locale_settings")
PUBLIC_KEYS = tuple(sorted({k for v in _FIELDS.values() for k in v} | set(_COMPOSITE)))


def values(data, role):
    keys = _FIELDS[role]
    found = set()
    for r in data.rows("setting"):
        if not r.active():
            continue
        for key in keys:
            if key != "free_replacement_attempts" and r.fields.get(key) is not None:
                found.add(str(r.fields[key]).strip())
        name = label(str(r.pick(*KEYS) or ""))
        if (
            name not in keys
            and name not in _COMPOSITE
            and name not in {"system_settings", "system_config"}
        ):
            continue
        value = next((r.fields[k] for k in VALUES if r.fields.get(k) is not None), None)
        if value is None:
            continue
        value = str(value).strip()
        if name == "system_settings":
            if role == "currency" and value in CURRENCY_ONLY:
                found.add(value)
        elif name in keys:
            if role == "redirections" and name == "free_replacement_attempts":
                # A replacement is not a redirection unless the key's
                # definition explicitly describes the latter, per booking.
                if not re.fullmatch(
                    r"(?:number of )?free redirection attempts per booking[.]?",
                    str(r.pick("description") or ""),
                    re.I,
                ):
                    continue
            found.add(value)
        elif role in {"currency", "timezone"} and name != "system_config":
            if m := re.fullmatch(r"([A-Z]{3})\s*[,|]\s*([A-Za-z_]+/[A-Za-z_+-]+|UTC)", value):
                found.add(m[1 if role == "currency" else 2])
        elif name == "system_config" and role in {"timezone", "currency", "asof"}:
            if m := re.fullmatch(_LOCALE_TRIPLE, value, re.I):
                # Only the whole public triple is meaningful. Reject malformed
                # zones/dates rather than interpreting one private fragment.
                try:
                    ZoneInfo(m[2])
                    day(m[4])
                except (ValueError, ZoneInfoNotFoundError, Missing):
                    continue
                found.add(m[{"currency": 1, "timezone": 2, "asof": 4}[role]])
                continue
            for item in value.split(";"):
                m = re.fullmatch(r"\s*(currency|timezone|asof)\s*:\s*([a-z0-9_./+:-]+)\s*", item, re.I)
                if m and m[1].casefold() == role:
                    found.add(m[2])
    return found


def currency(data):
    aliases = {
        "INDIAN RUPEE": "INR",
        "INDIAN RUPEES": "INR",
        "US DOLLAR": "USD",
        "US DOLLARS": "USD",
        "UNITED STATES DOLLAR": "USD",
        "EURO": "EUR",
        "EUROS": "EUR",
        "POUND STERLING": "GBP",
        "SINGAPORE DOLLAR": "SGD",
        "AUSTRALIAN DOLLAR": "AUD",
        "CANADIAN DOLLAR": "CAD",
    }
    units = {aliases.get(s.upper(), s.upper()) for s in values(data, "currency")}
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


def boolean(raw):
    require(raw.casefold() in {"true", "false", "yes", "no", "1", "0"})
    return raw.casefold() in {"true", "yes", "1"}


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
    if key == "point_value":
        amount = number(raw)
        unit = data.currency()
        if any(r.has("loyalty_point_value_inr", "point_value_inr") for r in data.rows("setting")):
            require(not unit or unit == "INR")
            unit = "INR"
        require(amount >= 0 and unit)
        return f"One loyalty point is worth {money(amount, unit)}"
    if key == "shipping":
        return f"The free shipping threshold is {money(number(raw), data.currency())}"
    if key == "adult":
        amount = number(raw)
        require(amount >= 0)
        return f"The default adult rate is {money(amount, data.currency())}"
    if key == "tax":
        value = tax_rate(data)
        return f"The tax rate is {qty(value)}%"
    if key in {"home", "preorder", "cod_enabled"}:
        flag = boolean(raw)
        if key == "cod_enabled":
            return "Cash on delivery is enabled" if flag else "No. Cash on delivery is not available"
        if key == "home":
            return "Home service is available" if flag else "Home service is not available"
        message = "Online preorders are accepted" if flag else "Online preorders are not accepted"
        if flag and values(data, "advance_hours"):
            message += " up to " + render(data, "advance_hours") + " in advance"
        return message
    if key in {"service_duration", "cutoff", "advance_hours", "vehicles", "minimum_deposit"}:
        n = number(raw)
        require(n >= 0)
        if key == "minimum_deposit":
            require(n <= 100)
            return f"The minimum instalment is {qty(n)}%"
        require(int(n) == n)
        return {
            "service_minimum": "free_service_threshold_inr free_service_threshold free_service_minimum",
            "service_price": "standard_service_fee_inr standard_service_fee standard_labour_fee standard_labor_fee",
            "service_duration": f"The default service duration is {qty(n)} minutes",
            "cutoff": f"The booking cutoff is {qty(n)} hours",
            "advance_hours": f"{qty(n)} hours",
            "vehicles": f"The daily limit is {qty(n)} vehicles",
        }[key]
    if key in {"exchange_days", "return_days", "basket_limit"}:
        amount = number(raw)
        require(amount >= 0 and int(amount) == amount)
        if key == "basket_limit":
            return f"The stated maximum is {qty(amount)} items per order"
        label = "exchange" if key == "exchange_days" else "return"
        return f"The listed {label} window is {qty(amount)} days"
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
    if re.fullmatch(
        r"(?:(?:what s|what is|how much is|value of|the|value|a|one|1|ek|of|per|each|loyalty|reward) )+point(?: (?:ki|ka|value|kya|hai|worth|in|rs|rupees|inr))*",
        req.q,
    ) and req.has("value|worth|how much"):
        return ["point_value"]
    if (
        req.prior.topic in {"basket", "checkout"}
        and req.has("tax|gst|vat")
        and not req.has("rate|percentage")
    ):
        return None
    if (
        re.fullmatch(
            r"(?:what happens if (?:i|we) spend|(?:what is|what s|tell me) (?:the |your )?loyalty (?:threshold|minimum|limit))(?: (?:\d+(?:[.,]\d+)*k?|rs|inr|usd|gbp|eur|dollar|dollars|rupees?|please))*",
            req.q,
        )
        and req.prior.operation != "shipping"
    ):
        return ["loyalty"]
    if not req.has(
        "my|this|that|today|last|damaged|opened|custom|only|online|offline|clearance|refund|policy|after|before|shipping|late|except|if|terms?|conditions?|rules?|exclusions?|requirements?|exceptions?"
    ):
        if (
            req.has(
                r"(?:return|exchange) (?:window|period|time limit)|how many day.*(?:return|exchange)"
            )
            and not req.codes
        ):
            return [k + "_days" for k in ("return", "exchange") if req.has(k)]
        if (
            req.has("items?|item count")
            and req.has("per order|in one order|single order")
            and req.has("maximum|max|limit|how many")
        ):
            return ["basket_limit"]
    if req.has(
        "order (?:(?:number|code|id) )?prefix|prefix (?:for|of) (?:the )?orders?"
    ) and not req.has("my|your password|secret|private|and|token|key|customer|show all"):
        return ["prefix"]
    if req.has("currency code") and not req.has(
        "account|card|exchange|convert|order|booking|rate|password"
    ):
        return ["currency"]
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
            r"(?:as of|reference|business|snapshot|current|reporting) date|what (?:is|s) today s date|as of when",
        ),
        ("area", r"service area|coverage area|service region"),
        (
            "booking",
            r"how far in advance|how many day (?:in advance|before).*book|(?:advance )?booking (?:window|horizon)|advance booking (?:limit|kitna)|kitna day (?:se |pehle )?(?:advance|.*advance book)|booking kitna day pehle|kitna day pehle (?:book|booking)",
        ),
        ("adult", r"(?:standard|default) adult (?:fee|rate|price)"),
        ("preorder", r"online pre ?orders?|pre ?orders? online"),
        ("home", r"home service|(?:service|repair).*ghar (?:pe|par)|ghar (?:pe|par).*service"),
        ("service_duration", r"default (?:service )?duration|standard service duration"),
        ("minimum_deposit", r"min(?:imum)? install?ment percent(?:age)?"),
        ("cutoff", r"booking cutoff|reservation cutoff"),
        (
            "vehicles",
            r"vehicles?.*(?:one day|per day|in a day|ek (?:hi )?day|daily)|(?:per day|ek (?:hi )?day|daily).*vehicles?",
        ),
        (
            "shipping",
            r"free (?:shipping|delivery) (?:ka |ke liye )?(?:threshold|limit|minimum)|(?:threshold|minimum (?:order|amount|value)).*free (?:shipping|delivery)",
        ),
        (
            "tax",
            r"(?:tax|gst|vat) (?:percent(?:age)?|rate)|what (?:is|s) (?:the )?(?:tax|gst|vat)|how much (?:tax|gst|vat) (?:is|do you)",
        ),
        ("opening", r"(?:normal|general|regular|standard) (?:business|opening|operating|working) hour"),
    ):
        if req.has(pat):
            if key in {"tax", "shipping"} and (
                (req.codes and not req.has(r"settings (?:on|as of|dated)"))
                or req.has(r"total|after|plus|including|included|charged|my|specific|this|that")
            ):
                return None
            roles.append(key)
    if (
        req.has("cod|cash on delivery")
        and req.has(
            "accept|allow|allowed|offer|possible|available|enabled|milta|accepted|pay|do you|can i|hota"
        )
        and not req.has(
            "extra|fees?|charges?|how much|handling|surcharge|collection|waive|refund|freight|on top"
        )
        and not any(not v.isdigit() for v in req.codes)
    ):
        roles.append("cod_enabled")
    return roles


def hours(data, req):
    """Opening hours in a single business-wide record, where no branch was named."""
    if not values(data, "open") or not values(data, "close"):
        return None
    names = values(data, "name")
    scope = set(
        "what when at do does is are the time it your you business store shop open opens opening closes closing close hour from to until daily and of s operate operation working kya kitna hai hain kab hota baje tak khula band khulta khulti ki ke ka aur aapke aapki".split()
    )
    scope.update(word for v in names for word in tokens(v, language=True))
    if set(req.parts) - scope:
        return None
    start = clock(one(values(data, "open")))
    end = clock(one(values(data, "close")))
    require(start != end)
    prefix = text(one(names)) if names else "The business"
    return reply(f"{prefix} opens at {start} and closes at {end}"), Frame("terms", "hours")


def answer(data, roles, req: Request):
    if req.has("settings (?:on|as of|dated)"):
        from dateutil.parser import parse

        q = re.split(r"\bsettings (?:on|as of|dated)\s+", req.q)
        require(len(q) == 2)
        require(
            re.fullmatch(r"(?:\d{1,2} [a-z]{3,9} \d{4}|[a-z]{3,9} \d{1,2} \d{4}|\d{4} \d\d \d\d)", q[1])
        )
        try:
            requested_date = (
                datetime.strptime(q[1], "%Y %m %d").date()
                if q[1][0:4].isdigit()
                else parse(q[1], fuzzy=False, dayfirst=True).date()
            )
        except (ValueError, OverflowError):
            raise Missing() from None
        require(
            len(re.findall(r"\d+", q[1])) >= 2
            and re.search(r"\b\d{4}\b", q[1])
            and requested_date == day(reference(data))
        )
    if "home" in roles and req.has(
        "charge|cost|fee|at my|how much|price|which|location|in my|area|where|tomorrow|for me"
    ):
        return None
    if "vehicles" in roles:
        return None
    if any(not values(data, k) and not (k == "timezone" and values(data, "offset")) for k in roles):
        if any(values(data, k) for k in roles):
            raise Missing()
        return None
    if "cod_enabled" in roles:
        if boolean(one(values(data, "cod_enabled"))) and req.has(
            r"\d+|orders?|for|with|at|in|only|above|below|to|maximum|minimum|limit|threshold|policy|rules?|conditions?"
        ):
            # A global switch cannot establish eligibility for a particular purchase.
            return None
    if roles == ["loyalty"]:
        from support.thresholds import loyalty

        return loyalty(data, req), Frame("terms", "loyalty")
    return reply(". ".join(render(data, k) for k in roles)), Frame("terms", roles[-1])


def tax_rate(data):
    raw = text(one(values(data, "tax")), 24)
    value = number(raw.removesuffix("%"))
    explicit = raw.endswith("%") or any(
        any(
            k.endswith(("percentage", "percent", "pct"))
            and (k in r.fields or k == label(str(r.pick(*KEYS) or "")))
            for k in _FIELDS["tax"]
        )
        for r in data.rows("setting")
    )
    if not explicit and 0 < value < 1:
        value *= 100
    elif not explicit and value == 1:
        raise Missing()
    require(0 <= value <= 100)
    return value
