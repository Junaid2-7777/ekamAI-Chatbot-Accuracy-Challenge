"""Perturb a fresh copy, never the unchanged practice run. Only invented facts live here."""

import re

import httpx
import pytest

from evaluation.http import chat, connect
from evaluation.practice import load

pytestmark = [pytest.mark.postgres, pytest.mark.practice]


@pytest.fixture(scope="module")
def altered(pg, live, practice):
    db = pg.database()
    cases = load(db)
    with db.owner() as c:
        c.execute("""
        CREATE TABLE business_clock(as_of date);
        INSERT INTO business_clock VALUES ('2026-12-17');
        INSERT INTO stores(store_id,store_name,city,opens_at,closes_at,weekly_off,has_experience_zone)
          VALUES (-1,'Sienna','Mapleton','09:40','20:45','Tuesday',TRUE),
                 (-2,'Ruby','Mapleton','11:10','18:35','Friday',FALSE);
        INSERT INTO products(product_id,product_name,category,material,warranty_months,assembly_included,status) VALUES
          (-1,'Marigold','Speaker','Bamboo',24,TRUE,'active'),
          (-2,'Evening','Speaker','Walnut',36,FALSE,'active'),
          (-3,'Marigolt','Speaker','Bamboo',6,FALSE,'discontinued');
        INSERT INTO variants VALUES
          (-1,-1,'QJM-11','Compact','Violet',24000,19000,true),
          (-2,-1,'QJM-12','Compact','Amber',24000,24000,true),
          (-3,-2,'QJM-13','Compact','Violet',22000,19000,true),
          (-4,-3,'QJM-14','Compact','Amber',18000,10000,true);
        INSERT INTO stock(store_id,variant_id,qty_available) SELECT s.store_id,v.variant_id,
          CASE WHEN v.variant_id=-1 AND s.store_id=-1 THEN 4 ELSE 0 END
          FROM stores s CROSS JOIN variants v WHERE v.variant_id<0 OR s.store_id<0
        """)
    db.grant()
    with httpx.Client(base_url=live.origin, trust_env=False, timeout=60) as client:
        h = connect(client, db)

        def ask(q, *must, avoid=(), session=None, refer=False):
            if isinstance(q, int):
                q = cases[q - 1]["message"]
            if session is None:
                from uuid import uuid4

                session = str(uuid4())
            body = chat(client, h, session, q)
            s = body["answer"].casefold().replace(",", "")
            assert body["handoff"] is refer
            assert all(m.casefold() in s for m in must)
            assert not any(a.casefold() in s for a in avoid)
            return s

        def change(query, args=()):
            with db.owner() as c:
                c.execute(query, args)

        yield db, cases, ask, change


def test_list_tie_strict_bound_and_eligibility(altered):
    _, _, ask, change = altered
    q = "What is your cheapest speaker?"
    ask(q, "Marigold", "Evening", "19000", avoid=["Marigolt", "Amber"])
    ask("Which speakers cost under 19000?", "none", avoid=["Marigolt"])
    ask("Which speakers cost up to 19000?", "Marigold", "Evening", avoid=["Amber", "Marigolt"])
    change("UPDATE variants SET is_sellable=false WHERE variant_id=-3")
    ask(q, "Marigold", avoid=["Evening", "Marigolt"])
    change("UPDATE variants SET is_sellable=true WHERE variant_id=-3")
    ask("Is Marigolt still available?", "discontinued", avoid=["Evening"])


