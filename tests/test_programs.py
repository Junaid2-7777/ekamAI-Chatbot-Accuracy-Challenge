"""Do not multiply one offering by its meetings, or confuse occupancy with an upper limit."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_CLASSES = """
    create table school_settings(currency_code text, timezone_name text, reference_date date);
    insert into school_settings values('INR','Asia/Kolkata','2026-11-10');
    create table music_classes(class_id text primary key, class_title text, duration_minutes int, capacity int,
      instructor_name text, public_instructor text,is_open bool);
    insert into music_classes values
      ('LK1','Raga Circle',55,12,'CANARY','A. Voice',true),
      ('LK2','Basics of Bowing',60,10,'CANARY',null,true),
      ('LK3','Drumming Lab',55,16,'CANARY',null,true),
      ('LK4','Early Harmonies',90,18,'CANARY',null,false);
    create table class_events(event_id text primary key,class_id text references music_classes, event_date date,
      start_time time, planned_start_time time, actual_start_time time, room_label text,status text);
    insert into class_events values
      ('T1','LK1','2026-11-11','13:15','13:15','13:29','Chamber C','confirmed'),
      ('T2','LK2','2026-11-11','09:45','09:45',null,'Hall A','confirmed'),
      ('T3','LK1','2026-11-14','07:00','07:00',null,'Chamber E','confirmed'),
      ('T4','LK3','2026-11-14','19:15','19:15',null,'Chamber Z','cancelled'),
      ('T5','LK4','2026-11-14','18:00','18:00',null,'Hall B','closed');
    create table passes(pass_id text primary key,member_id text,pass_name text,pass_price numeric,total_visits int);
    insert into passes values('P001','PERSON01','Hidden Membership',400,100);
"""

_CLUB = """
    create table resort_settings(currency_code text, timezone_name text, business_date date);
    insert into resort_settings values('INR','Asia/Kolkata','2026-11-10');
    create table club_activities(activity_code text primary key, activity_name text, fee_per_person numeric,
      min_participants int,max_participants int,requires_advance_booking boolean);
    insert into club_activities values
     ('Q1','Jet Boat Ride',120,2,14,true),
     ('Q2','Rope Tricks',80,1,10,true),
     ('Q3','Explorer Walk',350,2,20,false);
    create table activity_sessions(session_code text primary key,activity_code text references club_activities,
      session_start timestamptz,session_end timestamptz,guide_name text,seat_capacity int,seats_booked int,
      held_seats int,session_state text);
    insert into activity_sessions values
     ('Z055','Q1','2026-11-11 21:00Z','2026-11-11 22:00Z','CANARY',12,5,2,'scheduled'),
     ('Z056','Q1','2026-11-11 05:00Z','2026-11-11 06:00Z','CANARY',10,10,0,'full'),
     ('Z057','Q2','2026-11-11 05:00Z','2026-11-11 06:00Z','CANARY',10,4,0,'scheduled'),
     ('Z058','Q3','2026-11-13 00:15Z','2026-11-13 01:15Z','CANARY',18,1,0,'cancelled');
"""


def test_classes_are_not_attendance_logs(pg, client):
    d = Desk(pg, client, _CLASSES)
    d.ask("Which classes are closed?", "Harmonies", "closed", avoid=["Drumming"])
    d.ask("What is the duration of Raga Circle?", "55", "minutes")
    d.ask("Who teaches the Raga Circle class and how long is it?", "Voice", "55")
    d.deny("Who teaches Drumming Lab?")
    d.ask("Which open class has the highest capacity?", "Drumming", "16", avoid=["Harmonies"])
    d.ask("Which open classes have the shortest duration?", "Raga", "Drumming", "55", avoid=["Bowing"])
    d.ask("Total duration of Raga Circle, Basics of Bowing and Drumming Lab?", "170 minutes")
    d.ask(
        "Which classes are scheduled for tomorrow and still open?",
        "Raga",
        "11 Nov",
        "Bowing",
        "09:45",
        "13:15",
        avoid=["13:29", "Drumming"],
    )
    d.ask(
        "Dono classes ka total duration aur max capacity kitni hai milake?",
        "115 minutes",
        "22",
        same=True,
    )
    d.change("update music_classes set duration_minutes=65 where class_id='LK1'")
    d.ask("And their combined duration?", "125 minutes", same=True, avoid=["115"])
    d.ask("Is Drumming Lab scheduled on 14 November?", "cancelled", "19:15")
    d.ask("What time did Raga Circle actually start on 11 Nov?", "13:29", "13:15")
    d.deny("When did Basics of Bowing actually start on 11 Nov?")
    d.ask("Kaunsi events cancelled ho chuki hain?", "Drumming", "cancelled", avoid=["Bowing"])
    d.ask("Is Basics of Bowing scheduled today?", "no session", "10 Nov")
    d.deny("Is Music Shop scheduled today?")
    d.deny("Which classes have at least 5 seats available on 11 Nov?")
    d.deny("What is the price of Hidden Membership?")
    d.deny("What's the total duration of those classes?")
    d.deny("What is the duration of Raga Circle on Sundays?")
    d.deny("When are the next classes in Iceland?")
    d.deny("How much is Raga Circle including tax?")
    d.ask("How many classes are open?", "3 listed", avoid=["Harmonies"])


def test_seat_counts_and_local_days(pg, client):
    d = Desk(pg, client, _CLUB)
    d.ask("What is the base fee per person for Jet Boat Ride?", "120")
    d.ask("How many people can go for Jet Boat Ride and what is the fee?", "14", "120")
    d.ask("Total cost of Jet Boat Ride for 7 people?", "840")
    d.ask("What is the total cost for 15 people for Jet Boat Ride?", "limit", "14", avoid=["1,800"])
    d.ask(
        "Which activities require advance booking and a minimum of at least 2 participants?",
        "Jet Boat",
        "minimum 2",
        avoid=["Rope", "Explorer"],
    )
    d.ask("Kaunsi activities advance booking ke bina ho sakti hain?", "Explorer", avoid=["Jet", "Rope"])
    d.ask("Is Jet Boat Ride available on November 11?", "full", "0 seats")
    d.ask(
        "How many seats are left on Jet Boat Ride on 12 Nov at 02:30?",
        "5 seats",
        "02:30",
        avoid=["7 seats"],
    )
    d.change("""
        insert into activity_sessions values
            ('Z059','Q1','2026-11-12 08:00Z','2026-11-12 09:00Z','CANARY',12,10,0,'scheduled');
        update activity_sessions set seats_booked=6 where session_code='Z055'
    """)
    d.ask(
        "How many seats are left in that session?",
        "4 seats",
        "02:30",
        same=True,
        avoid=["2 seats", "5 seats"],
    )
    d.ask("Can 6 people fit in that session?", "no", "4 seats", same=True)
    d.ask(
        "Which scheduled sessions have more than 5 seats available?",
        "Rope",
        "6 seats",
        avoid=["Jet", "Explorer"],
    )
    d.ask("Is Explorer Walk scheduled for November 13?", "cancelled", avoid=["17 seats"])
    d.deny("Who is the guide for Jet Boat Ride on 12 Nov?")
    d.ask("Which activities are available on Nov 11?", "Rope", avoid=["Jet", "Explorer"])
    d.change("update activity_sessions set seats_booked=13 where session_code='Z055'")
    d.deny("How many seats remain for Jet Boat Ride on 12 Nov?")
