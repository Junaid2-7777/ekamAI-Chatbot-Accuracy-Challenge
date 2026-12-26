"""A title can be available in multiple languages at different prices."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
create table business_settings(currency_code text,as_of_date date,timezone_name text,free_shipping_threshold numeric);
insert into business_settings values('INR','2026-04-18','Asia/Kolkata',1750);
create table stores(store_id int primary key,store_name text,city text,is_active bool,holds_events bool);
insert into stores values (1,'Upper Walk','Pune',true,false),(2,'East Arcade','Chennai',true,true),
   (3,'Harbour Steps','Kochi',false,true);
create table product_families(family_id int primary key,family_name text,min_age int,max_players int,is_active bool);
insert into product_families values
   (1,'River Race',9,6,true),(2,'Harvest Moon',13,2,true),(3,'Peninsula Trails',12,4,true),
   (4,'Fog Town',8,7,false);
create table editions(edition_id int primary key,family_id int references product_families,edition_label text,
     language_code text,pack_type text,list_price numeric,is_supported bool);
insert into editions values
   (31,1,'Standard','en','boxed',1199,true),(32,1,'Standard','te','boxed',1350,true),
   (33,1,'Deluxe','en','boxed',2350,true),(34,1,'Standard','ta','boxed',1100,false),
   (35,2,'Standard','en','boxed',790,true),(36,2,'Deluxe','hi','boxed',1820,true),
   (37,3,'Deluxe','en','boxed',2750,true),(38,3,'Standard','hi','boxed',1700,true),
   (39,4,'Standard','en','boxed',800,true);
create table stock_levels(stock_id int primary key,store_id int references stores,edition_id int references editions,on_hand int);
insert into stock_levels values (1,1,36,8),(2,2,36,1),(3,2,33,5),(4,2,34,0);
create table promotions(promo_code text primary key,edition_id int references editions,discount_pct numeric,
    effective_from date,effective_to date,is_active bool,min_qty int);
insert into promotions values
   ('RUN-DUO-12',33,12,'2026-04-01','2026-05-01',true,2),
   ('RIV-ENG-20',31,20,'2026-04-01','2026-05-01',true,1),
   ('OLD-50',33,50,'2026-03-01','2026-04-17',true,1),
   ('VOID-25',33,25,'2026-03-01','2026-04-18',false,1);
create table support_policies(rule_id int primary key,topic text,rule_text text,applies_to text,is_active bool);
insert into support_policies values
   (1,'Shipping','Orders of INR 1750 or more ship free within the home state.','online_orders',true);
"""


def test_named_title_edition_and_store(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Pune store mein event hold karte hain?", "upper walk", "does not host")
    d.ask("Pune store mein event ho sakta hai kya?", "Upper Walk", "does not host")
    d.ask("क्या Chennai store में event conduct होते हैं?", "East Arcade", "hosts")
    d.deny("What events are on today at Chennai store?")
    d.ask("Which stores host events?", "East Arcade", avoid=("Upper", "Harbour"))
    d.ask("Price of River Race Deluxe?", "2350", "english")
    d.ask("And Telugu Standard?", "1350", "telugu", avoid=("2350", "1199"), same=True)
    d.ask("Price for 3 copies of River Race Standard in English please", "3597")
    d.ask("River Race Standard English ki 3 copies ka price bata do.", "3597")
    d.ask("River Race Standard English की दो copies का price कितना है?", "2398")
    d.ask("Is River Race Standard in Tamil available in any store?", "Tamil", "unavailable")
    d.deny("Price of River Race Standard in Swedish?")
    d.deny("When will the next batch of River Race Deluxe arrive in Chennai?")
    d.deny("Can you order 3 copies of River Race Standard in English?")


def test_edition_ranking_and_players(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "I want a boxed game for 4 players under 2000 rupees. What do you have?",
        "River Race",
        "1199",
        "1350",
        "Peninsula Trails",
        "1700",
        avoid=("Harvest Moon", "Fog Town", "1100", "2350"),
    )
    d.ask(
        "List all supported Deluxe games under 2750.",
        "River Race",
        "Harvest Moon",
        avoid=("Peninsula", "Standard"),
    )
    d.ask("Saste wala?", "Harvest Moon", "1820", avoid=("River",), same=True)
    d.ask("Is it in Chennai?", "1 in stock", "east arcade", same=True)
    d.ask("What is the minimum age for River Race Deluxe?", "9")
    d.ask("How many players for Peninsula Trails Standard?", "4")
    d.deny("Which boxed games are suitable for 14 players under 2000 rupees?")
    d.deny("How many copies of River Race Deluxe are on the next shipment?")


def test_named_promotion_must_cover_this_edition(pg, client):
    d = Desk(pg, client, DDL)

    def quote():
        d.ask("Price for 2 copies of River Race Deluxe?", "4700")

    quote()
    d.ask("If I use RUN-DUO-12 code?", "12%", "564", "4136", same=True)
    d.ask(
        "What if I buy 1,801 rupees worth of stuff?", "meets", "home state", "online orders", same=True
    )
    quote()
    d.ask("If I use RIV-ENG-20 code?", "does not apply", same=True)
    d.ask("If I use OLD-50 code?", "not currently active", same=True)
    d.ask("If I use VOID-25 code?", "not currently active", same=True)
    d.deny("If I use RUN-DUO-99 code?", same=True)
    d.ask("Price for River Race Deluxe?", "2350")
    d.ask("If I use RUN-DUO-12 code?", "requires at least 2", "1", same=True)
    quote()
    d.change("update editions set list_price=2200 where edition_id=33")
    d.ask("If I use RUN-DUO-12 code?", "4400", "3872", avoid=("4136",), same=True)
    quote_changed = d.ask("Price for 2 copies of River Race Deluxe?", "4400")
    assert "discount" not in quote_changed
    d.deny("If I use RUN-DUO-12 with VOID-25 code?", same=True)
