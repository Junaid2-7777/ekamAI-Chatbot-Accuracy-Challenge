import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
 create table store_locations(store_code text primary key,store_name text,city text,is_open boolean);
 insert into store_locations values ('S1','Lily Point','Nagpur',true), ('S2','Salt Lake','Ranchi',true), ('S3','Upper Lake','Mysuru',false);
 create table product_families(family_code text primary key, family_title text, category text, lifecycle_state text);
 insert into product_families values ('T','Everyday Audio','headphones','active'),('C','Travel Accessories','charging_case','active');
 create table sku_catalog(sku_code text primary key, family_code text references product_families,
     variant_label text,colourway text, list_price numeric,discount_pct numeric, is_sellable bool);
 insert into sku_catalog values
    ('P','T','Swift Plus','Sea Green',2000,25,true),
    ('L','T','Swift Lite','Cloud White',1800,5,true),
    ('C','T','Swift Carbon','Graphite Black',3000,0,true),
    ('D','T','Swift Basic','Frost',600,0,false),
    ('Q','C','Case for Swift Plus','Ruby',750,0,true),
    ('W','C','Case for Swift Lite','Black',480,0,true);
 create table store_stock(id serial primary key,store_code text references store_locations, sku_code text references sku_catalog,
      on_hand_qty int, reserved_qty int, shelf_price numeric);
 insert into store_stock(store_code,sku_code,on_hand_qty,reserved_qty,shelf_price) values
   ('S1','P',12,5,1950),('S1','L',2,2,1400),('S1','D',10,2,520),('S1','C',8,0,3100),
   ('S2','P',9,1,1790),('S2','L',5,1,1610),('S2','C',4,0,2200),('S3','P',3,1,780);
 create table policy_faq(topic text,rule_text text,is_active boolean);
 insert into policy_faq values('warranty','Headphones carry a 24-month warranty. Cases have 6 months of coverage.',true),
   ('warranty','CANARY',false),
   ('shipping','Orders with a payable total of INR 3200 or more ship free, below that a flat INR 50 delivery charge applies.',true);
 create table business_settings(base_currency text,as_of_date date);
 insert into business_settings values('INR','2026-06-01');
"""


def test_shelf_and_catalogue_calculations_keep_their_scope(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Which stores are currently open?", "Lily Point", "Salt Lake", avoid=["Upper Lake"])
    d.ask("Is Upper Lake open?", "closed")
    d.deny("What time will Upper Lake open?")
    d.ask(
        "What is the price of Swift Plus?",
        "2000",
        "25%",
        "1500",
        "Ranchi",
        "1790",
        "Nagpur",
        "1950",
        avoid=["780"],
    )
    d.ask("If I buy three Swift Plus, how much?", "4500", avoid=["6000", "5850"])
    d.ask("Cheapest headphones?", "Swift Plus", "1500", avoid=["Lite", "Basic"])
    d.ask("Headphones under 1600?", "Swift Plus", avoid=["Lite", "Carbon"])
    d.ask(
        "If I take 2 Swift Plus at the Ranchi shelf price what is the total?",
        "1790",
        "3580",
        avoid=["3000", "1500"],
    )
    d.ask("Do I get free shipping on that?", "3580", "meets", "3200", same=True)
    d.ask("Swift Lite price at Lily Point?", "1400")
    d.ask("And how many in stock there?", "0", "2 reserved", same=True)
    d.ask(
        "Cheapest headphones in stock at Lily Point?",
        "Swift Plus",
        "1950",
        "7 in stock",
        avoid=["1400", "Lite", "Basic"],
    )
    d.change("update store_stock set reserved_qty=1 where store_code='S1' and sku_code='L'")
    d.ask("Cheapest headphones in stock at Lily Point?", "Swift Lite", "1 in stock", "1400")
    d.ask("Swift Plus ka price kya hai?", "2000")
    d.ask("Uska warranty kitna hai?", "24-month", same=True, avoid=["2000"])
    d.ask("What is the price of the Case for Swift Plus?", "750")
    d.ask("Aur Swift Lite ka case?", "480", "case", same=True, avoid=["750", "1800"])


def test_unverified_shelf_eligibility_and_discounts(pg, client):
    d = Desk(pg, client, DDL)
    d.deny("Swift Plus shelf price at Upper Lake?")
    d.change("update store_locations set is_open=null where store_code='S3'")
    d.deny("Which stores are currently open?")
    d.change("update sku_catalog set discount_pct=110 where sku_code='P'")
    d.deny("Price of Swift Plus?")
    d.change(
        "update sku_catalog set discount_pct=20 where sku_code='P'; update store_stock set reserved_qty=15 where store_code='S1'"
    )
    d.deny("Swift Plus stock at Lily Point?")
