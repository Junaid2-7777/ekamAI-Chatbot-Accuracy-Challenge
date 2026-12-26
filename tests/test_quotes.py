"""Historical price selection, explicit item options, units and location surcharges."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_dated_price_windows_and_adjustments(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table settings(as_of_date date, currency_code text);
        insert into settings values('2027-07-01','INR');
        create table products(sku text primary key,product_name text,category text,is_configurable bool,base_price numeric);
        insert into products values ('KT1','Daylight Cap','Hat',true,720),('KT2','Rain Hood','Hat',false,650);
        create table price_history(sku text references products,effective_from date,effective_to date,selling_price numeric);
        insert into price_history values('KT1','2027-05-09','2027-06-30',595),('KT1','2027-07-01',null,715);
        create table product_options(sku text references products,option_name text,option_value text,price_delta numeric);
        insert into product_options values('KT1','colour','Lilac',30),('KT1','colour','Azure',0),('KT1','brim','Wide',60);
        create table bundles(bundle_code text primary key,bundle_name text,bundle_price numeric,valid_from date,valid_to date);
        insert into bundles values('TY-3','City Duo',1200,'2027-06-20','2027-07-31');
        create table bundle_items(bundle_code text references bundles,sku text references products,quantity int);
        insert into bundle_items values('TY-3','KT1',1),('TY-3','KT2',2);
    """,
    )
    d.ask("What does Daylight Cap cost?", "715", avoid=["595"])
    d.ask("What did it cost on 30 June 2027?", "595", "30 jun", same=True)
    d.ask("What is its price now?", "715", same=True)
    d.ask("What's the base price of Daylight Cap?", "720", avoid=["715"])
    d.ask("Which is the cheapest hat?", "650", "hood", avoid=["cap"])
    d.ask("Which products are configurable?", "Cap", avoid=["Hood"])
    d.ask(
        "What colours are available for it?",
        "Lilac",
        "30",
        "Azure",
        "no extra",
        avoid=["Wide"],
        same=True,
    )
    d.ask("Which one costs more?", "Lilac", "30", avoid=["Azure"], same=True)
    d.ask("How much extra for the wide brim option on Daylight Cap?", "60")
    d.ask("What's included in City Duo and how much does it cost?", "1 × Daylight", "2 × Rain", "1200")
    d.change("UPDATE settings SET as_of_date='2027-06-30'")
    d.ask("Which is the cheapest hat?", "cap", "595", avoid=["hood"])
    d.change("INSERT INTO price_history VALUES('KT1','2027-06-30',null,685)")
    d.deny("Daylight Cap price?")
    d.deny("What is the cheapest hat?")
    d.change("DELETE FROM settings")
    d.deny("Price of Daylight Cap?")
    d.deny("What does City Duo cost?")


def test_decimal_units_and_location_markup(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table global_settings(default_currency text);
        insert into global_settings values('EUR');
        create table outlets(id int primary key, outlet_name text, surcharge_percent numeric,is_active bool);
        insert into outlets values(1,'Hill Road',8,true),(2,'West Cross',0,true),(3,'Sun Avenue',0,false);
        create table services(id text primary key,service_name text, billing_unit text,base_price numeric);
        insert into services values('S2','Wool Care','kg',80),('S3','Leather Buff','piece',12);
    """,
    )
    d.ask("Base price per kg of Wool Care?", "80 per kg")
    d.ask("How much for 2.5 kg of Wool Care at Hill Road including the surcharge?", "200", "8%", "216")
    d.ask("And just the surcharge?", "16", same=True)
    d.ask("Same order total at West Cross?", "200", "no surcharge", avoid=["216"], same=True)
    d.ask("How much for 750 g of Wool Care?", "60")
    d.ask("List the piece based services and their prices", "Leather", "12 per piece", avoid=["Wool"])
    d.ask("How much for 2 pieces of Leather Buff?", "24")
    d.deny("How much for 2 kg of Leather Buff?")
    d.deny("How much for 5 kg of Wool Care at Hill Tops?")
    d.deny("How much for 5 kg of Wool Care at Sun Avenue?")
    d.change("UPDATE outlets SET surcharge_percent=NULL WHERE id=1")
    d.deny("How much for 5 kg of Wool Care at Hill Road including the surcharge?")


def test_stock_across_both_replays_locations(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table branches(branch_code text primary key,branch_name text);
        create table products(sku text primary key,product_name text,price_inr numeric);
        create table branch_inventory(branch_code text references branches,sku text references products, quantity_on_hand int);
        insert into branches values('STR-1','Cedar'),('STR-2','Birch'),('STR-3','Oak');
        insert into products values('F-08','Gala',6);
        insert into branch_inventory values('STR-1','F-08',11),('STR-2','F-08',22),('STR-3','F-08',150);
    """,
    )
    d.ask("How many units of F-08 are in stock at STR-1?", "11")
    d.ask("What about at Birch?", "22", same=True)
    d.change("UPDATE branch_inventory SET quantity_on_hand=12 WHERE branch_code='STR-1'")
    d.ask("Total stock of this item across both?", "34", "12", "22", avoid=["150", "183"], same=True)
    d.ask(
        "Dono ko mila kar is item ka total stock kitna hai?",
        "34",
        "12",
        "22",
        avoid=["150", "184"],
        same=True,
    )
    d.ask("How many units of F-08 are in stock at Cedar?", "12")
    d.deny("What is the total stock across both?", same=True)
    d.ask("How many units of F-08 are in stock at STR-1?", "12")
    d.ask("STR-2 pe kya situation hai?", "Birch", "22", same=True)
    d.ask(
        "Dono milaake is item ka total stock kitna hai?",
        "34",
        "Cedar",
        "Birch",
        same=True,
        avoid=["Oak"],
    )
    d.ask("And in Oak?", "150", same=True)
    d.ask("Total stock across both stores?", "172", "22", "150", same=True, avoid=["Cedar", "184"])
    d.change("delete from branch_inventory where branch_code='STR-2'")
    d.deny("Total stock across both stores?", same=True)
    d.ask("What is the total stock of Gala at both Cedar and Oak?", "162", "150", "12", avoid=["Birch"])
    d.deny("What is the total stock of Gala at both Cedar and Narnia?")
    d.deny("What is the total stock of Gala across both branches?")
