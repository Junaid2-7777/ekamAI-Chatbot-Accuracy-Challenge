"""Separate printed sizes from purchase quantities in a public listing.

A conversation can select a different size within a product family. Keep
the user's old label as the anchor and resolve its siblings again on each
turn. No item key, description or selected result belongs in a session.
"""

import re

from support.evidence import number, one, require
from support.matching import Hit

_UNIT = r"ml|millilit(?:re|er)s?|l|lit(?:re|er)s?|kg|kilograms?|g|gms?|grams?|gsm|gb|tb|inches|inch|cm|sheets?|gears?"
_MEASURE = re.compile(rf"(?<![\w.])(\d+(?:\.\d+)?)[ -]*({_UNIT})\b", re.I)
_LABELS = (
    "short_label",
    "size_label",
    "pack_label",
    "pack_size",
    "size_tag",
    "variant_label",
    "variant_name",
    "variant_title",
    "option_label",
    "model_variant",
    "volume_label",
    "capacity_label",
    "product_name",
    "model_name",
    "size",
)
_FIELDS = {
    "litre_volume": "l",
    "pack_weight_g": "g",
    "pack_size_g": "g",
    "pack_size_grams": "g",
    "pack_size_ml": "ml",
    "pack_volume_ml": "ml",
    "volume_ml": "ml",
    "net_weight_g": "g",
    "sheets_per_pack": "sheet",
    "sheet_count": "sheet",
    "paper_gsm": "gsm",
    "storage_gb": "gb",
    "gear_count": "gear",
    "number_of_gears": "gear",
    "wheel_diameter_in": "inch",
}


def _value(n, unit):
    unit = unit.lower()
    n = number(n)
    if unit.startswith("l"):
        return "ml", n * 1000
    if unit.startswith("m"):
        return "ml", n
    if unit.startswith("k"):
        return "g", n * 1000
    if unit.startswith("gear"):
        return "gear", n
    if unit.startswith("g") and unit not in {"gsm", "gb"}:
        return "g", n
    if unit.startswith("inch"):
        return "inch", n
    return unit.removesuffix("s"), n


def _parse(s):
    return {_value(m[1], m[2]) for m in _MEASURE.finditer(s)}


def _printed(o):
    stated = set()
    structured = set()
    for row in o.rows:
        for k in _LABELS:
            v = row.fields.get(k)
            if v:
                stated.update(_parse(str(v)))
        for k, u in _FIELDS.items():
            if (v := row.fields.get(k)) is not None and row.shape.fields[k].numeric:
                structured.add(_value(v, u))
    # A catalog may have one numeric comparison column for *both* 250 ml
    # and 250 g. The label decides the dimension. It must agree in magnitude.
    for dim, n in structured:
        if dim in {"inch", "gear"} and any(k == dim and v != n for k, v in stated):
            return None
        if dim in {"g", "ml"} and any(k in {"g", "ml"} for k, _ in stated):
            if not any(k in {"g", "ml"} and v == n for k, v in stated):
                return None
        else:
            stated.add((dim, n))
    return stated


def supplement(o, title):
    # A site listing can reuse one identical product name for all pack sizes.
    # Include the printed short label when the title omits the measurement.
    short = o.pick("short_label")
    if short and _parse(str(short)) - _parse(title):
        from support.evidence import text

        return f"{title} ({text(short)})"
    return title


def _family(o):
    if len(o.rows) == 2:
        return o.rows[1]
    first = o.rows[0]
    name = first.pick("family_name", "family_title", "product_name", "item_name")
    if name and first.has("variant_label", "variant_title", "size_tag", "size_label", "short_label"):
        return first.oid, name, first.get("brand"), first.get("category")
    return None


def _siblings(offers, hits, keys, valid):
    """Broaden only a stale, measured child label, through one proven family."""
    scope = set.intersection(*(set(hits[k].values) for k in keys))
    require(scope)
    family = one({_family(offers[i]) for i in scope})
    require(family)
    peers = frozenset(i for i, o in enumerate(offers) if _family(o) == family)
    require(peers & valid)
    for key in keys:
        h = hits[key]
        if h.values & valid:
            continue
        require(key in {"subject", "size", "extra"} and not h.positions and _parse(h.utterance))
        hits[key] = Hit(key, h.utterance, peers)


def constrain(offers, req, hits, frame):
    keys = hits.keys() - {"city", "place", "feature"}
    if not keys:
        return frame.edit(label_size=None)
    phrase = frame.get("label_size")
    positions = set()
    new = []
    for m in _MEASURE.finditer(req.q):
        i = len(req.q[: m.start()].split())
        if i and req.parts[i - 1] in {
            "than",
            "over",
            "under",
            "above",
            "below",
            "least",
            "most",
            "upto",
            "to",
        }:
            continue
        positions.update(range(i, i + len(m[0].split())))
        new.append(m[0])
    if new:
        phrase = " ".join(new)
    elif any(hits[k].positions for k in keys & {"code", "subject", "category", "size"}) and not req.has(
        "same size|same pack"
    ):
        phrase = None
    if not phrase:
        return frame.edit(label_size=None)
    requested = _parse(phrase)
    options = [_printed(o) for o in offers]
    if not any(options) and None not in options:
        # Let the measured-rate or attribute handlers bind independent quantities.
        return frame.edit(label_size=None)
    valid = frozenset(i for i, measures in enumerate(options) if measures and requested <= measures)
    if (
        not valid
        and all(o.get("basis") for o in offers)
        and not any(dim in {k for k, _ in requested} for m in options if m for dim, _ in m)
    ):
        return frame.edit(label_size=None)
    require(valid)
    if not any(all(i in hits[k].values for k in keys) for i in valid):
        _siblings(offers, hits, keys, valid)
    hits["label_size"] = Hit("label_size", phrase, valid, frozenset(positions))
    return frame.edit(label_size=phrase)


def sheet_count(search):
    req = search.req
    if not req.has(r"(?:kitna|how many|number of) sheets?") or not search.subjects:
        return None
    from support.evidence import money, qty, reply

    result = []
    for o in search.select():
        count = one({n for dim, n in (_printed(o) or ()) if dim == "sheet"})
        require(count == int(count) and count > 0)
        result.append(
            f"{search.describe(o)} has {qty(count)} sheets per pack and costs {money(o.price(), o.currency(search.db))}"
        )
    require(result)
    return reply(". ".join(sorted(result)))
