"""Daily rental prices, multi-location inventory and after-return charges."""

import re

from support import faq, ledger, policy, ranges, terms, time_math
from support.dialogue import Frame
from support.evidence import money, number, one, qty, reply, require, text
from support.language import as_number, normalize
from support.market import add_sites, site_label
from support.matching import Index
from support.relevance import unbound

_RENT = ledger.money_fields("daily_rate rate_per_day daily_rent rent_per_day daily_price rental_per_day")
_DEPOSIT = ledger.money_fields("security_deposit refundable_deposit deposit_amount deposit")
_DAMAGE = ledger.money_fields("damage_fee damage_charge damage_total")
_LATE = ledger.money_fields("late_fee late_charge late_return_fee")
_BILLED = ledger.money_fields("total_charged charged_amount total_charge final_charge amount_charged")
_FULL = ledger.money_fields("line_subtotal subtotal line_total")
_ADDRESS = (
    "address_line",
    "branch_address",
    "store_address",
    "street_address",
    "outlet_address",
    "address",
)
_WAIVER = (
    "is_damage_waiver_eligible",
    "waiver_eligible",
    "damage_waiver_eligible",
    "is_waiver_eligible",
)
_TOTAL = ("units_total", "total_units", "total_quantity", "total_count")
_WORDS = "rental rent daily per day hiring hire deposit refundable security waiver damage gear equipment how long s right now branch store keep somewhere in available actually bookable still come take listed charge them which where exactly there their his with me kya wala wali uska unka total stock stockroom quantity a unit does damaged scratch scratched cover apply include rentals add on".split()


def supported(data):
    return any(
        s.kind == "offer" and s.fields.keys() & set(_RENT) and s.fields.keys() & set(_DEPOSIT)
        for s in data.shapes.values()
    ) and any(
        s.kind == "stock" and s.fields.keys() & set(_TOTAL) and s.candidates("stock")
        for s in data.shapes.values()
    )


def _rules(data, pattern):
    return [
        policy.clause_text(r)
        for r in data.rows("rule")
        if r.get("body")
        and faq.allowed(r)
        and policy.current_rule(data, r)
        and re.search(pattern, str(r.get("body")), re.I)
    ]


def _grace(data):
    values = {number(s) for s in terms.values(data, "grace_hours")}
    for body in _rules(data, r"\bgrace\b"):
        for n in re.findall(r"\bgrace(?: period)? (?:of |is )?(\d+) hours?\b", body, re.I):
            values.add(number(n))
    return one(values)


def _late_rules(data):
    clauses = _rules(data, r"\blate (?:fees?|returns?|charges?)\b|\bgrace period\b")
    clauses = [c for c in clauses if not re.search(r"\bdeposit|outstanding late fees\b", c, re.I)]
    require(clauses)
    if any("grace" in s.casefold() for s in clauses):
        _grace(data)
    return reply(" ".join(sorted(set(clauses))))


def _waiver(data, req, products):
    rules = _rules(data, r"\b(?:damage )?waiver\b")
    matching = []
    general = []
    words = set(normalize(req.q).split())
    if len(products) == 1:
        words.update(normalize(text(products[0].get("name"))).split())
    for rule in rules:
        s = normalize(rule)
        if m := re.search(
            r"\b(?:not apply to|exclude|not available for) (.+?)(?: regardless| due to| even if|$)", s
        ):
            targets = set(m[1].split()) - {
                "a",
                "for",
                "any",
                "the",
                "of",
                "or",
                "and",
                "to",
                "item",
                "product",
                "damage",
            }
            if words & targets:
                matching.append(rule)
        else:
            general.append(rule)
    if matching:
        return reply(one(matching))
    if req.has("scratch|scratched|loss|cover|covered|covering|limit|water|amount"):
        require(general and not req.has("for it|mine|scratched|my"))
        return reply(" ".join(sorted(rules)))
    row = one(products)
    eligible = row.pick(*_WAIVER)
    require(type(eligible) is bool)
    available = terms.values(data, "waiver_enabled")
    if available:
        flag = one(available).casefold()
        require(flag in {"true", "false", "1", "0", "yes", "no"})
        if flag in {"false", "0", "no"}:
            return reply("The damage waiver is currently disabled")
    if not eligible:
        return reply(f"No. {text(row.get('name'))} is not eligible for the damage waiver")
    require(row.active())
    answer = f"{text(row.get('name'))} is marked as waiver-eligible"
    return reply(". ".join([answer, *sorted(rules)]))


