"""Model codes, capacities, label punctuation and linked stock cells."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_SHOWROOM = """
 create table global_configs(config_id text primary key,currency text,tax_rate numeric,timezone text);
 insert into global_configs values ('main','INR',0.12,'Asia/Kolkata');
 create table showrooms(branch_code text primary key,branch_name text,city text,has_warehouse bool);
 insert into showrooms values ('LL','Lotus Lane','Ludhiana',false),('RA','River Arcade','Raipur',true);
 create table inventory_items(sku text primary key,product_type text,capacity text,energy_rating text,unit_price numeric);
 insert into inventory_items values
  ('FR-A-280','Refrigerator','280 Litres','A+++',18500),('FR-B-450','Refrigerator','450 L','A++',24500),
  ('SW-TOP-10','Washer','10 kg','C',9700),('SW-FRONT-7','Washer','7 kg','A',26200),
  ('TV-UHD-58','Television','58 inch','A++',34500),('TV-HD-28','Television','28 inch','A',9600),
  ('TV-HD-30','Television','30 inch','A+++',18500);
 create table stock_levels(stock_id int primary key,sku text references inventory_items,branch_code text references showrooms,qty_on_hand int);
 insert into stock_levels values
 (1,'FR-A-280','LL',2),(2,'FR-A-280','RA',7),(3,'TV-HD-28','LL',0),(4,'SW-FRONT-7','LL',3),
 (5,'TV-UHD-58','RA',9),(6,'TV-HD-30','RA',0);
 create table warranty_policies(policy_id int primary key,product_type text,standard_months int,extended_eligible bool,rule_text text,is_current bool);
 insert into warranty_policies values
 (1,'Refrigerator',36,true,'Compressor coverage is 6 years. Excludes physical damage.',true),
 (2,'Washer',9,false,'There is no extension for top-load or front-load models.',true),
 (3,'Television',12,true,'Screen breakage is excluded.',true),
 (4,'Washer',4,true,'CANARY',false);
"""


def test_sku_dimensions_and_material_scope(pg, client):
    d = Desk(pg, client, _SHOWROOM)
    d.ask(
        "List TVs below INR 40,000 with A++ energy rating.",
        "TV-UHD-58",
        "34500",
        "A++",
        avoid=["A+++", "TV-HD"],
    )
    d.ask(
        "₹50,000 के नीचे वाले सारे televisions बताओ जिनकी energy rating A++ हो।",
        "TV-UHD-58",
        "34500",
        avoid=["each", "50000", "TV-HD"],
    )
    d.ask("34,500 se kam ki TVs dikhao", "TV-HD-30", "TV-HD-28", avoid=["each", "TV-UHD"])
    d.deny("A++ televisions price ₹47000?")
    d.ask("Show all A+++ televisions.", "TV-HD-30", "18500", avoid=["TV-UHD", "TV-HD-28"])
    d.ask("Any TVs with energy rating A?", "TV-HD-28", "9600", avoid=["TV-UHD", "A++"])
    d.ask("Price of the 280 litre fridge?", "FR-A-280", "18500", avoid=["24500"])
    d.ask("Is it available at River Arcade?", "7", "Raipur", same=True)
    d.ask("What about in Ludhiana?", "2", "Lotus Lane", same=True)
    d.ask("Do you have a 28 inch Television in stock in Ludhiana?", "0", "out of stock")
    d.deny("Is a 28-inch television available at River Arcade?")
    d.ask("What is the cheapest front load washing machine?", "SW-FRONT-7", "26200", avoid=["9700"])
    d.ask("What is the warranty on refrigerators?", "36 months", "6 years", "physical damage")
    d.ask("Can I get an extended warranty on the top-load washer?", "no", "9 months")
    d.ask("Show me all washers under ₹12,000.", "SW-TOP-10", "9700", avoid=["26200"])
    d.ask("Does it have extended warranty?", "no", "9 months", same=True)
    d.ask(
        "And what about the 7 kg front load?",
        "SW-FRONT-7",
        "9 months",
        "26200",
        same=True,
        avoid=["9700"],
    )
    d.deny("How about a 58cm TV?")
    d.deny("Show me 1000 watts refrigerators")
    d.deny("List A++++ TVs")
    d.deny("Show me all tubs under 70000 INR")
    d.deny("Any TVs under USD 20000?")
    d.change("update inventory_items set energy_rating='A+' where sku='TV-UHD-58'")
    d.ask("Any A+ TVs under Rs. 50,000?", "TV-UHD-58", "34500", avoid=["A++", "TV-HD"])
    d.change("insert into warranty_policies values (5,'Washer',8,false,'Other coverage.',true)")
    d.deny("Washer warranty?")


def test_quantity_vs_capacity_and_percent(pg, client):
    d = Desk(pg, client, _SHOWROOM)
    d.ask(
        "If I buy one 58 inch TV and one 280 litre fridge, what is the total before tax?",
        "34500",
        "18500",
        "53000",
        avoid=["59360"],
    )
    d.ask("What is the tax at 12%?", "6360", "12%", same=True)
    d.ask("And the final amount?", "59360", same=True)
    d.ask("Total for 2 7kg washers and a 450L refrigerator?", "52400", "24500", "76900")
    d.ask("Price for two 280 L fridges with tax?", "37000", "4440", "41440", avoid=["24500"])
    d.change("update inventory_items set unit_price=18900 where sku='FR-A-280'")
    d.ask("And the total before tax?", "37800", same=True, avoid=["37000", "4440"])
    d.deny("How much will a 250 litre fridge cost at Lotus Lane?")
    d.deny("Total for two washers and a 58 inch TV?")
    d.deny("Total for a washer and a television under 20000?")
