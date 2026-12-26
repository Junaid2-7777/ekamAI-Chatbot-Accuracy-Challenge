import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_attribute_question_does_not_bind_the_adjective_as_a_product(pg, client):
    d = Desk(
        pg,
        client,
        """
        CREATE TABLE product_catalog(sku text primary key, brand_name text, model_name text, category text,
           season_rating text, weight_kg numeric, nominal_price numeric, lifecycle_state text);
        INSERT INTO product_catalog VALUES
           ('S1','Cliff','Lark Light','Travel Bag','3-season',0.8,1250,'active'),
           ('S2','Cliff','Lark Heavy','Travel Bag','4-season',2.3,2300,'active'),
           ('S3','Cliff','Lark Light XL','Travel Bag','4-season',2.4,2180,'retired'),
           ('S4','Cliff','Lark Pro','Travel Bag','4-season',1.9,3300,'active');
        CREATE TABLE outlets(id int primary key,outlet_name text,city text);
        INSERT INTO outlets values(1,'South Fields','Nagpur'),(2,'Main St','Pune');
        CREATE TABLE inventory(sku text references product_catalog,outlet_id int references outlets, stock_count int);
        INSERT INTO inventory values('S2',1,0),('S2',2,13),('S4',1,4),('S4',2,2);
        """,
    )
    d.ask("How heavy is the Lark Pro travel bag?", "Lark Pro", "1.9 kg", avoid=["Heavy"])
    d.ask("and the Light one?", "0.8 kg", same=True)
    d.ask(
        "List all 4-season bags with prices", "Lark Heavy", "2300", "Pro", "3300", avoid=["1250", "2180"]
    )
    d.ask("Do you have the Lark Heavy bag in Pune?", "13 in stock", "Main St")
    d.ask("If I pick up 2 Lark Pro bags what will that cost at the listed price?", "6600")
    d.ask("And if I take three instead?", "9900", same=True)
    d.ask("Is Lark Light XL available for purchase right now?", "unavailable")


def test_inherited_filters_and_explicit_variant_price(pg, client):
    d = Desk(
        pg,
        client,
        """
        CREATE TABLE product_families(family_id int primary key, family_name text, gender text, category text, is_currently_supported bool);
        INSERT INTO product_families VALUES (1,'Weekend Collection','women','coat',true),
         (2,'Weekday Collection','men','coat',true), (3,'Trail Collection','men','coat',false);
        CREATE TABLE product_variants(variant_id int primary key, family_id int references product_families,
          variant_label text, fabric text,fit_type text,listed_size text, nominal_price numeric,effective_price numeric,is_supported bool);
        INSERT INTO product_variants VALUES (1,1,'Mango','cotton','slim','S',1200,1080,true),
         (2,2,'Saturn','wool','slim','XL',2000,1500,true),
         (3,2,'Solar','cotton','regular','S',1500,1300,true),
         (4,2,'Ice','wool','slim','L',1700,1580,false),
         (5,3,'Glacier','wool','slim','M',1800,1700,true);
    """,
    )
    d.ask(
        "I need a coat for men, slim fit, under 1800. Which one?",
        "Saturn",
        "1500",
        "XL",
        avoid=["Mango", "Solar", "Ice", "Glacier"],
    )
    d.ask("What is the price of Saturn?", "2000", "1500", "25%")
    d.ask("Aur iska fabric kya hai?", "wool", same=True)
    d.ask("I'm buying 2 Mango coats. Total kitna hua?", "2160")
    d.ask("Is Glacier available for new orders?", "unavailable")
    d.change("update product_families set is_currently_supported=null where family_id=3")
    d.deny("Is Glacier available for new orders?")
