"""Prices, physical stock and booked amounts can change independently."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres
_DDL = """
create table business_settings(setting_key text,setting_value text);
insert into business_settings values('currency','INR'), ('timezone','Asia/Kolkata'), ('max_rental_days','14'),
('late_fee_grace_hours','3'),('damage_waiver_available','true');
create table rental_locations(location_id text primary key,branch_name text,city text,address_line text,is_active bool,has_camera_inventory bool,has_audio_inventory bool);
insert into rental_locations values
('LOC-1','Lake Audio Rentals','Bhopal','B-2, Old Port, Bhopal 462001',true,true,true),
('LOC-2','Metro Studio','Bengaluru','Art Theatre Road, Bengaluru',true,false,true),
('LOC-3','Hilltop Rentals','Manali','Main street',false,true,true);
create table product_catalog(sku_id text primary key,product_name text,short_label text,category text,daily_rate_inr numeric,security_deposit_inr numeric,is_discontinued bool,is_damage_waiver_eligible bool);
insert into product_catalog values
 ('CAM-XX','Silver Vision X20 Cinema Camera','X20 Kit','camera',850,1700,false,true),
 ('CAM-Z','West Bay Pocket 5K Film Camera','Pocket 5K','camera',2200,4400,true,true),
 ('AUD-R','Boom H4 Field Recorder','H4','audio',1000,2800,false,false),
 ('AUD-M','Lapis PX 200 Headphones','PX 200','audio',270,0,false,true);
create table location_inventory(inventory_id text primary key, location_id text references rental_locations,sku_id text references product_catalog,units_total int,units_available int);
insert into location_inventory values
 ('I-1','LOC-1','CAM-XX',5,4),('I-2','LOC-1','CAM-Z',1,0),('I-3','LOC-2','AUD-R',3,0),
 ('I-4','LOC-2','AUD-M',8,2),('I-5','LOC-3','AUD-M',12,12);
create table bookings(booking_ref text primary key,location_id text references rental_locations,customer_ref text,status text,planned_pickup timestamptz,planned_return timestamptz,actual_pickup timestamptz,actual_return timestamptz,total_charged_inr numeric,damage_fee_inr numeric,late_fee_inr numeric,notes text);
insert into bookings values
 ('AC-541','LOC-1','CUST-REF-79','returned','2026-03-12 04:30Z','2026-03-14 04:30Z','2026-03-12 04:37Z','2026-03-14 08:30Z',1950,0,350,'CANARY');
create table booking_line_items(line_id int primary key,booking_ref text references bookings,sku_id text references product_catalog,quantity int,rate_per_day_inr numeric,rental_days int,line_subtotal_inr numeric,damage_waiver_added boolean,waiver_cost_inr numeric);
insert into booking_line_items values (1,'AC-541','CAM-XX',1,800,2,1600,true,240);
create table damage_reports(report_id int primary key,booking_ref text references bookings,sku_id text references product_catalog,issue_description text,resolved boolean,waiver_applied boolean,charge_inr numeric);
insert into damage_reports values(35,'AC-541','CAM-XX','CANARY',true,true,2000);
create table policy_faq(rule_id text primary key,topic text,rule_text text,applies_to text);
insert into policy_faq values
 ('L1','Return','A grace period of 3 hours applies to planned returns. Late fees start after that.','all'),
 ('L2','Return','Late fees apply per day, counting partial days in full.','all'),
 ('W1','Waiver','The damage waiver does not apply to headphones or microphones regardless of the eligibility flag.','audio'),
 ('R1','Deposit','Return the deposit after deducting any outstanding late fees.','all');
