"""Choose which public entity a request describes before filtering offers.

An offering with both its own price and independently named children can be a
valid subject even if it has no rows in a class schedule or add-on table.
"""

import re

from support.evidence import require
from support.matching import Hit
from support.structure import label, parts


def kind(shape):
    words = parts(label(shape.relation.name))
    keys = shape.fields.keys()
    if "kit" in words and keys & {"kit_code", "kit_name", "kit_label", "kit_price", "kit_id"}:
        return "kit"
    if "batch" in words and keys & {"batch_id", "batch_code", "batch_ref", "batch_name"}:
        return "batch"
    if "addon" in words or "add_on" in label(shape.relation.name):
        return "addon"
    if words & {"product", "sku"} or keys & {"product_name", "product_sku"}:
        return "product"
    if "zone" in words:
        return "zone"
    if "package" in words or keys & {"package_name", "package_title"}:
        return "package"
    if words & {"class", "course", "workshop"}:
        return "class"
    if words & {"pass", "plan", "membership", "subscription"} or (
        "tier" in words and keys & {"monthly_fee", "annual_fee", "membership_fee"}
    ):
        return "plan"
    if "service" in words or keys & {"service_name", "service_label", "service_title"}:
        return "service"
    return ""


def independent(shape):
    return kind(shape) in {"batch", "kit", "addon"}


_REQUEST = {
    "batch": r"batch(?:es)?|cohorts?",
    "kit": r"kits?",
    "addon": r"add ons?|addons?|optional extras?",
    "zone": r"zones?",
    "product": r"products?|items?|goods|skus?",
    "package": r"packages?",
    "class": r"classes|class|workshops?|courses?",
    "plan": r"plans?|passes|pass|memberships?|subscriptions?",
    "service": r"services?(?! (?:centres?|centers?|locations?|stations?|branches?|hours))",
}


def billing_period(offer):
    """A recurring price and a one-off charge cannot compete for one minimum."""
    row = offer.for_role("price") or offer.for_role("original")
    if row:
        column = row.field("price") or row.field("original")
        for adj, unit in (
            ("monthly", "month"),
            ("annual", "year"),
            ("yearly", "year"),
            ("weekly", "week"),
            ("daily", "day"),
            ("hourly", "hour"),
        ):
            if re.search(rf"(?:^|_)(?:{adj}|per_{unit})(?:_|$)", column):
                return unit
    return ""


def comparable(choices):
    require(len({billing_period(o) for o in choices}) <= 1)
    families = {kind(o.rows[0].shape) for o in choices}
    require(not {"service", "plan"} <= families)


def constrain(search):
    entities = {oid: kind(s) for oid, s in search.db.shapes.items() if s.kind == "offer"}
    if not any(entities.values()):
        return
    req = search.req
    matches = [
        (i, o)
        for i, o in enumerate(search.offers)
        if all(i in search.hits[k].values for k in search.subjects)
    ]
    if not matches:
        return
    found = {entities[o.rows[0].oid] for _, o in matches}
    # Names such as "Studio Services" can be the entire outlet name.
    bound = {i for role, hit in search.hits.items() if role in {"place", "city"} for i in hit.positions}
    words = " ".join(x if i not in bound else "_" for i, x in enumerate(req.parts))
    chosen = next(
        (
            key
            for key, pattern in _REQUEST.items()
            if key in found and re.search(rf"\b(?:{pattern})\b", words)
        ),
        None,
    )
    if (
        not chosen
        and "batch" in found
        and req.has("seats?|session date|when|time|slots?|start|end|schedule")
    ):
        chosen = "batch"
    if not chosen and not any(search.hits[k].positions for k in search.subjects):
        chosen = search.frame.get("grain")
        if chosen:
            require(chosen in found)
    if chosen is None and not search.subjects:
        return
    if chosen:
        valid = {i for i, o in matches if entities[o.rows[0].oid] == chosen}
        search.frame = search.frame.edit(grain=chosen)
    else:
        # A title hit may include both a standalone parent and all its
        # batches and kits. Prefer its own row for its intrinsic attributes.
        own = {o.rows[0] for _, o in matches}
        valid = {i for i, o in matches if not any(r in own for r in o.rows[1:])}
        search.frame = search.frame.edit(grain=None)
    if valid and (len(valid) != len(matches) or (chosen and not search.subjects)):
        search.hits["grain"] = Hit("grain", "", frozenset(valid))
