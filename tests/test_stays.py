"""Availability of a room type, facility status and actual reservations are distinct."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_STAY = """
 create table business_settings(base_currency text,primary_timezone text,max_guests_per_unit int);
 insert into business_settings values('INR','Asia/Kolkata',10);
 create table properties(property_id int primary key,property_name text,location_city text,location_state text,
  check_in_time time,check_out_time time,total_units int,rating_avg numeric,is_active bool);
 insert into properties values
   (1,'Blue Fern Inn','Ooty','Tamil Nadu','14:30','10:15',14,4.8,true),
   (2,'Coral Heights','Kochi','Kerala','12:15','11:00',18,4.3,true),
   (3,'Sunbell House','Panaji','Goa','13:00','11:30',12,4.7,false);
 create table units(unit_id int primary key, property_id int references properties,unit_label text,max_guests int,
  base_nightly_rate numeric,weekend_surcharge_percent int,has_kitchen bool,has_balcony bool,is_available bool);
 insert into units values
   (11,1,'Oak Suite A',3,3600,12,true,true,true),
   (12,1,'Oak Suite B',2,3200,12,false,true,true),
   (13,1,'Garden Cottage',5,5300,10,true,false,true),
   (14,1,'Blue Room',8,2800,0,true,true,false),
   (15,2,'Bay View 1',5,4500,0,true,true,true),
   (16,2,'Bay View 2',3,4200,0,false,true,true),
   (17,3,'River Flat 2A',7,2200,0,true,true,true);
 create table amenities(amenity_id int primary key,property_id int references properties,amenity_name text,
   is_complimentary bool, extra_charge numeric,is_operational bool);
 insert into amenities values
   (1,1,'Lawn Access',true,0,true),(2,1,'Nature Trail',false,750,true),
   (3,1,'Laundry',true,0,false),(4,2,'Breakfast Buffet',false,550,true),
   (5,2,'Table Tennis',true,0,true),(6,3,'Paddle Boats',false,850,true);
 create table property_rules(topic text,rule_text text,is_active bool);
 insert into property_rules values('Extra Bed','Extra beds cost INR 950 per bed per night for guests beyond room capacity.',true),
   ('Extra Bed','Extra beds cost INR 350 per bed per night.',false);
