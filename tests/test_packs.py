"""A unit count, a labelled measurement and a packaging type have different meanings."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


_SHOP = """
 create table store_settings(currency_code text,as_of_date date,timezone_name text);
 insert into store_settings values ('INR','2025-05-02','Asia/Kolkata');
 create table stores(store_code text primary key,store_name text,city text,is_active bool,supports_pickup bool);
 insert into stores values ('S-K1','Alto Palace Road','Kochi',true,true),('S-K2','Alto Gardens','Kochi',true,false),
 ('S-G','Alto Lake View','Goa',true,true),('S-M','Alto Sunshine','Mysore',false,false);
 create table product_families(family_code int primary key,family_title text,category text,launched_on date,retired_on date);
 insert into product_families values
  (1,'Bamboo Hand Lotion','bodycare','2023-03-04',null),
  (2,'Fig Face Mask','skincare','2024-05-08',null),
  (3,'Plum Jam Face Mist','skincare','2020-01-01',null),
  (4,'Pollen Lip Balm','skincare','2023-05-08',null),
  (5,'Iris Wooden Brush','haircare','2022-06-01','2025-01-30'),
  (6,'Lilac Strength Serum','haircare','2023-11-11',null);
 create table product_variants(variant_sku text primary key,family_code int references product_families,
    variant_label text,pack_size_ml int,listed_price numeric, discount_percent numeric,effective_price numeric,is_active bool,is_returnable bool);
 insert into product_variants values
 ('B-180',1,'180 ml bottle',180,470,10,423,true,true), ('B-400',1,'400 ml refill',400,600,5,570,true,false),
 ('F-120',2,'120 g tube',120,240,10,216,true,true), ('F-240',2,'240 g jar',240,450,20,360,true,true),
 ('P-050',3,'50 ml spray',50,275,0,275,true,true), ('P-110',3,'110 ml bottle',110,450,5,427.5,true,false),
 ('L-12',4,'12 g tin',12,110,0,110,true,false),('I-1',5,'single brush',null,80,0,80,false,false),
 ('S-50',6,'50 ml bottle',50,279,10,251.1,true,true), ('S-90',6,'90 ml pump',90,495,5,470.25,true,false);
 create table store_stock(stock_ref int primary key,store_code text references stores,variant_sku text references product_variants,
    on_hand_qty int,reorder_level int, aisle_label text);
 insert into store_stock values
   (1,'S-K1','B-180',7,3,'J2'), (2,'S-K2','B-400',12,15,'D4'),(3,'S-G','B-180',3,2,'M1'),
   (4,'S-G','B-400',0,4,'M2'), (5,'S-M','B-400',25,8,'M3'),
   (6,'S-G','F-240',17,20,'G2'),(7,'S-K2','F-120',5,5,'B6'),
   (8,'S-K2','S-50',38,25,'K2'),(9,'S-K2','S-90',12,8,'F2'), (10,'S-K1','S-90',20,19,'F9'),
   (11,'S-K1','P-050',4,2,'H2'),(12,'S-G','P-110',1,3,'M3');
