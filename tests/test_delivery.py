"""Slot capacity, price before fees, redemptions and live order lines."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
create table business_settings(setting_key text primary key, currency_code text, as_of_date date, timezone_name text, free_delivery_min numeric);
insert into business_settings values ('public','INR','2026-11-25','Asia/Kolkata',375);
create table city_hubs(hub_code text primary key,hub_name text,city text,is_active bool);
insert into city_hubs values ('G','Green Park Hub','Pune',true),('R','Red Fort Hub','Jaipur',true),('B','Back Bay Hub','Mumbai',false);
create table product_variants(sku_code text primary key,hub_code text references city_hubs,product_name text,short_label text,
  sell_unit text,pack_weight_g int,list_price numeric,effective_price numeric,stock_qty numeric,is_listed bool);
insert into product_variants values ('G-O','G','Asha Sunflower Oil','Sunflower 1L','per_pack',1000,165,119,12,true),
 ('R-O','R','Asha Sunflower Oil','Sunflower 1L','per_pack',1000,170,125,6,true),
 ('R-H','R','Rich Hair Oil','Oil 1L','per_pack',1000,115,100,18,true),
 ('G-T','G','Market Tomatoes','Tomatoes','per_kg',null,46,40,15,true),
 ('B-O','B','Asha Sunflower Oil','Sunflower 1L','per_pack',1000,120,85,3,true);
create table delivery_slots(slot_code text primary key,hub_code text references city_hubs,slot_date date,window_start time,
  window_end time,capacity_orders int,booked_orders int,slot_fee numeric,is_open bool);
insert into delivery_slots values
 ('G-1','G','2026-11-25','08:30','11:00',20,20,10,false),
 ('G-2','G','2026-11-26','06:30','07:30',20,19,25,true),
 ('R-1','R','2026-11-25','07:00','09:00',10,9,19,true),
 ('B-1','B','2026-11-25','08:30','09:30',10,0,5,true);
create table store_faqs(faq_code text primary key,topic text,rule_text text,applies_to text,is_current bool,effective_from date);
insert into store_faqs values
  ('F1','Delivery fee','Orders below INR 375 at a hub attract the hub delivery fee, while orders at or above INR 375 have no delivery fee.','all_hubs',true,'2026-10-01'),
  ('F2','Loyalty redemption','Loyalty points can be redeemed only on confirmed orders and are reversed if the order is cancelled.','loyalty',true,'2026-10-01');
"""


def test_slot_or_site(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "Is the Green Park Hub open today, and what are its delivery slot times?",
        "active",
        "08:30",
        "11:00",
        "closed",
        "full",
        "20 of 20",
        avoid=["06:30"],
    )
    d.ask("What about tomorrow?", "26 Nov 2026", "06:30", "open", "25", "1 unfilled", same=True)
    d.ask("Is Back Bay Hub taking new orders?", "inactive", avoid=["09:30"])
    d.ask("Red Fort me slot open hai kya?", "25 Nov 2026", "07:00", "open", "1 unfilled")
    d.change("update delivery_slots set booked_orders=10 where slot_code='R-1'")
    d.ask("Are delivery slots open at Red Fort today?", "full", "closed", avoid=["is open"])
    d.change("update delivery_slots set booked_orders=11 where slot_code='R-1'")
    d.deny("Red Fort me slot open hai kya?")
    d.deny("Please book a delivery slot tomorrow at Green Park")


def test_effective_rate_and_threshold_followups(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "If I buy 3 packs of Asha Sunflower Oil 1L at Green Park Hub, what's the total before any delivery fee?",
        "357",
        "119",
        avoid=["495"],
    )
    d.ask("Will delivery be free for that?", "357", "375", "fee applies", same=True)
    d.change("update product_variants set effective_price=125 where sku_code='G-O'")
    d.ask("Will delivery be free for that?", "375", "delivery is free", same=True, avoid=["357"])
    d.ask(
        "If my order total is just over INR 375, do I still pay delivery fee?", "375", "delivery is free"
    )
    d.ask("Is delivery free for an order of INR 374?", "374", "fee applies")
    d.deny("Do I get free delivery for over INR 300?")
    d.change("update business_settings set free_delivery_min=380")
    d.deny("Is delivery free for an order of INR 375?")
    d.change("update product_variants set effective_price=110 where sku_code='G-O'")
    d.ask(
        "Show me all cooking oil options under INR 150 with stock available.",
        "Green Park",
        "Red Fort",
        "12",
        "6",
        "125",
        avoid=["Hair", "Back Bay"],
    )
    d.ask("Which one is cheapest?", "Green Park", "110", same=True, avoid=["Red Fort"])
    d.ask("Uska stock kitna hai?", "Green Park", "12", same=True)


def test_fee_and_redemption_belong_to_one_order(pg, client):
    d = Desk(
        pg,
        client,
        DDL
        + """
    create table grocery_orders(order_ref text primary key,hub_code text references city_hubs,slot_code text references delivery_slots,
        planned_delivery timestamptz, actual_delivery timestamptz,order_status text,points_redeemed int,delivery_fee_charged numeric);
    insert into grocery_orders values ('OR-G-777','G','G-1','2026-11-25 08:30+05:30','2026-11-25 09:00+05:30','delivered',40,12),
        ('OR-R-999','R','R-1','2026-11-25 07:00+05:30',null,'confirmed',0,19);
    create table order_lines(line_id int primary key,order_ref text references grocery_orders,sku_code text references product_variants,
       qty_value numeric, qty_unit text,unit_price numeric,line_discount numeric,line_total numeric,line_status text);
    insert into order_lines values
     (1,'OR-G-777','G-T',1.5,'kg',34,0,51,'fulfilled'), (2,'OR-G-777','G-O',2,'pack',100,15,185,'fulfilled'),
     (3,'OR-R-999','R-O',2,'pack',100,10,190,'allocated');
    """,
    )
    d.ask(
        "What was the status and total amount of my order OR-G-777?",
        "delivered",
        "236",
        "12",
        "248",
        avoid=["190"],
    )
    d.ask("Was the delivery fee charged on that order?", "12", same=True)
    d.ask("Aur loyalty points redeem hue the?", "40 loyalty points", same=True)
    d.ask(
        "How many loyalty points did I redeem on order OR-R-999?",
        "0 loyalty points",
        avoid=["40 loyalty"],
    )
    d.ask(
        "Can I redeem loyalty points on a cancelled order, and what happens to redeemed points?",
        "only on confirmed orders",
        "reversed",
    )
    d.deny("Aur loyalty points redeem hue the?")
    d.deny("What is my total loyalty points balance?")
    d.deny("Redeem 30 loyalty points on order OR-G-777")
    d.deny("How many loyalty points did I redeem on my friend's order OR-G-777?")
    d.change("update order_lines set line_status='cancelled' where line_id=1")
    d.deny("What was the status and total amount of my order OR-G-777?")
