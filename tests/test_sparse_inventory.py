import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_filter_before_ranking_rebind_and_partial_coverage(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table stores(site_code text primary key,store_name text,city text,is_active bool);
        insert into stores values ('BX','Brick Lane','Pune',true),('KW','King Way','Thane',true),('VN','Vista North','Jaipur',false);
        create table product_catalog(sku text primary key,model_name text,category text,nominal_price numeric,is_active bool);
        insert into product_catalog values ('A','Ash Mini','tent',2400,true),('B','Ash Twin','tent',3200,true),
          ('C','Birch Max','tent',5800,true),('D','Beech Mini','tent',1600,false),('E','Spruce','tent',2800,true);
        create table store_inventory(id serial primary key,site_code text references stores,
             sku text references product_catalog,stock_count int);
        insert into store_inventory(site_code,sku,stock_count) values
         ('BX','A',0),('KW','A',3), ('BX','B',7),('BX','D',4),('KW','C',10),('BX','C',5),('VN','E',30);
    """,
    )
    d.ask(
        "Which tents cost under 4000 rupees and are actually in stock somewhere?",
        "Ash Mini",
        "3",
        "King Way",
        "2400",
        "Ash Twin",
        "7",
        "Brick Lane",
        "3200",
        avoid=["Birch", "Beech", "30 in stock"],
    )
    d.ask("List all tents with prices", "Ash Mini", "Ash Twin", "Birch Max", "Spruce", avoid=["Beech"])
    d.ask(
        "Which of those are in stock in Pune?",
        "Ash Twin",
        "7",
        "Birch Max",
        "5",
        same=True,
        avoid=["Beech", "Spruce is out of stock"],
    )
    d.ask(
        "Ok and cheapest among them?",
        "Ash Twin",
        "3200",
        same=True,
        avoid=["Ash Mini", "Spruce", "Birch"],
    )
    d.ask("Is Ash Mini in stock in Pune?", "out of stock", "0 units")
    d.deny("How many Spruce tents are there in Thane?")
    d.deny("How many Ash Twin tents are in stock across all stores?")
    d.change("insert into store_inventory(site_code,sku,stock_count) values ('BX','E',2)")
    d.ask("Cheapest in-stock tent in Pune?", "Spruce", "2800", avoid=["Ash Mini", "Ash Twin"])
    d.change("insert into store_inventory(site_code,sku,stock_count) values ('BX','E',3)")
    d.deny("Cheapest in-stock tent in Pune?")


def test_unreserved_sellable_quantity_and_exact_available_field(pg, client):
    d = Desk(
        pg,
        client,
        """
       create table outlets(id text primary key,outlet_name text,city_name text);
       insert into outlets values ('CO','Cloud Point','Pune');
       create table products(sku text primary key,product_name text,price numeric);
       insert into products values ('L','Lumen',750),('H','Halo',600);
       create table stock_evidence(sku text references products,outlet_id text references outlets,
             on_hand_qty int, reserved_qty int, primary key(sku,outlet_id));
       insert into stock_evidence values ('L','CO',17,13),('H','CO',9,9);
    """,
    )
    d.ask(
        "How many Lumen are available at Cloud Point?",
        "4",
        "17",
        "13",
        "reserved",
        avoid=["17 available", "17 in stock"],
    )
    d.ask("Is Halo in stock in Pune?", "0", "9", "reserved", avoid=["9 available", "9 in stock"])
    d.change("update stock_evidence set reserved_qty=18 where sku='L'")
    d.deny("Is Lumen available at Cloud Point?")
    d.change("update stock_evidence set reserved_qty=null where sku='L'")
    d.deny("How many Lumen are available in Pune?")

    ready = Desk(
        pg,
        client,
        """
       create table stores(id text primary key,store_name text);
       insert into stores values ('X','Park View');
       create table products(sku text primary key,product_name text,price numeric);
       insert into products values ('L','Lumen',700);
       create table stock(sku text references products,store_id text references stores,
             available_qty int, reserved_qty int, primary key(sku,store_id));
       insert into stock values ('L','X',14,11);
    """,
    )
    ready.ask("Stock of Lumen at Park View?", "14 in stock", avoid=["3 in stock"])
