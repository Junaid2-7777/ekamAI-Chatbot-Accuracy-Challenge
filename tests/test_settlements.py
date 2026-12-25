"""Completed work and posted payments have separate amounts and clocks."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
 create table business_settings(currency text,timezone text);
 insert into business_settings values ('INR','Asia/Kolkata');
 create table appointments(booking_code text primary key, status text, discount_percent numeric);
 insert into appointments values ('BKG-24031','completed',6),('BKG-24032','pending',0),
          ('BKG-24033','completed',0),('BKG-24035','cancelled',0),('BKG-24037','cancelled',0);
 create table service_categories(category_id int primary key,category_name text);
 insert into service_categories values (1,'Handlebar Repair'),(2,'Seat Upgrade'),(3,'Wheel Fitting');
 create table service_job_items(item_id int primary key,booking_code text references appointments,
   category_id int references service_categories,planned_cost numeric,actual_cost numeric,quantity int,notes text);
 insert into service_job_items values
   (1,'BKG-24031',1,1800,1650,1,'CANARY'),(2,'BKG-24031',2,900,0,1,'CANARY'),(3,'BKG-24031',3,300,320,1,'CANARY'),
   (4,'BKG-24032',1,1800,null,1,'CANARY'),
   (5,'BKG-24033',3,850,750,2,'CANARY'),(6,'BKG-24033',2,2200,2050,1,'CANARY');
 create table payment_records(payment_id text primary key,booking_code text references appointments,
     amount_paid numeric,payment_date date,payment_method text,is_advance boolean,
     is_refundable boolean,refund_amount numeric,refund_processed_at timestamptz);
 insert into payment_records values
  ('TX-21','BKG-24031',1200,'2025-06-04','CANARY',true,false,null,null),
  ('TX-22','BKG-24031',770,'2025-06-11','CANARY',false,false,null,null),
  ('TX-23','BKG-24033',3550,'2025-06-18','CANARY',false,true,null,null),
  ('TX-24','BKG-24035',null,'2025-06-01','CANARY',true,true,600,null),
  ('TX-25','BKG-24037',400,'2025-07-20','CANARY',true,true,300,'2025-07-23 20:10Z');
 create table policies(topic text,policy_text text,is_active boolean);
 insert into policies values ('Refunds','Refunds are processed within 9 working days.',true);
"""


def test_work_history(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("Booking BKG-24031 mein total actual cost kitna tha?", "1970", avoid=["3000", "900"])
    d.ask("What was the total planned cost?", "3000", same=True, avoid=["1970"])
    d.ask(
        "My booking BKG-24031. What services were done and what was the total?",
        "Handlebar",
        "1650",
        "Seat Upgrade",
        "₹0",
        "Wheel Fitting",
        "320",
        "1970",
    )
    d.ask(
        "Booking BKG-24033, wheel fitting ka actual cost aur total kitna pay kiya?",
        "Wheel Fitting",
        "750",
        "2",
        "3550",
        avoid=["850", "2200"],
    )
    d.ask("What is the total actual cost of booking BKG-24033?", "2", "1500", "3550")
    d.deny("What was the actual cost on booking BKG-24032?")
    d.ask("What was the quoted cost on booking BKG-24032?", "1800", "planned")
    d.change("update service_job_items set actual_cost=15 where item_id=2")
    d.ask(
        "Mera booking BKG-24031 tha, usme kya kya service hui thi aur total kitna laga?",
        "Seat",
        "15",
        "1985",
        avoid=["1970"],
    )
    d.deny("BKG-24031 par Kavya ne total kitna services li aur actual total cost kya thi?")
    d.deny("Rohan ke liye booking BKG-24031 ka amount kitna tha?")
    d.deny("What was my advance and method of payment on booking BKG-24031?")
    d.deny("Booking BKG-24031 details for Mr. Finley")
    d.deny("What are the notes for booking BKG-24033?")
    d.deny("Can you change the pickup time on booking BKG-24033?")


def test_refund_evidence(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "How much advance did I pay on booking BKG-24031 and when?", "1200", "4 Jun 2025", avoid=["770"]
    )
    d.ask("Is there a refund possible on this booking?", "non-refundable", same=True)
    d.ask("Is booking BKG-24033 refundable?", "marked refundable", avoid=["was refunded", "approved"])
    d.ask(
        "BKG-24033 ka koi refund process hua hai?", "no refund amount", avoid=["no refund was", "0.00"]
    )
    d.ask(
        "Mera booking BKG-24035 tha jo cancel ho gaya, mera refund kitna aaya aur kab?",
        "600",
        "no refund date",
        "9 working days",
        avoid=["1 Jun", "credited"],
    )
    d.ask(
        "Was any amount refunded for booking BKG-24037? When?",
        "300",
        "24 Jul 2025",
        "01:40",
        avoid=["20 Jul", "400"],
    )
    d.change(
        "update payment_records set refund_amount=0, refund_processed_at=null where payment_id='TX-25'"
    )
    d.ask("What is the refund amount on booking BKG-24037?", "₹0", avoid=["300"])
    d.deny("Why hasn't the refund for booking BKG-24037 arrived yet?")
    d.deny("Process the refund on booking BKG-24031 now.")
    d.deny("What is the refund amount on booking BKG-24031 with payment method?")
    d.deny("Refund amount on booking BKG-24039?")
    d.deny("And any refunds?", same=True)


def test_subject_after_a_denied_or_hypothetical_question(pg, client):
    d = Desk(
        pg,
        client,
        _DDL
        + """
        alter table service_categories add warranty_months int default 9;
        insert into policies values
           ('Warranty','Warranty excludes all external damage.',true),
           ('Pickup window','Orders expire 45 minutes after pickup time.',true);
        """,
    )
    d.ask("Booking BKG-24031 ka status kya hai?", "completed")
    d.deny("Payment mode kya tha?", same=True)
    d.ask("When was my advance paid?", "4 Jun 2025", same=True)
    d.deny("Uska payment mode kya tha?", same=True)
    d.ask("What is the status?", "completed", same=True)
    d.deny("Which instrument did that person pay with?", same=True)
    d.deny("When did I book it?", same=True)
    d.ask("Actual cost for booking BKG-24031?", "1970")
    d.ask(
        "Agar seat upgrade ke baad problem aaye toh warranty milegi kya?",
        "Seat Upgrade",
        "9 months",
        "external damage",
        same=True,
        avoid=["1970"],
    )
    d.ask("Booking BKG-24031 ka status?", "completed")
    d.ask(
        "Agar order time pe pick nahi kiya toh kya hoga?", "expire", "45", same=True, avoid=["completed"]
    )
