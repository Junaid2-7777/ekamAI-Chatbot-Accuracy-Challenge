"""Metered service tariffs, scoped eligibility and itemised receipts."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
 create table business_settings(currency_code text,as_of_date date,local_timezone text);
 insert into business_settings values('INR','2026-02-22','Asia/Kolkata');
 create table service_branches(branch_code text primary key,branch_name text,area text,is_active bool,opens_at time,closes_at time,express_cutoff time);
 insert into service_branches values
  ('R','Rose Gardener','Bridge Side',true,'09:00','22:00','16:30'),
  ('G','Green Gardens','Lily Lane',true,'07:00','19:30','15:00'),
  ('S','South Garden','Lake Road',false,'08:00','17:00',null);
 create table service_zones(zone_id text primary key,branch_code text references service_branches,
  locality text,pickup_slot text,delivery_window_hours int,zone_surcharge numeric,is_serviced bool);
 insert into service_zones values
   ('ZR','R','Park Road','Morning 09:00-11:00',48,22,true),
   ('ZQ','G','Island Cove','Morning 07:00-08:00',36,8,true),
   ('ZG','G','West Manor','Evening 17:00-18:00',24,0,true),
   ('ZS','S','Sunrise Park','Morning 08:30-09:00',12,0,true),
   ('ZX','G','West Court','Morning 08:00-09:30',null,null,false);
 create table service_offerings(offering_code text primary key,offering_name text,short_name text,
   billing_unit text,list_rate numeric,effective_rate numeric,express_surcharge numeric,
    standard_turnaround_hours int,express_turnaround_hours int,is_currently_offered bool);
 insert into service_offerings values
   ('AK','Classic Wash & Press per Kg','Wash Press','kg',100,80,25,36,18,true),
   ('BK','Classic Wash & Press per Kg Premium','Wash Press Premium','kg',160,130,40,36,18,true),
   ('DV','Duvet Clean per Kg','Duvet Clean','kg',320,300,70,72,40,true),
   ('PF','Premium Dry Clean per Piece','Premium Dry Clean','piece',200,180,60,48,30,true),
   ('SW','Silk Wash per Piece','Silk Wash','piece',210,160,35,72,56,true),
   ('IP','Steam Iron per Piece','Steam Iron','piece',20,15,4,24,12,true),
   ('BKD','Blazer Clean per Piece','Blazer Clean','piece',600,0,0,null,null,false);
 create table service_policies(topic text,rule_text text,applies_to text,is_active bool);
 insert into service_policies values
  ('Minimum weight','Wash and press orders below two kilograms are billed at the two kilogram rate.','AK',true),
  ('Express cutoff','Express service is confirmed only when the pickup is completed before the branch express cutoff time.','all',true),
  ('Express','Silk wash items are not eligible for express turnaround.','SW',true),
  ('Weight','Weights are rounded up to the nearest hundred grams at collection.','kg billing',true),
  ('Weight','CANARY','all',false);
"""


def test_pickup_cutoff_and_inherited_service_window(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What time does the Lily Lane branch close?", "19:30")
    d.ask("Bridge Side branch ka express cutoff time kya hai?", "16:30", "Rose Gardener")
    d.ask("Aur closing time?", "22:00", same=True, avoid=["16:30"])
    d.deny("What is the express cutoff at Lake Road?")
    d.ask(
        "Which serviced zones have a morning pickup slot? Show the surcharge.",
        "Park Road",
        "Island Cove",
        "22",
        "8",
        "09:00",
        "07:00",
        avoid=["Manor", "Sunrise", "Court"],
    )
    d.ask("West Manor ka delivery window aur surcharge?", "24-hour", "0", "Evening", same=True)
    d.ask("Island Cove?", "36-hour", "8", "07:00", same=True)
    d.ask("West Court delivery window?", "not currently serviced")
    d.deny("West Crescent delivery window?")
    d.change("update service_zones set zone_surcharge=null where zone_id='ZQ'")
    d.deny("Island Cove delivery window and surcharge?")


def test_metered_service_price_and_rules_are_live(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What's the effective rate for Silk Wash per piece?", "160 per piece", "210")
    d.ask(
        "Which premium dry clean or silk options under 190 per piece are currently offered?",
        "180",
        "160",
        avoid=["Iron", "Blazer"],
    )
    d.ask(
        "I got 4 shirts steam ironed at the effective rate. What do I pay for the ironing?", "60", "15"
    )
    d.ask("What is the standard turnaround for Duvet Clean?", "72", "hour")
    d.ask("And its per kg rate?", "300 per kg", same=True, avoid=["Press"])
    d.ask(
        "If my wash and press weighs only 1.25 kg, how am I billed?",
        "minimum",
        "2 kg",
        "160",
        avoid=["Premium"],
    )
    d.ask("Agar main 4.32 kg wash and press karwaun effective rate pe, kitna lagega?", "4.4", "352")
    d.ask("Usme express add karun to?", "25", "377", "18 hours", "cutoff", same=True)
    d.ask("2 kg se kam ho to?", "minimum", "185", same=True)
    d.change("update service_offerings set effective_rate=95 where offering_code='AK'")
    d.ask("And for 4 kg?", "405", same=True, avoid=["377"])
    d.ask("Express Silk Wash price per piece?", "not eligible", avoid=["35"])
    d.ask("Blazer clean price?", "not currently offered", avoid=["costs"])
    d.deny("Duvet Clean for 4 pieces, what is the price?")
    d.deny("Quote 2 kg wash and press excluding the minimum.")
    d.deny("Can you book Wash and Press for me tomorrow?")


def test_order_payment_is_established_by_its_receipt(pg, client):
    d = Desk(
        pg,
        client,
        DDL
        + """
        create table booking_orders(order_ref text primary key,zone_id text references service_zones,order_status text,
          planned_pickup_at timestamptz,actual_pickup_at timestamptz,planned_delivery_at timestamptz,actual_delivery_at timestamptz);
        insert into booking_orders values ('BY-7710','ZR','delivered','2026-01-10 10:00+05:30','2026-01-10 09:45+05:30',
          '2026-01-11 11:00+05:30','2026-01-11 11:10+05:30');
        create table order_line_items(line_no int,order_ref text references booking_orders,offering_code text references service_offerings,
          quantity numeric,unit_price numeric,line_charge numeric,item_note text, primary key(order_ref,line_no));
        insert into order_line_items values(1,'BY-7710','AK',3.5,60,210,'CANARY'),(2,'BY-7710','IP',4,8,32,'CANARY');
        create table receipts(receipt_no text primary key,order_ref text references booking_orders,subtotal numeric,zone_surcharge numeric,
          express_fee numeric,discount_amount numeric,total_payable numeric,payment_mode text,is_settled bool);
        insert into receipts values ('RR-10','BY-7710',242,22,0,10,254,'CANARY',true);
    """,
    )
    d.ask(
        "For order BY-7710 what was the status, and how much did I finally pay?",
        "254",
        "settled",
        "delivered",
    )
    d.ask(
        "Mera order BY-7710 ka itemized amount aur status batao.",
        "delivered",
        "242",
        "Steam Iron",
        "210",
        "32",
        "zone surcharge",
        "254",
        "discount",
    )
    d.ask("Pickup late hua tha kya?", "15 minutes early", "09:45", same=True)
    d.ask("Delivery kab hui?", "11 Jan 2026", "11:10", same=True)
    d.change("update receipts set is_settled=false,subtotal=280")
    d.ask("How much did I pay for order BY-7710?", "254", "unsettled", avoid=["paid 254"])
    d.deny("Order BY-7710 itemized breakdown?")
