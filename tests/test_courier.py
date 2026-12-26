"""Route-specific delivery terms and private shipment tracking are different data."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
 create table business_settings(setting_key text primary key, setting_value text, description text);
 insert into business_settings values
   ('currency','INR',null),('as_of_date','2026-11-10',null),('timezone','Asia/Kolkata',null),
   ('fuel_surcharge_pct','4.5','Current fuel surcharge on base freight'),
   ('cod_handling_fee','32','Flat cash on delivery fee'),
   ('max_parcel_weight_kg','55',null),('free_replacement_attempts','2','Number of free redirection attempts per booking'),
   ('private_endpoint','CANARY',repeat('CANARY',2000));
 create table pickup_offices(office_code text primary key, office_name text,city text,is_active bool,
   daily_capacity_parcels int,specializes_in text);
 insert into pickup_offices values
   ('F1','Oak View Depot','Pune',true,1600,'General and Fragile handling'),
   ('F2','Mill Town Depot','Surat',true,800,'Express and fragile'),
   ('F3','South Road Depot','Jaipur',true,1250,'Bulk sorting'),
   ('F4','Palace Depot','Delhi',false,3400,'Temporarily closed for renovation');
 create table delivery_tiers(tier_code text primary key,tier_label text,base_rate_per_kg numeric,
    min_rate numeric,est_delivery_hours int,max_weight_kg numeric,is_available bool,requires_signature bool);
 insert into delivery_tiers values
  ('E','Swift Air',44,110,24,32,true,true),('F','Fragile Care',52,135,48,20,true,true),
  ('B','Budget Ground',15,42,144,55,true,false),('S','Special Direct',35,170,6,19,false,true);
 create table parcel_restrictions(restriction_id int primary key,category_label text,description text,
   allowed_tiers text,max_value_inr numeric,requires_declaration bool,is_prohibited bool);
 insert into parcel_restrictions values
  (1,'Batteries','Lithium-ion cells and power banks','E',0,true,true),
  (2,'Electronics','Tablets and laptops with serial numbers','E,F,S',30000,true,false);
 create table delivery_promise_windows(promise_id int primary key,tier_code text references delivery_tiers,
   origin_city text,destination_city text,promised_days_min int,promised_days_max int,is_guaranteed bool,penalty_inr numeric);
 insert into delivery_promise_windows values
   (1,'E','Pune','New Delhi',1,2,true,150),(2,'E','New Delhi','Pune',3,4,false,0),
   (3,'B','Pune','New Delhi',6,8,false,0);
"""


def test_cargo_rules_and_qualified_route_terms(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "Which active pickup offices can handle fragile items and have daily capacity of at least 1,000 parcels?",
        "Oak View",
        "1600",
        avoid=["Mill", "South Road", "Palace"],
    )
    d.ask("Is the Palace depot in Delhi open for dropping parcels?", "inactive", "renovation")
    d.ask("Can I send a power bank by Swift Air?", "No", "prohibits")
    d.ask("Can I send a laptop by Budget Ground?", "No", "not listed as permitted")
    d.ask(
        "Which tier is cheapest per kg for a heavy 50 kg consignment?",
        "Budget Ground",
        "15",
        "55",
        avoid=["Swift Air"],
    )
    d.ask("Usme signature chahiye kya?", "no signature required", same=True)
    d.ask(
        "List all delivery tiers that allow electronics and cost under ₹55 per kg.",
        "Swift Air",
        "Fragile Care",
        "declaration",
        "30000",
        avoid=["Budget", "Special"],
    )
    d.ask("Inme se konsa sabse sasta hai?", "Swift Air", "44", same=True, avoid=["Fragile", "Budget"])
    d.ask("Aur fragile wale ka min rate?", "Fragile", "135", same=True)
    d.ask(
        "Swift Air delivery from Pune to New Delhi, is it guaranteed and what is the penalty?",
        "1 to 2 days",
        "guaranteed",
        "150",
        avoid=["6 to 8"],
    )
    d.ask(
        "What is the delivery window from New Delhi to Pune by Swift Air?",
        "3 to 4 days",
        "not guaranteed",
        avoid=["150"],
    )
    d.deny("What is the delivery window from Pune to Surat by Swift Air?")
    d.deny("What will my parcel's exact delivery time be next Tuesday if I book today?")
    d.deny("Can I send a violin by Budget Ground?")
    d.ask("What happens if my parcel weighs just over 55 kg?", "55 kg", "cannot be sent as one")


