"""Monetary independence of line items, enrollment fees and cash movements."""

import pytest

from evaluation.desk import Desk
from tests.test_tickets import _GATE

pytestmark = pytest.mark.postgres

_VISIT = (
    _GATE
    + """
    create table visit_bookings(booking_id text primary key, visit_date date, slot_time time, adult_count int,
       child_count int,booking_status text, advance_paid_cents int, notes text);
    insert into visit_bookings values
      ('NV-6401','2027-06-02','08:15',4,1,'confirmed',2000,'CANARY'),
      ('NV-6402','2027-05-31','15:35',3,0,'cancelled',0,'CANARY'),
      ('NV-6403','2027-05-31','15:35',8,1,'confirmed',50000,'CANARY');
    create table booking_lines(line_id serial primary key,booking_id text references visit_bookings,
        product_id text references ticket_products, quantity int,line_unit_price_cents int, line_discount_cents int, line_status text);
    insert into booking_lines(booking_id,product_id,quantity,line_unit_price_cents,line_discount_cents,line_status) values
      ('NV-6401','X48',2,1200,0,'confirmed'),
      ('NV-6401','Y17',3,1700,100,'confirmed'),
      ('NV-6403','X48',8,9500,300,'confirmed');
    create table activity_sessions(session_id text primary key,activity_id text references activities,session_start timestamp,
      seat_capacity int, seats_booked int,session_state text);
    insert into activity_sessions values
      ('A26','J78','2027-06-02 09:00',15,12,'scheduled'),
      ('A27','L90','2027-06-02 11:00',12,6,'full');
    create table session_enrolments(enrolment_code text primary key,booking_id text references visit_bookings,
       session_id text references activity_sessions, participant_count int, enrolment_fee_cents int, enrolment_status text);
    insert into session_enrolments values
      ('E27','NV-6401','A27',3,2500,'confirmed'),('E26','NV-6401','A26',5,2500,'confirmed'),
      ('E25','NV-6403','A26',8,90000,'confirmed');
    create table payments(payment_id text primary key,booking_id text references visit_bookings,
       amount_received_cents int,payment_mode text,paid_on date,payment_status text);
    insert into payments values
      ('K801','NV-6401',2000,'cash','2027-05-20','captured'),
      ('K802','NV-6401',2000,'card','2027-05-21','captured'),
      ('K803','NV-6401',2100,'card','2027-05-21','failed'),
      ('K804','NV-6402',0,'cash','2027-04-22','voided'),
      ('K805','NV-6403',50000,'cash','2027-04-22','captured');
"""
)

_CART = """
    create table store_settings(currency_code text);
    insert into store_settings values ('INR');
    create table products(sku text primary key, product_name text, price numeric);
    insert into products values ('X-22','Rope Roll',50),('X-23','Nails',100);
    create table orders(order_ref text primary key, order_status text,delivery_fee_paise int,order_total_paise int);
    insert into orders values ('OR-0672','completed',1575,13575),('OR-0673','delivered',2500,3000);
    create table order_items(line_id serial primary key,order_ref text references orders,sku text references products,
        quantity int, unit_price_paise int,line_discount_paise int,item_status text,line_total_paise int);
    insert into order_items(order_ref, sku,quantity,unit_price_paise,line_discount_paise,item_status,line_total_paise) values
      ('OR-0672','X-22',3,3000,1000,'fulfilled',8000), ('OR-0672','X-23',2,2000,0,'fulfilled',4000),
      ('OR-0673','X-22',1,500,0,'fulfilled',500);
"""