def test_amounts_colours_and_payment_threshold(altered):
    _, _, ask, change = altered
    change(
        "UPDATE policies SET policy_text='No-cost EMI above INR 19300 on credit cards.' WHERE policy_key='emi'"
    )
    change(
        "UPDATE policies SET policy_text='Free delivery on INR 19300 or more within city limits. Otherwise INR 540.' WHERE policy_key='delivery_charges'"
    )
    q = "Is no cost EMI available on Marigold Violet?"
    delivery = "Marigold Violet delivery charge to Sienna?"
    for n in (19299, 19300, 19301):
        change("UPDATE variants SET sale_price=%s WHERE variant_id=-1", (n,))
        assert ask(q, str(n)).startswith("yes" if n > 19300 else "no")
        ask(delivery, str(n), "delivery is free" if n >= 19300 else "540")
        ask("Total price for 3 Marigold Violet speakers?", str(n * 3), avoid=["Amber"])
    ask("Marigold Violet delivery fee to Azaroth?", refer=True)
    change(
        "UPDATE variants SET sale_price=CASE variant_id WHEN -2 THEN 11040 ELSE mrp END WHERE product_id=-1"
    )
    s = ask("What are the discounts on Marigold speakers?", "Violet", "Amber")
    assert re.search("amber.{0,55}11040.{0,80}54%", s)
    assert re.search("violet.{0,55}no discount", s)
    change(
        "UPDATE variants SET sale_price=CASE variant_id WHEN -1 THEN 19000 ELSE mrp END WHERE product_id=-1"
    )


def test_zero_missing_full_scope_and_holiday(altered):
    _, _, ask, change = altered
    q = "Is Marigold violet in stock at Ruby?"
    ask(q, "out of stock", "Sienna", "4 available")
    change("DELETE FROM stock WHERE variant_id=-1 AND store_id=-2")
    ask(q, refer=True)
    change("INSERT INTO stock(store_id,variant_id,qty_available) VALUES(-2,-1,0)")
    change("UPDATE stock SET qty_available=0 WHERE variant_id=-1")
    ask(q, "0 units", avoid=["4 available"])
    ask("How many Marigold Violet are in stock across all stores?", "0 in stock", "sienna", "ruby")
    ask("Any stores in Mapleton?", "Ruby", "Sienna")
    ask("Which Mapleton stores have an experience zone?", "Sienna", avoid=["Ruby"])
    ask("When does Ruby close?", "18:35", "Friday")
    change("UPDATE stores SET closes_at=NULL WHERE store_id=-2")
    ask("When does Ruby close?", refer=True)
    ask("When does Sienna open?", "09:40", "Tuesday")


def test_scoped_order_changes_and_noninterference(altered):
    db, cases, ask, change = altered
    order = int(re.search(r"\d+", cases[9]["message"])[0])
    s = "lines"
    base = ask(10, session=s)
    first = ask(11, session=s)
    change(
        "UPDATE variants SET sale_price=1 WHERE variant_id IN (SELECT variant_id FROM order_items WHERE order_id=%s)",
        (order,),
    )
    assert ask(11, session=s) == first
    change("UPDATE order_items SET qty=7,unit_price=2910 WHERE order_id=%s", (order,))
    with db.owner() as c:
        (total,) = c.execute(
            "SELECT sum(qty*unit_price) FROM order_items WHERE order_id=%s", (order,)
        ).fetchone()
    change("UPDATE orders SET order_total=%s WHERE order_id=%s", (total, order))
    assert ask(10, session=s) == base
    new = ask(11, str(total), "7 ×", "2910", session=s)
    assert new != first
    ask(12, "free", session=s)
    change("UPDATE orders SET status='shipped' WHERE order_id=%s", (order,))
    ask(12, "shipped", "fee", session=s, avoid=["has not shipped"])
    change("UPDATE orders SET delivered_on='2026-12-10' WHERE order_id=%s", (order,))
    ask(10, session=s, refer=True)


def test_clock_assisted_and_outside_window(altered):
    _, _, ask, change = altered
    assert ask(13, "17 dec 2026").startswith("yes")
    assert ask(21).startswith("no")
    change("UPDATE business_clock SET as_of='2050-01-01'")
    assert ask(13, "1 Jan 2050").startswith("no")
    change("UPDATE business_clock SET as_of='2026-12-17'")
    for i in (27, 29):
        ask(i, refer=True)
