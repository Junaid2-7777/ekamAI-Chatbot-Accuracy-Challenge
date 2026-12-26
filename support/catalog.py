"""Structural metadata visible to the given reader. No sampled values or database comments."""

from dataclasses import dataclass
from functools import cached_property

import psycopg
from psycopg import sql

_COLUMNS = """
SELECT c.oid, n.nspname, c.relname, c.relkind, a.attnum, a.attname, t.typname,
       coalesce(b.typname,t.typname), NOT a.attnotnull,
       coalesce(b.typnamespace,t.typnamespace)='pg_catalog'::regnamespace,
       c.relrowsecurity, coalesce(b.typtype,t.typtype)
FROM pg_catalog.pg_class c
JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid
JOIN pg_catalog.pg_type t ON t.oid=a.atttypid
LEFT JOIN pg_catalog.pg_type b ON b.oid=t.typbasetype
WHERE n.nspname NOT LIKE 'pg\\_%' ESCAPE '\\' AND n.nspname <> 'information_schema'
  AND c.relkind IN ('r','p','m') AND NOT c.relispartition
  AND a.attnum>0 AND NOT a.attisdropped
  AND pg_catalog.has_schema_privilege(c.relnamespace,'USAGE')
  AND pg_catalog.has_column_privilege(c.oid, a.attnum,'SELECT')
ORDER BY n.nspname,c.relname,a.attnum
LIMIT 12001
"""
_KEYS = """
SELECT conrelid,contype,conkey,confrelid,confkey,convalidated
FROM pg_catalog.pg_constraint
WHERE conrelid = ANY(%s::oid[]) AND contype IN ('p','u','f')
ORDER BY conrelid,contype,oid
LIMIT 6001
"""
_TYPES = frozenset(
    """int2 int4 int8 float4 float8 numeric bool text varchar bpchar name
                    date time timestamptz timestamp uuid interval timetz""".split()
)


class UnusableSchema(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Column:
    name: str
    number: int
    declared: str
    kind: str
    nullable: bool

    @property
    def numeric(self) -> bool:
        return self.kind in {"int2", "int4", "int8", "float4", "float8", "numeric"}


@dataclass(frozen=True, slots=True)
class Relation:
    oid: int
    schema: str
    name: str
    kind: str
    columns: tuple[Column, ...]
    pk: tuple[str, ...]
    unique: tuple[tuple[str, ...], ...]
    rls: bool

    @property
    def identifier(self) -> sql.Identifier:
        return sql.Identifier(self.schema, self.name)

    def column(self, name: str) -> Column:
        for c in self.columns:
            if c.name == name:
                return c
        raise UnusableSchema()


@dataclass(frozen=True, slots=True)
class Edge:
    child: int
    parent: int
    source: tuple[str, ...]
    target: tuple[str, ...]
    validated: bool
    declared: bool = True


@dataclass(frozen=True)
class Catalog:
    relations: tuple[Relation, ...]
    edges: tuple[Edge, ...]

    @cached_property
    def bindings(self):
        # Structural data lives exactly as long as this source's catalog, including refreshes.
        from support.relationships import edges
        from support.structure import layout

        shapes = layout(self)
        return shapes, tuple(edges(self, shapes))

    def relation(self, oid: int) -> Relation:
        for table in self.relations:
            if table.oid == oid:
                return table
        raise UnusableSchema()


async def discover(conn: psycopg.AsyncConnection) -> Catalog:
    rows = await (await conn.execute(_COLUMNS)).fetchall()
    if not rows or len(rows) > 12000:
        raise UnusableSchema()
    columns: dict[int, dict[int, Column]] = {}
    tables = {}
    for oid, ns, name, kind, pos, field, declared, base, nullable, builtin, rls, typetype in rows:
        if typetype == "e":
            base = "enum"
        elif not builtin or base not in _TYPES:
            continue
        tables[oid] = (ns, name, kind, rls)
        columns.setdefault(oid, {})[pos] = Column(field, pos, declared, base, nullable)
    if not tables or len(tables) > 512:
        raise UnusableSchema()
    keys = await (await conn.execute(_KEYS, (list(tables),))).fetchall()
    if len(keys) > 6000:
        raise UnusableSchema()
    unique: dict[int, list[tuple[str, ...]]] = {}
    primary = {}
    edges = []
    for oid, kind, source, other, target, ok in keys:
        try:
            left = tuple(columns[oid][i].name for i in source)
            if kind == "f":
                right = tuple(columns[other][i].name for i in target)
                if left and len(left) == len(right):
                    edges.append(Edge(oid, other, left, right, ok))
            elif ok:
                unique.setdefault(oid, []).append(left)
                if kind == "p":
                    primary[oid] = left
        except KeyError:
            # Do not invent a shorter key when a component is hidden or unsupported.
            continue
    relations = tuple(
        Relation(
            oid,
            ns,
            name,
            kind,
            tuple(columns[oid].values()),
            primary.get(oid, ()),
            tuple(unique.get(oid, ())),
            rls,
        )
        for oid, (ns, name, kind, rls) in tables.items()
    )
    return Catalog(relations, tuple(edges))
