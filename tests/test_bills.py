"""Explicit requests for line facts, state, dates and the fulfilling site in one conversation."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_SALE = """
 create table business_settings(currency text,timezone text);
 insert into business_settings values('INR','Asia/Kolkata');
 create table locations(store_id text primary key,store_name text,city text);
 insert into locations values ('H-B','Blue Lantern','Hyderabad'),('N-L','Lemon Street','Noida');
 create table editions(edition_id int primary key,full_title text,short_name text,base_price numeric);
 insert into editions values(8,'Paper Planes','Planes',960),(14,'Sunset over Marble','Sunset',300);
 create table customer_orders(order_ref text primary key,store_id text references locations,
     ordered_at timestamptz,planned_delivery date,total_amount numeric,current_status text);
 insert into customer_orders values
 ('ORD-8831','H-B','2026-04-11 06:10Z','2026-04-15',1160,'Shipped'),
 ('ORD-8832','N-L','2026-04-15 11:30Z',null,0,'Cancelled');
 create table order_items(order_ref text references customer_orders,edition_id int references editions,
 qty int,unit_price numeric, primary key(order_ref,edition_id));
 insert into order_items values('ORD-8831',8,1,760),('ORD-8831',14,2,200);
"""


def test_contents_and_status(pg, client):
    d = Desk(pg, client, _SALE)
    d.ask(
        "What did order ORD-8831 contain and what's its status?",
        "Planes",
        "2",
        "Sunset",
        "shipped",
        "Blue Lantern",
        "1160",
        avoid=["960", "300", "delivered"],
    )
    d.ask(
        "What was in order ORD-8831 and its status?", "Planes", "Sunset", "760", "200", "shipped", "1160"
    )
    d.ask("Total kitna tha?", "1160", same=True)
    d.ask("Kis store se?", "Blue Lantern", "Hyderabad", same=True, avoid=["1160", "Lemon"])
    d.ask("From which branch was ORD-8831 shipped?", "Blue Lantern", avoid=["Lemon"])
    d.ask("Which items and quantities are listed for order ORD-8831?", "Planes", "Sunset", "2")
    d.deny("Which items were on order ORD-8832 before it got cancelled?")
    d.deny("What is in order ORD-8813 and what is its status?")
    d.deny("What did I pay and how on order ORD-8831?")
    d.deny("Check their order ORD-8831. What items did they order?")
    d.change(
        "update customer_orders set store_id='N-L',current_status='Packing' where order_ref='ORD-8831'"
    )
    d.ask(
        "What did order ORD-8831 include? Tell me its current status as well.",
        "Planes",
        "Sunset",
        "Packing",
        "Lemon",
        avoid=["Blue"],
    )
    d.change("update customer_orders set current_status=null")
    d.deny("What was in order ORD-8831 and its status?")
    d.ask("What was in order ORD-8831?", "Planes", "Sunset")


def test_pickup_and_receipt(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table business_settings(currency text,timezone text);
        insert into business_settings values('INR','Asia/Kolkata');
        create table sales_outlets(outlet_id int primary key,branch_name text,city text);
        insert into sales_outlets values(89,'West Arcade','Surat');
        create table customer_orders(order_ref text primary key,outlet_id int references sales_outlets,planned_pickup timestamptz,actual_pickup timestamptz,order_status text);
        insert into customer_orders values ('ORD-8041',89,'2026-07-30 09:30Z','2026-07-30 09:37Z','Complete'),('ORD-8042',89,'2026-08-02 12:00Z',null,'Processing');
        create table order_items(item_id int primary key,order_ref text references customer_orders,item_name text,qty int,final_price numeric);
        insert into order_items values(77,'ORD-8041','Milk Roll',3,195),(78,'ORD-8041','Savoury Pie',1,120);
        """,
    )
    d.ask(
        "What was the status and pickup of order ORD-8042?",
        "Processing",
        "2 Aug",
        "17:30",
        "no actual pickup",
    )
    d.ask("And the pickup for order ORD-8041?", "30 Jul", "15:00", "15:07", same=True)
    d.ask(
        "What items and quantities were in order ORD-8041?",
        "3 × Milk Roll",
        "1 × Savoury Pie",
        "195",
        "120",
        avoid=["585", "each"],
    )
    d.ask("Which outlet?", "West Arcade", "Surat", same=True)
    d.ask(
        "Which items were in order ORD-8041 and when was it actually picked up?",
        "Milk Roll",
        "Savoury",
        "15:07",
    )
    d.deny("What did order ORD-8042 contain?")
    d.deny("Order ORD-8041. What did I pay and how?")
    d.change(
        "update customer_orders set actual_pickup='2026-08-02 12:04Z',order_status='Complete' where order_ref='ORD-8042'"
    )
    d.ask("What was the pickup and status for order ORD-8042?", "17:34", "Complete", avoid=["no actual"])


def test_historical_rate_aliases(pg, client):
    d = Desk(pg, client, _SALE.replace("unit_price", "price_per_unit"))
    d.ask("What did order ORD-8831 contain?", "Planes", "760", "Sunset", "200", avoid=["960", "300"])
