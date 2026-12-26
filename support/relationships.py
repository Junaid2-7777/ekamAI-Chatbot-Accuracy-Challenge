"""Candidate joins from structural labels only.

A key discovered this way is a hypothesis. Before a lookup the reader must still
see exactly one parent at the requested key. Inferred edges cannot establish
coverage or substitute for validated constraints in accounting checks.
"""

import re
from collections import defaultdict

from support.catalog import Catalog, Edge
from support.structure import Shape, label, stem

_GENERIC = {"id", "ref", "code", "number", "no"}
_PUBLIC = {
    "offer",
    "site",
    "stock",
    "calendar",
    "run",
    "trip",
    "fleet",
    "adjustment",
    "component",
    "tariff",
    "local_price",
    "other",
}
_TRANS = {"order", "event", "line"}
_BARE = {"sku", "isbn", "barcode", "ean", "upc"}
_SPECIAL = re.compile(r"([a-z][a-z0-9_]*?)_(id|ref|reference|code|number|tag|sku|no)")
_UNSPECIFIC = set(
    "type state status short long lookup external internal public currency iso country pin access postal language old new alt alternate reference client member customer user staff owner visitor account employee key row legacy value parent related other unit record serial index label display full name prefix key foreign sort".split()
)


def _names(parent: Shape):
    rel = parent.relation
    stem_name = stem(label(rel.name).split("_")[-1])
    keys = rel.unique or tuple(
        (c.name,)
        for k, c in parent.fields.items()
        if k in {f"{stem_name}_id", f"{stem_name}_code", "id", "code"}
    )
    for target in keys:
        names = tuple(map(label, target))
        if not names or not all(n in parent.fields for n in names):
            continue
        if len(names) > 1:
            # Never truncate a composite key. A generic component refers to
            # this entity, not to the child's own row number.
            yield target, tuple(f"{stem_name}_{n}" if n in _GENERIC else n for n in names), 0
            continue
        name = names[0]
        if name in _GENERIC:
            if stem_name not in _UNSPECIFIC and stem_name not in {
                "record",
                "detail",
                "header",
                "data",
                "entry",
                "catalog",
                "inventory",
                "item",
                "reference",
                "info",
            }:
                yield target, (f"{stem_name}_{name}",), 1
            continue
        m = _SPECIAL.fullmatch(name)
        if name in _BARE and rel.unique and parent.kind in _PUBLIC:
            yield target, names, 0
        elif m and m[1] not in _UNSPECIFIC:
            yield target, names, 0
            # Alternate suffixes require the entire entity stem and a declared
            # unique target. Never equate a separate natural key and surrogate.
            if m[1] == stem_name and rel.unique and m[2] in {"id", "code", "ref", "reference"}:
                for suffix in ("id", "code", "ref", "reference"):
                    candidate = f"{stem_name}_{suffix}"
                    if candidate not in parent.fields:
                        yield target, (candidate,), 2


def _eligible(child, parent, target, source, rank):
    if child.oid == parent.oid or child.relation.schema != parent.relation.schema:
        return False
    if parent.kind in _TRANS:
        if parent.kind != "order" or child.kind not in {"line", "event"}:
            return False
    elif parent.kind not in _PUBLIC or child.kind == "setting":
        return False
    # Inventory and price matrices often share the same (product, site)
    # key. Neither aggregate is the parent of the other.
    if parent.kind in {"stock", "tariff", "component", "local_price"} and child.kind not in _TRANS:
        return False
    if child.kind == parent.kind and source == tuple(map(label, child.relation.pk)):
        return False
    if rank >= 2 and any(label(k) in child.fields for k in target):
        return False
    return all(
        child.fields[k].kind == parent.fields[label(v)].kind for k, v in zip(source, target, strict=True)
    )


def edges(cat: Catalog, shapes: dict[int, Shape]):
    result = []
    used = defaultdict(set)
    occupied = set()
    for edge in cat.edges:
        # A relation excluded by the projection does not authorize redirecting
        # that reference to another relation with a convenient key.
        used[edge.child].update(map(label, edge.source))
        occupied.add((edge.child, edge.parent))
        if edge.child not in shapes or edge.parent not in shapes:
            continue
        if all(label(n) in shapes[edge.child].fields for n in edge.source) and all(
            label(n) in shapes[edge.parent].fields for n in edge.target
        ):
            result.append(edge)
    candidates = defaultdict(list)
    for parent in shapes.values():
        for key, variant, rank in _names(parent):
            candidates[variant].append((rank, parent, key))
    for child in shapes.values():
        proposals = defaultdict(list)
        for names, choices in candidates.items():
            if not set(names) <= child.fields.keys() or used[child.oid].intersection(names):
                continue
            matches = [(rank, p, k) for rank, p, k in choices if _eligible(child, p, k, names, rank)]
            if not matches:
                continue
            best = min(i for i, _, _ in matches)
            parents = [(p, k) for i, p, k in matches if i == best]
            if len(parents) != 1:
                continue
            parent, k = parents[0]
            if (child.oid, parent.oid) in occupied:
                continue
            proposals[parent.oid].append((best, names, k))
        picked = []
        for oid, choices in proposals.items():
            best = min(rank for rank, _, _ in choices)
            choices = [(source, key) for rank, source, key in choices if rank == best]
            if len(choices) == 1:
                source, key = choices[0]
                picked.append((source, oid, key))
        for source, oid, key in picked:
            if any(set(source).intersection(others) for others, p, _ in picked if p != oid):
                continue
            result.append(
                Edge(child.oid, oid, tuple(child.fields[n].name for n in source), key, False, False)
            )
    return result
