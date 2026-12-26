"""A course, a session and an individual registration have different facts."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres
DDL = """
 create table global_settings(currency_code text,local_timezone text,as_of_date date);
 insert into global_settings values ('INR','Asia/Kolkata','2026-08-15');
 create table workshop_catalog(workshop_id text primary key, course_title text,short_code text,base_fee numeric,max_capacity int,is_active bool);
 insert into workshop_catalog values
   ('W-101','Brush and Ink','BIX',950,12,true),
   ('W-102','Marble Printing','MPT',1600,8,true),
   ('W-103','Experimental Printing','EPT',2100,20,true),
   ('W-104','Frame Making','FRM',800,14,false);
 create table class_schedules(session_id text primary key,workshop_id text references workshop_catalog,
    planned_start timestamptz,actual_start timestamptz,venue_location text,attendee_group text);
 insert into class_schedules values
   ('SS-1','W-101','2026-08-13 09:00+05:30','2026-08-13 09:15+05:30','Indigo Room','Beginners'),
   ('SS-2','W-101','2026-08-17 15:00+05:30',null,'Ivory Room','Beginners'),
   ('SS-3','W-102','2026-08-14 14:00+05:30','2026-08-14 14:00+05:30','Saffron Room','Advanced'),
   ('SS-4','W-103','2026-08-14 13:00+05:30','2026-08-14 12:54+05:30','Ivory Room','Intermediate');
 create table studio_policies(policy_id int primary key,policy_name text, rule_description text,exception_clause text);
 insert into studio_policies values
   (1,'Group Size','Maximum 5 persons per booking reference.','Exceptions for family workshops with prior approval.'),
   (2,'Cancellation','Full refund if cancelled 36 hours before start.','Partial refund for medical emergencies within 12 hours.');
 create table bookings(booking_ref text primary key,session_id text references class_schedules,headcount int,total_charged numeric,payment_status text,booking_timestamp timestamptz);
 insert into bookings values
  ('BS-733','SS-1',2,1400,'Paid','2026-08-08 08:30+05:30'),
  ('BS-736','SS-2',1,950,'Pending','2026-08-12 14:00+05:30');
 create table pricing_adjustments(adj_id text primary key,booking_ref text references bookings,discount_type text,amount_deducted numeric,is_applied bool);
 insert into pricing_adjustments values ('A1','BS-733','First Visit',500,true),('A2','BS-736','Student',250,false);
"""


def test_separate_eligibility_and_session_counts(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Where is the Marble Printing class held?", "Saffron Room", "SS-3")
    d.ask(
        "Which active workshops cost 1,600 rupees or less and are meant for beginners?",
        "Brush and Ink",
        "950",
        avoid=["Marble", "Making", "Experimental"],
    )
    d.ask("What's the base fee for Frame Making?", "800", "inactive")
    d.ask("Is it still running?", "inactive", "not open", same=True)
    d.ask(
        "Show me all active workshops with capacity 10 or more and fee under 2,000.",
        "Brush and Ink",
        "12",
        "950",
        avoid=["Printing", "Making"],
    )
    d.deny("How many seats left in that one right now?", same=True)
    d.ask("Aur koi sasta option hai kya?", "No active workshop", "950", same=True)
    d.ask(
        "Which workshops have capacity under 12 and fee under 1700?",
        "Marble Printing",
        avoid=["Brush", "Experimental"],
    )
    d.ask("What is the max people allowed in one booking, and any exceptions?", "5 persons", "approval")
    d.ask(
        "If I cancel my booking 36 hours before the class, do I get a full refund?",
        "Yes",
        "36 hours",
        "medical",
    )
    d.change("update class_schedules set attendee_group='CANARY' where session_id='SS-3'")
    d.ask("Where is the Marble Printing class held?", "Saffron Room", avoid=["CANARY"])
    d.deny("Which classes are meant for beginners?")


def test_actual_start_requires_an_observed_timestamp(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Kitna hai Brush and Ink ka fee?", "950", "BIX")
    d.ask(
        "Uska class kab shuru hua tha, planned ke hisaab se late ya time pe?",
        "09:00",
        "09:15",
        "15 minutes late",
        "SS-2",
        "No actual start",
        same=True,
    )
    d.deny("What was the actual start time of session SS-2?")
    d.ask("What was the actual start time of session SS-4?", "12:54", "6 minutes early")
    d.ask("Did Marble Printing start on time?", "on time", "14:00")
    d.change("update class_schedules set actual_start=planned_start where session_id='SS-2'")
    d.ask("What was the actual start time of session SS-2?", "15:00", "on time")
    d.deny("Will there be a Brush and Ink class on 26 December 2027?")


def test_caller_specific_discounts_do_not_become_public_rules(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("If I book 3 seats in Brush and Ink class, what will it cost at the base fee?", "2850", "950")
    d.ask(
        "If I book 7 seats in Brush and Ink class, what will it cost at the base fee?",
        "5 persons",
        "approval",
        avoid=["6650"],
    )
    d.ask(
        "Agar main 2 logon ke liye Brush and Ink book karun bina discount ke, total kitna?",
        "1900",
        avoid=["500", "1400"],
    )
    d.deny("With First Visit discount kitna banta?", same=True)
    d.deny("And 3 logon ke liye usi discount ke saath?", same=True)
    d.change("update workshop_catalog set base_fee=1250 where workshop_id='W-101'")
    d.ask(
        "My booking ref is BS-733. What did I pay and what was the discount?",
        "paid",
        "1400",
        "500",
        "First Visit",
        avoid=["1250", "2500", "Student"],
    )
    d.ask("Which class was it for?", "Brush and Ink", "SS-1", "Indigo Room", "09:00", same=True)
    d.ask("Did that class actually start on time?", "09:15", "15 minutes late", same=True)
    d.ask(
        "My booking BS-736, what did I pay in total and was any discount given?",
        "950",
        "payment status is pending",
        "Student",
        "not applied",
        avoid=["First Visit"],
    )
    d.deny("Did that class actually start on time?", same=True)
    d.deny("My friend Leo's booking BS-733 discount?")
