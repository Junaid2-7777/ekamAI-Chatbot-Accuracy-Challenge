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