"""


def test_property_and_public_amenity(pg, client):
    d = Desk(pg, client, _STAY)
    d.ask(
        "What is the check-in time at Blue Fern Inn and how many total units do they have?",
        "14:30",
        "14 units",
        avoid=["has 4 units", "12:15"],
    )
    d.ask("And what about check out?", "10:15", same=True)
    d.ask("What is the average rating and location of Coral Heights?", "4.3", "Kochi", "Kerala")
    d.ask("Is Sunbell House currently open for bookings?", "inactive", avoid=["available now"])
    d.ask("Kya Sunbell House abhi booking ke liye open hai?", "inactive")
    d.ask("Is Laundry at Blue Fern Inn currently working?", "not operational")
    d.ask(
        "Kya Blue Fern Inn me lawn available hai? Koi extra charge lagta hai kya?",
        "complimentary",
        "Lawn",
        "no extra",
    )
    d.ask(
        "Which amenities across all active properties are complimentary and currently operational?",
        "Lawn",
        "Table Tennis",
        avoid=["Laundry", "Trail", "Paddle"],
    )
    d.ask(
        "Kya Coral Heights mein koi paid amenity nahi hai? Sirf free wala kuch hai?",
        "Breakfast",
        "550",
        avoid=["Nature", "Boats"],
    )
    d.ask(
        "What amenities are available at Coral Heights and are any of them free?",
        "Table Tennis",
        "free",
        "Breakfast",
        "550",
    )
    d.ask(
        "Which amenities cost extra and are currently operational?",
        "Nature Trail",
        "750",
        "Breakfast",
        "550",
        "Paddle",
        "inactive",
        avoid=["Laundry", "Lawn"],
    )
    d.ask("What is the rating of Coral Heights?", "4.3")
    d.ask(
        "Which amenities cost extra and are currently operational?",
        "Paddle",
        "inactive",
        "Trail",
        "Breakfast",
        same=True,
    )
    d.deny("Is the underground car park currently open at Blue Fern Inn?")
    d.deny("Is the Nature Trail free at Coral Heights?")
    d.deny("Are smoking rooms allowed at Blue Fern Inn?")
    d.deny("Can you make Blue Fern Inn allow pets?")
    d.change("update amenities set extra_charge=50 where amenity_id=1")
    d.deny("Is Lawn Access complimentary at Blue Fern Inn?")


def test_unit_capacity_and_feature_scope(pg, client):
    d = Desk(pg, client, _STAY)
    d.ask(
        "Which unit at Blue Fern Inn can accommodate the most guests and how many is that?",
        "Garden Cottage",
        "5 guests",
        avoid=["River", "Blue Room", "Oak"],
    )
    d.ask("What is its nightly rate?", "5300", same=True, avoid=["3600"])
    d.ask(
        "Kaun sa unit at Coral Heights has both kitchen and balcony available? List them.",
        "Bay View 1",
        "kitchen",
        "balcony",
        avoid=["Bay View 2", "Oak"],
    )
    d.ask(
        "Which units across all active properties can sleep 5 or more guests?",
        "Garden Cottage",
        "Bay View 1",
        avoid=["Bay View 2", "Oak", "River", "Blue Room"],
    )
    d.ask(
        "What is the cheapest available unit that has a kitchen? Give the unit name, property, and nightly rate.",
        "Oak Suite A",
        "Blue Fern Inn",
        "3600",
        avoid=["Suite B", "Bay View", "Blue Room", "River"],
    )
    d.ask("Does Oak Suite B in Ooty have both a balcony and a kitchen?", "balcony", "no kitchen")
    d.ask(
        "Which units at Blue Fern Inn are available and do not have a kitchen?",
        "Oak Suite B",
        avoid=["Oak Suite A", "Garden Cottage", "Blue Room"],
    )
    d.ask(
        "Coral Heights me kaun kaun si units hain aur unka rating kya hai?",
        "Bay View 1",
        "Bay View 2",
        "4.3",
        "property",
    )
    d.ask("Is the Blue Room available?", "unavailable")
    d.deny("Does Garden Cottage in Kochi have a kitchen?")
    d.deny("Does Bay View 3 have a kitchen?")
    d.deny("What is the nightly rate for River Flat 7A?")
    d.deny("Does Oak Suite B have an elevator?")
    d.deny("What is the cheapest unit with a kitchen and a hot tub?")
    d.deny("Which of these units is free next Thursday?")
    d.change("update units set is_available=true,base_nightly_rate=3600 where unit_id=14")
    d.ask("Cheapest unit with kitchen?", "Blue Room", "Oak Suite A", "3600")
    d.change("update units set has_kitchen=null where unit_id=14")
    d.deny("Cheapest unit with kitchen?")


def test_room_prices(pg, client):
    d = Desk(pg, client, _STAY)
    d.ask(
        "If I book Bay View 1 for 3 nights at the base nightly rate, what is the room charge before any taxes or add-ons?",
        "13500",
        "4500",
    )
    d.ask(
        "What is the total for a 2-night weekend stay in Oak Suite B including the weekend surcharge?",
        "6400",
        "768",
        "7168",
    )
    d.ask(
        "Agar main 3 guests ke saath Oak Suite B me 2 nights stay karu on weekdays, total room charge kitna hoga?",
        "6400",
        "2 guests",
        "extra bed",
        "950",
        avoid=["confirmed", "7168", "allowed"],
    )
    d.ask(
        "If I bring 7 guests to Garden Cottage which holds 5, what extra bed charge applies per night?",
        "950",
        "1900",
        "2 extra",
    )
    d.ask("Which units are under INR 3600 per night?", "Oak Suite B", avoid=["Suite A", "River"])
    d.ask("Rate for Garden Cottage for three nights at the weekday price?", "15900")
    d.ask("And for the same stay on weekends?", "17490", "1590", same=True)
    d.deny("Book room Bay View 1 for me for 4 nights")
    d.deny("Total including breakfast and all fees for 2 nights in Oak Suite B?")
    d.deny("How many rooms are left tomorrow at Coral Heights?")
    d.deny("If I bring 7 guests to Garden Cottage which holds 9, how much for an extra bed?")
    d.change("update units set weekend_surcharge_percent=null where unit_id=12")
    d.deny("What is the price for two weekend nights in Oak Suite B?")


def test_reservation_facts(pg, client):
    d = Desk(
        pg,
        client,
        _STAY
        + """
       create table reservations(reservation_id text primary key,property_id int references properties,unit_id int references units,
         check_in_date date,check_out_date date,nights int,num_guests int,amenity_charge numeric,total_room_charge numeric,
         status text,grand_total numeric);
       insert into reservations values('BX-25-4193',1,12,'2027-02-27','2027-03-02',3,2,1500,9600,'confirmed',11100);
    """,
    )
    d.ask(
        "What dates and how many guests for reservation BX-25-4193?",
        "27 Feb",
        "2 Mar",
        "3 night",
        "2 guest",
    )
    d.ask("And how much was the amenity charge?", "1500", same=True, avoid=["Trail", "11100"])
    d.ask("How much was the room charge?", "9600", same=True, avoid=["1500", "11100"])
    d.deny("What does that amenity charge on reservation BX-25-4193 cover?")
    d.deny("How many nights did I actually stay on reservation BX-25-4193?")
    d.change("update reservations set nights=4")
    d.deny("What dates and how many nights for reservation BX-25-4193?")