def _index(products, sites):
    index = Index()
    for i, row in enumerate(products):
        for v in (row.get("name"), row.pick("short_label", "short_name", "alias")):
            index.add(i, "product", v)
        index.add(i, "product", row.get("code"), exact=True)
        index.add(i, "kind", row.get("category"), exact=True)
    add_sites(index, sites)
    for i, site in enumerate(sites):
        if address := site.pick(*_ADDRESS):
            for part in str(address).split(","):
                if not any(c.isdigit() for c in part):
                    index.add(i, "place", part)
    for role in ("product", "place"):
        index.exclude_fragments(
            role, "rentals hire camera audio gear video branch kit lens location daily".split()
        )
    return index


def _site(data, req, frame, hits, sites):
    site = one(sites)
    title = site_label(site)
    if req.has("where|address|location|directions"):
        address = text(site.pick(*_ADDRESS), 240)
        require(
            not re.search(
                r"\b(?:home|personal|private|resident|billing|care of|staff|employee|owner|manager)\b|(?:\d[ ()+-]*){9}",
                address,
                re.I,
            )
        )
        return reply(f"{title} is at {address}"), frame.switch("rental_stock", "site")
    if req.has("inventory|keep|carry|gear") and "kind" in hits:
        kind = hits["kind"].utterance
        require(re.fullmatch(r"[a-z]{3,25}", kind))
        value = site.pick(f"has_{kind}_inventory", f"stocks_{kind}", f"has_{kind}_gear")
        require(type(value) is bool)
        return reply(
            title + (" has " if value else " does not have ") + kind + " inventory listed"
        ), frame.switch("rental_stock", "site")
    return None


def _stock(data, items, sites):
    cells = {}
    for r in data.rows("stock"):
        if not r.has(*_TOTAL):
            continue
        item = one(data.related(r, "offer"))
        if item not in items:
            continue
        site = one(data.related(r, "site"))
        if site not in sites:
            continue
        total = number(r.pick(*_TOTAL))
        available = number(r.get("stock"))
        require(total == int(total) and available == int(available) and 0 <= available <= total)
        key = (site, item)
        require(key not in cells)
        cells[key] = (available, total)
    return cells


def _duration(data, req, hits, limits):
    days = re.findall(r"\b([\d,.]+|one|two|three|four|five|six|seven|eight|nine|ten) days?\b", req.q)
    if not days:
        return None
    require(
        not limits
        and not req.has(
            "late|return|refund|more than|under|over|less than|between|extra|another|already|extension"
        )
    )
    count = as_number(one(days))
    maximum = terms.values(data, "rental_days")
    require(count and count == int(count) and 1 <= count <= (number(one(maximum)) if maximum else 365))
    amounts = re.findall(
        r"\b(?:rent|hire|take|want|need) (\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b(?! day)",
        req.q,
    )
    if not amounts:
        amounts = re.findall(
            r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten) (?:of|units?|copies|pieces?)\b",
            req.q,
        )
    n = as_number(one(amounts)) if amounts else 1
    require(n and n == int(n) and 1 <= n <= 500)
    bound = {i for h in hits.values() for i in h.positions}
    numerals = [
        as_number(s) for i, s in enumerate(req.parts) if i not in bound and as_number(s) is not None
    ]
    require(all(v in {count, n} for v in numerals))
    return count, n


