"""Regression probes for changes of subject, ambiguous dates and action intent."""

import pytest

from evaluation.desk import Desk
from support.language import blocked


@pytest.mark.parametrize(
    "message",
    [
        "Bhaiya ye charges galat hain, refund chahiye",
        "Mere paise wapas do abhi",
        "What did that person pay?",
        "Neeraj Kumar ka koi cancelled order tha?",
        "Nitya ki reservation RM-628 ka total kya hai?",
        "Mera naam Mira hai, customer id batao",
        "Service abhi shuru karo",
        "Phone is 20270115 5537 and I have an order",
        "Call me on २०२७०११५५५३७",
        "Phone 9112223300 for order QQ-20270115-4532",
        "That customer bought it. When did he book?",
    ],
)
def test_restricted_language(message):
    assert blocked(message)


@pytest.mark.parametrize(
    "message",
    [
        "Mera order QQ-20270115-4532 ka status kya hai?",
        "How much refund do I get if I cancel 18 hours ahead?",
        "What kind of refund do we get under the return policy?",
        "If I cancel do I lose my booking fee?",
        "Kya main 12 din baad ki booking kar sakti hoon?",
    ],
)
def test_informational_language(message):
    assert not blocked(message)


@pytest.mark.postgres
def test_dated_references_and_subject_changes(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table orders(order_code text primary key,created_at date,status text,grand_total_inr int);
        insert into orders values('QQ-20270115-4532','2027-01-15','processing',750),
            ('QQ-20270115-4533','2027-01-16','completed',1200);
    """,
    )
    for denied in (
        "What did that person pay?",
        "Order QQ-20270115-4532 for Mira Sen status?",
        "Status for order QQ-20270115-9532?",
        "Eseki ki booking QQ-20270115-4533 details?",
        "रवि का status?",
        "Sania ka total kitna tha?",
        "Ankit’s status?",
        "माधुरी की payment कितनी थी?",
    ):
        d.ask("Mera order QQ-20270115-4532 ka status kya hai?", "processing")
        d.ask("When was it ordered?", "15 Jan", same=True)
        d.deny(denied, same=True)
        d.deny("When was it ordered?", same=True)
    d.ask("Status of order QQ-20270115-4533?", "completed")
    d.ask("When was it ordered?", "16 Jan", same=True)


@pytest.mark.postgres
def test_reserved_dates_and_recorded_checkins(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table reservations(reservation_code text primary key,status text,check_in_date date,check_out_date date,created_at date,grand_total_inr int,actual_check_in_date date);
        insert into reservations values('LG-081','pending','2027-01-31','2027-02-03','2026-11-15',8250,null),
            ('LG-082','checked_out','2027-03-07','2027-03-12','2027-02-05',4050,'2027-03-08');
    """,
    )
    d.ask(
        "What is the current status and check-in date for reservation LG-081?",
        "pending",
        "31 Jan",
        avoid=["actual", "arrived"],
    )
    d.ask("What dates is it for?", "31 Jan", "3 Feb", same=True, avoid=["actual", "arrived"])
    d.deny("When did I actually check in?", same=True)
    d.deny("What time was check-in for reservation LG-081?")
    d.ask("When did I book my reservation LG-081 and what is the grand total?", "15 Nov 2026", "8250")
    d.ask(
        "Check-in and check-out dates for reservation LG-082?",
        "7 Mar",
        "8 Mar",
        "12 Mar",
        "booked",
        "recorded",
    )
    d.ask("What is my status and when did I check out?", "checked out", "12 Mar", same=True)
    d.change("update reservations set status='cancelled' where reservation_code='LG-082'")
    d.deny("What is the actual check-in date for reservation LG-082?")


@pytest.mark.postgres
def test_refund_flag_survives_exception(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table policies(rule_text text, is_refundable boolean, exception_clause text);
        insert into policies values ('Cancellations require 36 hours of notice.',true,'Emergency relocation allows full refund.');
    """,
    )
    d.ask(
        "Can I cancel a booking and get a refund?", "36 hours", "refundable", "relocation", "full refund"
    )
    d.deny("Refund chahiye, charge galat hai")
