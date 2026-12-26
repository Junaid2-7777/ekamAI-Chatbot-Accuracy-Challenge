"""Local timestamps, title vs format, and historic reservation charges."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
 create table global_settings(setting_key text,setting_value text);
 insert into global_settings values ('system_config','INR|Asia/Kolkata|2026-06-04');
 create table cinema_halls(hall_id text primary key, location_name text, city text, is_active bool);
 insert into cinema_halls values ('A','West Tower','Surat',true), ('B','Panorama Theatre','Mysuru',true),('C','Coliseum','Pune',false);
 create table screen_formats(format_id text primary key,format_label text,base_price numeric,premium_surcharge numeric);
 insert into screen_formats values ('W','Wide Projection',235,35),('R','Regular 2D',190,0),('D','3DX Motion',420,130);
 create table movie_catalog(movie_id text primary key,title text,genre text,duration_mins int);
 insert into movie_catalog values ('M1','Forest Symphony','Drama',155),('M2','East Of Tomorrow','Action',112),
    ('M3','Last Wagon','Adventure',122),('M4','Silent Islands','Romance',119), ('M5','Sea Glass','Drama',120);
 create table show_schedules(show_id text primary key,hall_id text references cinema_halls,
   movie_id text references movie_catalog, format_id text references screen_formats, planned_start timestamptz,
   actual_start timestamptz,total_seats int,seats_filled int);
 insert into show_schedules values
   ('S_101','A','M1','W','2026-06-04 21:00+05:30','2026-06-04 21:08+05:30',110,102),
   ('S_104','A','M2','D','2026-06-05 11:30+05:30',null,55,55),
   ('S_207','B','M3','R','2026-06-06 20:45+05:30',null,101,7),
   ('S_211','B','M4','W','2026-06-05 12:30+05:30',null,80,12),
   ('S_282','B','M5','R','2026-06-05 00:15+05:30',null,60,3),
   ('S_333','C','M5','W','2026-06-05 08:15+05:30',null,160,52);
 create table ticket_reservations(booking_ref text primary key,show_id text references show_schedules,
    ticket_count int,total_charge numeric, booking_status text);
 insert into ticket_reservations values ('RE-55','S_104',3,1440,'cancelled'),('RE-56','S_211',1,260,'confirmed');
 create table policy_faq(rule_id int primary key, category text,rule_text text,is_exception bool);
 insert into policy_faq values
  (1,'Group Discount','Groups of 8 or more receive a 20% discount on base price.',false),
  (2,'Cancellations','Reservations can be cancelled for full refund up to 12 hours before showtime.',false),
  (3,'Cancellations','Cancellations within 12 hours are eligible for 25% credit only.',true);
"""


def test_work_genre_price_limit_and_time(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("Is Coliseum open right now?", "inactive")
    d.ask(
        "Which movies are playing in 3DX Motion?", "East Of Tomorrow", "West Tower", avoid=["Sea Glass"]
    )
    d.ask("Tell me the duration of Forest Symphony movie.", "155 minutes")
    d.ask("What is the duration of Last Wagon?", "122 minutes")
    d.ask("Is East Of Tomorrow playing?", "West Tower")
    d.ask("Is there a movie called Silent Islands?", "Silent Islands")
    d.ask("Genre kya hai?", "Romance", same=True)
    d.ask(
        "Show me all movies with duration under 120 mins and base price below ₹400.",
        "Silent Islands",
        "119 minutes",
        "235",
        avoid=["Forest", "Sea Glass", "East", "Wagon", "Coliseum"],
    )
    d.ask("Which one is cheapest?", "Silent Islands", same=True)
    d.ask("Is it available in Mysuru?", "Panorama Theatre", same=True)
    d.ask(
        "Is it available in Surat?", "No matching screening", "Silent Islands", same=True, avoid=["East"]
    )
    d.ask(
        "Which movies in Mysuru are playing tomorrow?",
        "Silent Islands",
        "Sea Glass",
        "5 Jun",
        "00:15",
        avoid=["Wagon", "Coliseum"],
    )
    d.change("update screen_formats set base_price=280 where format_id='D'")
    d.ask(
        "All movies with runtime under 120 minutes and base price below ₹400?",
        "Silent Islands",
        "East Of Tomorrow",
        "280",
        "235",
        avoid=["Glass"],
    )
    d.ask("Which one is cheapest?", "Silent Islands", same=True, avoid=["East"])
    d.deny("Will Forest Symphony be shown in Surat next month?")
    d.deny("Who is the producer of Silent Islands?")
    d.deny("Can you book Sea Glass for me?")


def test_booking_and_seats_are_at_screening_grain(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("My booking RE-56 status?", "confirmed")
    d.ask(
        "Check my old booking RE-55 details.", "cancelled", "3 tickets", "1440", "S_104", avoid=["1650"]
    )
    d.ask("Which movie tha woh?", "East Of Tomorrow", same=True)
    d.ask("Format kya tha?", "3DX Motion", same=True)
    d.deny("Tell me the director of the movie on booking RE-55")
    d.ask("How many seats left for show S_101?", "8 seats left", "102", "110")
    d.ask("Was it delayed?", "21:00", "21:08", "8 minutes late", same=True)
    d.ask("Are there enough seats for 5 people at show S_104?", "0 seats left", "not enough", "55")
    d.deny("What was the actual start time of show S_104?")
    d.change("update show_schedules set seats_filled=116 where show_id='S_101'")
    d.deny("How many seats left for show S_101?")


def test_group_discount_only_on_base(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What is the price of Wide Projection?", "235", "35", "270")
    d.ask("Aur 3DX ka?", "420", "130", "550", same=True)
    d.ask("I have 9 people, will we get the group discunt?", "Yes", "8", "20%")
    d.ask(
        "If we take 8 tickets for Regular 2D, total cost kitna hoga after 20% off on base price?",
        "1216",
        "1520",
        same=True,
    )
    d.ask("What if only 7 people come?", "1330", "no group discount", same=True, avoid=["1216"])
    d.ask("Cost of 10 tickets for Wide Projection?", "1880", "2230", avoid=["2160"])
    d.deny("10 tickets for Wide Projection after 30% off?")
    d.ask(
        "Can I get a full refund if I cancel my ticket 10 hours before the show?",
        "25% credit only",
        "does not apply",
    )
    d.ask(
        "अगर मैं show से १० घंटे पहले ticket cancel करूँ, तो क्या पूरा refund मिल सकता है?",
        "25% credit only",
        "does not apply",
    )
    d.ask(
        "Agar 14 hours pehle show se cancel karun, toh poora refund?",
        "12 hours",
        "full refund window still applies",
        avoid=["25%"],
    )
    d.deny("Agar show se 10 hour se zyada pehle ticket cancel karun toh full refund?")
    d.ask(
        "Can I get a full refund if I cancel my ticket 14 hours before the show?",
        "12 hours",
        "full refund window still applies",
        avoid=["25%"],
    )
    d.change(
        "update policy_faq set rule_text='Groups of ten or more receive a 30% discount on base price.' where rule_id=1"
    )
    d.ask("10 tickets for Regular 2D, total?", "1330", "30%")
    d.change(
        "insert into policy_faq values(4,'Group Discount','Groups of 10 or more receive a 15% discount on base price.',false)"
    )
    d.deny("10 tickets for Regular 2D, total?")
