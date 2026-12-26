"""Variant attributes on one row and a saved basket of independently priced choices."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_ROAST = """
 create table global_configs(config_id text primary key,currency text,base_timezone text,as_of_date date);
 insert into global_configs values('MAIN','INR','Asia/Kolkata','2025-10-06');
 create table kiosks_outlets(outlet_id text primary key,branch_name text,city text,is_operational boolean);
 insert into kiosks_outlets values ('K-01','Cloud Peak MG','Bengaluru',true), ('K-02','Cloud Peak Mall','Kochi',true);
 create table coffee_catalog(sku_id text primary key,full_name text,short_name text,bean_type text,
     roast_level text,grind_type text,pack_size_grams int,unit_price numeric,is_available bool);
 insert into coffee_catalog values
    ('BW-1','Trellis Hills Garden','Hills Garden','Arabica','Medium','Whole Bean',200,340,true),
    ('BW-2','Trellis Hills Garden','Hills Garden','Arabica','Medium','Fine',200,370,true),
    ('EV-1','Evening Haze Dark','Evening Dark','Robusta','Dark','Whole Bean',500,790,true),
    ('EV-2','Evening Haze Dark','Evening Dark','Robusta','Dark','Coarse',500,815,true),
    ('CV-4','Valley Light','Valley','Arabica','Light','Whole Bean',200,210,false);
 create table promotions(promo_id text primary key,code text,discount_percent numeric,min_spend numeric,is_active boolean);
 insert into promotions values ('AD1','SALE20',20,700,true),('AD2','ONE10',10,0,true),('AD3','XMAS30',30,200,false);
 create table customer_orders(order_ref text primary key, outlet_id text references kiosks_outlets,
      promo_id text references promotions,planned_pickup timestamptz,actual_pickup timestamptz,order_status text);
 insert into customer_orders values ('ORD-8004','K-01','AD1','2025-10-04 06:00Z','2025-10-04 06:03Z','collected'),
    ('ORD-8005','K-02','AD2','2025-10-06 09:00Z',null,'pending'),('ORD-8006','K-01',null,'2025-10-07 09:00Z',null,'pending');
 create table order_items(item_id int primary key,order_ref text references customer_orders,sku_id text references coffee_catalog,qty int, final_price numeric);
 insert into order_items values(1,'ORD-8004','BW-1',2,544),(2,'ORD-8004','EV-2',1,652),(3,'ORD-8005','BW-2',1,333),(4,'ORD-8006','BW-2',2,740);
 create table business_policies(policy_id int primary key,policy_title text,rule_text text);
 insert into business_policies values
 (1,'Freshness guarantee','Beans are replaced free of charge if they were roasted over 45 days ago.'),
 (2,'Pickup window','Orders must be collected within 16 hours of the planned pickup time or they are discarded.'),
 (3,'Discount exception','Promotional codes cannot be combined with other offers or applied to discounted clearance items.'),
 (4,'Refunds','Incorrect grinds may be refunded if reported within 8 hours of pickup.');
"""


def test_facets_and_list_price(pg, client):
    d = Desk(pg, client, _ROAST)
    d.ask(
        "What is the price of Evening Dark whole bean 500g?",
        "Evening Haze Dark",
        "500",
        "whole bean",
        "790",
        avoid=["815", "Coarse"],
    )
    d.ask(
        "Which 200 g whole bean Arabica coffees are available and under 360 rupees?",
        "Hills Garden",
        "340",
        avoid=["Fine", "Valley", "370"],
    )
    d.ask(
        "If I buy 4 packs of Evening Dark coarse 500g, what is the total?", "815", "3260", avoid=["790"]
    )
    d.ask("Do you have any light roast whole bean in stock?", "Valley", "unavailable", avoid=["Hills"])
    d.ask(
        "List all available dark roast coffees with their pack sizes and prices.",
        "Evening Haze Dark",
        "500",
        "Coarse",
        "815",
        "Whole Bean",
        "790",
        avoid=["Hills"],
    )
    d.ask("Coarse wala kitna?", "815", same=True, avoid=["790"])
    d.ask("Whole bean ka price batao", "790", same=True, avoid=["Coarse", "815", "340"])
    d.ask("3 packs of Hills Garden fine 200g — total?", "1110", "370")
    d.ask("Aur 2 packs of Evening Dark coarse?", "1630", "815", same=True)
    d.ask("Dono milake?", "1110", "1630", "2740", same=True)
    d.change("update coffee_catalog set unit_price=800 where sku_id='EV-2'")
    d.ask("And the total now?", "2710", same=True, avoid=["2740", "1630"])
    d.deny("How many packs of Evening Dark are in stock?")
    d.deny("What is the price of Evening Dark fine 500g?")
    d.deny("List all light roast whole bean coffees at the airport branch.")
    d.deny("Which supplier does Evening Dark use?")
    d.deny("Do you have Evening Dark espresso from Nepal, 500g?")
    d.deny("Is there a 250 g version of Evening Dark Coarse?")


def test_counter_terms_and_order(pg, client):
    d = Desk(pg, client, _ROAST)
    d.ask(
        "How long do I have to pick up my order?", "16 hours", "discarded", avoid=["8 hours", "45 days"]
    )
    d.ask("Can I use SALE20 on clearance items?", "cannot", "clearance")
    d.deny("Can I use STARS20 on clearance items?")
    d.deny("Apply SALE20 on my next order")
    d.ask("Which promo did order ORD-8004 use and what discount?", "SALE20", "20%", "700")
    d.ask("Uska status kya hai?", "collected", same=True, avoid=["active", "SALE20"])
    d.ask(
        "What was the status and pickup of order ORD-8005?",
        "pending",
        "14:30",
        "IST",
        "no actual",
        avoid=["8:00 UTC"],
    )
    d.ask("Order ORD-8005 ka status aur pickup kya tha?", "pending", "14:30", "no actual")
    d.ask(
        "Cloud Peak MG ka planned pickup time kya tha ORD-8004 ke liye?",
        "11:30",
        "4 Oct",
        avoid=["items", "11:33"],
    )
    d.ask("Aur actual pickup?", "11:33", same=True, avoid=["11:30"])
    d.ask(
        "What items and quantities were in order ORD-8004?",
        "2 × Trellis",
        "whole bean",
        "1 × Evening Haze",
        "coarse",
        "544",
        "652",
        avoid=["1088"],
    )
    d.ask("Kaunse outlet se?", "Cloud Peak MG", "Bengaluru", same=True)
    d.ask("Total kitna hua?", "1196", same=True, avoid=["1740"])
    d.change("update order_items set final_price=530 where item_id=1")
    d.ask(
        "What do the recorded final prices on order ORD-8004 add up to?", "1182", avoid=["1196", "1740"]
    )
    d.deny("How much did I actually pay for order ORD-8004?")
    d.deny("Give me the total paid by everyone using SALE20.")
    d.deny("What are the bank details of who used THIS50?")
