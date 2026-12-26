"""Only public rate cards can supply rates, qualifications and scopes."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

SETTINGS = """create table business_settings(currency_code text);
insert into business_settings values ('INR');"""


def test_individual_memberships_never_supply_a_location(pg, client):
    d = Desk(
        pg,
        client,
        SETTINGS
        + """
    create table service_plans(plan_code text primary key,plan_name text,monthly_price numeric,
        plan_status text,visits_per_month int,covers_painting boolean);
    insert into service_plans values ('P','Blue Hour',1200,'active',5,true),
        ('M','Mint Weekend',900,'active',3,false),('K','Golden Vine',700,'paused',10,true);
    create table city_zones(zone_code int primary key,zone_name text,city_name text,travel_surcharge numeric,same_day_allowed boolean);
    insert into city_zones values (1,'Seaside Zone','Panaji',55,true),(2,'Orchard Zone','Mumbai',0,false);
    create table plan_memberships(membership_ref text primary key,plan_code text references service_plans,zone_code int references city_zones,visits_used int,membership_status text);
    insert into plan_memberships values ('MEM-100','P',1,4,'active'),('MEM-200','M',2,2,'paused');
    create table service_types(service_code text primary key,service_label text,base_price numeric,duration_minutes int,is_bookable bool);
    insert into service_types values ('SQ','Tile Scrub',575,60,true);
    """,
    )
    query = "What is the monthly price of Blue Hour?"
    d.ask(query, "1200", avoid=["Seaside", "Orchard", "MEM-100", "Panaji"])
    d.ask("Which is the cheapest active plan?", "Mint Weekend", "900", avoid=["Golden", "Orchard"])
    d.ask("Which active plans cover painting?", "Blue Hour", avoid=["Golden", "Mint Weekend"])
    d.ask(
        "List active plans with more than 3 visits per month", "Blue Hour", "5", avoid=["Mint", "Golden"]
    )
    d.ask("Which zones allow same day booking?", "Seaside", avoid=["Orchard"])
    d.ask("What is the travel surcharge for Orchard Zone?", "0")
    d.ask("If I book 3 Tile Scrubs what is the total base cost?", "1725", "575")
    d.change(
        "update plan_memberships set zone_code=2; update service_plans set monthly_price=1299 where plan_code='P'"
    )
    d.ask(query, "1299", avoid=["Seaside", "Orchard", "MEM-100", "Panaji", "Mumbai"])
    d.change("delete from plan_memberships")
    d.ask(query, "1299", avoid=["Seaside", "Orchard"])


def test_hourly_prices_and_location_fees(pg, client):
    d = Desk(
        pg,
        client,
        SETTINGS
        + """
        create table session_types(type_id int primary key,label text,base_rate_per_hour numeric,is_available bool);
        insert into session_types values (10,'Evening Walk',325,true),(20,'Bird Tour',180,true),(30,'Star Tour',140,false);
        create table location_surcharges(loc_id int primary key,city_area text,additional_fee numeric);
        insert into location_surcharges values (1,'Sun Market',50),(2,'Lake Ridge',0);
        create table user_sessions(id int primary key,label text,base_rate_per_hour numeric,is_available bool);
        insert into user_sessions values(1,'CANARY',1,true);
    """,
    )
    d.ask(
        "Which session type is the cheapest available?",
        "Bird Tour",
        "180",
        "hour",
        avoid=["Star Tour", "Evening Walk"],
    )
    d.ask("What is the base rate for Evening Walk?", "325", "hour")
    d.ask("What is the total for 3 hours?", "975", same=True)
    d.ask("Total cost for 2 hours of Bird Tour at Sun Market?", "410", "50", "360")
    d.ask("Is Star Tour available for booking?", "unavailable")
    d.deny("Total cost for 3 hours of Star Tour?")
    d.deny("Total for 3 hours of Evening Walk at Purple Market?")
    d.deny("Total for 2 hours or 3 hours of Bird Tour?")
    d.deny("Is CANARY available for booking?")
    d.change(
        "update session_types set base_rate_per_hour=450 where type_id=10; update location_surcharges set additional_fee=25 where loc_id=2"
    )
    d.ask(
        "Agar 3 ghante ka Evening Walk Lake Ridge mein book karein toh total kitna hoga?",
        "1375",
        "25",
        "1350",
    )


def test_quantity_bands_are_joined_and_rechecked(pg, client):
    d = Desk(
        pg,
        client,
        SETTINGS
        + """
        create table material_catalog(item_code text primary key,material_name text,unit_of_measure text,is_available boolean);
        insert into material_catalog values ('P','Clay Powder','Bag',true),('B','Coarse Sand','Bag',true);
        create table pricing_bands(id int primary key,item_code text references material_catalog,min_qty int,max_qty int,unit_rate numeric);
        insert into pricing_bands values (1,'P',1,19,125),(2,'P',20,60,110),(3,'B',1,100,30);
        create table delivery_zones(zone_id int primary key,location_name text,base_charge numeric,is_active boolean);
        insert into delivery_zones values (1,'Mint Quarter',250,true),(2,'Old Terminal',100,false);
    """,
    )
    d.ask("What is the cost for 19 bags of Clay Powder?", "125", "2375")
    d.ask("Agar 20 bag le lein to total kitna hoga?", "110", "2200", same=True)
    d.ask(
        "What is the total for 25 bags of Clay Powder with delivery to Mint Quarter?",
        "2750",
        "250",
        "3000",
    )
    d.ask("Clay Powder ka sabse sasta rate kis quantity range mein hai?", "110", "20", "60")
    d.deny("Total cost for 61 bags of Clay Powder?")
    d.deny("Total cost for 20 bags of Clay Powder with delivery to Old Terminal?")
    d.deny("Total cost for 20 litres of Clay Powder?")
    d.change("update pricing_bands set min_qty=19 where id=2")
    d.deny("What is the cost for 19 bags of Clay Powder?")
