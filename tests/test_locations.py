import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_location_attributes_and_unknowns(pg, client):
    d = Desk(
        pg,
        client,
        """
      create table branches(branch_code text primary key,branch_name text,city text,pin_code text,
         has_wifi boolean,has_rooftop boolean,is_active boolean,surcharge_pct numeric,opened_on date,public_extension text);
      insert into branches values
      ('BX-1','Aster Gate','Surat','050910',true,true,true,5.5,'2024-05-02','512'),
      ('BX-2','Aster Lane','Surat','050912',true,false,true,0,'2025-05-01','513'),
      ('BX-3','Wind Mill','Kochi','070050',true,true,false,7,'2025-04-02','514'),
      ('BX-4','Iris Arch','Kolkata','070071',false,true,true,5.5,'2026-04-01','CANARY');
    """,
    )
    d.ask("Which active branches have both a rooftop and WiFi?", "Gate", avoid=["Mill", "Lane", "Arch"])
    d.ask("Is Wind Mill still active?", "no", "inactive")
    d.ask("Are there any active branches in Kochi?", "no", "active")
    d.ask("Do you have any branches in Bareilly?", "no", "bareilly")
    d.ask("Bareilly mein koi active branch hai kya?", "no", "bareilly")
    d.ask("Which branches charge a 5.5 percent surcharge?", "Gate", "Arch", "5.5%", avoid=["Lane"])
    d.ask(
        "Kaunse active branches hain jahan koi surcharge nahi hai?", "Lane", "0%", avoid=["Gate", "Arch"]
    )
    d.ask("Which active branches don't have any surcharge?", "Lane", "0%", avoid=["Gate", "Arch"])
    d.ask("Which active branches have zero surcharge?", "Lane", "0%", avoid=["Gate"])
    d.ask("What about inactive branches?", "no", same=True)
    d.ask("Which active branch has the lowest surcharge?", "Lane", same=True)
    d.ask("Which branch is Aster Gate?", "Aster Gate", "BX-1", "Surat")
    d.ask("What is the branch code of Aster Lane?", "BX-2")
    d.ask("What is the surcharge at Aster Gate?", "5.5%")
    d.ask("Is that location active?", "yes", "active", "Gate", same=True)
    d.ask("What is its postal code?", "050910", same=True)
    d.ask("Which city is it in?", "surat", same=True)
    d.ask("Where is Aster Lane located?", "aster lane", "surat")
    d.ask("Is this location still active?", "yes", "active", "lane", same=True)
    d.ask("When was Aster Lane opened?", "1 May 2025")
    d.ask("Does Aster Lane have a rooftop?", "no", "rooftop")
    d.deny("Which stores have a swimming pool?")
    d.deny("What is the distance to Aster Gate?")
    d.deny("Does the Aster Gate branch have wifi and a sauna?")
    d.deny("What is Aster Lane's owner's personal contact number?")
    d.change("UPDATE branches SET has_wifi=NULL WHERE branch_code='BX-2'")
    d.deny("Which branches in Surat have WiFi?")


def test_weekend_on_related_calendar(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table hubs(id text primary key,hub_name text,has_parking bool);
    insert into hubs values ('XA','Violet Centre',true),('XB','Valley Road',true),('XC','Lake Tower',false);
    create table schedules(hub_ref text primary key references hubs,open_time time,close_time time,open_weekends bool);
    insert into schedules values('XA','10:00','19:00',true),('XB','09:00','21:00',false),('XC','09:00','20:00',true);
    """,
    )
    d.ask("What are opening and closing times at Violet Centre?", "10:00", "19:00", avoid=["09:00"])
    d.ask("What time is Valley Road open?", "09:00", "21:00", "closed on weekends")
    d.ask("Is Valley Road open on Sunday?", "closed", avoid=["09:00"])
    d.ask("Which hubs have parking and are open on weekends?", "Violet", avoid=["Valley", "Lake"])
    d.ask("Which hubs are open on the weekend?", "Violet", "Lake", avoid=["Valley"])
    d.ask("Does Lake Tower offer parking?", "no", "parking")
    d.deny("Is Valley Road open now?")
    d.deny("What are your hours at Violet Crescent?")


def test_noun_in_name_does_not_pick_an_unrelated_inactive_branch(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table garage_locations(garage_code text primary key, garage_name text, city text, total_bays int,
            established_year int, has_ev_charging boolean, is_active boolean);
        insert into garage_locations values
            ('D12','Sunshine Repairs','Rohtak',7,1998,true,true),
            ('D13','Waterside Workshop','Kota',4,2013,false,true),
            ('D14','Drift Garage & Service','Shimla',2,1990,true,false);
        create table workshop_settings(setting_key text,setting_value text);
        insert into workshop_settings values ('max_vehicles_per_day','9');
        create table service_policies(topic text,rule_text text);
        insert into service_policies values ('Limit', 'Maximum 9 vehicles are serviced per garage per day.');
    """,
    )
    d.ask("Kaunse garage mein EV charging hai?", "Sunshine", "charging", avoid=["Waterside", "Drift"])
    d.ask("Which garage has the most bays?", "Sunshine", "7", avoid=["Waterside"])
    d.ask("Waterside Workshop mein kitne bays hain?", "4", "Kota")
    d.ask(
        "Sunshine Repairs me EV charging hai kya? Aur ye garage kab se chal raha hai?",
        "charging",
        "1998",
    )
    d.ask("Shimla me kaunsa garage active hai aur usme kitne bays hain?", "inactive", "2 bays")
    d.ask(
        "Garage locations me sabse purana garage kaunsa hai aur kis city me hai?",
        "Sunshine",
        "Rohtak",
        "1998",
    )
    d.ask(
        "Mere paas 5 gaadiyan hain. Sunshine Repairs ek din me kitni gaadiyan serve kar sakta hai?",
        "9 vehicles",
        "within",
        "confirmation",
    )
    d.ask("Can you service 10 vehicles in a day at Sunshine Repairs?", "9 vehicles", "over")
    d.deny("Can I bring 5 vehicles tomorrow to Sunshine Repairs for a free inspection?")
    d.deny("Is the Drift Garage street address available?")
    d.deny("Which outlet was it?")
    d.change("update garage_locations set has_ev_charging=true where garage_code='D13'")
    d.ask("Kaun se garage mein EV charging hai?", "Sunshine", "Waterside", avoid=["Drift"])
    d.change("update garage_locations set has_ev_charging=null where garage_code='D13'")
    d.deny("Which garages have EV charging?")


def test_branch_opened_and_mode(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table branch_centres(branch_id text primary key,centre_name text,city text, mode text,
            opened_on date,is_active bool);
        insert into branch_centres values('BR-P01','Winter Garden','Nagpur','Hybrid','2018-05-06',true);
    """,
    )
    d.ask("Winter Garden branch ka mode kya hai aur woh kab khula?", "Hybrid", "6 May 2018")
    d.deny("Winter Garden branch ka payment mode kya hai?")
