"""Timed rental plans, scoped equipment and actual charges on hired units."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
 create table business_settings(currency_code text,tz_name text,as_of_date date);
 insert into business_settings values ('INR','Asia/Kolkata','2026-07-28');
 create table hubs (hub_id int primary key,hub_name text,area_label text,opens_at time,closes_at time,is_active boolean);
 insert into hubs values (1,'South Docks','Broad Street','10:00','21:00',true),(2,'Rail Crossing','Toll House','11:00','20:00',true),(3,'Blue Diamond','Market Road','09:00','18:00',false);
 create table vehicle_models(model_id int primary key,model_name text,short_name text,category text,gear_type text,is_listed boolean);
 insert into vehicle_models values (11,'Sky Runner','Sky','scooter','automatic',true),
  (12,'Solar Dust 21','Solar','scooter','automatic',true),(13,'Moon Shadow','Luna','bicycle','multi_gear',true),
  (14,'Red Shift','Shift','bicycle','non_gear',true),(15,'Highway Green','Green','scooter','automatic',false);
 create table rate_cards(rate_id int primary key,model_id int references vehicle_models,plan_label text,duration_minutes int, base_fee_inr numeric,discount_inr numeric,effective_fee_inr numeric,is_offered boolean);
 insert into rate_cards values (41,11,'First Hour',60,100,0,100,true),(42,12,'First Hour',60,130,45,85,true),
 (43,12,'Half Day',240,300,10,290,true),(44,13,'Full Day',480,400,50,350,true),(45,14,'Full Day',480,180,0,180,true),
 (46,11,'Half Day',240,200,10,190,false),(47,15,'First Hour',60,75,0,75,true);
 create table hub_fleet(fleet_tag text primary key,hub_id int references hubs,model_id int references vehicle_models,
  battery_band text,is_rentable boolean,note_text text);
 insert into hub_fleet values
 ('HF-11',1,11,'high',true,'CANARY'),('HF-11b',2,11,'low',true,null),
 ('HF-12',1,12,'high',false,null),('HF-12b',2,12,'high',true,null),
 ('HF-13',2,13,'none',true,null),('HF-14',1,14,'none',true,null),('HF-14b',2,14,'none',true,null),
 ('HF-15',1,15,'high',true,null),('HF-3',3,11,'high',true,null);
 create table service_policies(policy_code int primary key,topic text,rule_text text,applies_to text,limit_value numeric,limit_unit text,is_enforced bool);
 insert into service_policies values
 (1,'Age','Riders must be at least fifteen years old for bicycles and nineteen for scooters.','bicycles',15,'years',true),
 (2,'Helmet','A helmet add-on costs twenty rupees per helmet per ride.','scooters',20,'INR',true),
 (3,'Helmet','CANARY','scooters',100,'INR',false),
 (4,'Grace','A ten-minute grace window after the planned end time is not charged.','all_models',10,'minutes',true),
 (5,'Overdue','Rides returned after the planned end time are billed in whole eight-minute blocks at six rupees per block.','all_models',8,'minutes',true);
"""


