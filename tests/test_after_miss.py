"""Unsupported follow-ups should never broaden a customer's selection."""

import pytest

from evaluation.desk import Desk
from support.dialogue import EMPTY, UNRESOLVED, Frame, after_miss, unbound_follow_up
from support.language import parse
from support.records import references

PUBLIC = Frame("catalog", "stock").edit(match_subject="titanium brush", match_city="jaipur")
PRIVATE = Frame("record", "status").edit(ref="ORD-2291")


@pytest.mark.parametrize(
    "message",
    [
        "And of those, which one is the cheapest?",
        "Which of them has stock?",
        "Unme se sabse sasta kaunsa hai?",
        "Iska price?",
        "Where is the other one?",
        "How many items?",
        "And total stock?",
        "What's its end date?",
        "Where was it ordered?",
        "Which branch stocks it?",
        "Woh kaunsi movie thi?",
        "How many of these are available in Jaipur?",
        "Aur uske liye student fare kitna hai?",
        "What is the total across both?",
    ],
)
def test_prior_failure_is_not_a_population(message):
    failed = parse("Does the blank compass have stock at XX-82?", PUBLIC)
    after = after_miss(failed, references(failed))
    assert after == UNRESOLVED and not after.slots
    assert unbound_follow_up(parse(message, after))
    assert not unbound_follow_up(parse(message, PUBLIC))


@pytest.mark.parametrize(
    "message",
    [
        "Show all the shops in Jaipur.",
        "Which classes are open and which of them is shortest?",
        "How much are both Compass Kit and Desk Stand?",
        "When is order ORD-1111 due?",
        "Is an item returnable if it was opened?",
        "How much does delivery cost for orders over Rs 400?",
        "Which store has a Desk Stand?",
    ],
)
def test_can_start_over(message):
    assert not unbound_follow_up(parse(message, UNRESOLVED))


def test_failed_reference_replaces_earlier_subject():
    for old in (EMPTY, PRIVATE, PUBLIC):
        q = parse("What is the status of my order ORD-2235?", old)
        assert after_miss(q, references(q)) == UNRESOLVED
    for field in ("When was it delivered?", "And what payment mode was it?", "How much credit is due?"):
        q = parse(field, PRIVATE)
        assert after_miss(q, references(q)) == PRIVATE


CATALOG = """
    create table products(product_id text primary key,product_name text,category text,unit_price numeric,currency text);
    insert into products values('PB-2','Titanium Brush','Tools',120,'INR'),
     ('PB-4','Canvas Roll','Cloth',190,'INR'), ('PB-7','Desk Stand','Tools',70,'INR');
    create table branches(branch_id text primary key,branch_name text,city text);
    insert into branches values ('ST-01','Town Corner','Jaipur'),('ST-02','Lake Side','Mumbai');
    create table inventory(product_id text references products,branch_id text references branches,
        qty_available int,primary key(product_id,branch_id));
    insert into inventory values ('PB-2','ST-01',4),('PB-2','ST-02',7),('PB-7','ST-02',35);
    create table orders(order_ref text primary key,grand_total_inr int,order_status text);
    insert into orders values ('ORD-2291',260,'Shipped'),('ORD-5500',190,'Pending');
"""


@pytest.mark.postgres
def test_failed_replacement_and_new_query(pg, client):
    d = Desk(pg, client, CATALOG)
    d.ask("How much for a Titanium Brush?", "120")
    d.deny("Price of a Flamingo Desk Lamp?", same=True)
    d.deny("And what is its stock?", same=True)
    d.deny("Iska price?", same=True)
    d.ask("What is the price of a Desk Stand?", "70", avoid=["120"], same=True)
    d.ask("How many Titanium Brushes are in stock at ST-01?", "4", avoid=["11 in stock"])
    d.deny("And what is the stock at ST-33?", same=True)
    d.deny("What is its total stock across both?", same=True)
    d.ask("How much is the Canvas Roll?", "190", same=True)
    d.deny("List all ceramic vases under Rs 500", same=True)
    d.deny("Of those, which one is cheapest?", same=True)
    d.deny("Which of these are in stock in Mumbai?", same=True)
    d.ask("Show me all the Tools under Rs 100", "Desk Stand", avoid=["Titanium Brush"], same=True)


@pytest.mark.postgres
def test_failed_attribute_vs_new_order(pg, client):
    d = Desk(pg, client, CATALOG)
    d.ask("Order ORD-2291 status?", "Shipped")
    d.deny("When was it actually delivered?", same=True)
    d.ask("What was the total?", "260", same=True)
    d.deny("What is the status on order ORD-9999?", same=True)
    d.deny("What was the total?", same=True)
    d.deny("How many items?", same=True)
    d.ask("Order ORD-5500 total?", "190", same=True, avoid=["260"])
    d.deny("Show me my friend's order ORD-2291", same=True)
    d.deny("What was its status?", same=True)
