"""Public product properties and stock totals at incompatible levels of detail."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_STORES = """
 create table store_locations(store_id text primary key,store_name text,city text,state text,is_flagship bool,total_staff int,manager_name text);
 insert into store_locations values
 ('L','Wild Fig','Surat','Gujarat',true,20,'CANARY'),('M','Mask & Tassel','Vapi','Gujarat',false,14,'CANARY'),
 ('D','Tea Garden','Kochi','Kerala',false,7,'CANARY'),('K','Sunny','Pune','Maharashtra',false,6,'CANARY');
 create table product_catalog(sku_code text primary key,product_name text,category text,fabric_type text,base_price_inr numeric,season_tag text,colour_primary text,colour_secondary text,is_limited_edition bool,care_washing text,stock_qty_all_stores int);
 insert into product_catalog values
 ('SKU-MR-22','Mint Ribbon Top','Top','Fine Cotton',1200,'Summer','Deep Green','White',false,'Cold wash only',31),
 ('SKU-MR-84','Tassel Silk Top','Top','Bengal Silk',2200,'Festive','Yellow','Slate',true,'Dry clean only',4),
 ('SKU-GB-98','Amber Bootcut','Trousers','Cotton Linen',1800,'Summer','Navy Blue','Grey',false,'Gentle hand wash',19),
 ('SKU-HF-59','Jute Vest','Vest','Raw Jute',1100,'Festive','Light Brown',null,true,null,0);
 create table store_inventory(inventory_id int primary key,store_id text references store_locations,sku_code text references product_catalog,stock_on_hand int,reorder_level int,shelf_location text);
 insert into store_inventory values
 (1,'L','SKU-MR-22',7,3,'CANARY'),(2,'M','SKU-MR-22',6,2,'CANARY'),
 (3,'D','SKU-MR-84',3,2,'CANARY'),(4,'K','SKU-MR-84',1,2,'CANARY'),
 (5,'D','SKU-GB-98',19,6,'CANARY'),(6,'K','SKU-HF-59',0,3,'CANARY');
"""


def test_mixed_levels(pg, client):
    d = Desk(pg, client, _STORES)
    d.ask("What is the care instruction for the Tassel Silk Top?", "dry clean only")
    d.ask("Need something in Fine Cotton under 1400 INR.", "Mint Ribbon", "1200")
    d.ask("What is the price of Amber Bootcut?", "1800")
    d.ask("And the colour?", "Navy Blue", "Grey", same=True)
    d.ask("What is the cheapest Top available?", "Mint Ribbon", "1200", avoid=["2200"])
    d.ask("Which fabric is that?", "Fine Cotton", same=True)
    d.ask("Stock kahan hai?", "Wild Fig", "Surat", "7", "Vapi", "6", "13", "31", same=True)
    d.ask(
        "Total stock for SKU-MR-22 across all stores?",
        "13",
        "31",
        "7",
        "6",
        "catalog",
        avoid=["zero", "0 units"],
    )
    d.ask("Which stores stock the limited edition Tassel Silk Top?", "Kochi", "Pune", "3", "1")
    d.ask("Is the Jute Vest available at Sunny?", "0", "out of stock")
    d.ask("Any limited edition items in the Kochi store?", "Tassel", "3", avoid=["Amber"])
    d.ask(
        "Any limited edition items in the Vapi store?",
        "no",
        "listed",
        avoid=["out of stock", "0 units", "none available"],
    )
    d.ask("Is the Tassel Silk Top limited edition?", "yes", "limited")
    d.ask("Mint Ribbon Top limited edition hai?", "no", "Mint Ribbon")
    d.deny("Is the Jute Vest available at Wild Fig?")
    d.deny("Is this in stock?")
    d.deny("What are the care instructions for the Jute Vest?")
    d.deny("Where on the shelf is Tassel Silk Top?")
    d.change("update store_inventory set stock_on_hand=8 where inventory_id=1")
    d.ask("Total stock for Mint Ribbon Top?", "14", "31", "8")
    d.change("insert into store_inventory values(7,'M','SKU-MR-22',1,1,'CANARY')")
    d.deny("Total stock for Mint Ribbon Top?")


def test_aggregate_only_staff_and_followup_filters(pg, client):
    d = Desk(pg, client, _STORES)
    d.ask("Total staff in Surat and Vapi stores combined?", "34", "20", "14")
    d.ask("And in Kochi?", "7", "Kochi", same=True)
    d.ask("Sum of all three?", "41", "Surat", "Vapi", "Kochi", same=True, avoid=["Sunny", "47"])
    d.ask("Which branch has the most staff?", "Wild Fig", "20", avoid=["Sunny"])
    d.ask("How many staff work across all stores?", "47")
    d.ask("Wild Fig store kahan hai?", "Surat", "Gujarat")
    d.ask("Which store is the flagship?", "Wild Fig")
    d.ask("Is it in Pune?", "No", "flagship", same=True)
    d.ask("And in Surat?", "Yes", "Wild Fig", same=True)
    d.ask("And in Vapi?", "no", "flagship", same=True)
    d.deny("What is the store staff phone number in Kochi?")
    d.deny("Which staff are available in Surat?")
    d.deny("List all store staff in Vapi")
    d.deny("Name the manager of the Surat store")
    d.change("update store_locations set total_staff=15 where store_id='M'")
    d.ask("Total number of staff at Vapi and Kochi?", "22", "7", "15")
