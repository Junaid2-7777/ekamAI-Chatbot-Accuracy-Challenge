"""Dated seats, comparison prices and a separate historical fee."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
 create table site_settings(currency_code text,timezone text,as_of_date date);
 insert into site_settings values('INR','Asia/Kolkata','2025-07-14');
 create table event_catalog(event_id text primary key,title text,venue_city text,category text);
 insert into event_catalog values
 ('EV-3','Speed Race 500','Kochi','Outdoor'),('EV-1','Hills Reunion','Chennai','Music'),('EV-2','Hills Theatre','Chennai','Drama');
 create table ticket_classes(tier_id text primary key,event_id text references event_catalog,class_name text,weekday_rate numeric,weekend_rate numeric);
 insert into ticket_classes values
 ('CL-1','EV-1','Gold',550,850),('CL-2','EV-1','Standard',450,650),
 ('CL-3','EV-2','Premium',900,950),('CL-4','EV-3','General',200,290),('CL-5','EV-3','VIP Box',1500,1900);
 create table seat_inventory(seat_code text primary key,tier_id text references ticket_classes,event_date date,is_available boolean);
 insert into seat_inventory values
 ('S-801','CL-1','2025-07-18',false), ('S-802','CL-1','2025-07-18',true),
 ('S-450','CL-2','2025-07-19',true),('S-951','CL-3','2025-07-18',false),
 ('S-291','CL-4','2025-07-18',true),('S-901','CL-5','2025-07-19',true);
 create table bookings(booking_ref text primary key,seat_code text references seat_inventory,planned_start timestamptz,actual_start timestamptz,total_paid numeric,status text);
 insert into bookings values
 ('AA-205','S-801','2025-07-18 04:00Z','2025-07-18 04:25Z',650,'completed'),
 ('AA-318','S-951','2025-07-18 04:00Z','2025-07-18 04:00Z',900,'completed');
 create table reschedule_logs(log_id text primary key,booking_ref text references bookings,old_date date,new_date date,fee_charged numeric);
 insert into reschedule_logs values ('AA-1','AA-205','2025-07-14','2025-07-18',140);
 create table policy_faq(rule_name text,description text,is_strict bool);
 insert into policy_faq values('Reschedule Window','Changes allowed up to 32 hours before event start.',true), ('Refund Policy','Refunds are not issued within 14 hours of the event.',true), ('VIP Access','VIP seats come with free parking.',false);
"""


def test_account_change_and_current_rates_are_independent(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("What was the total paid and status for booking AA-205?", "650", "completed")
    d.ask(
        "Was there any reschedule on it, and if so what was the fee?",
        "14 Jul",
        "18 Jul",
        "140",
        same=True,
        avoid=["650", "900"],
    )
    d.ask(
        "What was the actual start time compared to planned?",
        "09:30",
        "09:55",
        "25 minutes late",
        same=True,
    )
    d.ask("Any reschedule fee for booking AA-318?", "no rescheduling", avoid=["140"])
    d.ask("Actual start compared to planned?", "on time", same=True)
    d.change("update reschedule_logs set fee_charged=null")
    d.deny("What reschedule fee was recorded for booking AA-205?")
    d.deny("Can you reschedule my booking AA-205?")
    d.deny("Was there any reschedule on it, and if so what fee?", same=True)


def test_public_change_window_and_explicit_arithmetic(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "Can I reschedule my ticket within 24 hours of the event?",
        "no",
        "32 hours",
        avoid=["14 hours", "parking"],
    )
    d.ask("Can I reschedule my ticket exactly 32 hours before the event?", "32 hours", avoid=["No,"])
    d.ask(
        "I paid 1,200 for a Gold seat on 18 July and also got charged a 220 rescheduling fee. What's my total outlay?",
        "1200",
        "220",
        "1420",
        "you gave",
    )
    d.deny("I paid 800 USD and got charged an extra 50 EUR change fee. What is the total?")
    d.deny("I paid 800 and got charged an extra 50 change fee. What's the total with tax?")
    d.deny("Please reschedule my ticket")


def test_ticket_price_cards_and_mixed_counts(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("What city is Hills Theatre in?", "Chennai", "Hills Theatre")
    d.ask("Which classes does it offer?", "Premium", same=True, avoid=["Gold"])
    d.ask("Gold class weekend rate for Hills Reunion?", "850", avoid=["Premium", "650"])
    d.ask("and weekday for the same class?", "550", same=True)
    d.ask(
        "I bought two General tickets for Speed Race 500 on a weekday. What's the total?", "400", "200"
    )
    d.ask(
        "What if it were weekend instead, how much more would I pay total?",
        "580",
        "180",
        "more",
        same=True,
    )
    d.change("update ticket_classes set weekday_rate=210 where tier_id='CL-4'")
    d.ask(
        "And what if I add one VIP Box weekend ticket to the two General weekday tickets?",
        "1900",
        "420",
        "2320",
        same=True,
        avoid=["free parking", "2300"],
    )
    d.deny("What if I add VIP Box?", same=True)
    d.deny("Gold seat rate on a weekend at Hills Reunion including fees?")
    d.deny("Price of platinum class at Hills Reunion on a weekend?")
    d.deny("Price of Gold at Hills Reunion on a weekday, 19 July?")


def test_compare_seat_prices_or_filter_by_actual_day(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "List all available seats on a weekday under 550 INR, show event and class",
        "S-291",
        "General",
        "200",
        avoid=["S-801", "S-802", "S-450", "S-951", "VIP"],
    )
    d.ask(
        "List available seats with weekend rate at or below 850 INR, along with event title and class",
        "S-802",
        "Gold",
        "850",
        "S-450",
        "650",
        "S-291",
        "290",
        avoid=["S-801", "S-901", "S-951", "VIP"],
    )
    d.ask("Which of those is the cheapest?", "S-291", "290", avoid=["Gold", "Standard"], same=True)
    d.ask(
        "What if I only want Music category events?",
        "S-802",
        "S-450",
        "850",
        "650",
        avoid=["VIP", "S-291"],
        same=True,
    )
    d.change("update seat_inventory set is_available = false where seat_code = 'S-450'")
    d.ask("Which one is the cheapest?", "S-802", "850", same=True, avoid=["S-450", "650", "S-291"])
    d.ask(
        "Is any VIP Box seat available for Hills Theatre on 18 July?",
        "no such",
        "Premium",
        avoid=["VIP seats", "parking"],
    )
    d.ask("Is any Premium seat available for Hills Theatre on 18 July?", "no seats")
    d.ask("Available seats for Speed Race 500 on 19 July?", "S-901", "1900", avoid=["S-291"])
    d.change("update seat_inventory set is_available=null where seat_code='S-951'")
    d.deny("Are there any available seats at Hills Theatre?")
    d.deny("Available seats in Velvet class?")
    d.deny("Are three seats available together for Hills Reunion?")


def test_scope_preserved_for_different_passes(pg, client):
    d = Desk(
        pg,
        client,
        _DDL
        + """
    alter table policy_faq add column applies_to text;
    update policy_faq set applies_to='Annual Pass' where rule_name='Reschedule Window';
    insert into policy_faq values('Other tickets','Day tickets cannot be rescheduled.',true,'Day Pass');
    """,
    )
    d.ask(
        "What is the rule for rescheduling a booking?",
        "Annual Pass",
        "32 hours",
        "Day Pass",
        "cannot be rescheduled",
    )
    d.deny("Can I reschedule my ticket within 24 hours of the event?")
