"""Price a selection from independent catalog sections and bound its claims."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def store(pg, client):
    return Desk(
        pg,
        client,
        """
        create table global_settings(currency_code text);
        insert into global_settings values ('INR');
        create table service_catalog(package_id text primary key,package_name text,base_price numeric,duration_mins int,is_premium bool);
        insert into service_catalog values ('R02','Forest Clean',1200,50,false),('R11','Reed Scrub',2100,85,false),
            ('A53','Pearl Wave',2300,95,true),('D24','Dune Spray',3800,55,true);
        create table addon_options(extra_id text primary key,feature_name text,add_cost numeric,requires_premium bool);
        insert into addon_options values ('MD-02','Corner Scrub',125,false),('MD-06','Cotton Filter',100,false),
            ('MD-11','Dry Clean',425,true),('MD-13','Sea Polish',1499,true);
        create table service_bookings(booking_ref text primary key,package_id text references service_catalog,total_billed numeric,status_code text);
        insert into service_bookings values ('CV-512','R11',2325,'COMPLETED'),('CV-715','A53',2350,'COMPLETED');
        create table booking_extras(entry_id int primary key,booking_ref text references service_bookings,extra_id text references addon_options,applied_discount numeric);
        insert into booking_extras values(1,'CV-512','MD-06',0),(2,'CV-512','MD-02',0),(3,'CV-715','MD-06',50);
        create table company_policies(rule_text text,exception_clause text);
        insert into company_policies values ('Add-ons cannot be added after confirmation.', 'Manager approval is required for priority orders.');
    """,
    )


def test_compatible_quote_and_separate_billed_price(pg, client):
    d = store(pg, client)
    d.ask("Reed Scrub plus Corner Scrub, total kitna?", "2100", "125", "2225", avoid=["2325"])
    d.ask("Aur agar Cotton Filter bhi add karein?", "2325", "100", "125", same=True)
    d.ask("Booking CV-512 ka total isi se match karta hai?", "yes", "2325", same=True)
    d.ask("If I take Pearl Wave with Cotton Filter, what's the total?", "2300", "100", "2400")
    d.ask("Does that match booking CV-715?", "no", "2350", "2400", "50", same=True)
    d.ask("Price of R02 plus MD-06?", "Forest", "Cotton", "1300")
    d.ask("Is Dry Clean available with Forest Clean?", "no", "requires", "premium")
    d.ask("Dune Spray plus Dry Clean total?", "3800", "425", "4225")
    d.deny("Please add Cotton Filter to the booking CV-512")
    d.deny("If I take Dune Spray with Cotton Filter and wall paint, what is the price?")
    d.deny("Two Cotton Filter plus one Forest Clean total?")
    d.deny("Reed Scrub plus Corner Scrub including GST and discount?")
    d.deny("Both extras plus Pearl Wave?")


def test_prerequisites_apply_after_price_ordering(pg, client):
    d = store(pg, client)
    d.ask(
        "Which add-ons cost under 500 rupees and don't need a premium package?",
        "Cotton",
        "Corner",
        "125",
        "100",
        avoid=["Dry", "Polish"],
    )
    d.ask("Any add-ons that cost nothing?", "no", "100", avoid=["125"])
    d.ask("Show premium packages below 2400", "Pearl", "2300", avoid=["Dune", "Reed"])
    d.ask(
        "Which packages are non-premium and cost 2500 or less?",
        "Forest",
        "Reed",
        avoid=["Pearl", "Dune"],
    )
    d.ask("How long is the costlier one?", "Reed", "85 minutes", same=True)
    d.ask("Can I add Dry Clean to it?", "no", "requires", "premium", "Reed", same=True)
    d.ask("Does Corner Scrub require a premium plan?", "no")
    d.ask("Can add-ons be added after confirmation?", "cannot", "approval")
    d.deny("Which optional extras require a lifetime membership?")
    d.change("update addon_options set requires_premium=null where extra_id='MD-06'")
    d.deny("Can I add Cotton Filter to Reed Scrub?")
    d.deny("Which add-ons under 500 do not require premium?")


def test_recalculate_without_storing_a_database_price_or_identity(pg, client):
    d = store(pg, client)
    d.ask("How much for Reed Scrub with Cotton Filter?", "2200")
    d.change("update addon_options set add_cost=175 where extra_id='MD-06'")
    d.ask("Also add Corner Scrub, how much now?", "2400", "175", "125", avoid=["2325"], same=True)
    d.ask("And booking CV-512, does the total match?", "no", "2325", "2400", same=True)
    d.ask("Which is the cheapest non premium package?", "Forest", "1200")
    d.change("update service_catalog set base_price=1100 where package_id='R11'")
    d.ask("With Cotton Filter, what's the total?", "Reed", "1275", avoid=["Forest"], same=True)
    d.deny("Plus two more of those?", same=True)


def test_ambiguity_and_nullable_price(pg, client):
    d = store(pg, client)
    d.change("insert into addon_options values('MD-09','Cotton Filter',500,false)")
    d.deny("Reed Scrub plus Cotton Filter price?")
    d.ask("Reed Scrub plus MD-09 price?", "2600")
    d.deny("Dune Spray plus Corner Scrub or Dry Clean?")
    d.change("update addon_options set add_cost=0 where extra_id='MD-02'")
    d.ask("Any free add-ons?", "Corner", "0")
    d.change("update addon_options set add_cost=null where extra_id='MD-02'")
    d.deny("Any free add-ons?")
    d.deny("Reed Scrub plus Corner Scrub price?")