def answer(data, req):
    if req.has("late|grace") and not req.has("my|booking|order|charged|paid|pay|my account|waive"):
        return _late_rules(data), Frame("policy", "late")
    if req.has(
        "cancel|refund|return|late|grace|booking|history|charged|orders?|customer|pick ?up|extension|extend|delivery|repair|policy|rules?|already|hours?|open|closing"
    ):
        return None
    products = [r for r in data.rows("offer") if r.has(*_RENT) and r.has(*_DEPOSIT)]
    sites = data.rows("site")
    index = _index(products, sites)
    frame = req.prior.switch("rental_stock")
    fresh, _ = index.search(req, Frame())
    if "product" in fresh and not req.has("there|same|them|in that|also|instead|aur"):
        frame = Frame("rental_stock")
    if (
        not fresh
        and not frame.slots
        and not req.has("damage waiver|deposit|daily rate|gear|rent|rental")
    ):
        return None
    hits, frame = index.search(req, frame)
    require(
        not req.has(
            "without|except|not|no|after|tax|discount|coupon|promotion|tomorrow|yesterday|next|last|paid|pay now|why|lost|buy|other than|total stock|all branches combined|upfront"
        )
    )
    allowed = set(_WORDS)
    if req.has("damage waiver"):
        for rule in _rules(data, r"\bwaiver\b"):
            allowed.update(normalize(rule).split())
    require(not list(unbound(data, req, hits, allowed)))
    specific = hits.keys() & {"city", "place"}
    stores = [
        s
        for i, s in enumerate(sites)
        if s.active() and all(i in h.values for k, h in hits.items() if k in {"city", "place"})
    ]
    require(stores)
    if (
        specific
        and "product" not in hits
        and (
            req.has("where|address")
            or (frame.operation == "site" and req.has("keep|inventory|carry|gear"))
        )
    ):
        if result := _site(data, req, frame, hits, stores):
            return result
    selected = [
        r
        for i, r in enumerate(products)
        if all(i in h.values for k, h in hits.items() if k in {"product", "kind"})
    ]
    require(selected)
    limits = ranges.bounds(req.q, bare=True)
    # A new rate constraint must bind before a previous budget can be reused.
    if req.has(r"at most|\d[\d,.]* (?:a |per )?day se (?:kam|zyada|niche|neeche|upar)"):
        require(limits)
    if limits:
        frame = frame.edit(budget=ranges.pack(limits))
    elif frame.get("budget"):
        limits = ranges.unpack(frame.get("budget"))
    active = [
        r
        for r in selected
        if r.active() and ranges.within(ledger.price_of(r, data, _RENT).value, limits)
    ]
    cells = _stock(data, selected, stores)
    if not active and "product" in hits and not limits:
        row = one(selected)
        require(
            row.pick("is_discontinued", "discontinued") is True
            and req.has("available|daily rate|rent|bookable|per day")
        )
        require(not specific or cells)
        return reply(
            f"{text(row.get('name'))} is discontinued. The listed rate is {ledger.price_of(row, data, _RENT)} per day"
        ), frame
    if req.has("waiver|cover"):
        require(not req.has("fee|cost|price|pay|how much|per day|plus|days?"))
        return _waiver(data, req, active), frame.switch("rental_stock", "waiver")
    if duration := _duration(data, req, hits, limits):
        days, n = duration
        require(
            not req.has(
                "total deposit|with deposit|including deposit|plus deposit|refundable amount|waiver"
            )
        )
        item = one(active)
        rate = ledger.price_of(item, data, _RENT)
        deposit = ledger.price_of(item, data, _DEPOSIT)
        require(rate.currency == deposit.currency)
        line = f"{text(item.get('name'))}. {qty(n)} × {qty(days)} days × {rate} per day = {money(n * days * rate.value, rate.currency)} rent"
        if specific:
            site = one(stores)
            require((site, item) in cells)
            count = cells[site, item][0]
            line += f". {site_label(site)} lists {qty(count)} units available"
            if count < n:
                line += " which is below the requested quantity"
        line += f". Product deposit listed separately at {deposit}"
        return reply(line), frame.switch("rental_stock", "rate")
    stock = req.has(
        "stock|available|availability|still bookable|which branch|where|which store|how many units?|how many left|quantity|do you have|where can i rent"
    )
    if stock:
        require(
            not req.has(
                r"total|together|deposit|cheapest|lowest|highest|(?<!at )most|minimum|maximum|nearest|all units|any other"
            )
        )
        lines = []
        for (place, item), (n, total) in cells.items():
            if item in active and (n > 0 or (len(active) == 1 and len(stores) == 1)):
                lines.append(
                    f"{text(item.get('name'))} at {site_label(place)} has {qty(n)} of {qty(total)} units available at {ledger.price_of(item, data, _RENT)} per day"
                )
        if not lines:
            require(selected and active and (limits or specific or "product" in hits))
            require(all((s, r) in cells for s in stores for r in active))
            require(cells and all(not s.shape.relation.rls for s in data.rows("stock")))
            return reply(
                "No matching units are listed as available at the selected locations"
            ), frame.switch("rental_stock", "stock")
        return reply(". ".join(sorted(lines))), frame.switch("rental_stock", "stock")
    if frame.operation == "stock":
        active = [r for r in active if any(t is r and n > 0 for (_, t), (n, _) in cells.items())]
    row = one(active)
    require(not specific or any(t is row for _, t in cells))
    require(req.has("deposit|daily|per day|rate|rent|charges?|price|cost|kitna"))
    require(
        not req.has(
            "total|per week|per month|weekend|hourly|weight|how heavy|fee after|waive|for two|for three"
        )
    )
    parts = []
    if not req.has("deposit") or req.has("daily|rent|per day"):
        parts.append(f"{ledger.price_of(row, data, _RENT)} per day")
    if req.has("deposit"):
        parts.append("deposit " + str(ledger.price_of(row, data, _DEPOSIT)))
    return reply(f"{text(row.get('name'))} — " + ", ".join(parts)), frame.switch("rental_stock", "rate")


