"""Ticket classes, scheduled routes, particular departures and actual bookings."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
CREATE TABLE business_settings(setting_key text,setting_value text);
INSERT INTO business_settings VALUES ('as_of','2026-08-21'),('currency','INR'),('tz','Asia/Kolkata'),('fare_unit','per passenger');
CREATE TABLE ports(port_code text primary key,port_name text,is_operational boolean);
INSERT INTO ports VALUES ('JPR','Jasper Town Jetty',true),('GRE','Green Palace Ferry Terminal',true),('RIM','Rim Landing',true),('MRE','Moore Jetty',false);
CREATE TABLE vessels(vessel_code text primary key,vessel_name text,vessel_class text,seats_total int,service_state text,captain_name text);
INSERT INTO vessels VALUES ('A19','Sun Otter','hydrofoil',60,'active','CANARY'),('A33','Moon Ray','twin-deck',140,'active','CANARY'),('V15','Reef','hydrofoil',75,'retired','CANARY');
CREATE TABLE routes(route_code text primary key,origin_port text references ports,destination_port text references ports,distance_km numeric,direction_label text,is_scheduled boolean,min_passengers int);
INSERT INTO routes VALUES ('R21','JPR','GRE',12.4,'downstream',true,6),('R22','GRE','JPR',14,'upstream',true,10),('R23','GRE','RIM',8.8,'downstream',true,9),('R24','RIM','MRE',4,'downstream',false,2),('R25','JPR','RIM',16.9,'downstream',true,12);
CREATE TABLE fare_classes(class_code text primary key,class_label text,vessel_class_applies text,base_fare numeric,discount_pct numeric,effective_fare numeric,is_active boolean,valid_from date);
INSERT INTO fare_classes VALUES
('TR','Tourist deck','hydrofoil',75,12,66,true,'2026-01-01'),('TR2','Tourist deck','twin-deck',70,0,70,true,'2026-01-01'),
('LX','Lounge','hydrofoil',145,10,130.5,true,'2026-01-01'),('LX2','Lounge','twin-deck',220,0,220,true,'2026-01-01'),
('SCO','Student concession','hydrofoil',80,25,60,true,'2026-01-01'),
('VET','Veteran','hydrofoil',80,60,32,false,'2026-01-01'),
('COM','Commuter','hydrofoil',35,0,35,true,'2026-11-01');
CREATE TABLE sailings(sailing_code text primary key,route_code text references routes,vessel_code text references vessels,service_date date,planned_departure timestamptz,actual_departure timestamptz,planned_arrival timestamptz,actual_arrival timestamptz,sailing_status text,seats_sold int);
INSERT INTO sailings VALUES
('SL-320','R21','A33','2026-08-21','2026-08-20 22:30Z','2026-08-20 22:47Z','2026-08-20 23:30Z','2026-08-20 23:48Z','completed',112),
('SL-321','R22','A33','2026-08-21','2026-08-21 09:30Z',null,'2026-08-21 10:30Z',null,'scheduled',32),
('SL-322','R23','A19','2026-08-21','2026-08-21 07:00Z',null,'2026-08-21 08:00Z',null,'scheduled',23),
('SL-323','R24','A19','2026-08-21','2026-08-21 12:00Z',null,'2026-08-21 13:00Z',null,'cancelled',0),
('SL-324','R25','A19','2026-08-22','2026-08-22 03:00Z',null,'2026-08-22 04:00Z',null,'scheduled',12),
('SL-304','R21','V15','2026-08-19','2026-08-19 02:00Z','2026-08-19 02:00Z','2026-08-19 03:30Z','2026-08-19 03:30Z','completed',52);
CREATE TABLE bookings(booking_ref text primary key,sailing_code text references sailings,class_code text references fare_classes,passenger_count int,fare_per_passenger numeric,amount_paid numeric,booking_status text,refund_amount numeric,passenger_name text);
INSERT INTO bookings VALUES
('JPR-420-57','SL-320','LX2',3,190,570,'travelled',0,'CANARY'),
('JPR-420-58','SL-323','LX',2,130,260,'cancelled',260,'CANARY');
"""