"""


def test_pack_and_inventory(pg, client):
    d = Desk(pg, client, _SHOP)
    d.ask("What is the price of the 240 g Fig Face Mask jar?", "240 g", "360", avoid=["120 g"])
    d.ask("Is it returnable?", "yes", "returnable", "240 g", same=True)
    d.ask("What about the 120g tube?", "120 g", "returnable", same=True, avoid=["240 g"])
    d.ask(
        "If I buy 3 bottles of the 50 ml Lilac Strength Serum what is the total cost?",
        "50 ml",
        "753.3",
        avoid=["90 ml"],
    )
    d.ask("If I buy 2 jars of Fig Face Mask 0.24 kg what is the total?", "240 g", "720")
    d.ask(
        "Are there any 400 ml bottles of Bamboo Hand Lotion available in Alto Palace Road, Kochi?",
        "no",
        "400",
        "refill",
        avoid=["180 ml", "7 in stock"],
    )
    d.deny("Is 400 ml Bamboo Hand Lotion in stock at Alto Palace Road?")
    d.ask("Is 400ml Bamboo Hand Lotion in stock at Alto Gardens?", "400", "refill", "12", avoid=["180"])
    d.ask("How about Goa?", "400", "out of stock", same=True, avoid=["180 ml"])
    d.ask(
        "Where can I find this 400 ml refill in Kochi?",
        "D4",
        "Gardens",
        same=True,
        avoid=["Palace Road"],
    )
    d.ask("Where is Bamboo Hand Lotion 0.4 litre in Goa?", "400", "no stock", avoid=["180 ml"])
    d.ask("Bamboo Hand Lotion 180ml bottle price?", "180 ml", "423", avoid=["400 ml"])
    d.ask(
        "Bamboo Hand Lotion 400 ml refill. Is it returnable?",
        "no",
        "returnable",
        "400 ml",
        avoid=["180 ml"],
    )
    d.ask(
        "Which skincare products priced below 400 INR do you have, excluding a face mask?",
        "Mist",
        "275",
        "Balm",
        "110",
        avoid=["Fig", "427"],
    )
    d.ask(
        "I need a skincare product under 500 rupees that is not a face mask. What do you have?",
        "Mist",
        "50 ml",
        "110 ml",
        "Balm",
        avoid=["Mask", "Lotion"],
    )
    d.ask("Show me all active hair care products.", "Lilac", "50 ml", "90 ml", avoid=["Iris"])
    d.ask("Sasta wala batao?", "50 ml", "251.1", same=True, avoid=["90 ml"])
    d.ask(
        "Is that one in stock at Gardens?", "Gardens", "38", "50 ml", same=True, avoid=["90 ml", "12 in"]
    )
    d.ask("Show body care products under 300 ml", "180 ml", avoid=["400 ml"])
    d.ask(
        "Are there any 50 ml bottles of Lilac Strength Serum under 260?",
        "251.1",
        "50 ml",
        avoid=["90 ml"],
    )
    d.deny("Does Alto Gardens have 240 ml Fig Face Mask in stock?")
    d.deny("Do you have a 210 ml bottle of Bamboo Hand Lotion?")
    d.deny("What is the price of 50 mL violet Peony Serum in the gardens?")
    d.deny("I want a 120 gram spray of Fig Face Mask. What is the cost after the subscription discount?")
    d.deny("How many jars are left at the garden shop on 17 July next year?")
    d.deny("What is the price for 50 g and 90 ml Lilac Strength?")
    d.deny("Price of a 4 oz Bamboo Hand Lotion pack?")
    d.change("update store_stock set on_hand_qty=26 where stock_ref=2")
    d.ask(
        "Check stock of Bamboo Hand Lotion 400 ml refill in Alto Gardens.", "26", avoid=["12 in stock"]
    )
    d.change("update product_variants set variant_label='450 ml refill' where variant_sku='B-400'")
    d.deny("Check stock of Bamboo Hand Lotion 400 ml refill in Alto Gardens.")
    d.deny("Is 450 ml Bamboo Hand Lotion in stock at Alto Gardens?")


def test_family_and_store_state(pg, client):
    d = Desk(pg, client, _SHOP)
    d.deny("Which branch has them in stock?")
    d.ask("Is Iris Wooden Brush still available for sale?", "unavailable", "2025")
    d.ask("Which store in Kochi allows pickup?", "Palace Road", avoid=["Gardens", "Goa"])
    d.ask("Does Alto Sunshine store operate currently?", "inactive", "Mysore")
    d.ask("Is it in Mysore?", "yes", "Sunshine", "Mysore", same=True, avoid=["Goa"])
    d.ask("Is it in Goa?", "no", "Sunshine", "Mysore", same=True, avoid=["Lake View"])
    d.change("update product_variants set is_active = true where variant_sku='I-1'")
    d.ask("Show the active haircare products", "Lilac", avoid=["Iris"])
    d.change("update product_families set retired_on=null where family_code=5")
    d.ask("Show the active haircare products", "Lilac", "Iris")
    d.change("update product_families set launched_on='2025-05-04' where family_code=5")
    d.ask("Show the active haircare products", "Lilac", avoid=["Iris"])


def test_mixed_language_shopping_quantity_budget_and_exclusion(pg, client):
    d = Desk(pg, client, _SHOP)
    d.ask(
        "50 ml Lilac Strength Serum ki do bottles loon toh total kitna hoga?",
        "2 ×",
        "502.2",
        "50 ml",
        avoid=["90 ml"],
    )
    d.ask("अगर मैं 50 ml Lilac Strength Serum की दो bottles खरीदूँ तो total कितना होगा?", "502.2", "50 ml")
    d.ask("Agar main 50 ml Lilac Strength Serum ki 3 bottles kharidu toh total kitna padega?", "753.3")
    d.ask("How much do bottles of the 50 ml Lilac Strength Serum cost?", "251.1", avoid=["502.2"])
    d.ask(
        "Do you have any 50ml bottles of Lilac Strength Serum at Alto Gardens?",
        "38",
        avoid=["502.2", "90 ml"],
    )
    d.deny("Agar main 50 ml Lilac Strength Serum ki do ya 3 bottles loon toh total kitna hoga?")
    d.deny("Total price for -3 bottles of 50 ml Lilac Strength Serum?")
    d.deny("Total price for −3 bottles of 50 ml Lilac Strength Serum?")
    d.ask(
        "Mujhe 275 rupees ke andar ek skincare product chahiye jo face mask na ho. Kya hai aapke paas?",
        "Mist",
        "275",
        "Lip Balm",
        avoid=["Mask", "427.5"],
    )
    d.ask(
        "I'm looking for some skincare item below 275 rupees, but it shouldn't be a face mask. What options are there?",
        "Lip Balm",
        avoid=["Mask", "Mist"],
    )
    d.ask(
        "Kaunse skincare products hain jo 275 se kam hon?",
        "Fig",
        "Lip Balm",
        avoid=["275", "Mist", "360"],
    )
    d.deny("Mujhe 300 rupees ke andar skincare product chahiye jo gold scrub nahi ho")
    d.deny("Which skincare products are under 300 INR, excluding a mask or mist?")
    d.ask(
        "Show me all skincare items that cost less than 275 INR, except a face mask",
        "Lip Balm",
        avoid=["Mask", "Mist"],
    )
    d.change(
        "update product_variants set effective_price=260, discount_percent=null where variant_sku='P-050'"
    )
    d.ask(
        "Mujhe 275 rupees ke andar ek skincare product chahiye jo face mask na ho. Kya hai aapke paas?",
        "Mist",
        "260",
        "Lip Balm",
        avoid=["Mask", "275"],
    )