def test_prices_for_the_eligible_units_and_hubs(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Is Highway Green available for rent?", "not listed", avoid=["75"])
    d.ask(
        "Which scooters are listed and cost less than 100 for the first hour?",
        "Solar Dust 21",
        "85",
        "130",
        avoid=["Sky", "Highway"],
    )
    d.ask("Are there any multi-gear bicycles at the South Docks hub?", "No listed", avoid=["Red Shift"])
    d.ask("Toll House branch pe kaunse bicycles hain?", "Moon Shadow", "Red Shift", avoid=["Sky"])
    d.ask("Aur unka price kya hai for full day?", "350", "180", "400", "Rail Crossing", same=True)
    d.ask("Base fee for Sky Runner first hour?", "100")
    d.ask("Half day ka kitna hoga?", "No such plan", "Sky Runner", same=True, avoid=["190", "200"])
    d.ask(
        "Show me all available scooters with high battery band.",
        "HF-11",
        "HF-12b",
        "Solar Dust 21",
        avoid=["HF-11b", "HF-15", "HF-3", "CANARY"],
    )
    d.ask(
        "Isme se cheapest kaunsa hai for 1 hour?",
        "Solar Dust 21",
        "85",
        "Rail Crossing",
        same=True,
        avoid=["Sky Runner"],
    )
    d.change("update hub_fleet set is_rentable=false where fleet_tag='HF-12b'")
    d.ask(
        "Wo kahan milega?", "Sky Runner", "South Docks", same=True, avoid=["Rail Crossing", "Solar Dust"]
    )
    d.change("update rate_cards set base_fee_inr=85 where rate_id=41")
    d.deny("Sky Runner first hour price?")
    d.deny("Can I get Sky Runner next Friday?")
    d.deny("Which motorcycles are available at Toll House?")


def test_rules_and_partial_units(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("I want to rent 4 helmets for a scooter ride, how much total?", "20", "80")
    d.deny("Cost of 4 helmets for a bicycle?")
    d.ask("How old do I need to be to rent a scooter?", "nineteen", "scooters")
    d.ask("Agar 10 minutes late ho toh kya charge hoga?", "No late fee")
    d.ask("Aur agar 11 minutes late ho toh?", "1 minute left", "6", "8-minute", "round up", same=True)
    d.ask("What if 26 min late?", "2 full blocks", "12")
    d.change("update service_policies set limit_value=10 where policy_code=2")
    d.deny("How much to rent 4 helmets for a scooter?")


def test_charges_waivers_deposit_and_elapsed_time(pg, client):
    d = Desk(
        pg,
        client,
        DDL
        + """
     create table bookings(booking_code text primary key,fleet_tag text references hub_fleet,hub_id int references hubs,
        rate_id int references rate_cards,planned_start timestamptz,planned_end timestamptz,actual_start timestamptz,actual_end timestamptz,
        booking_status text,deposit_held_inr numeric);
     insert into bookings values
      ('RNT-01','HF-11',1,41,'2026-07-20 23:00+05:30','2026-07-21 00:00+05:30','2026-07-20 23:05+05:30','2026-07-21 00:35+05:30','closed',500),
      ('RNT-02','HF-13',2,44,'2026-07-28 10:00+05:30','2026-07-28 18:00+05:30','2026-07-28 10:20+05:30',null,'active',500);
     create table charge_lines(line_ref int primary key,booking_code text references bookings,charge_kind text,quantity numeric,unit_amount_inr numeric,line_total_inr numeric,is_waived bool);
     insert into charge_lines values
      (1,'RNT-01','plan_fee',1,90,90,false),(2,'RNT-01','overdue_minutes',4,6,24,false),
      (3,'RNT-01','helmet_addon',2,15,30,false),(4,'RNT-01','late_return_grace',1,6,6,true),
      (5,'RNT-02','plan_fee',1,350,350,false);
    """,
    )
    d.ask(
        "My booking was RNT-01, tell me the status and total amount paid.",
        "closed",
        "144",
        "don’t confirm",
        avoid=["350", "500", "150"],
    )
    d.ask(
        "I had booking RNT-01. Give me the duration and total cost.",
        "23:05",
        "00:35",
        "1 hour 30 minutes",
        "144",
    )
    d.ask("Overdue charges kitne lage?", "24", same=True)
    d.ask("Grace period mila tha?", "grace", "waived", "6", same=True)
    d.ask("Deposit held?", "500", same=True, avoid=["144"])
    d.ask("How late was I?", "35 minutes late", same=True)
    d.deny("My booking RNT-02 duration and total cost?")
    d.change("update charge_lines set quantity=7 where line_ref=2")
    d.deny("What was the total cost for booking RNT-01?")
    d.deny("Send the ID proof for booking RNT-01")
