"""Structural joins can be proposed by names, never by overlapping row numbers alone."""

import pytest

from evaluation.desk import Desk
from support.catalog import Catalog, Column, Edge, Relation
from support.evidence import Missing
from support.reader import Data, Row


def shape(oid, table, fields, *, pk="", schema="public"):
    cols = tuple(
        Column(
            n, i, "int4" if n.endswith("_id") else "text", "int4" if n.endswith("_id") else "text", False
        )
        for i, n in enumerate(fields.split(), 1)
    )
    key = tuple(pk.split())
    return Relation(oid, schema, table, "r", cols, key, (key,) if key else (), False)


def derived(*relations, edges=()):
    return Catalog(tuple(relations), tuple(edges)).bindings[1]


def test_natural_identifiers_and_scoped_keys():
    products = shape(1, "product_catalog", "sku product_name", pk="sku")
    sites = shape(2, "store_branches", "branch_code city", pk="branch_code")
    stock = shape(3, "branch_stock", "branch_code sku quantity", pk="branch_code sku")
    rates = shape(4, "price_overrides", "sku branch_code effective_price", pk="sku branch_code")
    links = derived(products, sites, stock, rates)
    assert {(e.child, e.parent, e.source) for e in links} == {
        (cid, pid, (k,)) for cid in (3, 4) for pid, k in [(1, "sku"), (2, "branch_code")]
    }
    assert not any(e.validated or e.declared for e in links)


def test_no_short_keys_or_competing_parents():
    products = shape(1, "product_catalog", "sku product_name", pk="sku")
    services = shape(2, "equipment", "sku item_name", pk="sku")
    stock = shape(3, "inventory", "sku store_id")
    assert not derived(products, services, stock)
    assert not derived(products, shape(3, "inventory", "sku store_id", schema="another"))
    assert not derived(shape(1, "products", "sku season product_name", pk="sku season"), stock)
    assert not derived(
        shape(1, "products", "id product_name", pk="id"), shape(2, "inventory", "id quantity", pk="id")
    )
    assert not derived(
        shape(1, "products", "order_id product_name", pk="order_id"),
        shape(2, "inventory", "order_id quantity"),
    )
    assert not derived(
        shape(1, "products", "currency_code product_name", pk="currency_code"),
        shape(2, "store_locations", "currency_code city"),
    )
    assert not derived(
        shape(1, "products", "sku product_name", pk="sku"),
        shape(2, "equipment", "sku equipment_name", pk="sku"),
    )


def test_hidden_and_declared_targets_stay_authoritative():
    products = shape(1, "products", "sku product_name", pk="sku")
    other = shape(2, "private_clients", "other", pk="other")
    stock = shape(3, "inventory", "sku store_id")
    assert not derived(products, other, stock, edges=[Edge(3, 2, ("sku",), ("other",), True)])
    site = shape(2, "shops", "site_code shop_name", pk="site_code")
    edge = Edge(3, 2, ("sku",), ("site_code",), True)
    assert derived(products, site, stock, edges=[edge]) == (edge,)
    r = shape(4, "booking_items", "site_code sku")
    assert not derived(products, site, r, edges=[Edge(4, 11, ("site_code", "sku"), ("x", "y"), False)])


def test_check_unique_parent_on_each_lookup():
    p = shape(1, "products", "product_id product_name")
    s = shape(2, "inventory", "product_id quantity")
    d = Data(Catalog((p, s), ()))
    assert len(d.edges) == 1
    parent = d.shapes[1]
    child = Row(d.shapes[2], {"product_id": 7})
    d.tables[1] = [Row(parent, {"product_id": 7, "product_name": n}) for n in ("A", "B")]
    d.tables[2] = [child]
    with pytest.raises(Missing):
        d.related(child, "offer")
    with pytest.raises(Missing):
        d.related(d.tables[1][0], "stock", parents=False)
    with pytest.raises(Missing):
        d.related(Row(d.shapes[2], {"product_id": 9}), "offer")


@pytest.mark.postgres
def test_declared_primary_keys_without_declared_references(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table business_settings(as_of_date date, currency text);
        insert into business_settings values('2025-10-01','INR');
        create table product_catalog(sku text primary key,product_name text,price numeric,is_active bool);
        insert into product_catalog values('QK-77','Tiny Paperback',450,true),('QK-79','Large Paperback',610,true);
        create table branch_locations(branch_code text primary key,branch_name text,city text,is_active bool);
        insert into branch_locations values('A','Rainbow Books','Thane',true),('Z','Iris Books','Pune',true);
        create table branch_stock(sku text,branch_code text,quantity int,primary key(branch_code,sku));
        insert into branch_stock values ('QK-77','A',4),('QK-79','A',6),('QK-77','Z',1);
        create table price_overrides(sku text,branch_code text,effective_price numeric, primary key(sku,branch_code));
        insert into price_overrides values('QK-77','A',360),('QK-79','A',555),('QK-77','Z',415);
    """,
    )
    d.ask("What is the price of Tiny Paperback in Thane?", "360", avoid=["415", "555"])
    d.ask("How many in stock there?", "4 in stock", same=True, avoid=["6 in stock"])
    d.ask("Tiny Paperback price at Iris Books?", "415", avoid=["360"])
    d.change("update branch_stock set quantity=19 where sku='QK-77' and branch_code='Z'")
    d.ask("Is it in stock at Iris Books?", "19", same=True, avoid=["4 in stock"])
    d.change("delete from branch_stock where branch_code='Z'")
    d.deny("Is Tiny Paperback in stock at Iris Books?")
