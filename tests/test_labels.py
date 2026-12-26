import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_next_size_retains_the_family_not_the_chosen_row(pg, client):
    d = Desk(
        pg,
        client,
        """
        CREATE TABLE product_families(id int PRIMARY KEY,family_name text);
        INSERT INTO product_families VALUES(1,'Aurora Carafe'),(2,'Slate Lunch Jar');
        CREATE TABLE product_variants(sku text PRIMARY KEY,family_id int REFERENCES product_families,
            variant_label text,litre_volume numeric,nominal_price numeric,effective_price numeric,is_supported bool);
        INSERT INTO product_variants VALUES ('AT',1,'1 litre carafe twin pack',1,450,410,true),
         ('AS',1,'750 ml carafe single',0.75,300,270,true),
         ('AP',1,'500 ml carafe single',0.5,280,255,false),
         ('SJ',2,'750 ml lunch jar single',0.75,500,490,true),
         ('SP',2,'400 ml lunch jar twin pack',0.4,610,590,true);
    """,
    )
    d.ask("What is the price of the 1 litre carafe twin pack?", "410")
    d.ask("And the 750ml one?", "carafe single", "270", avoid=["lunch", "410"], same=True)
    d.change("UPDATE product_variants SET effective_price=285 WHERE sku='AS'")
    d.ask("If I take two instead?", "570", same=True, avoid=["980", "820", "540"])
    d.deny("And the 400 ml one?", same=True)
    d.ask("Price of the 0.75 litre carafe?", "285")
    d.ask("and 500ml?", "unavailable", same=True)
    d.deny("How much is a 350 ml carafe?")
    d.deny("What about 750g Aurora Carafe?")
    d.change("UPDATE product_variants SET litre_volume=2.5 WHERE sku='AS'")
    d.deny("Price of the 750ml carafe?")


def test_short_qualifier_does_not_change_the_unit_of_measure(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table hubs(id integer primary key, hub_name text,city text);
        insert into hubs values (1,'Red Plaza','Kochi'),(2,'Old Quarter','Nagpur');
        create table product_variants(sku_code text primary key,hub_id int references hubs,product_name text,
          short_label text,pack_weight_g int,list_price numeric,effective_price numeric,stock_qty int,is_listed bool);
        insert into product_variants values ('S1',1,'Fieldstone Salt','Salt 500g',500,80,70,16,true),
         ('S2',1,'Fieldstone Salt','Salt 100g',100,20,18,20,true),
         ('S3',2,'Fieldstone Salt','Salt 100g',100,25,22,0,true),
         ('S4',1,'Coral Oil','Oil 500ml',500,250,240,15,true);
    """,
    )
    d.ask("Fieldstone Salt 500g price at Red Plaza?", "500g", "70", avoid=["100g"])
    d.ask("Aur 100g wala kitna hai?", "100g", "18", same=True, avoid=["500g"])
    d.ask("Is it in stock in Nagpur?", "out of stock", "Old Quarter", same=True)
    d.deny("Do you have Fieldstone Salt 500ml in Kochi?")
    d.ask("What is the price of 0.5 litres of Coral Oil in Kochi?", "240", "500ml")
    d.deny("What is the price of Coral Oil 500g?")
    d.deny("What about 650ml of Coral Oil?")
    d.ask(
        "If I buy 3 packs of Fieldstone Salt 100g in Kochi what is the total?",
        "54",
        avoid=["210", "22 each"],
    )


def test_grammage_and_sheet_count_are_independent(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table product_variants(variant_sku text primary key,family_name text,variant_label text,
            unit_name text, list_price_inr numeric,is_sellable bool);
        insert into product_variants values ('LS-30','Linen Outline Paper','180 gsm 30 sheets','pack',450,true),
         ('LS-20','Linen Outline Paper','220 gsm 20 sheets','pack',540,true),
         ('CS-30','Cotton Drawing Paper','220 gsm 30 sheets','pack',780,true);
        """,
    )
    d.ask(
        "Do you have the 180 gsm Outline Paper, and how many sheets in a pack?",
        "180 gsm",
        "30 sheets",
        "450",
        avoid=["540"],
    )
    d.ask(
        "And the 220 gsm one, kitne sheets?", "20 sheets", "540", avoid=["780", "30 sheets"], same=True
    )
    d.deny("How much is 220 gsm 30 sheets of Outline Paper?")
    d.ask("I'm buying 3 packs of 180 gsm Outline Paper. Total?", "1350")
    d.deny("Price of the 120gsm Outline Paper?")
