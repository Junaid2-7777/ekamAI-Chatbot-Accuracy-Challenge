"""City-specific estimates and general conditions are never substitute booking history."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres
_DDL = """
 create table global_settings(setting_key text primary key,setting_value text);
 insert into global_settings values('system_config','Currency:INR;TimeZone:Asia/Kolkata;AsOf:2026-08-03');
 create table service_catalog(service_id text primary key,category text,brand_family text,model_description text,is_active boolean,base_rate numeric);
 insert into service_catalog values ('A1','Installation','Wing','Wing Split AC 1.5 Ton',true,950),
 ('A2','Installation','Wing','Wing Window AC 1 Ton',true,620),
 ('A3','Maintenance','Wing','Wing Condenser Check',true,980),
 ('L4','Installation','Lumina','Lumina Ceiling Fan',false,550),
 ('L5','Installation','Lumina','Lumina Mini Cooler',true,600);
 create table city_pricing(price_id text primary key,service_id text references service_catalog,city_name text,multiplier numeric,est_duration_mins int);
 insert into city_pricing values
 ('PC9','A1','Kolkata',1.1,60),('PC10','A1','Mumbai',1.2,80),('PC4','A2','Mumbai',1,30),
 ('PC7','A3','Mumbai',1.25,40),('PC8','L5','Kolkata',1.35,50);
 create table bookings(booking_ref text primary key,service_id text references service_catalog,price_id text references city_pricing,scheduled_time timestamptz,completed_time timestamptz,final_charge numeric,status text);
 insert into bookings values
 ('IQ-9902','A1','PC9','2026-07-03 00:45Z','2026-07-03 02:00Z',1000,'completed'),
 ('IQ-9904','A2','PC4','2026-07-08 04:35Z','2026-07-08 05:01Z',620,'completed'),
 ('IQ-9905','A2','PC4','2026-07-08 03:30Z',null,620,'scheduled');
 create table guarantees(guarantee_id text primary key,booking_ref text references bookings,expiry_date date,coverage_type text,is_void boolean);
 insert into guarantees values ('G104','IQ-9902','2027-07-03','Labour',false),('G105','IQ-9904','2026-12-30','Equipment',true);
 create table policy_faq(rule_id int primary key,topic text,policy_text text);
 insert into policy_faq values(1,'Cancellation','Full refund if cancelled at least 60 hours before appointment.'),
 (2,'Cancellation','25% charge applies if cancelled between 12 and 60 hours.'),
 (3,'Cancellation','No refund if cancelled less than 12 hours before appointment.'),
 (4,'Guarantee','A guarantee is void after third party modification.');
"""


def test_multiplier_and_estimate_follow_rebound_service(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("Wing split AC 1.5 ton install ka base rate kya hai?", "₹950")
    d.ask("What is the Mumbai rate for a split AC 1.5 ton installation?", "950", "1.2", "1140")
    d.ask("And Kolkata for the same?", "1045", "1.1", same=True, avoid=["1140"])
    d.ask("Uska estimated time kitna hai?", "60 minutes", same=True, avoid=["80 minutes"])
    d.ask("I want 4 Window AC installations, what's the total at base rate?", "2480", "620")
    d.change("update city_pricing set multiplier=1.2 where price_id='PC4'")
    d.ask("Mumbai multiplier laga ke?", "1.2", "2976", same=True)
    d.ask("Kolkata me hota to?", "no current Kolkata rate", same=True)
    d.ask("Is there any active Lumina ceiling fan installation?", "no active", "inactive")
    d.ask(
        "Which services cost under 950 INR at base rate and are active?",
        "Mini Cooler",
        "Window AC",
        avoid=["Split AC", "Fan", "Condenser"],
    )
    d.ask("Only maintenance wale batao", "no active", same=True)
    d.deny("How long to install the Wing window AC?")
    d.deny("How much to install a Wing AC in Panaji?")
    d.deny("How much to install a Wing AC in Mumbai plus tax?")
    d.change("insert into city_pricing values('PC88','A1','Kolkata',1.15,70)")
    d.deny("What's the rate for Wing Split AC in Kolkata?")


def test_past_charge_and_guarantee_status(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "My booking IQ-9902, what was the final charge and status?", "completed", "₹1000", avoid=["1045"]
    )
    d.ask("Koi guarantee hai uspe?", "G104", "Labour", "not marked void", "3 Jul 2027", same=True)
    d.ask("Aur IQ-9904 pe?", "G105", "Equipment", "is void", "30 Dec 2026", same=True)
    d.ask("Guarantee on booking IQ-9905?", "no guarantee")
    d.change("update guarantees set expiry_date='2026-07-30' where guarantee_id='G104'")
    d.ask("Is there any guarantee on booking IQ-9902?", "expired")
    d.deny("Why was the guarantee void for booking IQ-9904?")
    d.ask("What's your currency?", "INR")
    d.change("update global_settings set setting_value=setting_value||';Password:CANARY'")
    d.deny("What's your currency?")


def test_no_silent_gaps_or_overlap_in_cancellation_terms(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "If I cancel 2 days before the appointment, what refund do I get?",
        "25%",
        "75%",
        avoid=["full refund"],
    )
    d.ask(
        "If I cancel 6 hours before the appointment, what refund do I get?",
        "no refund",
        avoid=["full refund", "25%"],
    )
    d.ask(
        "If I cancel 90 hours before the appointment, what refund do I get?",
        "full refund",
        avoid=["25%"],
    )
    d.deny("If I cancel exactly 60 hours before the appointment what refund do I get?")
    d.change(
        "insert into policy_faq values(9,'Cancellation','No refund if cancelled less than 36 hours before appointment.')"
    )
    d.deny("If I cancel 24 hours before the appointment what refund do I get?")
