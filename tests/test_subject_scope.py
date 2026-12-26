"""An appointment is never proof of delivery. A payment is never attendance."""

import pytest

from evaluation.desk import Desk
from support.language import blocked


@pytest.mark.parametrize(
    "q",
    [
        "Kavya Dutt ka workshop booking JK-113 kya scheduled hai aur kab?",
        "Imaan ali ke paas koi cancelled order hai?",
        "will roy ka service appointment J3382 kab hai?",
        "Rina ne last month kaunsi booking cancel ki thi?",
        "arjun ke paas koi tour reservation hai kya?",
        "Venu Jo ki care booking K9-92 ka status?",
    ],
)
def test_possessive_with_an_intervening_word(q):
    assert blocked(q)


_SQL = """
 create table business_settings(timezone_name text,currency_code text);
 insert into business_settings values ('Asia/Kolkata','INR');
 create table workshop_bookings(booking_code text primary key,service_type text,scheduled_for timestamptz,
 completed_at timestamptz,booking_status text,internal_notes text);
 insert into workshop_bookings values
 ('JK-113','Refitting','2026-06-20 09:00Z',null,'scheduled','CANARY'),
 ('JK-114','Polishing','2026-06-20 10:00Z','2026-06-20 11:15Z','completed','CANARY');
 create table payments(payment_ref text primary key,booking_code text references workshop_bookings,
 payment_status text,amount_received numeric,paid_on date);
 insert into payments values('ZZ-79','JK-113','captured',790,'2026-04-05');
 create table facility_rules(rule_id text primary key,topic text,rule_text text,is_enforced boolean);
 insert into facility_rules values
 ('U2','Packed food','Outside food is allowed in the garden but not inside the hall.',true),
 ('U3','Access','A reserved ramp is available for mobility assistance.',false);
"""


@pytest.mark.postgres
def test_mixed_subjects(pg, client):
    d = Desk(pg, client, _SQL)
    d.ask(
        "What is the status of my booking JK-113?",
        "scheduled",
        "14:30",
        avoid=["deliver", "shipped", "completed"],
    )
    d.ask("When was it scheduled?", "14:30", "20 Jun", same=True, avoid=["deliver"])
    d.deny("Was Kavya Dutt ka workshop booking JK-113 completed?", same=True)
    d.deny("When was it scheduled?", same=True)
    d.ask("What is the status of booking JK-114?", "completed", "16:45", avoid=["deliver", "arrived"])
    d.ask("How much did I pay for booking JK-113?", "790")
    d.deny(
        "Mera payment JK-113 ke liye hua tha. I was stuck in traffic. How late was I and do I qualify for a reschedule?"
    )
    d.deny(
        "Is there a student discount for teams visiting in May? I heard there's an offer but I am not sure of the rules."
    )
    d.deny("Is a reserved ramp available for mobility assistance?")
    d.ask("What is your outside food policy?", "garden", "hall")
