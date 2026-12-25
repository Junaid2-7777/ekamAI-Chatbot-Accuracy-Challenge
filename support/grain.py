"""Choose which public entity a request describes before filtering offers.

An offering with both its own price and independently named children can be a
valid subject even if it has no rows in a class schedule or add-on table.
"""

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
    if words & {"pass", "plan"}:
        return "plan"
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
    "plan": r"plans?|passes|pass",
}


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
    chosen = next((key for key, pattern in _REQUEST.items() if key in found and req.has(pattern)), None)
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
