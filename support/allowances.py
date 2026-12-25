"""Per-period and flat allowances. Never conflate a quota with remaining usage."""

import re

from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import Limit, Request, as_number, boundary
from support.reader import Data, Row

_DATA = {"data_gb", "daily_gb", "total_gb", "allowance_gb", "data_per_day_gb", "data_limit_gb"}


def supports(data: Data):
    return any(
        _DATA.intersection(shape.fields) for shape in data.shapes.values() if shape.kind == "offer"
    )


def _period(row: Row):
    value = row.pick("allowance_period", "period", "cycle", "recurrence", "data_period", "frequency")
    if value is not None:
        require(
            str(value).casefold()
            in {"day", "daily", "per day", "total", "fixed", "once", "one-time", "flat"}
        )
        return "daily" if "day" in str(value).casefold() or "daily" == str(value).casefold() else "total"
    if row.has("daily_gb", "data_per_day_gb"):
        return "daily"
    if row.has("total_gb"):
        return "total"
    if row.has("is_daily") and isinstance(row.pick("is_daily"), bool):
        return "daily" if row.pick("is_daily") else "total"
    return None


def _gb(row):
    fields = [k for k in _DATA if row.fields.get(k) is not None]
    return number(row.fields[one(fields)])


def _days(row):
    return number(
        row.pick("validity_days", "duration_days", "valid_days", "valid_for_days", "days_valid")
    )


def _code(row):
    return text(row.get("code") or row.get("name"))


def allowance(data: Data, req: Request):
    plans = [r for r in data.rows("offer") if _DATA.intersection(r.fields) and r.active()]
    require(
        plans and not req.has("rollover|carry forward|calls?|sms|download|speed|international|top up")
    )
    frame = req.prior.switch("allowance")
    explicit = next((w for w in req.codes if any(_code(r) == w for r in plans)), None)
    if explicit:
        frame = Frame("allowance", frame.operation).edit(code=explicit)
    else:
        require(not any(re.fullmatch(r"[A-Za-z]\d+", w) for w in req.codes))
    limit = boundary(req.q)
    if req.has("which|packs|options|find|list") and not explicit:
        frame = Frame("allowance", "list")
    if limit:
        frame = frame.edit(op=limit.op, cap=limit.amount)
    elif frame.get("cap"):
        limit = Limit(frame.get("op"), number(frame.get("cap")))
    if req.has("ott|streaming|roaming"):
        op = "benefit"
    elif req.has(r"remaining|left|balance"):
        op = "balance"
    elif limit and not frame.get("code"):
        op = "list"
    elif req.has("validity|chalega|valid|lasts"):
        op = "validity"
    elif req.has(r"quota|data kitna|daily allowance|data volume"):
        op = "data"
    elif req.has(r"price|cost|how much|recharge"):
        op = "price"
    elif req.has(r"detail\w*|benefits?|used"):
        op = "details"
    else:
        op = frame.operation or "list"
    frame = frame.switch("allowance", op)
    amount = None
    if m := re.search(r"\b(\w+(?:\.\d+)?) (gb|mb)\b", req.q):
        amount = as_number(m[1])
        require(amount is not None and amount >= 0)
        if m[2] == "mb":
            ratio = one(
                {number(r.pick("mb_per_gb")) for r in data.rows("setting") if r.has("mb_per_gb")}
            )
            require(ratio > 0)
            amount /= ratio
        if req.has("used|consumed|spent"):
            frame = frame.edit(used=amount, period_used="daily" if req.has("today|daily") else "total")
        else:
            frame = frame.edit(data=amount)
    days = None
    if m := re.search(r"\b(\d+) day\b", req.q):
        days = number(m[1])
        if op != "validity":
            frame = frame.edit(days=days)
    if not frame.get("code"):
        if req.has("daily|every day|per day"):
            frame = frame.edit(period="daily")
        elif req.has("total|fixed|overall|one time"):
            frame = frame.edit(period="total")
    if code := frame.get("code"):
        plans = [one(r for r in plans if _code(r) == code)]
    if frame.get("period"):
        require(all(_period(r) for r in plans))
        plans = [r for r in plans if _period(r) == frame.get("period")]
    if frame.get("data"):
        plans = [r for r in plans if _gb(r) == number(frame.get("data"))]
    if frame.get("days"):
        plans = [r for r in plans if _days(r) == number(frame.get("days"))]
    if limit:
        plans = [r for r in plans if limit.accepts(r.amount())]
    require(plans)
    lines = []
    for row in sorted(plans, key=lambda r: (r.amount(), _code(r))):
        code = _code(row)
        if op == "benefit":
            if req.has("roaming"):
                feature = "roaming"
                flag = row.pick("roaming", "roaming_included", "includes_roaming")
            else:
                feature = "a streaming subscription"
                flag = row.pick(
                    "streaming_included", "ott_included", "includes_ott", "includes_streaming"
                )
            require(isinstance(flag, bool))
            lines.append(
                f"Yes, {code} includes {feature}" if flag else f"No, {code} does not include {feature}"
            )
        elif op == "balance":
            require(_period(row) == frame.get("period_used"))
            left = _gb(row) - number(frame.get("used"))
            require(left >= 0)
            lines.append(
                f"{code} has {qty(left)} GB remaining" + (" today" if _period(row) == "daily" else "")
            )
        elif op == "validity":
            duration = _days(row)
            prefix = "" if days is None else ("Yes, " if duration >= days else "No, ")
            lines.append(f"{prefix}{code} is valid for {qty(duration)} days")
        elif op == "price":
            lines.append(f"{code} costs {money(row.amount(), data.currency(row))}")
        else:
            period = _period(row)
            require(period)
            line = f"{code} includes {qty(_gb(row))} GB {period}"
            if op != "data":
                line += f" for {qty(_days(row))} days at {money(row.amount(), data.currency(row))}"
            lines.append(line)
    return reply(". ".join(lines)), frame