def late_explanation(req):
    return req.has("late fees?|late charges?") and bool(
        re.search(r"\b(?:charged and why|and why was (?:it|that) charged)$", req.q)
    )


async def booking(conn, purchase):
    data, req, row = purchase.data, purchase.req, purchase.header
    if (
        row.kind != "order"
        or not row.has(*_BILLED)
        or not row.has("planned_return", "planned_return_at")
    ):
        return None
    if req.has("late fee|late charge|damage fee|damage charge|damage waiver|penalty|late return"):
        require(
            not req.has(
                "refund|reduce|waive|wrong|reverse|contest|cancel|pay|who|inspector|fault|report details|notes"
            )
        )
        details = []
        if req.has("late fee|late charge|penalty|late return"):
            fee = ledger.price_of(row, data, _LATE)
            details.append(f"The recorded late fee is {fee}")
            scheduled = row.pick("planned_return", "planned_return_at")
            actual = row.pick("actual_return", "actual_return_at")
            if actual and scheduled:
                delta = time_math.minutes(scheduled, actual)
                details.append(
                    f"Planned return {ledger.render_date(data, scheduled)}. Actual return {ledger.render_date(data, actual)}, {time_math.punctuality(scheduled, actual)}"
                )
                if late_explanation(req):
                    grace = _grace(data)
                    require(delta > grace * 60 and fee.value > 0 and grace >= 0)
                    details.append(f"That exceeds the {qty(grace)}-hour grace period")
            else:
                require(not late_explanation(req))
        if req.has("damage fee|damage charge|damage waiver"):
            fee = ledger.price_of(row, data, _DAMAGE)
            details.append(f"The recorded damage fee is {fee}")
            await data.children(conn, [row], "event")
            reports = [
                r
                for r in data.related(row, "event", parents=False)
                if r.has("waiver_applied") and r.has("resolved", "is_resolved")
            ]
            if reports:
                report = one(reports)
                applied = report.pick("waiver_applied")
                resolved = report.pick("is_resolved", "resolved")
                require(type(applied) is bool and type(resolved) is bool)
                details.append(
                    "The damage report is "
                    + ("resolved" if resolved else "unresolved")
                    + ". Waiver "
                    + ("applied" if applied else "not applied")
                )
            else:
                require(not req.has("waiver"))
        return reply(purchase.title + ". " + ". ".join(details))
    if not req.has(
        "what did i rent|what was i charged|what was rented|what did i hire|rental items|which items|what did i get|what gear|contents|rented items|what items"
    ):
        return None
    require(
        not req.has(
            "return|duration extension|refund|status|cancel|dispute|any other|total paid|method|new booking"
        )
    )
    await data.children(conn, [row], "line")
    total = ledger.price_of(row, data, _BILLED)
    lines = []
    for line in purchase.lines():
        item = one(data.related(line, "offer"))
        n = number(line.get("quantity"))
        days = number(line.pick("rental_days", "days_charged", "number_days"))
        require(n > 0 and n == int(n) and days > 0 and days == int(days))
        price = ledger.price_of(line, data, _RENT)
        full = ledger.price_of(line, data, _FULL)
        require(
            full.currency == total.currency == price.currency and full.value == price.value * days * n
        )
        description = (
            f"{qty(n)} × {text(item.get('name'))} for {qty(days)} days at {price} per day ({full})"
        )
        if line.pick("damage_waiver_added", "waiver_added") is True:
            cost = ledger.price_of(line, data, ledger.money_fields("waiver_cost waiver_fee"))
            require(cost.currency == total.currency)
            description += f", waiver listed at {cost}"
        lines.append(description)
    require(lines)
    return reply(purchase.title + ". " + ". ".join(sorted(lines)) + f". Recorded total charged {total}")
