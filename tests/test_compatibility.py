"""Exact dimensions, directed compatibility and same-invoice benefits."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
create table business_settings(currency_code text,as_of_reference timestamptz,timezone_name text,
    free_service_threshold_inr numeric,standard_service_fee_inr numeric);
insert into business_settings values ('INR','2026-05-20T14:00Z','Asia/Kolkata',2100,225);
create table outlets(outlet_code text primary key,outlet_label text,city_name text,is_service_hub bool);
insert into outlets values ('A','Blue Wheel Vadodara','Vadodara',false),('B','Valley Bikes Kochi','Kochi',true);
create table product_families(family_code text primary key,family_title text,lifecycle_state text);
insert into product_families values ('AD','Sand Dune Adult Bicycles','active'),('JR','Swift Kids Bicycles','active');
create table product_variants(sku text primary key,family_code text references product_families,variant_title text,
    gear_count int,wheel_diameter_in numeric,list_price_inr numeric,effective_price_inr numeric,is_sellable bool);
insert into product_variants values
   ('AD01','AD','Sand Dune Adult Bicycles 27.5 inch 21-gear',21,27.5,21600,19440,true),
   ('AD02','AD','Sand Dune Adult Bicycles 27.5 inch 21-gear road',21,27.5,22200,22200,true),
   ('AD03','AD','Sand Dune Adult Bicycles 29 inch 18-gear',18,29,19100,19100,true),
   ('JR01','JR','Swift Kids Bicycles 16 inch 7-gear',7,16,5500,5500,true);
create table accessories(accessory_code text primary key,accessory_title text,fits_family_code text references product_families,
     unit_charge_inr numeric,is_offered bool);
insert into accessories values
   ('Z1','Kids safety helmet','JR',650,true),('Z2','Titanium lock','AD',670,true),('Z3','Kids bell','JR',80,false);
create table service_jobs(job_code text primary key,sku text references product_variants,outlet_code text references outlets,
    job_nature text,job_state text,labour_charge_inr numeric);
insert into service_jobs values ('JOB-3104','AD02','B','gearing adjustment','completed',625);
create table public_policies(policy_code text primary key,policy_topic text,policy_text text,applies_from date,is_current bool);
insert into public_policies values
   ('W1','Service fee','A single service job is free when the order value on the same invoice is at least INR 2100.','2025-10-01',true),
   ('W2','Assembly','Assembly is included only for adult bicycles bought at a service hub outlet.','2026-01-01',true),
   ('W3','Service fee','Free service on every purchase.','2026-05-21',true);
"""


def test_dimensions_for_ranking_and_stock(pg, client):
    d = Desk(pg, client, DDL)
    s = d.ask(
        "Show all sellable adult bicycles with 21 gears",
        "19440",
        "22200",
        avoid=("19100", "5500", "18-gear"),
    )
    assert s.count("sand dune") == 2
    d.ask("Which of those is cheapest?", "19440", avoid=("19100",), same=True)
    d.ask(
        "What is the effective price of the Sand Dune Adult Bicycles 27.5 inch 21-gear?",
        "19440",
        "21600",
        "10%",
        avoid=("22200",),
    )
    d.ask("Where is the Blue Wheel Vadodara outlet located?", "in Vadodara")
    d.deny("Show me all adult bicycles with 24 gears")
    d.deny("What is the effective price of the Sand Dune Adult Bicycles 29 inch 21-gear?")
    d.change("update product_variants set gear_count=17 where sku='AD02'")
    d.ask("Which adult bicycles have 21 gears?", "19440", avoid=("22200", "19100"))


def test_compatibility_is_rechecked_on_change(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What is the price of the kids safety helmet?", "650")
    d.ask("Does it fit the Swift Kids Bicycles?", "fits Swift", same=True)
    d.change("update accessories set fits_family_code='AD' where accessory_code='Z1'")
    d.ask("Does it fit the Swift Kids Bicycles?", "not confirmed", "Sand Dune", same=True)
    d.ask("What is the price of the Kids bell?", "unavailable")
    d.deny("What is the price of the Kids safety helmet in Kochi?")
    d.deny("Can you add the Titanium lock to my order?")


def test_service_claims_need_public_terms(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "Is assembly included for adult bicycles bought at Blue Wheel Vadodara?",
        "no",
        "not a service hub",
    )
    d.ask(
        "Is assembly included for adult bicycles bought at Valley Bikes Kochi?",
        "is a service hub",
        "only for adult",
    )
    d.deny("Is assembly included for adult bicycles bought at Missing Store?")
    d.ask(
        "What is the labour charge for a gearing adjustment service job?",
        "standard",
        "225",
        avoid=("625",),
    )
    d.ask("Is it free if my invoice is over INR 2100?", "yes", "same invoice", same=True)
    d.ask("If I buy 3 Titanium locks, what is the total?", "2010")
    d.ask(
        "Will I get free service on a bike order with that?", "2010", "does not meet", "2100", same=True
    )
    d.ask("What if my order is just INR 2,100?", "meets", "same invoice", same=True)
    d.change("update business_settings set free_service_threshold_inr=1800")
    d.deny("Is a service free if my order is INR 2000?")
