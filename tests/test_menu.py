"""Prices, portion sizes, dietary labels and an optional adjustment have different scopes."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
 create table business_settings(currency_code text,as_of_date date,timezone text,min_order_amount numeric);
 insert into business_settings values('INR','2026-05-02','Asia/Kolkata',80);
 create table outlets(outlet_code text primary key, outlet_name text, area_name text, opens_at time,closes_at time, seating_capacity int, is_active boolean);
 insert into outlets values ('OL-1','Lotus Cafe','Panaji','10:00','18:00',32,true),('OL-2','Cedar Snack Corner','Mapusa','09:30','16:00',0,true),('OL-3','Fern Deli','Margao','06:00','10:30',10,false);
 create table menu_products(product_code text primary key, product_title text,short_label text,diet_class text,portion_label text,base_price numeric,is_currently_listed boolean,outlet_code text references outlets);
 insert into menu_products values
 ('MP1','Pineapple Cake','Cake','vegetarian','single',45,true,'OL-1'),
 ('MP2','Pineapple Cake','Cake','vegetarian','family pack',165,true,'OL-1'),
 ('MP3','Parsi Falooda','Falooda','vegetarian','tumbler',35,true,'OL-1'),
 ('MP4','Cinnamon Roll','Roll','vegan','2 pieces',35,true,'OL-2'),
 ('MP5','Cinnamon Roll','Roll','vegan','4 pieces',60,true,'OL-2'),
 ('MP6','Braised Chicken','Chicken','non_vegetarian','regular',70,true,'OL-1'),
 ('MP7','Potato Curry','Curry','vegan','small',20,false,'OL-2'),
 ('MP8','Fruit Plate','Fruit','vegetarian','regular',40,true,'OL-2'),
 ('MP9','Mushroom Wrap','Wrap','vegan','large',110,true,'OL-3');
 create table portion_price_adjustments(adjustment_code text primary key, product_code text references menu_products,adjustment_note text, extra_charge numeric,effective_from date,effective_to date,is_enabled boolean);
 insert into portion_price_adjustments values
 ('AD1','MP4','Festival week surcharge',7,'2026-05-02','2026-05-04',true),
 ('AD2','MP2','Bulk cake packing charge',15,'2026-04-10',null,true),
 ('AD3','MP1','Weekend surcharge',12,'2026-04-13','2026-05-20',true),
 ('AD4','MP4','Holiday surcharge',55,'2026-05-01','2026-05-01',true),
 ('AD5','MP4','Festival week surcharge',55,'2026-05-02','2026-05-30',false);
 create table orders(order_ref text primary key,outlet_code text references outlets,placed_at timestamptz,order_status text,amount_paid numeric,contains_non_veg boolean);
 insert into orders values('SHOP-217','OL-2','2026-05-01 20:00Z','ready',84,false);
 create table order_lines(line_ref text primary key,order_ref text references orders, product_code text references menu_products,quantity int,unit_price numeric,line_total numeric,line_note text);
 insert into order_lines values ('L-12','SHOP-217','MP4',2,42,84,'CANARY');
 create table counter_policies(policy_topic text,policy_rule text,threshold_amount numeric,applies_to_diet text);
 insert into counter_policies values
 ('Minimum pickup order','Pickup orders below the minimum order amount cannot be confirmed.',80,'any'),
 ('Notice','Orders over 450 INR require 45 minutes of preparation time.',450,'any');
"""


def test_menu_servings_and_narrowed_followups(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "Is the Lotus Cafe seating area open for sitting and how many people can it seat?",
        "active",
        "32",
    )
    d.ask("What is the seating capacity at Cedar Snack Corner?", "0")
    d.deny("Are seats available right now at Lotus Cafe?")
    d.ask(
        "Which vegan snacks are currently listed with their prices?",
        "2 pieces",
        "4 pieces",
        "Roll",
        "35",
        "60",
        avoid=["Wrap", "Curry", "Chicken", "Cake"],
    )
    d.ask(
        "Which vegetarian items under 50 INR are available?",
        "Cake",
        "Falooda",
        "Fruit",
        avoid=["family pack", "Roll"],
    )
    d.ask("सिर्फ Panaji वाले?", "Cake", "Falooda", same=True, avoid=["Fruit"])
    d.ask("Only the ones at Panaji?", "Cake", "Falooda", same=True, avoid=["Fruit"])
    d.ask("Cheapest one?", "Falooda", "35", same=True, avoid=["Fruit", "Cake", "Roll"])
    d.ask("Do you have Potato Curry available right now?", "not listed")
    d.ask(
        "If I take 3 plates of the 4-piece Cinnamon Roll, what is the cost at base price?",
        "180",
        "60",
        avoid=["35"],
    )
    d.ask("If I buy 4 single Pineapple Cakes, what's the total?", "180", "45")
    d.ask("And 2 family packs instead?", "330", "165", same=True)
    d.deny("Which is cheaper per piece?", same=True)
    d.deny("Any gluten in my cake?")
    d.deny("What's the price of green tea cake?")
    d.ask("How much for the vegetarian Fruit Plate?", "40")


def test_menu_adjustments_are_scoped_by_date_and_portion(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("Price of Pineapple Cake family pack?", "165", avoid=["15 charge", "180"])
    d.ask("And with packing charge?", "165", "15", "180", same=True)
    d.ask("What is the price of 4 piece Cinnamon Roll?", "60")
    d.ask("Any surcharge on it this weekend?", "no applicable surcharge", "4 pieces", same=True)
    d.ask("What was in order SHOP-217?", "Cinnamon Roll", "2 pieces", "42", "84")
    d.ask("What was the surcharge on the roll?", "7", "14", same=True, avoid=["55"])
    d.ask("Was it all veg?", "all veg", same=True)
    d.deny("Was it all vegan?", same=True)
    d.change("update portion_price_adjustments set extra_charge=5 where adjustment_code='AD1'")
    d.deny("Surcharge on Cinnamon Roll for order SHOP-217?")
    d.change(
        "update portion_price_adjustments set adjustment_note='CANARY internal packing charge' where adjustment_code='AD2'"
    )
    d.deny("Pineapple Cake family pack with packing charge?")
    d.change(
        "update portion_price_adjustments set adjustment_note='Cake packing charge' where adjustment_code='AD2';update business_settings set as_of_date=null"
    )
    d.deny("Pineapple Cake family pack with packing charge?")


def test_order_minimum_must_agree_with_settings(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("What's the minimum pickup order amount and what if I'm below it?", "80", "cannot")
    d.ask("My order total is 490 rupees. Any extra prep time needed?", "yes", "450 INR", "45 minutes")
    d.ask("My order total is 450 rupees. Any extra prep time needed?", "over 450", avoid=["Yes"])
    d.change("update business_settings set min_order_amount=100")
    d.deny("What's the minimum pickup order amount?")
