"""The scheduled event, screen, audience class and work can have different facts."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def cinema(pg, client):
    return Desk(
        pg,
        client,
        """
    CREATE TABLE settings(as_of_date date,currency text);
    INSERT INTO settings VALUES('2027-09-03','INR');
    CREATE TABLE cinemas(site_code text primary key,cinema_name text,city text,total_screens integer);
    INSERT INTO cinemas VALUES('R2','Ruby Court','Surat',4),('V3','Crystal Place','Mysore',5);
    CREATE TABLE screens(roomcode text primary key,site_code text references cinemas,screen_number int,seat_rows integer,seats_per_row int,screen_format text,is_recliner bool);
    INSERT INTO screens VALUES ('A7','R2',1,8,14,'2D',false),('A8','R2',2,10,8,'3D',true),
        ('A9','V3',1,14,13,'Panorama',true);
    CREATE TABLE movies(film_code text primary key,title text,language text,genre text,is_3d bool,duration_minutes integer);
    INSERT INTO movies VALUES ('K9','Rising River','Kannada','Drama',true,137),
        ('K6','Red Signal 2','Marathi','Thriller',false,114), ('K3','Purple Dice','Hindi','Comedy',false,128);
    CREATE TABLE screenings(show_code text primary key,film_code text references movies,roomcode text references screens,
       show_date date,show_time time,show_status text,base_price_inr numeric);
    INSERT INTO screenings VALUES ('TT12','K9','A8','2027-09-03','18:00','scheduled',280),
       ('TT13','K6','A7','2027-09-03','09:20','scheduled',160),
       ('TT14','K6','A9','2027-09-03','18:30','scheduled',170),
       ('TT15','K6','A9','2027-09-03','12:30','cancelled',170),
       ('TT16','K3','A8','2027-09-03','11:10','completed',130),
       ('TT17','K9','A9','2027-09-04','14:30','scheduled',290);
    CREATE TABLE seat_groups(group_id text primary key, show_code text references screenings,
       group_label text, row_range text, seat_count int, unit_price_inr numeric, is_available boolean, remaining_seats int);
    INSERT INTO seat_groups VALUES ('AA','TT12','Back','F-J',40,310,true,20),
       ('AB','TT12','Front','A-E',40,240,false,0),('AC','TT13','Front','A-D',56,145,true,9),
       ('AD','TT14','Front','A-D',52,125,true,11), ('AE','TT14','Circle','E-K',91,200,true,83),
       ('AF','TT15','Front','A-F',78,110,true,70);
    """,
    )


def test_same_title_and_row_label_at_multiple_sites(pg, client):
    d = cinema(pg, client)
    d.ask(
        "What is the base ticket price of Red Signal 2 at Crystal Place on 3 September?",
        "170",
        "18:30",
        avoid=["160", "125", "12:30"],
    )
    d.ask(
        "And the price of the Front seats for that show?",
        "125",
        "Front",
        "11",
        same=True,
        avoid=["145", "240"],
    )
    d.ask("Can I get 12 seats in that group?", "no", "11", same=True)
    d.ask(
        "How many seats are left in total for Red Signal 2 at Crystal Place on 2027-09-03?",
        "94",
        avoid=["164"],
    )
    d.ask("How much for two Circle tickets to that show?", "200", "400", same=True)
    d.ask("Is there a Kannada movie at Crystal Place today?", "no", "3 Sep")
    d.ask("How about tomorrow?", "Rising River", "14:30", "4 Sep", same=True)
    d.deny("Reserve two front seats for Red Signal 2")
    d.deny("How many front seats are available for that show?")
    d.deny("What is the base price of Red Signal 2 at Blue Lake Mall on 3 September?")
    d.deny("What is the price for a Front seat at TT15?")


def test_screen_movie_and_chronology(pg, client):
    d = cinema(pg, client)
    d.ask("What's the capacity of the Panorama screen in Mysore?", "182", "14", "13")
    d.ask("Is that screen a recliner?", "yes", "recliner", same=True)
    d.ask("How many people can screen 1 at Ruby Court hold?", "112", "14", "8")
    d.ask("Does that screen have recliner seating?", "no", same=True)
    d.ask("Bhai, Purple Dice kitne minute ki movie hai?", "128", "minute")
    d.ask(
        "Show me 3D films playing on 3 September at any location",
        "Rising River",
        "18:00",
        "Ruby",
        avoid=["Purple", "Red Signal"],
    )
    d.ask("Was there an earlier show on that screen?", "Purple Dice", "11:10", same=True)
    d.ask("What was playing before that in the same screen?", "no", "earlier", same=True)
    d.ask("How many seats remain for that 3D show?", "20", "Rising", same=True)
    d.ask("Which shows are scheduled at Ruby Court on 3 Sep?", "Rising", "Red", avoid=["Purple"])
    d.ask("Which movie played there at 11:10 am?", "Purple", same=True)
    d.ask("Does the Front group have seats available for TT12?", "no", "Front", "0")
    d.change("UPDATE seat_groups SET remaining_seats=NULL WHERE group_id='AA'")
    d.deny("How many seats are left for TT12?")
    d.change("UPDATE seat_groups SET remaining_seats=21 WHERE group_id='AA'")
    d.ask("How many seats are left for TT12?", "21", avoid=["20 seats"])
    d.deny("How many seats still available for the show TT17?")
    d.deny("Can I get a wheelchair seat for TT12?")
    d.deny("Are balcony seats still available for TT12?")
    d.deny("How many seats are already booked for TT12?")
