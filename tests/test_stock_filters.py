"""Separate stock comparisons from monetary filters and flag missing evidence."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

LOCAL = """
create table business_settings(currency text);
insert into business_settings values ('INR');
create table stores(store_code text primary key, store_name text, is_active boolean);
insert into stores values('I1','River Tools',true),('I2','White Square',true),('I3','Blue Crane',false);
create table products(sku text primary key, item_name text, unit_price numeric,is_discontinued boolean);
insert into products values('SH-1','Orbit Wrench',411,false),('SH-2','Loop Driver',20,false);
create table inventory_levels(entry_key int primary key,store_code text references stores,
    sku text references products, quantity_on_hand int,reserved_qty int,restock_threshold int);
insert into inventory_levels values
    (1,'I1','SH-1',14,4,5),(2,'I2','SH-1',13,1,17),(3,'I3','SH-1',1,0,6),(4,'I1','SH-2',4,0,8);
"""


def test_stock_rank_has_its_own_quantity_and_ties(pg, client):
    d = Desk(pg, client, LOCAL)
    d.ask(
        "Sabse kam quantity kahan hai Orbit Wrench ke liye, aur kitni?",
        "River Tools",
        "10",
        "reserved",
        avoid=["411", "Crane", "White Square"],
    )
    d.ask("Where is the highest stock of Orbit Wrench?", "White Square", "12", avoid=["411", "Crane"])
    d.ask(
        "Which store has the lowest stock of Loop Driver?",
        "River Tools",
        "4",
        "listed",
        avoid=["20", "Crane"],
    )
    d.deny("Is Loop Driver in stock at White Square?")
    d.change("UPDATE inventory_levels SET quantity_on_hand=11 WHERE entry_key=2")
    d.ask(
        "Which store has the most units of Orbit Wrench?",
        "River Tools",
        "White Square",
        "10",
        avoid=["Crane"],
    )
    d.change("UPDATE inventory_levels SET quantity_on_hand=1 WHERE entry_key=2")
    d.ask("Where is Orbit Wrench stock lowest?", "White Square", "0", avoid=["River Tools"])
    d.ask(
        "Which active stores have Orbit Wrench in stock? Sab batao.",
        "River Tools",
        "10",
        "White Square",
        "out of stock",
        avoid=["Crane"],
    )
    d.change("UPDATE inventory_levels SET quantity_on_hand=null WHERE entry_key=2")
    d.deny("Where is the lowest stock of Orbit Wrench?")


def test_threshold_is_a_location_specific_fact(pg, client):
    d = Desk(pg, client, LOCAL)
    d.ask(
        "River Tools mein Loop Driver ka stock threshold se kitna zyada hai?",
        "4 below",
        "threshold",
        "8",
        avoid=["4 above", "20"],
    )
    d.ask("How far above its reorder level is Loop Driver at River Tools?", "4 below", "8")
    d.ask("Kaunse stores mein Orbit Wrench stock hai?", "River Tools", "White Square", "22", same=True)
    d.deny("Is the Orbit Wrench above its restock threshold?")
    d.change("UPDATE inventory_levels SET quantity_on_hand=18 WHERE entry_key=4")
    d.ask(
        "At River Tools how much does Loop Driver exceed its restock threshold by?",
        "10 above",
        "8",
        "18",
    )
    d.change("UPDATE inventory_levels SET restock_threshold=18 WHERE entry_key=4")
    d.ask("How far from the threshold is the stock of Loop Driver at River Tools?", "at the", "18")
    d.change("UPDATE inventory_levels SET restock_threshold=null WHERE entry_key=4")
    d.deny("How far above its threshold is Loop Driver at River Tools?")
    d.deny("When will River Tools restock the Orbit Wrench?")


SINGLE = """
create table business_settings(currency text);
insert into business_settings values ('INR');
create table product_catalog(product_id int primary key,product_name text,category text,unit_of_measure text,
   unit_price_inr numeric,stock_available int,is_active boolean);
insert into product_catalog values
 (2,'Mini Eraser','Tools','box',255,10,true),
 (3,'Graphite Lead Refill','Tools','pack',17,311,true),
 (4,'Round Compass','Tools','piece',840,300,true),
 (5,'Wool Filament','Craft','spool',15,440,true),
 (6,'A2 Blue Paper','Paper','ream',375,555,false),
 (7,'Silver Pin','Tools','piece',20,0,true);
"""


def test_global_count_limits_do_not_change_a_budget(pg, client):
    d = Desk(pg, client, SINGLE)
    d.ask(
        "List all products with stock available above 300",
        "Graphite",
        "311",
        "Wool",
        "440",
        avoid=["A2", "Compass", "Eraser"],
    )
    d.ask("Which of those is the cheapest?", "Wool", "15", same=True, avoid=["Pin", "Graphite"])
    d.ask(
        "Which Tools have at least 300 units in stock?", "Graphite", "Compass", avoid=["Wool", "Eraser"]
    )
    d.ask("Which products have stock below 10?", "Silver Pin", "0", avoid=["Mini Eraser"])
    d.ask("List all products with more than 1000 units in stock", "no", avoid=["Compass", "Filament"])
    d.ask(
        "Which items in stock cost under Rs 20?", "Graphite", "Wool", avoid=["Eraser", "Pin", "Compass"]
    )
    d.ask(
        "Show me products with stock under 20 rupees.",
        "Graphite",
        "Wool",
        avoid=["Tools", "Mini", "Silver Pin"],
    )
    d.ask("What tools have more than 300 units left and cost under Rs 15?", "no", avoid=["Graphite"])
    d.ask(
        "Which products have at least 10 units available for under ₹200?",
        "Wool",
        "440",
        "Graphite",
        "311",
        avoid=["Mini", "Silver Pin", "Compass"],
    )
    d.ask(
        "What tools have more than 300 units left and cost under Rs 19?",
        "Graphite",
        "17",
        "311",
        avoid=["Compass"],
    )
    d.deny("What tools have more than 300 units left and cost under USD 19?")
    d.deny("What tools have more than 300 units left or cost under INR 19?")
    d.change("update product_catalog set stock_available=null where product_id=4")
    d.deny("List the products with stock above 300")
    d.ask("Which product has the most stock in Craft?", "Wool", "440")


def test_selling_unit_is_distinct_from_price_and_stock(pg, client):
    d = Desk(pg, client, SINGLE)
    d.ask("Graphite Lead Refill ki unit kya hai?", "pack", avoid=["17", "311"])
    d.ask("Agar main 5 packs loon toh kitna hoga?", "85", "17", same=True)
    d.ask("What is the unit of measure for Wool Filament?", "spool", avoid=["440"])
    d.ask("How much is the unit price of Mini Eraser?", "255")
    d.ask("How many total items are in the Tools category?", "4", avoid=["255", "840"])
    d.ask("How many units of Round Compass are available?", "300", avoid=["840"])
    d.deny("What is the cost of 2 kg of Graphite Lead Refill?")
    d.change("update product_catalog set unit_of_measure='tube' where product_id=3")
    d.ask("What unit is Graphite Lead Refill sold in?", "tube", avoid=["pack"])
    d.deny("Agar main 5 packs loon toh kitna hoga?", same=True)
