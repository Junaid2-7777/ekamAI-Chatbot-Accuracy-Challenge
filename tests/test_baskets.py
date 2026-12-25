"""Quantity and pack size define different dimensions of one public item."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_TEA = """
 create table store_settings(setting_key text primary key,currency_code text,free_ship_threshold numeric,standard_ship_fee numeric,gst_rate numeric);
 insert into store_settings values ('main','INR',750,70,0.05);
 create table product_catalog(sku_code text primary key,item_title text,food_category text,pack_grams int,flavour_note text,list_price numeric,stock_on_hand int,is_listed bool);
 insert into product_catalog values
 ('LF-RS-1','Lotus Rose Black Tea','beverage',500,'rose',150,3,true),
 ('LF-RS-2','Lotus Rose Black Tea','beverage',1000,'rose',275,21,true),
 ('LF-CS-5','Lotus Citrus Black Tea','beverage',500,'citrus',165,0,true),
 ('BW-MT-3','Bayway Mint Green Tea','beverage',250,'mint',110,60,true),
 ('BW-RS-8','Bayway Rose Green Tea','beverage',250,'rose',120,5,true),
 ('BW-CI-4','Bayway Citrus Green Tea','beverage',250,'citrus',125,7,true),
 ('MC-AS-1','Mug Army Silver','accessory',null,'not_applicable',90,11,true),
 ('MC-AU-2','Mug Army Gold','accessory',null,'not_applicable',100,13,true),
 ('MC-RD-0','Mug Army Red','accessory',null,'not_applicable',80,1,false);
 create table shipping_tiers(tier_code text primary key,min_basket numeric,max_basket numeric,ship_charge numeric,is_current bool);
 insert into shipping_tiers values ('Old',0,399.99,175,false), ('A',0,399.99,70,true),('B',400,749.99,45,true),('C',750,null,0,true);
"""


def test_food_dimensions(pg, client):
    d = Desk(pg, client, _TEA)
    d.ask("Which flavour is the Lotus Rose Black Tea?", "rose", avoid=["citrus"])
    d.ask("Citrus wala also available?", "Lotus", "out of stock", same=True, avoid=["Bayway"])
    d.ask(
        "Show me green tea items under 125 rupees that are in stock.",
        "Bayway",
        "Mint",
        "Rose",
        avoid=["Citrus", "Lotus"],
    )
    d.ask(
        "Show me black tea packs at least 0.75kg but under 300 INR.",
        "Lotus",
        "275",
        avoid=["150", "165"],
    )
    d.ask("Is it in stock?", "21", same=True, avoid=["3 in stock"])
    d.ask("Any other flavours?", "no other", same=True)
    d.ask(
        "I need a black tea pack at least 0.5kg and cheaper than Rs. 160",
        "Lotus",
        "150",
        avoid=["165", "275"],
    )
    d.ask("What black tea is available in 500g?", "Rose", "150", avoid=["275"])
    d.ask("Which 500g black teas are in stock?", "Rose", avoid=["Citrus"])
    d.ask("Is 1 kg of Lotus Rose Black Tea in stock?", "21", avoid=["3 in stock"])
    d.ask("Price of Lotus Rose Black Tea?", "150", "275", "500", "1000")
    d.ask("Which other flavours of green tea are available?", "Mint", "Rose", "Citrus")
    d.ask("Price of LF-RS-2?", "275", avoid=["150"])
    d.ask("How much for 2 packs of Lotus Rose Black Tea 1kg?", "275", "550", avoid=["150", "1000 units"])
    d.deny("Price of a 550g Lotus Rose Black Tea?")
    d.deny("Which flavour is this tea?")
    d.deny("Show me green teas in glass bottles under INR 140")
    d.deny("Is it safe to give this to an infant?")


def test_recomputable_quotes(pg, client):
    d = Desk(pg, client, _TEA)
    d.ask(
        "Total list price of one Lotus Rose Black Tea 1kg and one Bayway Mint Green Tea?",
        "275",
        "110",
        "385",
        avoid=["150"],
    )
    d.ask(
        "How much for a 500 gram Lotus Rose Black Tea and a Mug Army Gold together?",
        "150",
        "100",
        "250",
        avoid=["275"],
    )
    d.ask("Total cost of two units of Bayway Rose Green Tea?", "120", "240")
    d.ask("Add one Mug Army Silver to that, total kitna hoga?", "240", "90", "330", same=True)
    d.ask("If I buy three mugs instead of one, total price?", "240", "270", "510", same=True)
    d.change("update product_catalog set list_price=95 where sku_code='MC-AS-1'")
    d.ask("And the total now?", "240", "285", "525", same=True, avoid=["510"])
    d.ask("How much GST at 5%?", "26.25", same=True)
    d.ask("And the final price?", "551.25", same=True)
    d.ask(
        "If I buy 1 Mug Army Gold and 2 Bayway Mint Green Tea, what's the total before tax?",
        "100",
        "220",
        "320",
    )
    d.ask("Add tax.", "16", "336", same=True)
    d.deny("If I buy one Lotus Rose Black Tea and one Mug Army Gold, total?")
    d.deny("If I buy one Mug Army Red and one Mug Army Gold, total?")
    d.deny("If I buy one Mug Army Gold and a Mug Army Emerald, total?")
    d.deny("What is the price of 1kg of Bayway Rose Green Tea and one Mug Army Gold?")
    d.ask("Total for two Mug Army Silver and three Mug Army Gold?", "190", "300", "490")
    d.deny("Make it 4 mugs instead of 2", same=True)
    d.deny("Please add one Mug Army Gold to my order now.")
    d.deny("How much is a Mug Army Gold and seven blue mugs?")
    d.deny("Total price for 2 or 3 Mug Army Gold?")
    d.deny("And total with tax?")
