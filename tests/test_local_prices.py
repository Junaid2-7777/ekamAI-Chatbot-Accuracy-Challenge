"""The local rate can override the catalog price and duration independently."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_SERVICES = """
 create table studio_outlets(outlet_id text primary key,outlet_name text,city text,state text,
    opening_time time,closing_time time,weekly_off_day text,total_chair_count int,is_active bool);
 insert into studio_outlets values
   ('OK','Cobalt Art Studio', 'Kolkata','West Bengal','10:15','20:30','Wednesday',9,true),
   ('SC','Blue Door','Kolkata','West Bengal','11:15','19:30','Thursday',6,true),
   ('ER','East Arcade','Ranchi','Jharkhand','11:00','20:00','Friday',8,true),
   ('AX','West Arcade','Asansol','West Bengal','11:00','20:00','Friday',5,false);
 create table service_catalog(service_code text primary key,service_name text,category text,
    standard_duration_min int,base_price_inr int,is_active bool);
 insert into service_catalog values
    ('F1','Fantasy Facepaint','Painting',30,740,true),('F2','Metallic Facepaint','Painting',50,1250,true),
    ('H1','Headshot Session','Photography',25,550,true),('H2','Portrait Session','Photography',35,650,true),
    ('CL','Clay Sculpting','Craft',75,1750,false);
 create table outlet_service_pricing(pricing_id text primary key,outlet_id text references studio_outlets,
    service_code text references service_catalog,outlet_price_inr int,outlet_duration_min int,available_days text,
    max_slots_per_day int);
 insert into outlet_service_pricing values
 ('L0','OK','F1',690,25,'Thu–Tue',10),
 ('L1','SC','F1',840,35,'Fri–Wed',8),
 ('L2','ER','F1',600,20,'Sat–Thu',12),
 ('L3','SC','F2',1390,55,'Fri–Wed',6),
 ('L4','OK','H1',615,30,'Thu–Tue',8),
 ('L5','ER','H2',580,40,'Sat–Thu',6),
 ('L6','AX','F1',500,25,'Sat–Thu',6);
 create table prepaid_bundles(bundle_code text primary key,bundle_name text,outlet_id text references studio_outlets,
    included_service_codes text,total_sessions int,bundle_price_inr int,validity_days int,is_active bool);
 insert into prepaid_bundles values
   ('P1','Art of Life','OK','F1;H1',6,3250,65,true),
   ('P2','Light Play','ER','F1;H2',4,1950,30,true),
   ('P3','Family Deal','SC','F2',2,1200,15,false),
   ('P4','Weekend Fun','OK','F1',3,1500,15,true);
"""


def test_outlet_card(pg, client):
    d = Desk(pg, client, _SERVICES)
    d.ask(
        "Total cost of one Headshot Session and one Portrait Session at base prices?",
        "550",
        "650",
        "1200",
        avoid=["615", "580", "Cobalt", "Ranchi"],
    )
    d.ask(
        "Which Facepaint options do you have in Kolkata under INR 800?",
        "Cobalt",
        "690",
        avoid=["Arcade", "Blue Door", "740"],
    )
    d.ask("What's the duration of that one?", "25 min", avoid=["30 min", "35 min"], same=True)
    d.ask(
        "I need a face paint in Kolkata under 800 INR, any options?",
        "Fantasy",
        "Cobalt",
        "690",
        avoid=["Blue Door", "600"],
    )
    d.ask("Price of Fantasy Facepaint at Blue Door?", "840", avoid=["740", "690"])
    d.ask("What about Metallic Facepaint?", "1390", "Blue Door", same=True, avoid=["1250"])
    d.ask("And how many slots per day?", "6", same=True)
    d.ask("How much for two Headshot Sessions at Cobalt Art Studio?", "615", "1230", avoid=["550"])
    d.ask("Which outlet has the cheapest Fantasy Facepaint?", "East Arcade", "600", avoid=["500", "690"])
    d.ask("What is the base price of Fantasy Facepaint?", "740", avoid=["690", "840"])
    d.ask("Is Clay Sculpting active?", "inactive")
    d.ask("What about Fantasy Facepaint?", "active", same=True, avoid=["Arcade", "Blue Door"])
    d.ask("Cobalt Art Studio ka weekly off day kya hai?", "Wednesday")
    d.ask("And total chairs wahan kitne hain?", "9", same=True)
    d.deny("Which days are free for Headshot Session at Blue Door?")
    d.deny("How much is Fantasy Facepaint at Green Door?")
    d.deny("Can I book Fantasy Facepaint at Blue Door for Friday at 10am?")
    d.deny("What is the price of Headshot Session and Portrait Session at Cobalt Art Studio together?")
    d.change("update outlet_service_pricing set outlet_price_inr=815 where pricing_id='L0'")
    d.ask("Price of Fantasy Facepaint at Cobalt Art Studio?", "815", avoid=["740", "690"])
    d.change("update outlet_service_pricing set outlet_price_inr=null where pricing_id='L0'")
    d.deny("Price of Fantasy Facepaint at Cobalt Art Studio?")


def test_outlet_package_scope(pg, client):
    d = Desk(pg, client, _SERVICES)
    d.ask(
        "Any active bundle under 2000 INR that includes a portrait?",
        "Light Play",
        "1950",
        avoid=["Family", "Weekend"],
    )
    d.ask("How many sessions in that?", "4 sessions", "Light Play", same=True)
    d.ask("Validity kitna din hai?", "30 days", same=True, avoid=["65", "15 days"])
    d.ask(
        "Is there any active bundle for the Blue Door outlet?",
        "no active",
        avoid=["Light Play", "Family Deal"],
    )
    d.ask(
        "Any active bundles at Cobalt Art Studio with Headshot Session?",
        "Art of Life",
        "3250",
        avoid=["Light Play", "Weekend Fun"],
    )
    d.ask("Is Family Deal still active?", "inactive")
    d.ask(
        "What services are included in Art of Life?",
        "Fantasy",
        "Headshot",
        avoid=["Metallic", "Portrait"],
    )
    d.deny("Does Indigo Rush contain a facepaint service?")
    d.change("update prepaid_bundles set included_service_codes='F1;H22' where bundle_code='P1'")
    d.deny("What services are included in Art of Life?")
