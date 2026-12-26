"""Parts stock, product names, public cover and historical service details."""

import pytest

from evaluation.desk import Desk
from support.language import blocked

pytestmark = pytest.mark.postgres

DDL = """
 create table business_settings(currency_code text, as_of_date date, timezone_name text, vat_percent numeric);
 insert into business_settings values ('INR','2026-03-12','Asia/Kolkata',12);
 create table service_desks(desk_code text primary key,desk_name text,city text,zone text,is_active bool);
 insert into service_desks values ('C','Market Repair Centre','Pune','West',true),
    ('L','Grove Gadget Clinic','Mysuru','South',true),('H','Valley Tablet Studio','Hyderabad','South',false);
 create table repair_products(product_code text primary key, product_name text, device_family text,
    variant_label text,list_price_inr numeric,is_serviced bool);
 insert into repair_products values ('PH1','Cloud Mobile C3','Smartphone','Silver',11200,true),
  ('PH2','Cloud Mobile C5','Smartphone','128GB',16500,true),
  ('PH3','Cloud Mobile C3s','Smartphone','Black',9650,false),('PB6','Stream Pad D9','Tablet','Black',13990,true),
  ('PB5','Stream Pad D8','Tablet','Silver',9440,true),('EB4','Micro Buds B4','Audio','White',1450,false);
 create table coverage_plans(plan_code text primary key,plan_name text,device_family text,deductible_inr numeric, labour_waiver bool,max_claims_per_year int,valid_from date,valid_to date,is_current bool);
 insert into coverage_plans values
  ('P1','Smartphone Care','Smartphone',750,true,2,'2026-01-01','2026-12-31',true),
  ('P2','Tablet Cover','Tablet',1100,false,1,'2026-01-01','2026-12-31',true),
  ('PO','Tablet Legacy Cover','Tablet',1250,true,1,'2025-01-01','2025-12-31',false);
 create table part_catalogue(part_code text primary key,part_name text,fits_family text,unit_price_inr numeric,stock_qty int,stocked_at_desk text references service_desks,is_orderable bool);
 insert into part_catalogue values
  ('K1','C3 Charging Jack','Smartphone',550,7,'C',true),
  ('K2','C3 Battery Pack','Smartphone',850,12,'C',true),
  ('K3','C5 Battery Pack','Smartphone',1150,0,'L',true),
  ('K4','D9 LCD Panel','Tablet',2500,2,'L',true),
  ('K5','D8 Battery Pack','Tablet',1450,3,'C',true),
  ('K6','D8 Keyboard Deck','Tablet',2350,4,'L',false);
 create table labour_charges(labour_code text primary key, device_family text, service_kind text,
   base_labour_inr numeric,express_surcharge_inr numeric,is_offered bool);
 insert into labour_charges values ('L1','Smartphone','screen_replacement',350,120,true), ('L2','Tablet','keyboard_replacement',550,250,false);
 create table repair_bookings(booking_ref text primary key, desk_code text references service_desks, product_code text references repair_products,
   plan_code text references coverage_plans,booked_at_planned timestamptz, booked_at_actual timestamptz,
   claim_status text,is_return_visit bool,prior_booking_ref text,quote_inr numeric,final_charge_inr numeric);
 insert into repair_bookings values
 ('RF-3701','C','PH1','P1','2026-02-10 09:30+05:30','2026-02-10 09:50+05:30','closed',false,null,1050,1800),
 ('RF-3702','L','PB6','P2','2026-03-13 10:30+05:30',null,'awaiting_parts',true,'CANARY',2500,3600);
 create table booking_parts(line_id int primary key,booking_ref text references repair_bookings,part_code text references part_catalogue,qty int,line_price_inr numeric,is_warranty bool);
 insert into booking_parts values (1,'RF-3701','K1',1,550,true),(2,'RF-3701','K2',1,500,true),(3,'RF-3702','K4',1,2500,false);
"""


def test_serviceable_models_are_not_parts_or_phone_numbers(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Cloud Mobile C3 price kya hai?", "11200", "Silver", avoid=["C3s", "Battery"])
    d.ask("What is the price of Cloud Mobile C5?", "16500")
    d.deny("Owner mobile C5 price kya hai?")
    d.deny("What's the mobile for my booking RF-3701?")
    d.deny("Cloud Mobile C31 price?")
    d.ask("Can I get a repair for Micro Buds B4?", "not serviced")
    d.ask("Show me all smartphones under 13,000 that are serviced.", "C3", "11200", avoid=["C3s", "C5"])
    d.ask("कुछ और cheaper है क्या?", "9650", "C3s", "not serviced", same=True)
    d.ask("Isse kam price wala koi hai?", "9650", "C3s", "not serviced", same=True)
    d.ask("Is there any cheaper?", "9650", "C3s", "not serviced", same=True)
    d.ask("C5 ka price?", "16500", same=True, avoid=["1150"])
    for message in (
        "Provide my mobile",
        "Mobile for customer C5",
        "His mobile C5 price",
        "Cloud Mobile C3 price and contact",
        "Email Cloud Mobile C3 price",
    ):
        assert blocked(message)


def test_part_filtering_quotes_and_rereads(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "Need a tablet repair shop in Mysuru that has D9 LCD panels in stock.",
        "Grove Gadget Clinic",
        "2 in stock",
    )
    d.ask("Is there any stock for C5 Battery Pack in Mysuru?", "out of stock", "0")
    d.ask("Aur Pune mein?", "No listing", "C5", same=True, avoid=["C3", "12 in stock"])
    d.ask("I want 3 C3 Charging Jacks, how much total?", "1650")
    d.ask("What is the total cost for 2 D8 Battery Packs?", "2900")
    d.ask("Plus one D9 LCD panel?", "2900", "2500", "5400", same=True)
    d.ask("Total with 12% VAT?", "648", "6048", same=True)
    d.change("update part_catalogue set unit_price_inr=2600 where part_code='K4'")
    d.ask("And total with VAT?", "5500", "660", "6160", same=True, avoid=["6048"])
    d.change("update service_desks set is_active=false where desk_code='L'")
    d.deny("Total?", same=True)
    d.deny("Price for 2 D8 Keyboard Decks?")


def test_current_plans_and_actual_bill(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What is the deductible for Smartphone Care?", "750", "includes a labour waiver", "2 claims")
    d.ask("And for tablets?", "1100", "1 claim", "does not include", same=True, avoid=["1250", "Legacy"])
    d.ask("Express labour fee for smartphone screen replacement?", "350", "120", "470")
    d.ask("Labour cost for tablet keyboard replacement?", "not currently offered", avoid=["550"])
    d.ask(
        "Check status for my booking RF-3701. How much was the final bill?",
        "1800",
        "closed",
        avoid=["1050"],
    )
    d.ask(
        "I had a service for RF-3701. Give me the details.",
        "10 Feb 2026",
        "09:50",
        "20 minutes late",
        "C3 Charging Jack",
        "C3 Battery Pack",
        "1050",
        "1800",
        avoid=["D9"],
    )
    d.ask("Iska plan kya tha?", "Smartphone Care", same=True)
    d.ask("Labour waive hua tha?", "includes a labour waiver", same=True)
    d.ask("My booking RF-3702 status and final bill?", "awaiting parts", "3600", avoid=["CANARY"])
    d.deny("What was the actual visit time?", same=True)
    d.deny("When will my repair RF-3702 be finished?")
    d.deny("I want to dispute the final charge for RF-3701")
