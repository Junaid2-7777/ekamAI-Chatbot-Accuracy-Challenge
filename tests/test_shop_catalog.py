"""Shop facts, direct catalogue ownership and inventory are different assertions."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_STORES = """
   create table trading_settings(currency_code text,timezone_name text,business_date date);
   insert into trading_settings values ('GBP','Europe/London','2026-12-17');
   create table shops(shop_code text primary key, shop_name text, city text, opened_on date,is_active bool,
     daily_capacity int, capacity int);
   insert into shops values
    ('A1','West Arcade','Belfast','2021-08-12',true,36,4),
    ('B1','Willow Hill','Newcastle','2018-06-07',true,29,6),
    ('C1','The Triangle','Cardiff','2022-05-10',false,80,10),
    ('D1','Clock Alley','Belfast','2022-01-02',true,43,9);
   create table products(product_code text primary key, product_name text, shop_code text references shops,
       category text, unit_price numeric, is_perishable boolean,care_required boolean);
   insert into products values
    ('TR8','Oat Cake 500 g','A1','bakery', 9.50,true,false),
    ('TR9','Rose Ribbon','B1','gift',12.25,false,false),
    ('TR10','Dry Moss','C1','garden',3.40,false,true),
    ('TR11','Care Box','A1','gift',8.00,false,true),
    ('TR12','Glass Garden Globe','B1','garden',14.30,false,true),
    ('TR13','Willow Basket','D1','garden',21.15,false,false),
    ('TR14','Lemon Tree','A1','garden',32.00,true,true);
"""


def test_business_opening_date_count_and_daily_limit(pg, client):
    d = Desk(pg, client, _STORES)
    d.ask("Willow Hill shop kis city mein hai aur kab opened hua tha?", "Newcastle", "7 Jun 2018")
    d.ask(
        "Is shop ka daily capacity kitna hai aur total kitna shops active hain abhi?",
        "Willow Hill",
        "29",
        "3 are active",
        same=True,
        avoid=["36", "80"],
    )
    d.ask("West Arcade kab opened hua tha? Date batao na", "12 Aug 2021")
    d.change("update shops set daily_capacity=28 where shop_code='A1'")
    d.ask("What is its daily capacity?", "West Arcade", "28", same=True, avoid=["36"])
    d.ask(
        "Kaunsi shops active hain jinki daily capacity 28 se zyada hai?",
        "Willow Hill",
        "Clock Alley",
        "29",
        "43",
        avoid=["West Arcade", "The Triangle"],
    )
    d.ask(
        "How many active shops have a daily capacity of at least 28?",
        "3 matching",
        "West Arcade",
        avoid=["Triangle"],
    )
    d.ask(
        "Which shops have the highest daily capacity?",
        "Clock Alley",
        "43",
        avoid=["Willow Hill", "Triangle"],
    )
    d.ask(
        "Which active shops have a daily capacity under 28?",
        "no listed",
        avoid=["West Arcade", "Triangle"],
    )
    d.ask("Kya The Triangle shop abhi orders accept kar raha hai?", "inactive", "no")
    d.deny("Is West Arcade taking orders now?")
    d.deny("Is there remaining daily capacity at Willow Hill today?")
    d.deny("What is its daily capacity?")
    d.deny("What is the daily capacity at Jade Farm?")
    d.deny("When was West Arcade opened and who is its owner?")
    d.change("update shops set daily_capacity=null where shop_code='D1'")
    d.deny("Which shops have a daily capacity over 30?")


def test_listed_price_does_not_imply_stock(pg, client):
    d = Desk(pg, client, _STORES)
    d.ask("Rose Ribbon ka price aur category kya hai?", "12.25", "gift")
    d.ask("Lemon Tree ki price kya hai aur kaunsi category mein aata hai?", "32", "garden")
    d.ask(
        "Dry Moss product kis shop mein milta hai aur uska kitna price hai?",
        "Triangle",
        "Cardiff",
        "inactive",
        "3.4",
        avoid=["in stock"],
    )
    d.ask("Oat Cake 500 g kis shop mein milta hai aur kitna ka hai?", "West Arcade", "9.5")
    d.ask(
        "Newcastle mein kaunsi shop hai aur usme kaunse products available hain price ke saath batao",
        "Willow Hill",
        "Rose Ribbon",
        "12.25",
        "Glass Garden Globe",
        "14.3",
        avoid=["in stock", "Moss"],
    )
    d.ask("Cardiff shop se abhi order kar sakta hoon kya?", "Triangle", "inactive", same=True)
    d.ask("What is the price and category for Lemon Tree?", "garden", "32")
    d.ask(
        "Belfast shop mein kaunse perishable products hain?",
        "Lemon Tree",
        "Oat Cake",
        same=True,
        avoid=["Care Box"],
    )
    d.deny("How many units of Rose Ribbon are in stock at Willow Hill?")
    d.deny("Is Oat Cake 500 g in stock at West Arcade today?")
    d.deny("Which store has Rose Ribbon on sale?")
    d.deny("What category and price is a peach ribbon?")
    d.ask(
        "Which garden products require care?",
        "Lemon Tree",
        "Glass Garden Globe",
        "inactive",
        avoid=["Willow Basket", "Care Box"],
    )
    d.ask(
        "Kaun se garden products hain jinme care required nahi hai?",
        "Willow Basket",
        avoid=["Globe", "Moss", "Tree"],
    )
    d.ask("Does Lemon Tree require care?", "yes", "requires care", avoid=["Moss"])
    d.ask("Does Willow Basket need care?", "no", "does not require care")
    d.change("update products set care_required=null where product_code='TR14'")
    d.deny("Which garden products require care?")


def test_quantified_cart_rebinds_on_existing_links(pg, client):
    d = Desk(pg, client, _STORES)
    d.ask(
        "Agar koi 3 Oat Cake 500 g aur 1 Rose Ribbon le toh total kitna hoga?",
        "3 × £9.5",
        "1 × £12.25",
        "£40.75",
    )
    d.change("update products set unit_price=6.75 where product_code='TR9'")
    d.ask("And what is the total now?", "£35.25", same=True, avoid=["40.75", "12.25"])
    d.ask("Total cost for two Lemon Tree and four Rose Ribbon?", "£64", "£27", "£91")
    d.ask(
        "I want 3 Oat Cake and 2 Willow Basket plus 1 Care Box. Total?", "£28.5", "£42.3", "£8", "£78.8"
    )
    d.deny("Total cost for 2 Oat Cake 750 g and 1 Care Box?")
    d.deny("Total for 5 Lemon Tree and 3 Dry Moss?")
    d.deny("Total for 1 Oat Cake 500 g and 3 Ribbon with a 10 percent discount?")
    d.deny("Total for 1 Oat Cake and 3 Apple Pie?")
    d.deny("Total for 0 Oat Cake and 1 Lemon Tree?")
    d.deny("Total for 2 Lemon Tree and 1 Rose Ribbon including express shipping?")
    d.change("insert into products values('TR18','Oat Cake 250 g','B1','bakery',4.90,true,false)")
    d.deny("Cost for 3 Oat Cake and 1 Willow Basket?")
    d.ask("Total for 3 Oat Cake 250 g and 1 Willow Basket?", "£14.7", "£35.85")
