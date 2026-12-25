"""Listing facts, actual charges, inspection results and deposit movements."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def assets(pg, client):
    return Desk(
        pg,
        client,
        """
        create table business_settings(currency text,timezone text);
        insert into business_settings values ('INR','Asia/Kolkata');
        create table branch_locations(branch_code text primary key,branch_name text,city text,accepts_walkin bool,daily_multiplier numeric);
        insert into branch_locations values ('A70','Park Lane','Pune',false,1.3),('B50','Shutter World','Kanpur',true,1.1);
        create table gear_items(gear_tag text primary key,gear_title text,gear_class text,branch_code text references branch_locations,listed_rate numeric,security_deposit int,replacement_value int,is_rentable bool);
        insert into gear_items values ('LR-301','Luna Kit','lighting','A70',599,2000,23000,true),('LR-302','Glass Lamp','lighting','A70',800,3200,30000,false),
            ('LR-309','Lower Sun 720','camera_body','B50',750,4100,25000,true), ('LR-310','Snow Probe','camera_body','B50',650,2800,13800,false);
        create table rental_bookings(booking_ref text primary key,gear_tag text references gear_items,pickup_branch text references branch_locations,booking_state text,quoted_days int,planned_from timestamptz,actual_from timestamptz,planned_to timestamptz,actual_to timestamptz);
        insert into rental_bookings values ('RET-007','LR-309','B50','closed',3,'2025-03-28 16:00+05:30','2025-03-28 16:20+05:30','2025-03-31 16:00+05:30','2025-04-01 09:00+05:30'),
         ('RET-009','LR-301','A70','active',2,'2025-04-03 08:00+05:30','2025-04-03 08:05+05:30','2025-04-05 08:00+05:30',null);
        create table booking_charges(charge_ref int primary key,booking_ref text references rental_bookings,charge_kind text,amount numeric,is_waived bool);
        insert into booking_charges values(11,'RET-007','base_rental',2475,false),(12,'RET-007','late_fee',400,false),(14,'RET-007','tax',200,false),
            (15,'RET-009','base_rental',1198,false),(16,'RET-009','late_fee',500,true);
        create table return_inspections(inspection_ref text primary key,booking_ref text references rental_bookings,inspected_at timestamptz,condition_grade text,missing_parts int,damage_cost numeric,deposit_released bool);
        insert into return_inspections values('INS-13','RET-007','2025-04-01 09:10+05:30','fair',2,600,false);
        create table deposit_ledger(ledger_ref text primary key,booking_ref text references rental_bookings,held_amount numeric,released_amount numeric,held_on date,released_on date);
        insert into deposit_ledger values('LT-03','RET-007',4100,3500,'2025-03-28','2025-04-02'),('LT-07','RET-009',2000,0,'2025-04-03',null);
    """,
    )


def test_available_means_rentable_at_that_branch(pg, client):
    d = assets(pg, client)
    d.ask("Park Lane wale store pe walk-in allow hai kya?", "no", avoid=["Kanpur"])
    d.ask("Does Shutter World accept walk-ins?", "yes")
    d.ask("Luna Kit kahan milega?", "Park Lane", "Pune")
    d.ask("Uska security deposit kitna hai?", "2000", same=True, avoid=["23000"])
    d.ask("What is the listed rate for Lower Sun 720?", "750", avoid=["825"])
    d.ask("And the replacement value?", "25000", same=True, avoid=["4100"])
    d.ask("Show me all camera bodies available in Kanpur", "Lower Sun", avoid=["Snow", "Luna"])
    d.ask("Is it rentable?", "yes", same=True)
    d.ask("What is its tag?", "LR-309", same=True)
    d.ask("Is there any rentable camera body in Pune?", "no", "Kanpur", avoid=["Snow"])
    d.ask("Is Glass Lamp rentable?", "no", avoid=["599", "Luna"])
    d.deny("Show camera bodies available in London")
    d.deny("Is Lower Sun 720 free for pickup tomorrow?")
    d.deny("What's the new replacement value for my stolen camera?")


def test_charges_use_actual_rows_instead_of_current_daily_price(pg, client):
    d = assets(pg, client)
    d.ask(
        "Base rental plus late fee for booking RET-007?", "2475", "400", "2875", avoid=["3075", "2250"]
    )
    d.ask("How many days was RET-007 quoted for?", "3 days")
    d.ask("And total base rental for it?", "2475", same=True)
    d.ask("Rate per day for that item?", "825", "750", "listed", same=True)
    d.ask("Total charges on booking RET-009?", "1198", "waived", "500", avoid=["1698"])
    d.ask("When was gear actually returned on booking RET-007?", "1 Apr", "09:00", avoid=["31 Mar"])
    d.ask("Actual pickup time on booking RET-009?", "08:05", avoid=["08:00"])
    d.deny("When was booking RET-009 actually returned?")
    d.deny("Is my deposit paid on booking RET-007?")
    d.change("update booking_charges set is_waived=null where charge_ref=12")
    d.deny("Base rental plus late fee for booking RET-007?")
    d.ask("Base rental for booking RET-007?", "2475", avoid=["400"])
    d.deny("What is the base rental plus express fee on booking RET-007?")


def test_conflicting_deposit_marks_and_actual_movements(pg, client):
    d = assets(pg, client)
    d.ask("RET-007 ka inspection kaisa tha?", "fair", "2", "missing")
    d.ask("Damage cost kitna tha?", "600", same=True)
    d.ask(
        "Deposit release hua?",
        "3500",
        "4100",
        "not released",
        "600",
        same=True,
        avoid=["fully released"],
    )
    d.ask("When was that released?", "2 Apr", "3500", same=True)
    d.ask("How much of the deposit is still held on booking RET-009?", "2000", avoid=["4100"])
    d.deny("What was the inspection grade for booking RET-009?")
    d.deny("Why was my deposit withheld on booking RET-007?")
    d.deny("Release my deposit for booking RET-007")
    d.change("update deposit_ledger set released_amount=4200 where booking_ref='RET-007'")
    d.deny("Was the deposit released for booking RET-007?")
    d.change(
        "insert into return_inspections select 'INS-17',booking_ref,inspected_at,'Good',0,0,true from return_inspections"
    )
    d.deny("How was the inspection on booking RET-007?")
