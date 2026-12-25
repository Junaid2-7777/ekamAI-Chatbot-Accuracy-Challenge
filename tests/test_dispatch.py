"""Normalized routes, assigned vehicles, capacities and actual timestamps."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def buses(pg, client):
    return Desk(
        pg,
        client,
        """
        create table settings(currency text,tz_offset text);
        insert into settings values ('INR','UTC+05:30');
        create table fleet_inventory(bus_id text primary key, bus_type text,total_seats int,has_wifi bool,has_charging bool,has_water bool);
        insert into fleet_inventory values('V501','AC Seater',28,true,true,true),('V502','Non-AC Seater',31,false,false,true),
            ('V503','Sleeper',42,true,false,true),('V504','Comfort Coach',26,true,true,false);
        create table route_pricing(route_id text primary key,origin_city text,dest_city text,base_fare numeric,peak_multiplier numeric);
        insert into route_pricing values ('RA4','Chennai','Madurai',860,1.25),('RA5','Madurai','Chennai',900,1.2),
            ('RA6','Mysore','Salem',750,1.05);
        create table trip_schedules(trip_id text primary key,bus_id text references fleet_inventory,route_id text references route_pricing,
            planned_departure timestamptz,actual_departure timestamptz,planned_arrival timestamptz,actual_arrival timestamptz);
        insert into trip_schedules values ('T003','V501','RA4','2025-01-10 23:55+05:30','2025-01-11 00:10+05:30',
            '2025-01-11 06:30+05:30','2025-01-11 07:10+05:30'),
            ('T004','V502','RA5','2025-01-11 21:45+05:30','2025-01-11 21:45+05:30',
            '2025-01-12 06:30+05:30','2025-01-12 06:13+05:30'),
            ('T005','V504','RA6','2025-01-12 08:15+05:30','2025-01-12 08:20+05:30',
            '2025-01-12 11:15+05:30',null);
        create table passenger_bookings(booking_ref text primary key,trip_id text references trip_schedules,seat_number int,ticket_status text,booking_timestamp timestamptz);
        insert into passenger_bookings values ('BN-802','T005',7,'Confirmed','2025-01-10 19:00+00');
    """,
    )


def test_vehicle_features_are_filtered_after_capacity_not_inferred_from_brand(pg, client):
    d = buses(pg, client)
    d.ask("Which bus type runs trip T004?", "V502", "Non-AC Seater", avoid=["V501"])
    d.ask("Does bus V501 have wifi and charging?", "yes", "wifi", "charging")
    d.ask("And water?", "yes", "water", same=True)
    d.ask("Is there any bus in the fleet with charging but no water?", "V504", avoid=["V503", "V501"])
    d.ask("Which buses have water and at least 31 seats?", "V502", "V503", avoid=["V501", "V504"])
    d.ask("Which of those has wifi?", "V503", same=True, avoid=["V502", "V504"])
    d.ask("Does it have charging?", "no", "V503", same=True, avoid=["V502", "V504"])
    d.deny("AC buses under 28 seats that have wifi?")
    d.deny("How many empty seats now on trip T005?")
    d.deny("Do buses have free wifi and breakfast?")
    d.deny("Is wheelchair seating available on bus V501?")
    d.change("update fleet_inventory set bus_type='AC Coach' where bus_id='V504'")
    d.ask("AC buses under 28 seats that have wifi?", "V504", "26", avoid=["V501", "V503"])
    d.change("update fleet_inventory set has_water=null where bus_id='V504'")
    d.deny("Does V504 have water?")


def test_fares_are_directional_and_peak_is_conditional(pg, client):
    d = buses(pg, client)
    d.ask("What is the base fare for the Chennai to Madurai route?", "860", avoid=["900", "1075"])
    d.ask("What is the peak multiplier?", "1.25", same=True)
    d.ask("So what is the peak fare?", "1075", "860", same=True)
    d.ask("Base fare to Chennai from Madurai?", "900", avoid=["860"])
    d.deny("Peak fare to Coimbatore from Chennai?")
    d.deny("Is trip T005 a peak trip?")
    d.deny("What's the peak fare with a student discount on Chennai to Madurai?")
    d.change("update route_pricing set peak_multiplier=null where route_id='RA4'")
    d.deny("What is the peak fare from Chennai to Madurai?")


def test_planned_times_and_actual_delays_by_local_day(pg, client):
    d = buses(pg, client)
    d.ask(
        "Trip T003 was delayed. How many minutes late did it depart and arrive?",
        "15 minutes",
        "40 minutes",
    )
    d.ask("What about T004?", "on time", "17 minutes early", same=True)
    d.ask("And T005 departure?", "5 minutes late", same=True)
    d.ask("When did T003 actually depart?", "11 Jan", "00:10")
    d.ask("Planned arrival for T005?", "12 Jan", "11:15")
    d.deny("When did trip T005 actually arrive?")
    d.deny("How late did T005 arrive?")
    d.deny("How late did trip T500 arrive?")
    d.ask("What trip and seat is booking BN-802 on?", "T005", "seat 7")
    d.ask("When was it booked?", "11 Jan", "00:30", same=True)
    d.change(
        "update trip_schedules set actual_arrival=actual_departure - interval '1 hour' where trip_id='T003'"
    )
    d.deny("How late did T003 arrive?")
