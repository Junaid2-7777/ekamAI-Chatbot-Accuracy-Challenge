"""Combined quotes must agree on a fee basis, currency and availability."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

REPAIR = """
create table business_settings(currency text);
insert into business_settings values ('INR');
create table service_centres(branch_id text primary key,centre_name text,city text,active boolean);
insert into service_centres values ('BC-10','West Road','Pune',true),('BC-11','Lake Junction','Kochi',true),
 ('BC-12','Quarry Park','Agra',false);
create table service_catalog(service_code text primary key,service_label text,is_available boolean,base_price numeric);
insert into service_catalog values ('SA-1','Lens Cleaning',true,375), ('SA-2','Frame Adjustment',true,105),
 ('SA-3','Lens Polishing',true,380), ('SA-4','Frame Repair',false,300);
create table membership_plans(plan_code text primary key,plan_name text,monthly_fee numeric,active boolean);
insert into membership_plans values ('PG-A','Basic Shield',300,true),('PG-B','Plus Shield',575,true),
 ('PG-C','Complete Shield',850,false);
create table appointments(booking_ref text primary key, service_code text references service_catalog, current_status text);
insert into appointments values ('BK-4833','SA-1','Completed');
create table customer_policies(id int primary key,policy_text text);
insert into customer_policies values (1,'Plus Shield members receive 12% off labour charges.');
"""


def test_each_quantity_is_local_to_one_line(pg, client):
    d = Desk(pg, client, REPAIR)
    d.ask(
        "Do Lens Cleaning aur ek Frame Adjustment milakar kitna total hoga?",
        "750",
        "105",
        "855",
        avoid=["480", "300"],
    )
    d.ask("What is the total now?", "750", "855", same=True)
    d.change("update service_catalog set base_price=140.50 where service_code='SA-2'")
    d.ask("And now total?", "750", "140.5", "890.5", same=True, avoid=["855"])
    d.ask("Lens Cleaning aur Frame Adjustment dono milkar kitne ka padega?", "375", "140.5", "515.5")
    d.ask("How much do Lens Cleaning and Frame Adjustment cost together?", "515.5", avoid=["890.5"])
    d.ask(
        "What's the combined cost of two Lens Cleanings and three Frame Adjustments?",
        "750",
        "421.5",
        "1171.5",
    )
    d.ask(
        "Total for two Lens Cleanings and one Frame Adjustment and one Lens Polishing?",
        "750",
        "140.5",
        "380",
        "1270.5",
    )
    d.deny("Cost of two Lens Cleanings and Frame Adjustments combined?")
    d.deny("How much do Frame Repair and Lens Cleaning cost together?")
    d.deny("How much do Lens Cleaning and Lens Replacement cost together?")
    d.deny("How much do lenses and Frame Adjustment cost together?")
    d.deny("How much for two Lens Cleanings and one Frame Adjustment after 12% labour discount?")
    d.deny("If I get two Lens Cleanings and negative three Frame Adjustments, total?")
    d.deny("How much for -2 Lens Cleanings and 1 Frame Adjustment?")
    d.deny("How much for two Lens Cleanings and 1 Frame Adjustment per month?")
    d.deny("Do Lens Cleaning and two Frame Adjustments include a discount?")
    d.deny("For one Lens Cleaning and one Frame Adjustment, how long in total?")
    d.deny("Is one Lens Cleaning and one Frame Adjustment available together at Lake Junction?")


def test_fee_period_and_conversation_scope(pg, client):
    d = Desk(pg, client, REPAIR)
    d.ask("What's the status of my appointment BK-4833?", "completed")
    d.ask(
        "Basic Shield aur Plus Shield dono plans ek saath ek mahine ke liye lein toh total kitna hoga?",
        "875",
        "month",
        "575",
        "300",
        same=True,
        avoid=["4833", "375"],
    )
    d.ask("What is the combined total?", "875", "month", same=True)
    d.ask("Combined monthly cost of Basic Shield and Plus Shield?", "875", "month")
    d.ask("Combined monthly cost of Plus Shield and Basic Shield?", "875", "month")
    d.deny("Is there a discount on Lens Cleaning?")
    d.ask("How much are Basic Shield and Plus Shield together for one month?", "875", "month")
    d.deny("What is the total for Basic Shield and Plus Shield together for one year?")
    d.deny("What is the total for Basic Shield and Plus Shield together for three months?")
    d.deny("What do Basic Shield and Complete Shield cost together?")
    d.deny("What is the total for one Lens Cleaning and one Basic Shield?")
    d.deny("Total for Basic Shield and Plus Shield including taxes?")
    d.deny("Can you switch me to Basic Shield and cancel Plus Shield?")
    d.ask("Total for one Lens Cleaning and one Frame Adjustment?", "480")
    d.deny("Add one Basic Shield", same=True)


def test_estimate_at_two_locations_requires_two_active_locations(pg, client):
    d = Desk(pg, client, REPAIR)
    q = "Pune aur Kochi dono centres pe ek-ek Lens Cleaning karwaye toh total kitna lagega?"
    d.ask(q, "750", "375", "West Road", "Lake Junction", "unconfirmed")
    d.ask(
        "How much for one Frame Adjustment at Pune and Kochi each?",
        "210",
        "Kochi",
        "Pune",
        "unconfirmed",
    )
    d.deny("Pune aur Agra dono centres pe ek-ek Lens Cleaning karwaye toh total kitna lagega?")
    d.deny("Pune aur Pune dono centres pe ek-ek Lens Cleaning karwaye toh total kitna lagega?")
    d.deny("Pune aur Lahore dono centres pe ek-ek Lens Cleaning karwaye toh total kitna lagega?")
    d.deny("Can I book a Lens Cleaning at Pune and Kochi each?")
    d.change("update service_centres set active=false where branch_id='BC-11'")
    d.deny(q)


def test_conflicting_rate_units_and_currencies(pg, client):
    d = Desk(
        pg,
        client,
        REPAIR
        + """
    alter table service_catalog add column currency text default 'INR';
    update service_catalog set currency='USD' where service_code='SA-1';
    """,
    )
    q = "How much for one Lens Cleaning and two Frame Adjustments?"
    d.deny(q)
    d.change("update service_catalog set currency='INR'")
    d.ask(q, "585")
    d2 = Desk(
        pg, client, REPAIR + "alter table service_catalog add column billing_unit text default 'hour';"
    )
    d2.deny(q)


def test_pair_of_stocked_goods_uses_selling_price(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table products(product_id int primary key,product_name text,unit_price numeric,currency text,is_active boolean);
    insert into products values (1,'Lake Bottle',245,'USD',true), (2,'Camp Cup',130,'USD',true),(3,'Sand Pot',120,'USD',false);
    """,
    )
    d.ask("Lake Bottle aur Camp Cup dono milkar kitne ka padega?", "245", "130", "375", "$")
    d.ask("Do Lake Bottle aur teen Camp Cup milakar total kitna hoga?", "490", "390", "880")
    d.deny("How much are Sand Pot and Camp Cup together?")
    d.deny("What is the price difference between the Lake Bottle and Camp Cup including shipping?")
