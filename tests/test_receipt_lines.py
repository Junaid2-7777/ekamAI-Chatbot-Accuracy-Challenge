"""Customer questions about quantities and the contents of an exact receipt."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

SALES = """
create table business_settings(currency text);
insert into business_settings values ('INR');
create table products(sku text primary key,item_name text,category text, unit_price numeric);
insert into products values ('IP-18','Ocean Mist Varnish','Varnish',350),
 ('IP-19','Satin Clear Varnish','Varnish',255), ('IP-99','Deep Blue Roller','Tools',80);
create table orders(order_ref text primary key,order_status text,total_amount numeric);
insert into orders values ('ORD-4790','Processing',880), ('ORD-4791','Delivered',250),
 ('ORD-4792','Partially shipped',840);
create table order_items(line_code text primary key,order_ref text references orders,sku text references products,
  quantity_ordered int,quantity_shipped int, unit_price_at_sale numeric,line_status text);
insert into order_items values
 ('L1','ORD-4790','IP-18',2,0,230,'Pending'),
 ('L2','ORD-4790','IP-19',2,0,210,'Pending'),
 ('L3','ORD-4791','IP-19',1,1,250,'Shipped'),
 ('L4','ORD-4792','IP-18',2,2,230,'Shipped'),
 ('L5','ORD-4792','IP-99',5,1,76,'Partly shipped');
"""


def test_informal_receipt_and_status(pg, client):
    d = Desk(pg, client, SALES)
    d.ask("ORD-4791 me kya item hai aur kitne ka?", "Satin Clear", "250", "1", avoid=["255"])
    d.ask(
        "ORD-4790 mein kya item hai aur status kya hai?",
        "Ocean Mist",
        "Satin Clear",
        "Processing",
        avoid=["Delivered", "255"],
    )
    d.ask("My order ORD-4792 — what all was in it?", "Ocean Mist", "Roller", "230", "76")
    d.ask("Mera order ORD-4792 hai, uske andar kya hai?", "Ocean Mist", "Roller", "230", "76")
    d.ask("What was the content and status of order ORD-4791?", "Satin Clear", "Delivered")
    d.ask(
        "Which items and what quantities were included in order ORD-4790?",
        "2",
        "Ocean Mist",
        "Satin Clear",
        avoid=["Roller"],
    )
    d.ask("Order ORD-4790 items and amounts what were?", "Satin Clear", "210", "230")
    d.ask("What was included in my order ORD-4791?", "250", "Satin Clear")
    d.change(
        "update order_items set unit_price_at_sale=245 where line_code='L3';update orders set total_amount=245 where order_ref='ORD-4791'"
    )
    d.ask("My order ORD-4791, what is inside?", "Satin Clear", "245", avoid=["255", "250"])
    d.deny("What was inside my friend's order ORD-4791?")
    d.deny("What was inside ORD-4791 for Nisha Bhat?")
    d.deny("Mera order ORD-4793 mein kya item hai?")


def test_distinguish_ordered_quantities_from_dispatch(pg, client):
    d = Desk(pg, client, SALES)
    d.ask("ORD-4790 mein kitne varnish cans hain?", "4 units", "varnish", avoid=["350", "255"])
    d.ask("ORD-4792 mein kitne varnish cans hain?", "2 units", "varnish", avoid=["7 units"])
    d.deny("ORD-4792 mein kitne adhesive cans hain?")
    d.ask(
        "ORD-4792 mein kitne items ship hue?",
        "2 line items",
        "3 units",
        "7 ordered",
        avoid=["7 shipped", "delivered"],
    )
    d.ask("How many units have shipped for order ORD-4790?", "0 units", "4 ordered")
    d.ask("How many items were shipped on order ORD-4791?", "1 unit", avoid=["delivered"])
    d.deny("What is the total number of units shipped across all orders?")
    d.deny("How many units of order ORD-4792 were returned?")
    d.ask("How many tools were shipped in order ORD-4792?", "1 unit", "Roller", avoid=["Varnish"])
    d.ask(
        "How many varnish items were shipped in order ORD-4792?",
        "2 units",
        "Ocean Mist",
        avoid=["Roller"],
    )
    d.deny("How many blue items were shipped in order ORD-4792?")
    d.deny("How many widgets in total were dispatched for ORD-4792?")
    d.deny("How many items shipped to Calcutta from order ORD-4792?")
    d.deny("How many distinct items were shipped from order ORD-4792?")
    d.ask(
        "How many units of ocean mist varnish did order ORD-4792 contain?", "2 units", avoid=["7 units"]
    )
    d.ask("How many pieces of the Deep Blue Roller are in my order ORD-4792?", "5 units")
    d.change("update order_items set quantity_shipped=6 where line_code='L5'")
    d.deny("How many units shipped for order ORD-4792?")
    d.change("update order_items set quantity_shipped=null where line_code='L5'")
    d.deny("How many units shipped for order ORD-4792?")


def test_a_partial_shipment_does_not_establish_delivery(pg, client):
    d = Desk(
        pg,
        client,
        SALES
        + """
    create table shipment_records(shipment_id int primary key,order_ref text references orders,
        line_code text references order_items, shipment_status text,actual_delivery_date date);
    insert into shipment_records values (1,'ORD-4792','L4','Delivered','2025-03-03'),
        (2,'ORD-4792','L5','In Transit',null);
    """,
    )
    d.ask(
        "How many units of Ocean Mist Varnish were actually delivered for ORD-4792?",
        "2 units",
        "Ocean Mist",
        "delivered",
        avoid=["Roller", "3 units"],
    )
    d.ask("How many units of Deep Blue Roller were ordered on my order ORD-4792?", "5 units", "ordered")
    d.ask(
        "How many units of Deep Blue Roller were shipped for ORD-4792?",
        "1 unit",
        "shipped",
        avoid=["5 units", "delivered"],
    )
    delivered = "How many units of Deep Blue Roller were delivered for ORD-4792?"
    d.deny(delivered)
    d.change("update shipment_records set shipment_status='Delivered' where shipment_id=2")
    d.deny(delivered)
    d.change("update shipment_records set actual_delivery_date='2025-03-05' where shipment_id=2")
    d.ask(delivered, "1 unit", "delivered", avoid=["5 units"])
    d.change("update shipment_records set order_ref='ORD-4790' where shipment_id=2")
    d.deny(delivered)
    d.deny("How many units of Nisha Bhat were ordered for ORD-4792?")
    d.deny("How many units of Ocean Mist Varnish were delivered for Nisha Bhat on order ORD-4792?")
    d.deny("How many units of Ocean Mist Varnish were delivered for my friend's order ORD-4792?")
    d.deny("How many units of Deep Blue Roller were shipped for ORD-4790?")
