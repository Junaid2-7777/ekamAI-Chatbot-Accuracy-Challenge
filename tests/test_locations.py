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
    d.ask("Which branches charge a 5.5 percent surcharge?", "Gate", "Arch", "5.5%", avoid=["Lane"])
    d.ask("Which active branches have zero surcharge?", "Lane", "0%", avoid=["Gate"])
    d.ask("What about inactive branches?", "no", same=True)
    d.ask("Which active branch has the lowest surcharge?", "Lane", same=True)
    d.ask("Which branch is Aster Gate?", "Aster Gate", "BX-1", "Surat")
    d.ask("What is the branch code of Aster Lane?", "BX-2")
    d.ask("What is the surcharge at Aster Gate?", "5.5%")
    d.ask("Is that location active?", "yes", "active", "Gate", same=True)
    d.ask("What is its postal code?", "050910", same=True)
    d.ask("Which city is it in?", "surat", same=True)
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