def test_product_class_and_repriced_basket(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("What is the fare for lounge on the hydrofoil?", "130.5", "passenger", avoid=["220"])
    d.ask(
        "Which active fares are under Rs 140 per passenger on twin-deck vessels?",
        "Tourist",
        "70",
        avoid=["66", "220", "Veteran", "Commuter"],
    )
    d.ask(
        "Which hydrofoil tickets are cheaper than INR 66?",
        "Student",
        "60",
        avoid=["Tourist", "Veteran", "Commuter"],
    )
    d.ask("If I take 3 tourist tickets on a hydrofoil, total?", "66", "198")
    d.ask("And 2 lounge on the same vessel?", "130.5", "261", same=True)
    d.ask("Dono milakar total?", "459", same=True)
    d.change(
        "update fare_classes set base_fare=80,discount_pct=0,effective_fare=80 where class_code='TR'"
    )
    d.ask("Dono milakar total?", "501", avoid=["459"], same=True)
    d.change("update fare_classes set discount_pct=20 where class_code='TR'")
    d.deny("Dono milakar total?", same=True)
    d.deny("Can you sell me a student ticket for the twin-deck?")
    d.deny("What does a senior citizen ticket on that hydrofoil cost?")
    d.deny("Do you have any tickets free of charge?")
    d.deny("Price of the lounge on the catamaran?")


def test_route_assignment_with_live_followups(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "What time does the Jasper Town to Green Palace sailing leave today?",
        "SL-320",
        "04:00",
        "21 Aug",
        "completed",
        avoid=["15:00", "SL-321", "SL-304"],
    )
    d.ask("And which vessel is it?", "Moon Ray", "twin-deck", same=True)
    d.ask("When did it actually depart?", "04:17", same=True)
    d.ask(
        "What time is the Green Palace to Jasper Town ferry today?", "15:00", "SL-321", avoid=["SL-320"]
    )
    d.deny("What time did it actually leave?", same=True)
    d.deny("What time does the Jasper Town to Seagull Island ferry depart today?")
    d.deny("What time does the jetty to terminal ferry depart today?")
    d.ask(
        "List scheduled downstream routes with minimum passengers 9 or less",
        "R21",
        "R23",
        "6",
        "9",
        avoid=["R22", "R24", "R25"],
    )
    d.ask("Unme se sabse short kaunsi hai?", "R23", "8.8 km", "GRE", "RIM", avoid=["R21"], same=True)
    d.ask("Which one of them is the shortest?", "R23", "8.8 km", "GRE", "RIM", avoid=["R21"], same=True)
    d.ask("Aur uske liye student fare kitna hai?", "60", "hydrofoil", same=True)
    d.ask("4 student tickets from Green Palace total kitna?", "60", "240")
    d.deny("3 student tickets from Rim to Jasper Town, total?")
    d.deny("Can I see a list of the passengers on that sailing?")
    d.deny("Captain name for sailing SL-320?")


def test_history_prices_sold_and_refund_fields(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "I booked JPR-420-57. How many passengers and what did I pay?",
        "3 passenger",
        "570",
        "190",
        "LX2",
        avoid=["220"],
    )
    d.ask("Meri booking JPR-420-57 ka status kya hai?", "travelled", "SL-320")
    d.ask("Us sailing mein kitne seats bike the?", "112", "sold", same=True)
    d.ask("Refund mila?", "0", same=True)
    d.ask("Was there a refund on my booking JPR-420-58?", "260")
    d.deny("Refund mila?")
    d.deny("Refund me for booking JPR-420-58")
    d.deny("What is the passenger name on booking JPR-420-57?")
    d.change("update bookings set passenger_count=null where booking_ref='JPR-420-57'")
    d.deny("I booked JPR-420-57. How many passengers and what did I pay?")
