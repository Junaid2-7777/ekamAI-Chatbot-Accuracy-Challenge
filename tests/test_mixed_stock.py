"""Retail inventory and classes share shops but have independent capacities."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
create table global_config(base_currency text,as_of_date date,default_timezone text);
insert into global_config values ('INR','2026-06-04','Asia/Kolkata');
create table retail_outlets(outlet_id text primary key,store_name text,city_center text,is_active bool);
insert into retail_outlets values ('R1','Lakeview','Darjeeling',true),('R2','Palm Grove','Kochi',true);
create table product_catalog(sku_id text primary key,brand_label text,category text,is_discontinued bool);
insert into product_catalog values
('K1','Blue Farm Grain-Free','Food',false),('K2','Royal Pet Bed','Bedding',false),
('K3','Trail Hound Tug','Toys',false),('K4','Crest Woven Lead','Accessories',true);
create table item_variants(variant_id text primary key,parent_sku text references product_catalog,
    size_tag text,variant_price numeric,stock_level int);
insert into item_variants values
('P1','K1','Medium (4kg)',1300,11),('P2','K1','Large (9kg)',2400,0),
('P3','K2','Puppy',1100,9),('P4','K2','Adult',2550,7),('P5','K2','Giant',3100,0),
('P6','K3','Medium',560,8),('P7','K3','Large',870,4);
create table inventory_mapping(map_id int primary key,variant_id text references item_variants,
     outlet_id text references retail_outlets,available_qty int);
insert into inventory_mapping values
(1,'P1','R1',5),(2,'P2','R1',0),(3,'P4','R2',7),(4,'P7','R2',2);
create table service_policies(policy_id int primary key,rule_name text,rule_description text,exception_clause text);
insert into service_policies values
(1,'Free shipping','Orders above 2500 INR qualify for free delivery.','Oversized beds are excluded.');
create table art_classes(class_code text primary key,class_title text,shop_code text references retail_outlets,
  starts_at timestamptz,ends_at timestamptz,seats_total int,seats_taken int,fee_inr numeric,class_status text);
insert into art_classes values ('L1','Indigo Print Evening','R2','2026-06-05T18:00+05:30',
    '2026-06-05T20:00+05:30',10,10,475,'full');
"""


def test_multiple_grains_never_add_local_to_overall(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "Which dog beds are in stock and cost under 3,000 rupees?",
        "Puppy",
        "9 in stock",
        "Adult",
        "7 in stock",
        avoid=("3100", "Giant"),
    )
    d.ask(
        "Show me all Trail Hound Tug sizes with price and stock",
        "medium",
        "560",
        "8 in stock",
        "large",
        "870",
        "4 in stock",
        "2 at Palm Grove",
    )
    d.ask("Large wala Kochi mein hai?", "2 in stock", avoid=("4 in stock",), same=True)
    d.deny("Is Trail Hound Tug Medium in stock at Lakeview?")
    d.ask("Do you have the Blue Farm Grain-Free Large 9kg pack in stock anywhere?", "out of stock", "0")
    d.ask("Is the Crest Woven Lead still available for purchase?", "discontinued")
    d.change("update inventory_mapping set available_qty=12 where map_id=4")
    d.deny("Is Trail Hound Tug Large in stock anywhere?")


def test_size_and_charge_rebinding(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("If I take 4 Medium Blue Farm packs, what do I pay?", "4kg", "5200", avoid=("560",))
    d.ask("Free shipping milega?", "meets", "2500", "excluded", same=True)
    d.ask("Aur 2 Large packs?", "4800", "0 in stock", "unavailable", avoid=("870",), same=True)
    d.deny("If I take 4 Medium Blue Farm 6kg packs, what do I pay?")


def test_class_capacity_is_independent_of_store_merchandise(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What's the fee for the Indigo Print Evening class?", "475")
    d.ask("Any seats left for it?", "full", "10 of 10", same=True)
    d.change("update art_classes set seats_taken=7,class_status='open'")
    d.ask("Any seats left for it?", "3 seats", same=True)
    d.change("update art_classes set seats_taken=12")
    d.deny("Any seats left for it?", same=True)
