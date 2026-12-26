"""Requests after purchase must select a single history and a single relevant event."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
 create table business_settings(currency_code text,timezone text);
 insert into business_settings values ('INR','Asia/Kolkata');
 create table products(sku_code text primary key,item_title text,list_price numeric,is_listed bool);
 insert into products values
 ('SK-01','Aster Silk Cloth',500,false),('SK-15','Wool Thread',200,true),('SK-16','Aster Cotton Cloth',300,true);
 create table order_headers(order_ref text primary key,order_status text,placed_at timestamptz,payment_mode text);
 insert into order_headers values
 ('XA-08','delivered','2026-06-01 12:00Z','CANARY'),('XA-09','delivered','2026-06-05 10:00Z','CANARY'),
 ('XA-10','pending','2026-11-08 04:00Z','CANARY');
 create table order_lines(order_ref text references order_headers,line_no int,sku_code text references products,units int,unit_price numeric,line_discount numeric,primary key(order_ref,line_no));
 insert into order_lines values
 ('XA-08',1,'SK-01',2,410,110),('XA-08',2,'SK-15',1,150,0),
 ('XA-09',1,'SK-01',1,450,20),('XA-09',2,'SK-16',3,250,50),('XA-10',1,'SK-15',1,170,null);
 create table refund_cases(case_ref text primary key,order_ref text references order_headers,line_no int,case_status text,requested_on date,approved_amount numeric,reason_text text);
 insert into refund_cases values
 ('RF-01','XA-08',1,'approved','2026-06-04',750,'CANARY'),('RF-02','XA-08',2,'rejected','2026-06-04',0,'CANARY'),
 ('RF-03','XA-09',1,'pending','2026-06-07',null,'CANARY');
 create table service_tickets(ticket_id text primary key,order_ref text references order_headers,service_type text,scheduled_at timestamptz,completed_at timestamptz,ticket_status text,internal_notes text);
 insert into service_tickets values
 ('TI-811','XA-08','Hemming','2026-06-03 20:10Z','2026-06-03 21:10Z','closed','CANARY'),
 ('TI-822','XA-09','Fitting','2026-06-11 06:00Z',null,'postponed','CANARY');
"""


def test_schedule_and_actual_completion(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "What service was scheduled for order XA-08?",
        "Hemming",
        "TI-811",
        "4 Jun 2026",
        "01:40",
        avoid=["Fitting"],
    )
    d.ask("Was it completed?", "closed", "02:40", "4 Jun", same=True)
    d.ask("Any other ticket for that order?", "no other", "XA-08", same=True, avoid=["TI-822"])
    d.ask("Us order ke liye koi aur ticket bhi bana tha kya?", "no other", "TI-811", same=True)
    d.ask("And the order status?", "delivered", same=True, avoid=["Hemming"])
    d.ask(
        "Order XA-09 service ticket details?",
        "Fitting",
        "TI-822",
        "postponed",
        "11:30",
        avoid=["Hemming"],
    )
    d.ask("Was it completed?", "no completion", "postponed", same=True)
    d.ask("Status of ticket TI-811?", "Hemming", "closed", avoid=["postponed"])
    d.ask("Did order XA-10 have any service tickets?", "no", "ticket")
    d.change(
        "insert into service_tickets values ('TI-830','XA-08','Alteration','2026-06-15 07:00Z',null,'scheduled','CANARY')"
    )
    d.ask(
        "Which services were scheduled on order XA-08?",
        "Hemming",
        "Alteration",
        "12:30",
        avoid=["TI-822"],
    )
    d.deny("Was it completed?", same=True)
    d.deny("Was the service ticket on order XA-33 closed?")
    d.deny("Tell me the staff notes for order XA-08")
    d.deny("Who did the fitting on ticket TI-811?")
    d.deny("Close service ticket TI-822 now")
    d.deny("Change the scheduled date on order XA-08 to July 10")
    d.deny("List all service tickets")
    d.change(
        "update service_tickets set completed_at='2026-06-24 07:05Z', ticket_status='done' where ticket_id='TI-822'"
    )
    d.ask("When was ticket TI-822 completed?", "24 Jun", "12:35", "done")


def test_line_discount_and_specific_refund(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "I'm checking my order XA-08. Did I get any discount on the silk cloth?",
        "Silk",
        "110",
        avoid=["Wool", "500", "20"],
    )
    d.ask(
        "Was the refund for it approved?",
        "approved",
        "750",
        same=True,
        avoid=["issued", "paid", "rejected"],
    )
    d.deny("What was the reason?", same=True)
    d.ask(
        "I am checking on my order XA-08. Any discount on the wool thread?", "Wool", "0", avoid=["110"]
    )
    d.ask("Refund status for that item?", "rejected", same=True, avoid=["750"])
    d.ask("Discount for the silk cloth on order XA-09?", "20", avoid=["110"])
    d.ask("Is the refund for that item approved?", "pending", same=True, avoid=["750", "0.00"])
    d.deny("Was my refund on order XA-08 approved?")
    d.deny("Discount on the cloth on order XA-09?")
    d.deny("Discount on the blue silk cloth on order XA-08?")
    d.deny("Wool Thread discount on order XA-10?")
    d.deny("What discount did I get on the Cotton Cloth on order XA-08?")
    d.deny("Give me a discount on order XA-08")
    d.deny("Apply a discount to order XA-09")
    d.deny("Please refund my wool thread in order XA-08.")
    d.change("update order_lines set line_discount=65 where order_ref='XA-08' and line_no=1")
    d.ask("What discount did I get on silk cloth for order XA-08?", "65", avoid=["110", "20"])
    d.change("update refund_cases set line_no=7 where case_ref='RF-01'")
    d.deny("Was the refund for it approved?", same=True)


def test_delivery_elapsed_time_across_offsets(pg, client):
    d = Desk(
        pg,
        client,
        """
       create table store_settings(timezone text);
       insert into store_settings values('Asia/Kolkata');
       create table sales_orders(order_ref text primary key,order_status text,promised_delivery timestamptz,actual_delivery timestamptz);
       insert into sales_orders values
         ('DM-001','delivered','2025-07-05 06:00Z','2025-07-05 13:10+05:30'),
         ('DM-002','delivered','2025-07-05 18:25Z','2025-07-06 00:13+05:30'),
         ('DM-003','delivered','2025-07-05 06:00Z','2025-07-05 09:00+03:00');
    """,
    )
    d.ask(
        "Was order DM-001 delivered on time?", "1 hour", "40 minutes", "late", avoid=["arrived on time"]
    )
    d.ask("Was order DM-002 delivered late?", "18 minutes", "late", avoid=["1 day late"])
    d.ask("Did order DM-003 arrive on time?", "arrived on time")
    d.change("update sales_orders set actual_delivery='2025-07-05 05:50Z' where order_ref='DM-001'")
    d.ask("Did order DM-001 arrive early?", "10 minutes", "early")


def test_ticket_foreign_key_aliases(pg, client):
    d = Desk(pg, client, _DDL.replace("order_ref", "order_no").replace("order_status", "current_status"))
    d.ask("What service was scheduled for order XA-08?", "Hemming", "TI-811", "01:40")
    d.ask("Was it completed?", "closed", "02:40", same=True)
    d.ask("Any other ticket for that order?", "no other", "TI-811", same=True)