"""


def test_public_inventory_rechecks_stock_by_location(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("Lake Audio Rentals me X20 kit ka daily rate kya hai?", "850", "day")
    d.ask("Daily rate for the West Bay Pocket 5K film camera?", "discontinued", "2200")
    d.ask(
        "Which audio items can I rent in Bengaluru that are actually in stock?",
        "Lapis",
        "2 of 8",
        avoid=["Recorder", "Hilltop"],
    )
    d.ask(
        "If I take 3 of the Silver Vision X20 at the Bhopal Old Port branch for 2 days, what will the rental come to?",
        "5100",
        "1700",
        "4 units",
    )
    d.ask("What is the deposit on the Silver Vision X20?", "1700")
    d.ask("Aur uska daily rate?", "850", same=True)
    d.ask("Where exactly is the Bhopal branch of Lake Audio Rentals?", "Old Port", "462001")
    d.ask("Do they keep camera gear there?", "has camera inventory", same=True)
    d.ask(
        "List all camera items under INR 1000 a day that are still bookable and in stock somewhere",
        "X20",
        "850",
        "4 of 5",
        avoid=["West Bay", "Recorder"],
    )
    d.ask("Which branch has it?", "Lake Audio Rentals", same=True)
    d.ask("And the deposit for one?", "1700", same=True)
    d.ask("If I rent 2 Lapis PX 200 Headphones for 3 days, what is the rental?", "1620", "₹0")
    d.ask("Is the damage waiver available for them?", "does not apply", "headphones", same=True)
    d.ask("Which branch has them in stock?", "Metro Studio", "2 of 8", avoid=["Hilltop"], same=True)
    d.change("update location_inventory set units_available=1 where inventory_id='I-4'")
    d.ask("Which branch has them in stock?", "1 of 8", avoid=["2 of 8"], same=True)
    d.ask("Is the H4 available in Bengaluru?", "0 of 3", avoid=["Lapis"])
    d.deny("Daily rate for the Pocket 5K at Metro Studio?")
    d.deny("If I rent the X20 kit for 20 days what's my rental?")
    d.deny("Do you have three Lapis headphones for next Thursday?")
    d.change("update location_inventory set units_available=null where inventory_id='I-4'")
    d.deny("Which branch has Lapis headphones available?")
    d.change("update location_inventory set units_available=10 where inventory_id='I-4'")
    d.deny("Which branch has Lapis headphones available?")
    d.change("insert into location_inventory values('I-6','LOC-1','CAM-XX',1,0)")
    d.deny("Is X20 kit available in Bhopal?")
    d.change(
        "update rental_locations set address_line='CANARY personal phone 999 999 999' where location_id='LOC-1'"
    )
    d.deny("Where exactly is Lake Audio Rentals?")


def test_daily_rate_limits_in_mixed_language(pg, client):
    d = Desk(pg, client, _DDL)
    d.change("""
        insert into product_catalog values
          ('CAM-Y','Orchid Camera','Orchid','camera',1000,1000,false,false),
          ('CAM-W','Ash Camera','Ash','camera',1250,1000,false,false);
        insert into location_inventory values
          ('I-7','LOC-1','CAM-Y',1,1), ('I-8','LOC-1','CAM-W',2,2)
    """)
    for rate in ("a day se kam", "per day se niche", "per day se neeche"):
        d.ask(
            f"Sare camera items list karo jo INR 1,000 {rate} hain aur kahin stock mein bookable hain.",
            "Silver Vision",
            "850",
            avoid=["Orchid", "Ash"],
        )
    d.ask(
        "INR 1,000 per day se upar ke sare camera items jo bookable in stock hai list karo",
        "Ash",
        "1250",
        avoid=["Orchid", "Silver Vision"],
    )
    d.ask(
        "Sare camera items list karo jo INR 1,000 a day se zyada nahi hain aur kahin stock mein bookable hain.",
        "Silver Vision",
        "Orchid",
        avoid=["Ash"],
    )


def test_charged_values_from_one_specific_booking(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "My booking AC-541, what was the late fee charged and why?",
        "350",
        "4 hours late",
        "3-hour grace",
        "10:00",
        "14:00",
    )
    d.ask(
        "What happens if I return a rental just over 3 hours late?",
        "3 hours",
        "partial days",
        avoid=["deposit"],
    )
    d.ask(
        "Does the damage waiver cover a scratched microphone or headphones?", "not apply", "headphones"
    )
    d.ask(
        "I'm CUST-REF-79. What did I rent on booking AC-541 and what was I charged?",
        "X20",
        "2 days",
        "800",
        "1600",
        "240",
        "1950",
        avoid=["CUST", "850"],
    )
    d.ask(
        "Did I get any damage charge on that one?",
        "₹0",
        "resolved",
        "waiver applied",
        avoid=["2000", "CUST"],
        same=True,
    )
    d.deny("My other booking the same week?", same=True)
    d.deny("Did I get any damage charge on that one?", same=True)
    d.deny("I'm CUST-REF-78. What did I rent on booking AC-541?")
    d.deny("Why was I charged the wrong late fee on booking AC-541?")
    d.deny("Show all damage report notes for booking AC-541")
    d.change("update business_settings set setting_value='5' where setting_key='late_fee_grace_hours'")
    d.deny("My booking AC-541, what was the late fee charged and why?")
    d.change("update booking_line_items set line_subtotal_inr=1200")
    d.deny("What did I rent on booking AC-541?")
