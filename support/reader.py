"""Compile authorized, size-limited projections and bind records inside one snapshot."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import psycopg
from psycopg import sql

from support import terms
from support.catalog import Catalog, Edge
from support.evidence import number, one, require
from support.structure import (
    ACCESS_FIELDS,
    PUBLIC_AUDIENCES,
    PUBLIC_FLAGS,
    RESTRICTED_FLAGS,
    Shape,
    label,
    stem,
)


@dataclass(eq=False, slots=True, repr=False)
class Row:
    shape: Shape
    fields: dict[str, Any]

    @property
    def kind(self):
        return self.shape.kind

    @property
    def oid(self):
        return self.shape.oid

    def field(self, *roles: str) -> str | None:
        return next(iter(self.shape.candidates(*roles)), None)

    def get(self, *roles: str):
        name = self.field(*roles)
        return self.fields.get(name) if name else None

    def pick(self, *names: str):
        for n in names:
            if n in self.fields:
                return self.fields[n]
        return None

    def has(self, *names: str):
        return any(n in self.fields for n in names)

    def key(self, columns: tuple[str, ...]):
        return tuple(self.fields.get(label(n)) for n in columns)

    def amount(self, role="price") -> Decimal:
        name = self.field(role)
        require(name)
        value = number(self.fields.get(name))
        require(value >= 0)
        return value / 100 if name.endswith(("_paise", "_cents", "_paisa")) else value

    def currency(self, role="price") -> str | None:
        if cur := self.get("currency"):
            return str(cur).upper()
        suffix = (self.field(role) or "").split("_")[-1]
        if suffix in {"paise", "paisa", "inr", "rs"}:
            return "INR"
        return suffix.upper() if suffix in {"usd", "eur", "gbp", "aud", "cad"} else None

    def active(self) -> bool:
        if any(self.fields[n] is True for n in self.shape.candidates("disabled")):
            return False
        if any(self.fields[n] is False for n in self.shape.candidates("enabled")):
            return False
        for n in self.shape.candidates("enabled", "disabled"):
            require(self.fields[n] is not None)
        state = self.pick("status", "listing_status", "product_status", "availability_status")
        if "status" in self.fields:
            require(state is not None)
        return str(state).strip().casefold() not in {
            "inactive",
            "disabled",
            "retired",
            "expired",
            "closed",
            "cancelled",
            "canceled",
            "discontinued",
            "unavailable",
            "sold out",
            "deleted",
            "draft",
            "suspended",
            "not for sale",
            "out of service",
            "unpublished",
            "archived",
            "out_of_stock",
            "blocked",
        }

    def visible(self) -> bool:
        if self.has("visibility", "audience", "access_level", "scope_type"):
            if str(self.pick("visibility", "audience", "access_level", "scope_type")).casefold() not in {
                "public",
                "everyone",
                "customer",
                "customers",
                "all",
                "external",
                "customer-facing",
            }:
                return False
        return all(
            self.fields[k] is True
            for k in ("public", "is_public", "customer_visible", "published", "is_published")
            if k in self.fields
        )


@dataclass(frozen=True, slots=True)
class Projection:
    shape: Shape
    # OR of AND clauses. Only internally constructed exact predicates against projected fields.
    scope: tuple[tuple[tuple[str, str], ...], ...] = ()

    def compile(self, cap: int, byte_cap: int):
        s = self.shape
        require(0 < len(s.fields) <= 90)
        # Bound each text field before serialization. An oversize value invalidates the
        # projection instead of turning into a silently truncated policy or a false zero.
        expressions = []
        key = (
            next((s.fields[k] for k in terms.KEYS if k in s.fields), None)
            if s.kind == "setting"
            else None
        )
        for f in s.fields.values():
            column = sql.Identifier(f.name)
            expr = column
            if f.kind in {"text", "varchar", "bpchar", "name", "enum"}:
                expr = sql.SQL(
                    "CASE WHEN octet_length({0}::text)>8192 THEN chr(1) ELSE {0}::text END"
                ).format(column)
            if key and label(f.name) in terms.VALUES:
                # A mixed key/value relation can include credentials. Discard unrecognized
                # values in PostgreSQL, even on a row carrying a shared reference date.
                expr = sql.SQL(
                    "CASE WHEN lower(btrim({0}::text)) = ANY({1}::text[]) THEN {2} "
                    "WHEN lower(btrim({0}::text))='system_settings' AND {3}::text=ANY({4}::text[]) THEN {2} END"
                ).format(
                    sql.Identifier(key.name),
                    sql.Literal(list(terms.PUBLIC_KEYS)),
                    expr,
                    column,
                    sql.Literal(list(terms.CURRENCY_ONLY)),
                )
            expressions.append(expr)
        args = []
        clauses = []
        for clause in self.scope:
            predicates = []
            for name, value in clause:
                field = s.fields[name]
                predicates.append(sql.SQL("{}::text = %s").format(sql.Identifier(field.name)))
                args.append(str(value))
            require(predicates)
            clauses.append(sql.SQL("({})").format(sql.SQL(" AND ").join(predicates)))
        require(s.kind not in {"order", "event", "line"} or clauses)
        filters = [sql.SQL("({})").format(sql.SQL(" OR ").join(clauses))] if clauses else []
        for c in s.relation.columns:
            name = label(c.name)
            col = sql.Identifier(c.name)
            if name in PUBLIC_FLAGS:
                filters.append(sql.SQL("{} IS TRUE").format(col))
            elif name in RESTRICTED_FLAGS:
                filters.append(sql.SQL("{} IS FALSE").format(col))
            elif name in ACCESS_FIELDS:
                filters.append(sql.SQL("lower(btrim({}::text)) = ANY(%s::text[])").format(col))
                args.append(list(PUBLIC_AUDIENCES))
        where = sql.SQL("WHERE ") + sql.SQL(" AND ").join(filters) if filters else sql.SQL("")
        args.extend([cap + 1, byte_cap])
        query = sql.SQL("""
            (SELECT {index}, CASE WHEN sum(octet_length(j)) OVER (ROWS UNBOUNDED PRECEDING) <= %s
                                  THEN j ELSE NULL END
              FROM (SELECT json_build_array({fields})::text AS j FROM {relation} {where} LIMIT %s) bounded)
        """).format(
            index=sql.Literal(s.oid),
            fields=sql.SQL(",").join(expressions),
            relation=s.relation.identifier,
            where=where,
        )
        return query, [args[-1], *args[:-1]]


def _edges(cat: Catalog, shapes: dict[int, Shape]) -> list[Edge]:
    result = []
    for edge in cat.edges:
        if edge.child not in shapes or edge.parent not in shapes:
            continue
        if all(label(n) in shapes[edge.child].fields for n in edge.source) and all(
            label(n) in shapes[edge.parent].fields for n in edge.target
        ):
            result.append(edge)
    # Propose only semantically named references. Verify uniqueness against the
    # complete relevant parent set at lookup time, even for a declared key.
    possible = defaultdict(list)
    for parent in shapes.values():
        rel = parent.relation
        stem_name = stem(label(rel.name).split("_")[-1])
        keys = rel.unique or tuple(
            (c.name,)
            for k, c in parent.fields.items()
            if k in {f"{stem_name}_id", f"{stem_name}_code", "id", "code"}
        )
        for k in keys:
            if not k or not all(label(n) in parent.fields for n in k):
                continue
            names = tuple(label(n) for n in k)
            variants = {tuple(f"{stem_name}_{v}" if v in {"id", "ref", "code"} else v for v in names)}
            if any(v.startswith(stem_name + "_") for v in names):
                variants.add(names)
            for variant in variants:
                if len(variant) > 1 or any(v.startswith(stem_name + "_") for v in variant):
                    possible[variant].append((parent, k))
    for child in shapes.values():
        for names, candidates in possible.items():
            if not all(n in child.fields for n in names):
                continue
            parents = [
                (p, k)
                for p, k in candidates
                if p.oid != child.oid
                and all(
                    child.fields[n].kind == p.fields[label(m)].kind
                    for n, m in zip(names, k, strict=True)
                )
            ]
            if len(parents) != 1:
                continue
            parent, k = parents[0]
            if any(
                e.child == child.oid
                and (e.parent == parent.oid or set(map(label, e.source)) & set(names))
                for e in result
            ):
                continue
            result.append(
                Edge(child.oid, parent.oid, tuple(child.fields[n].name for n in names), k, False, False)
            )
    return result


class Data:
    """A single turn's evidence. Never placed in the registry, session or provider."""

    def __init__(self, cat: Catalog):
        self.shapes, self.edges = cat.bindings
        self.tables: dict[int, list[Row]] = {}
        self.indexes = {}
        self.bytes = 0
        self.statements = 0

    def rows(self, *kinds: str) -> list[Row]:
        return [r for oid, rows in self.tables.items() if self.shapes[oid].kind in kinds for r in rows]

    def matches(self, oid: int, cols: tuple[str, ...], key: tuple):
        require(oid in self.tables)
        if None in key:
            return []
        ix = (oid, cols)
        if ix not in self.indexes:
            index = defaultdict(list)
            for row in self.tables[oid]:
                index[row.key(cols)].append(row)
            self.indexes[ix] = index
        return self.indexes[ix].get(key, [])

    def related(self, row: Row, kind: str, *, parents: bool = True) -> list[Row]:
        result = []
        for e in self.edges:
            if parents and e.child == row.oid and self.shapes[e.parent].kind == kind:
                key = row.key(e.source)
                if None not in key:
                    result.append(one(self.matches(e.parent, e.target, key)))
            if not parents and e.parent == row.oid and self.shapes[e.child].kind == kind:
                key = row.key(e.target)
                require(None not in key and len(self.matches(e.parent, e.target, key)) == 1)
                result.extend(self.matches(e.child, e.source, key))
        return list(dict.fromkeys(result))

    def currency(self, *rows: Row, role="price") -> str | None:
        units = {x for r in rows if (x := r.currency(role))}
        if not units:
            units = {x} if (x := terms.currency(self)) else set()
        if not units:
            # A single explicit currency across public monetary terms is usable contextual evidence.
            for r in self.rows("rule"):
                body = str(r.get("body") or "")
                for found in re.findall(r"(?:₹|\b(?:Rs\.?|INR|USD|EUR|GBP))\s*(?=\d)", body, re.I):
                    units.add(
                        "INR"
                        if found.strip().casefold() in {"₹", "rs", "rs.", "inr"}
                        else found.strip().upper()
                    )
        return one(units) if units else None

    async def load(self, conn: psycopg.AsyncConnection, items: list[Projection]):
        if not items:
            return
        self.statements += 1
        require(self.statements <= 6 and len(items) <= 24)
        caps = {
            "stock": 12000,
            "site": 1500,
            "rule": 500,
            "order": 40,
            "line": 500,
            "event": 1000,
            "setting": 500,
        }
        parts = []
        args = []
        for item in items:
            shape = item.shape
            require(shape.oid not in self.tables and shape is self.shapes[shape.oid])
            self.tables[shape.oid] = []
            stmt, params = item.compile(
                caps.get(shape.kind, 5000), min(2_500_000, 7_500_000 // len(items))
            )
            parts.append(stmt)
            args.extend(params)
        cur = await conn.execute(sql.SQL(" UNION ALL ").join(parts), args)
        for oid, raw in await cur.fetchall():
            shape = self.shapes[oid]
            require(raw is not None and len(self.tables[oid]) < caps.get(shape.kind, 5000))
            self.bytes += len(raw.encode())
            require(self.bytes <= 7_500_000)
            fields = json.loads(raw, parse_float=Decimal)
            require("\x01" not in fields)
            row = Row(shape, dict(zip(shape.fields, fields, strict=True)))
            if row.visible():
                self.tables[oid].append(row)

    async def public(self, conn, *, stock=False, trip=False, offers=True):
        kinds = {"rule", "setting", "site", "hours"}
        if stock:
            kinds.add("stock")
        if trip:
            kinds.update(("trip", "run", "fleet"))
        if offers:
            kinds.update(("offer", "tariff", "component", "adjustment", "local_price", "calendar"))
        await self.load(
            conn,
            [
                Projection(s)
                for s in self.shapes.values()
                if s.kind in kinds and s.oid not in self.tables
            ],
        )

    def identifiers(self, s: Shape):
        # Only a record's own identifiers, never a customer's or branch's number.
        fk = {label(k) for e in self.edges if e.child == s.oid for k in e.source}
        candidates = [n for n in s.candidates("reference") if n not in fk and n in s.fields]
        if s.kind == "event":
            # A foreign booking or invoice code in an event without a declared
            # parent cannot serve as its own reference.
            own = {label(n) for n in s.relation.pk}
            candidates = [
                n
                for n in candidates
                if n in own
                or n in {"code", "ref", "id", "reference", "number"}
                or re.fullmatch(
                    r"(?:refund|request|return|invoice|inv|bill|receipt|claim|transaction|payment|change|ticket|event)_(?:ref|code|number|no|id)",
                    n,
                )
            ]
        return tuple(
            k
            for k in candidates
            if not k.startswith(
                (
                    "customer_",
                    "client_",
                    "user_",
                    "pupil_",
                    "person_",
                    "learner_",
                    "employee_",
                    "card_",
                    "patron_",
                    "student_",
                    "payment_method_",
                    "account_",
                )
            )
        )

    def identifies(self, row: Row, ref: str):
        return any(
            row.fields[name] is not None and str(row.fields[name]) == ref
            for name in self.identifiers(row.shape)
        )

    async def records(self, conn, refs: tuple[str, ...], kind="order"):
        require(0 < len(refs) <= 6)
        projections = []
        for s in self.shapes.values():
            if s.kind != kind or s.oid in self.tables:
                continue
            names = self.identifiers(s)
            if names:
                projections.append(
                    Projection(s, tuple(((name, v),) for name in names[:5] for v in refs))
                )
        await self.load(conn, projections)

    async def children(self, conn, parents: list[Row], *kinds: str, also: tuple[str, ...] = ()):
        clauses = defaultdict(set)
        if also:
            require(len(also) <= 3 and kinds == ("event",))
            for shape in self.shapes.values():
                if shape.kind == "event":
                    for key in self.identifiers(shape)[:5]:
                        clauses[shape.oid].update(((key, code),) for code in also)
        for parent in parents:
            for e in self.edges:
                if e.parent != parent.oid or self.shapes[e.child].kind not in kinds:
                    continue
                values = parent.key(e.target)
                require(None not in values)
                clauses[e.child].add(
                    tuple((label(k), str(v)) for k, v in zip(e.source, values, strict=True))
                )
        await self.load(
            conn,
            [Projection(self.shapes[k], tuple(v)) for k, v in clauses.items() if k not in self.tables],
        )
