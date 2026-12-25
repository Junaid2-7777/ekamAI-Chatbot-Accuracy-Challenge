"""Branch-specific prices are a partial override on a catalog, not the product universe."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


_CRAFT = """
 create table business_settings(currency_code text,as_of_date date,local_timezone text);
 insert into business_settings values ('INR','2026-03-15','Asia/Kolkata');
 create table store_branches(branch_code text primary key,branch_name text,city text,is_active boolean);
 insert into store_branches values ('K','Studio Tree','Kochi',true),('N','Studio Earth','Noida',true),('G','Studio Stars','Goa',false);
 create table product_catalog(sku text primary key,display_name text,short_name text,category text,unit_label text,list_price numeric,is_sellable boolean);
 insert into product_catalog values
  ('R-20','Reva Cotton Letterpress A3','Reva Paper A3','paper','sheet',36,true),
  ('R-21','Reva Cotton Letterpress A4','Reva Paper A4','paper','sheet',21,true),
  ('R-22','Reva Cotton Letterpress A5','Reva Paper A5','paper','sheet',10,false),
  ('R-51','Neon Green Pigment 25g','Neon Green 25g','pigment','tub',190,true),
  ('R-54','Neon Green Pigment 100g','Neon Green 100g','pigment','tub',390,true),
  ('R-55','Ochre Mud Pigment 100g','Ochre 100g','pigment','tub',295,true),
  ('C-01','Clay Moulding Workshop','Moulding','workshop','seat',680,true),
  ('C-02','Basket Weaving Workshop','Weaving','workshop','seat',560,true),
  ('C-03','Painting with Leaves Workshop','Leaves','workshop','seat',510,true),
  ('T-2','Jewel Coloured Pencil Set of 24','Jewel Colour 24','pencil','pack',320,false),
  ('T-1','Jewel Graphite Pencil Set of 12','Jewel Graphite 12','pencil','pack',185,true);
 create table branch_stock(branch_code text references store_branches,sku text references product_catalog, on_hand_qty int,aisle_label text,is_listed bool,primary key(branch_code,sku));
 insert into branch_stock values
 ('K','R-20',13,'A1',true),('K','R-21',30,'A2',true),('K','R-22',4,'A2',true),
 ('G','R-21',100,'X1',true),('N','R-21',10,'B1',true),
 ('K','R-51',3,'A5',true),('N','R-51',0,'B4',true),
 ('N','R-54',40,'B5',true),('N','R-55',8,'C3',true),
 ('K','C-01',10,'W0',true),('N','C-02',5,'W3',true),('K','C-03',7,'W4',true),('N','T-1',7,'C1',true);
 create table price_overrides(sku text references product_catalog,branch_code text references store_branches,effective_price numeric,valid_from date,valid_to date);
 insert into price_overrides values
 ('R-20','K',30,'2026-03-01','2026-03-18'),('R-20','K',31,'2026-03-19','2026-03-30'),
 ('R-21','G',5,'2026-02-20','2026-04-01'),
 ('R-54','N',320,'2026-02-12','2026-04-30'),('C-02','N',550,'2026-03-01','2026-03-31'),
 ('T-1','N',170,'2026-03-14','2026-03-20');
"""

_BOOKS = """
 create table business_settings(currency text);
 insert into business_settings values('INR');
 create table book_editions(edition_id text primary key,full_title text,short_name text,format text,base_price numeric,is_active bool);
 insert into book_editions values
 ('ET-101','Sandalwood Sketches: First Edition','Sketches First','Hardcover',1100,true),
 ('ET-102','Sandalwood Sketches: Standard Edition','Sketches Std','Paperback',560,true),
 ('ET-103','River Moon: Special Volume','River Spec','Hardcover',1450,true),
 ('ET-104','River Moon: Mass Market','River Mass','Paperback',345,true),
 ('ET-105','River Moon: Collector''s Set','River Collector','Hardcover',2800,false);
 create table outlet_stores(store_id text primary key, store_name text,city text,region text);
 insert into outlet_stores values ('ST-P','Pune Readers','Pune','West'),('ST-D','Page House','Delhi','North'),('ST-G','Goa Books','Goa','West');
 create table inventory_stock(stock_id int primary key,edition_id text references book_editions,store_id text references outlet_stores,quantity int,discount_price numeric);
 insert into inventory_stock values
 (1,'ET-101','ST-P',12,1000),(2,'ET-101','ST-D',8,1100),
 (3,'ET-102','ST-G',20,500),(4,'ET-103','ST-D',5,1350),
 (5,'ET-104','ST-G',24,300),(6,'ET-105','ST-D',0,null);
 create table shipping_policies(policy_id int primary key,rule_name text,description text,threshold_amount numeric,is_exception bool);
 insert into shipping_policies values (1,'Free Delivery','Orders above 1000 INR qualify for free shipping',1000,false),
 (2,'Standard Shipping','Flat fee of 60 INR for orders below 1000 INR',0,false),
 (3,'Non-Deliverable','Collector sets cannot be shipped via standard courier',0,true);