def test_reconcile_items_advance_and_enrolments(pg, client):
    d = Desk(pg, client, _VISIT)
    d.ask(
        "What was included in my booking NV-6401 and what was the total?",
        "8:15",
        "4 adults",
        "1 child",
        "Plus Pass",
        "€1",
        "€50",
        "€74",
        "Fishing with Nets",
        "Cloud Maze",
        "€25",
        "€124",
        "advance paid €20",
        avoid=["900", "€500"],
    )
    d.ask("And the status and advance paid?", "confirmed", "€20", "€40", same=True, avoid=["61", "21"])
    d.ask("Total admission cost after discount on booking NV-6401?", "€74", avoid=["124", "€40"])
    d.change(
        "update ticket_products set price_cents=999; update booking_lines set line_unit_price_cents=1575 where booking_id='NV-6401' and product_id='X48';"
    )
    d.ask(
        "Booking NV-6401 ka admission total aur enrollment fee alag se?",
        "€81.5",
        "€50",
        "€131.5",
        avoid=["€9.99", "€124", "€74", "€500"],
    )
    d.ask(
        "What is the cheapest entry for 2 adults and 1 child under 7?",
        "€19.98",
        "Adult Entry",
        same=True,
        avoid=["NV-6401"],
    )
    d.deny("Total admission after discount for 6 Plus Passes on booking NV-6401?")
    d.deny("How much was admission for the Historic Entry ticket on booking NV-6401?")
    d.deny("What was the admission and tax for NV-6401?")
    d.ask(
        "Booking NV-6403 mein 8 Adult Entry tickets ka admission cost after discount?",
        "€757",
        avoid=["€74", "€9.99"],
    )
    d.change("update session_enrolments set enrolment_status='cancelled' where enrolment_code='E27'")
    d.deny("What was the enrollment fee for booking NV-6401?")
    d.ask("Total admission cost after discounts on NV-6401?", "€81.5")
    d.change("update booking_lines set line_discount_cents=null where booking_id='NV-6401'")
    d.deny("Total admission cost after discount for booking NV-6401?")
    d.deny("Total admission cost for booking NV-6400?")


def test_void_not_processed_refund(pg, client):
    d = Desk(pg, client, _VISIT)
    d.ask(
        "Booking NV-6402 was cancelled. How much did I pay?",
        "cancelled",
        "€0",
        "voided",
        "31 May",
        "15:35",
    )
    d.ask("Booking NV-6402 kya tha aur kya refund process hua?", "voided", "no processed refund", "€0")
    d.change("update payments set amount_received_cents=3000 where booking_id='NV-6402'")
    d.deny("Booking NV-6402 kya tha aur kya refund process hua?")
    d.deny("How much did I pay on cancelled booking NV-6402?")
    d.change("update payments set payment_status='captured' where booking_id='NV-6402'")
    d.deny("Booking NV-6402 kya tha aur kya refund process hua?")
    d.change("update visit_bookings set advance_paid_cents=8800 where booking_id='NV-6401'")
    d.deny("Booking NV-6401 status and advance paid?")


def test_cost_after_line_discount_and_delivery(pg, client):
    d = Desk(pg, client, _CART)
    d.ask(
        "Order OR-0672 ka total item cost including discounts but excluding delivery fee?",
        "Rope Roll",
        "Nails",
        "₹80",
        "₹120",
        "₹15.75",
        avoid=["135.75", "₹100"],
    )
    d.ask("And what is the total with delivery?", "₹135.75", same=True)
    d.deny("Order OR-0672 total including delivery and gift wrapping?")
    d.ask("Order OR-0673 total including delivery?", "₹30", avoid=["₹135.75"])
    d.change("update orders set order_total_paise=19999 where order_ref='OR-0672'")
    d.deny("Order OR-0672 total including delivery fee?")
    d.change(
        "update orders set order_total_paise=13575;update order_items set line_total_paise=555 where sku='X-23'"
    )
    d.deny("Order OR-0672 total including delivery fee?")
    d.change("update order_items set line_total_paise=4000,item_status='cancelled' where sku='X-23'")
    d.deny("Order OR-0672 total including delivery fee?")
    d.deny("What is the total for OR-0672 including delivery and gift wrapping?")
