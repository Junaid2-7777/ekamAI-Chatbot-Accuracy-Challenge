"""The leading noun can also be part of the ID. Never query a shorter reference."""

import pytest

from evaluation.desk import Desk
from support.dialogue import EMPTY
from support.language import parse
from support.records import references


@pytest.mark.parametrize(
    "ask,code",
    [
        ("What did I pay on BILL88?", "BILL88"),
        ("My job-82 was late.", "job-82"),
        ("Status for payment-CH42?", "payment-CH42"),
        ("Is order_0225 shipped?", "order_0225"),
        ("Track order123456", "order123456"),
        ("What's the status of Loan/042-00?", "Loan/042-00"),
        ("Status of ORDER-0225", "ORDER-0225"),
        ("Order Order-0225", "Order-0225"),
        ("Job code: JOB-0015", "JOB-0015"),
        ("order id 00225", "00225"),
        ("order: 323", "323"),
        ("Appointment number #24", "24"),
        ("receipt no. 21", "21"),
        ("Status for job 560", "560"),
    ],
)
def test_user_reference_spelling(ask, code):
    assert references(parse(ask, EMPTY)) == (code,)


@pytest.mark.postgres
def test_colliding_numeric_suffix(pg, client):
    d = Desk(
        pg,
        client,
        """
       create table orders(order_ref text primary key,order_status text,total_amount numeric);
       insert into orders values
       ('ORDER-600','processing',720),('600','returned',135), ('Order_600','cancelled',509),
       ('ORDER600','delivered',619), ('6001','not_found',80);
       """,
    )
    d.ask("Status of ORDER-600?", "processing", avoid=["returned"])
    d.ask("Total for ORDER-600?", "720", avoid=["135"])
    d.ask("Status of order 600?", "returned", avoid=["processing"])
    d.ask("What is the total of Order_600?", "509", avoid=["135"])
    d.ask("Status on ORDER600?", "delivered", avoid=["returned"])
    d.deny("What is the amount on ORDER-6001?", same=True)
    d.deny("And the total?", same=True)
    d.deny("Status of order-600?", same=True)


@pytest.mark.postgres
def test_business_reference_excludes_private_notes_and_promo_codes(pg, client):
    d = Desk(
        pg,
        client,
        """
      create table bookings(booking_ref text primary key, status text, special_requests text, referral_code text,referrer_no int,transferred_from text);
      insert into bookings values ('BOK-510','accepted','REQUEST_CANARY','AFF-505',12345,'BOK-308');
    """,
    )
    d.ask("Status of booking BOK-510?", "accepted", avoid=["CANARY", "12345", "AFF", "308"])
    d.deny("What was my special request on booking BOK-510?")
    d.deny("Which referral code was used on booking BOK-510?")
    d.deny("What is the status of booking AFF-505?")
    d.deny("What is the status of booking 12345?")
    d.deny("Status of booking BOK-308?")


@pytest.mark.postgres
def test_total_less_discount_binds_exact_record_without_noun(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table bookings(booking_code text primary key, total_amount numeric,discount_amount numeric,currency text);
    insert into bookings values ('ZB-2032-00159',2240,80,'INR'),('ZB-2032-159',450,0,'INR');
    """,
    )
    d.ask("For ZB-2032-00159, what is the total amount minus discount?", "2160", avoid=["450"])
    d.deny("For ZB-2032-0159, total minus discount?")