"""


def test_partial_overrides(pg, client):
    d = Desk(pg, client, _CRAFT)
    d.ask("Is the Goa shop open?", "Studio Stars", "inactive")
    d.ask("Aur Noida wala?", "Studio Earth", "active", "no opening times", same=True)
    d.ask("Do you have Jewel Colour 24 in stock anywhere?", "24", "unavailable", avoid=["12"])
    d.ask("What is the price of Reva Paper A4?", "A4", "21", avoid=["A3", "30", "36"])
    d.ask("What is the price of Reva Cotton Letterpress A3 in Kochi?", "A3", "30", avoid=["31"])
    d.ask("Reva Paper A4 in Noida, how much for two sheets?", "21", "42", avoid=["30"])
    d.ask("I want 3 packs of Jewel Graphite 12, total kitna hoga?", "185", "555", avoid=["510"])
    d.ask("At Studio Earth?", "170", "510", same=True)
    d.ask(
        "Show me all pigments priced below 320 INR.",
        "Neon",
        "25",
        "190",
        "Ochre",
        "295",
        avoid=["390", "Neon Green Pigment 100"],
    )
    d.ask(
        "Show me all pigments in stock up to 320 rupees in Noida.",
        "100",
        "Neon",
        "320",
        "Ochre",
        "295",
        avoid=["25g", "390", "190"],
    )
    d.ask("Do you have Reva Paper A5 anywhere?", "A5", "unavailable", avoid=["A4"])
    d.ask("Where can I find Neon Green 100g in Noida?", "B5", "Earth")
    d.ask("And Ochre?", "C3", "Earth", same=True, avoid=["B5"])
    d.ask("List the cheapest workshops available.", "Leaves", "510", avoid=["550", "Weaving"])
    d.ask("Koi aur?", "Weaving", "Moulding", same=True, avoid=["Leaves"])
    d.ask("Sasta wala Noida mein hai?", "no", "Kochi", "Leaves", same=True, avoid=["Weaving"])
    d.ask(
        "I'm buying 2 seats for Basket Weaving workshop at Noida, total price?",
        "550",
        "1100",
        avoid=["1120"],
    )
    d.ask("If I take 3, will it be more?", "1650", "550", same=True)
    d.deny("When will the next Basket Weaving workshop be in Kochi?")
    d.deny("What is the price of Reva Paper A2 in Kochi?")
    d.deny("Tell me which shops have it?")
    d.deny("Do you have Indigo Green 100g?")
    d.deny("Is there stock for Ochre 100g in Kochi?")
    d.deny("What's the price of Reva Paper A4 in Jaipur?")
    d.deny("Discount on Reva Paper A4 in Goa?")
    d.deny("Price for 20 seats of Basket Weaving if I get a staff discount?")
    d.change("update business_settings set as_of_date='2026-03-18'")
    d.ask("Reva Paper A3 in Kochi price?", "30", avoid=["31"])
    d.change("update business_settings set as_of_date='2026-03-19'")
    d.ask("Price now?", "31", same=True, avoid=["30"])
    d.change("insert into price_overrides values('R-20','K',8,'2026-03-18','2026-03-22')")
    d.deny("Reva Paper A3 in Kochi price?")
    d.change(
        "delete from price_overrides where effective_price=8;update business_settings set as_of_date='2026-04-03'"
    )
    d.ask("Reva Paper A3 in Kochi price?", "36", avoid=["30", "31"])
    d.change("insert into price_overrides values('R-21','N',null,'2026-04-01','2026-04-19')")
    d.deny("Reva Paper A4 in Noida price?")


def test_markdown_inside_site_stock(pg, client):
    d = Desk(pg, client, _BOOKS)
    d.ask("Do you offer free shipping?", "above", "1000", "60", "below", avoid=["Collector"])
    d.ask("Kya free delivery milta hai?", "above", "1000", "60", "below")
    d.ask("Can a collector's set be shipped normally?", "cannot", "standard courier", avoid=["above"])
    d.deny("Can a luxury set be shipped normally?")
    d.deny("Can this be delivered by regular courier?")
    d.ask(
        "What's the price of Sandalwood Sketches paperback?",
        "560",
        "500",
        "Goa",
        avoid=["First", "hardcover"],
    )
    d.ask("Sandalwood Sketches first edition kitna ka hai?", "1100", "Pune", "1000", avoid=["Paperback"])
    d.ask(
        "Which paperback books do you have under 600 rupees?",
        "River",
        "Sandalwood",
        avoid=["First Edition", "Special Volume"],
    )
    d.ask(
        "If I pick 3 copies of Sketches First from Pune, what do I pay total?",
        "1000",
        "3000",
        avoid=["3300"],
    )
    d.ask(
        "Do you have River Moon Collector's Set in stock anywhere?", "unavailable", avoid=["Mass Market"]
    )
    d.ask("How much is River Moon mass market paperback?", "345", "300", "Goa")
    d.ask("Is it active?", "active", "River Moon", same=True)
    d.ask("Sandalwood Sketches standard edition price in Goa?", "500", "560")
    d.ask("And how many copies remain there?", "20", "Goa", same=True)
    d.ask(
        "Show me all hardcover books with stock, under 1,300 rupees.",
        "Pune",
        "1000",
        "12",
        "Delhi",
        "1100",
        "8",
        avoid=["River", "Collector"],
    )
    d.ask("Cheapest among them?", "Pune", "1000", same=True, avoid=["Delhi", "Goa"])
    d.ask("Which stores have it?", "Delhi", "Pune", same=True, avoid=["Goa"])
    d.ask("2 copies of Sketches Std from Goa — total?", "500", "1000", avoid=["1120"])
    d.ask("Does that cross free delivery?", "1000", "above", same=True, avoid=["qualifies for", "yes"])
    d.ask("What if I add one more?", "1500", "free", same=True)
    d.deny("Price for 5 copies of Sketches Std in Portugal?")
    d.deny("Who bought River Moon at Page House?")
    d.deny("Which stores have it?")
    d.deny("Cheapest among those?")
    d.deny("Give me 3 copies of River Moon special in Goa now and book it.")
    d.change("update inventory_stock set discount_price=450 where edition_id='ET-102'")
    d.ask("2 copies of Sketches Std from Goa total?", "450", "900", avoid=["1120", "1000"])
    d.change("insert into inventory_stock values (30,'ET-102','ST-G',5,400)")
    d.deny("2 copies of Sketches Std from Goa total?")


def test_calendar_is_not_the_catalog(pg, client):
    d = Desk(
        pg,
        client,
        _CRAFT
        + """
      create table workshop_sessions(session_ref text primary key,sku text references product_catalog,
        branch_code text references store_branches,starts_at timestamptz,ends_at timestamptz,min_age int,max_age int,seat_capacity int,is_confirmed bool);
      insert into workshop_sessions values
      ('CAL-1','C-02','N','2026-04-04 04:30Z','2026-04-04 06:30Z',10,65,7,true),
      ('CAL-2','C-02','K','2026-03-30 09:30Z','2026-03-30 11:30Z',14,55,16,false),
      ('CAL-3','C-03','K','2026-03-12 08:30Z','2026-03-12 10:00Z',16,70,8,true),
      ('CAL-4','C-03','K','2026-04-16 08:30Z','2026-04-16 10:00Z',16,70,8,true);
      create table policy_faq(topic text, rule_text text);
      insert into policy_faq values ('Workshop','Workshop seats may be rescheduled once if requested 12 hours in advance.');
    """,
    )
    d.ask(
        "When is the next Painting with Leaves workshop in Kochi?",
        "16 Apr",
        "14:00",
        avoid=["12 Mar", "rescheduled"],
    )
    d.ask("What is the age limit?", "16", "70", "years", same=True)
    d.ask("2 seats in Basket Weaving in Noida, price?", "1100")
    d.ask(
        "What if I book 8 seats, is there a limit?",
        "7",
        "8",
        "exceed",
        same=True,
        avoid=["rescheduled", "price", "5 seats"],
    )
    d.ask("Basket Weaving workshop in Noida, what time does it start and end?", "10:00", "12:00")
    d.deny("When is the next Basket Weaving workshop in Kochi?")
    d.deny("How many seats are still available for Basket Weaving next week?")
    d.deny("I'm visiting Kochi. Reserve the next Basket Weaving workshop for me.")
    d.change("update workshop_sessions set is_confirmed=true where session_ref='CAL-2'")
    d.ask("When is the next Basket Weaving workshop in Kochi?", "30 Mar", "15:00")
    d.change("update business_settings set as_of_date='2026-04-03'")
    d.deny("When is the next Basket Weaving workshop in Kochi?")
    d.ask("When is the next Basket Weaving workshop?", "4 Apr", "Noida")
    d.change("update workshop_sessions set seat_capacity=9 where session_ref='CAL-1'")
    d.ask("What is the seat limit?", "9", same=True, avoid=["7 seats"])
