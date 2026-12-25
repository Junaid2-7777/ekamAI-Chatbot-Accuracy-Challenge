"""A return is a separate workflow from the delivered purchase and any payment."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_SHOP = """
 create table store_settings(currency_code text,as_of_date date,timezone_name text,loyalty_point_value_inr numeric);
 insert into store_settings values ('INR','2026-08-12','Asia/Kolkata',0.50);
 create table products(variant_sku text primary key,variant_label text,price numeric);
 insert into products values('TT-R','500 ml refill',900), ('TT-B','200 ml bottle',540);
 create table orders(order_code text primary key,order_status text,placed_at timestamptz,
      promised_delivery_on date,actual_delivery_at timestamptz,items_subtotal numeric,
      amount_payable numeric,loyalty_points_earned int,customer_id int,payment_mode text);
 insert into orders values
 ('BR-ORD-5145','delivered','2026-08-03 04:05Z','2026-08-06','2026-08-05 21:00Z',1440,1440,28,545,'CANARY'),
 ('BR-ORD-5146','in_transit','2026-08-07 06:25Z','2026-08-14',null,540,540,0,546,'CANARY'),
 ('BR-ORD-5147','delivered','2026-08-01 07:15Z','2026-08-03','2026-08-08 07:30Z',1440,1440,18,547,'CANARY');
 create table returns(return_code text primary key,order_code text references orders,variant_sku text references products,return_qty int,requested_on date,resolved_on date,return_status text,refund_amount numeric,reason_note text);
 insert into returns values
 ('BR-R-211','BR-ORD-5145','TT-R',1,'2026-08-09',null,'in_review',null,'CANARY'),
 ('BR-R-212','BR-ORD-5147','TT-B',1,'2026-08-10','2026-08-12','rejected',0,'CANARY');
"""


def test_request_state(pg, client):
    d = Desk(pg, client, _SHOP)
    d.ask(
        "I have order BR-ORD-5145. My return for the refill pack is pending. What is the status?",
        "in review",
        avoid=["delivered", "rejected"],
    )
    d.deny("Why not approved?", same=True)
    d.ask("Kitne din pehle request kiya tha?", "9 Aug", "3 calendar days", same=True)
    d.deny("What is the refund amount?", same=True)
    d.ask("What's the return status on BR-ORD-5147?", "rejected", avoid=["delivered", "in review"])
    d.ask("When was it resolved?", "12 Aug", same=True)
    d.ask("What is the return status for BR-R-211?", "in review")
    d.deny("Why was my return rejected on BR-ORD-5147? Show me the reason notes.")
    d.deny("What is the return status on BR-ORD-5146?")
    d.deny("My return for the bottle on order BR-ORD-5145, what is the status?")
    d.deny("What did my friend return on order BR-ORD-5145?")
    d.deny("What was the status?", same=True)
    d.change(
        "update returns set return_status='refunded', resolved_on='2026-08-12', refund_amount=825 where return_code='BR-R-211'"
    )
    d.ask("What is my return status on order BR-ORD-5145 now?", "refunded", avoid=["in review"])
    d.ask("How much was the refund?", "825", same=True)
    d.ask("What is my order status?", "delivered", same=True, avoid=["refunded"])
    d.change(
        "insert into returns values('BR-R-213','BR-ORD-5145','TT-B',1,'2026-08-11',null,'pending',null,'CANARY')"
    )
    d.deny("What was the return status on order BR-ORD-5145?")
    d.ask("What is the status of my bottle return on order BR-ORD-5145?", "pending", avoid=["refunded"])
    d.ask("When did I request the return?", "11 Aug", same=True)
    d.deny("Approve my return on order BR-ORD-5145 for me.")


def test_delivered_and_earned(pg, client):
    d = Desk(pg, client, _SHOP)
    d.ask("I am customer BR-ORD-5145. Did my order reach me?", "delivered", "6 Aug", "02:30")
    d.ask(
        "I am the customer. Has my order BR-ORD-5146 been delivered?",
        "in transit",
        "14 Aug",
        "no delivery",
    )
    d.deny("I am customer 545. Did my order reach me?")
    d.deny("I am customer Robert. Did my order BR-ORD-5145 reach me?")
    d.deny("I am customer BR-ORD-5145. Did their order reach them?")
    d.deny("What is the address for customer BR-ORD-5145?")
    d.ask(
        "I spent 1,440.00 on order BR-ORD-5145. How many loyalty points did I get?",
        "28",
        avoid=["18", "customer"],
    )
    d.ask("1 point ki value kya hai?", "₹0.5", same=True)
    d.ask("What's the value of one loyalty point?", "₹0.5")
    d.ask("How many loyalty points did I earn on order BR-ORD-5146?", "0")
    d.deny("My current loyalty points?")
    d.deny("How many loyalty points did another customer get on order BR-ORD-5145?")
    d.deny("How many points will I earn next time if I pay 1,500 rupees?")
    d.change("update orders set loyalty_points_earned=11 where order_code='BR-ORD-5145'")
    d.ask("How many points did I get on order BR-ORD-5145?", "11", avoid=["28"])