def test_tariff_and_fuel_calculations_are_rebound(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What's the fuel surcharge percentage you're charging right now?", "4.5%")
    d.ask(
        "If I send 3 parcels each at the Swift Air minimum rate, what's my total before surcharge?",
        "330",
        "110",
        avoid=["4.5%"],
    )
    d.ask("Fuel surcharge bhi add karo.", "14.85", "344.85", same=True)
    d.ask("COD ho to kitna extra?", "32", "376.85", same=True)
    d.change("update delivery_tiers set min_rate=120 where tier_code='E'")
    d.ask("Fuel surcharge bhi add karo.", "360", "376.2", same=True, avoid=["344.85"])
    d.ask("What is the total cost for a 4 kg parcel by Swift Air with fuel?", "176", "7.92", "183.92")
    d.ask("How many free redirection attempts do I get per booking?", "2 free")
    d.change(
        "update business_settings set description='Number of free item replacements per booking' where setting_key='free_replacement_attempts'"
    )
    d.deny("How many free redirection attempts do I get per booking?")
    d.deny("How much for 3 parcels weighing 5 kg by Swift Air?")


def test_freight_and_redirection_use_booked_record(pg, client):
    d = Desk(
        pg,
        client,
        DDL
        + """
     create table shipments(booking_ref text primary key,origin_office text references pickup_offices, destination_city text,
       delivery_tier text references delivery_tiers, declared_weight_kg numeric, actual_weight_kg numeric,
       freight_charges numeric, fuel_surcharge numeric,total_charges numeric,is_cod bool,cod_amount numeric,
       is_insured bool,insurance_premium numeric,current_status text);
     insert into shipments values
       ('PK-3101','F1','Delhi','E',2,2.5,102,3.06,105.06,false,0,true,9,'Delivered'),
       ('PK-3102','F1','Pune','B',4,5,70,2.1,72.1,true,450,false,0,'In transit');
     create table tracking_events(event_id int primary key,booking_ref text references shipments,event_type text, planned_at timestamptz, actual_at timestamptz,event_description text);
     insert into tracking_events values
      (1,'PK-3101','PICKUP','2026-11-10 08:15+05:30','2026-11-10 08:26+05:30','CANARY'),
      (2,'PK-3101','DELIVERED','2026-11-10 16:15+05:30','2026-11-10 16:42+05:30','CANARY'),
      (3,'PK-3102','DELIVERED','2026-11-10 17:15+05:30',null,'CANARY');
     create table redirection_rules(rule_id int primary key,booking_ref text references shipments, original_city text,
       new_city text,redirection_fee numeric,is_approved bool, requested_at timestamptz);
     insert into redirection_rules values
       (1,'PK-3101','New Delhi','Noida',25,true,'2026-11-09 15:00+05:30'),
       (2,'PK-3102','Pune','Lonavala',20,false,'2026-11-09 23:00+05:30');
    """,
    )
    d.ask(
        "My booking PK-3101 — what's the status and what did I pay in total?",
        "105.06",
        "102",
        "3.06",
        "9",
        "Delivered",
        "not confirmed",
        avoid=["CANARY", "114.06"],
    )
    d.ask("Kab deliver hua tha?", "10 Nov 2026", "16:15", "16:42", "27 minutes late", same=True)
    d.ask("Koi redirection tha usme?", "New Delhi", "Noida", "approved", "25", same=True, avoid=["Pune"])
    d.ask(
        "For my booking PK-3102, what's the status and total I paid?",
        "in transit",
        "72.1",
        "COD",
        "450",
        avoid=["Noida"],
    )
    d.ask("Koi redirection tha usme?", "not approved", "Lonavala", "20", same=True, avoid=["Noida"])
    d.deny("Kab deliver hua tha?", same=True)
    d.deny("Please redirect booking PK-3102 to my home")
    d.deny("I think booking PK-3102 is lost. What compensation will I get?")
