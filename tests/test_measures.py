"""Public grains, assignment of quantities, and replay of ordered selections."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_role_price_and_departures(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table global_settings(currency text,tax_percent numeric);
    insert into global_settings values ('INR',8);
    create table excursions(tour_code text primary key,tour_name text,region text,nights int,adult_rate numeric,child_rate numeric,min_adults int,is_active boolean);
    insert into excursions values('X2','Blue Ridge','Delta',3,1550,725,2,true),('X3','Azure Palace','East',1,750,320,1,true),('X4','Cedar Grove','North',2,900,480,3,false);
    create table departures(departure_code text primary key,tour_code text references excursions,depart_date date,depart_time time,return_date date,total_seats int,seats_booked int,status text);
    insert into departures values('D-12','X2','2027-05-03','06:45','2027-05-06',10,7,'open'),
      ('D-13','X2','2027-06-11','08:10','2027-06-14',10,10,'full'),
      ('D-14','X3','2027-04-19','18:45','2027-04-20',30,4,'open'),
      ('D-20','X4','2027-05-05','08:45','2027-05-07',18,12,'cancelled');
    """,
    )
    d.ask("Which tours are active in Delta?", "Ridge", avoid=["Palace", "Grove"])
    d.ask("What is the adult rate for Blue Ridge?", "1550", avoid=["725"])
    d.ask("Base cost of Blue Ridge for 2 adults and 1 child?", "3825", "1550", "725")
    d.ask("How much for Blue Ridge for 2 adults and 1 child including tax?", "3825", "306", "4131")
    d.ask("Cost of Blue Ridge for 1 adult and 3 children?", "at least 2", avoid=["3725"])
    d.ask("Is there an active tour available in North?", "unavailable")
    d.ask("Which tours have a minimum requirement of 2 adults?", "Ridge", "2", avoid=["Palace"])
    d.ask("How many nights does that one last?", "3 night", same=True)
    d.ask("Child rate for it?", "725", avoid=["1550"], same=True)
    d.ask("What is the return date for departure D-12?", "6 May 2027")
    d.ask("And what time does it depart?", "06:45", same=True)
    d.deny("What is the return date for departure D-120?")
    d.deny("Reserve the trip for three adults and a child")
    d.deny("How many nights is Blue Ridge with complimentary meals?")
    d.deny("What is the return date for departure D-12 in Pineville?")


def test_filter_by_level_and_rank_at_asked_grain(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table courses(id int primary key,title text,language_name text,level_band text,session_count int,list_price_inr integer,active bool);
        insert into courses values (1,'Tamil Dawn','Tamil','basic',6,850,true),(2,'Sunrise French','French','basic',7,800,true),
          (3,'French Sprint','French','advanced',9,710,false),(4,'Second Wind','Tamil','advanced',10,900,true);
        create table batches(batch_code text primary key,course_id int references courses, seats_total int, seats_taken int,batch_status text,start_date date,end_date date);
        insert into batches values ('T8',1,18,6,'scheduled','2027-03-01','2027-04-21'),
         ('T9',2,15,4,'scheduled','2027-02-22','2027-04-15'),
         ('T10',3,14,9,'completed','2027-01-01','2027-02-14'),
         ('T11',4,12,12,'full','2027-03-02','2027-05-15');
    """,
    )
    d.ask(
        "Total number of seats taken across all scheduled batches?",
        "10 seats",
        avoid=["12 seats", "18", "15"],
    )
    d.ask("Show me the active basic courses", "Tamil Dawn", "Sunrise", avoid=["Sprint", "Second"])
    d.ask("Which of those is the cheapest?", "Sunrise", "800", avoid=["Tamil", "710"], same=True)
    d.ask("How many sessions does it have?", "7", "Sunrise", avoid=["Tamil"], same=True)
    d.change("UPDATE courses SET list_price_inr=720 WHERE id=1")
    d.ask("And what is its price?", "Tamil", "720", avoid=["Sunrise", "800"], same=True)
    d.ask("Any active advanced courses in French?", "unavailable")
    d.ask("When does batch T9 start?", "22 Feb")
    d.ask("When does it end?", "15 Apr", same=True)
    d.deny("Will you register me for French Sprint?")
    d.deny("Total seats booked across all scheduled batches in Lisbon?")
    d.deny("How many sessions does Tamil Dawn have in the special summer edition?")


def test_advertised_period_is_not_prorated(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table plans(plan_id text primary key, plan_label text, duration_days int, price_inr numeric);
        insert into plans values ('X1', 'Daily Pass',1,480),('X7','Flexi Access',7,1400);
    """,
    )
    d.ask("What is the daily price of the Daily Pass plan?", "480", "per day", avoid=["1400"])
    d.ask("How long is its duration?", "1 day", same=True)
    d.deny("What is the daily price of Flexi Access?")


def test_individual_resources_and_ratings(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table facilities(site_id text primary key,site_name text,city text);
        insert into facilities values('P-1','Quartz Park','Surat'),('P-2','City Plaza','Jaipur'),('P-3','Pearl Mill','Surat');
        create table plug_types(plug_code text primary key, standard_name text,max_kw int);
        insert into plug_types values('K7','Solar Channel',55),('L8','Induction',21);
        create table charging_points(point_id text primary key,site_id text references facilities,plug_code text references plug_types,rate_per_unit numeric,is_functional boolean);
        insert into charging_points values('M01','P-1','K7',12,true),('M02','P-2','K7',14,true),('M03','P-3','K7',10,false),('M04','P-2','L8',10,true);
        create table settings(currency_code text);
        insert into settings values('USD');
    """,
    )
    d.ask("What is the rate per unit for K7 at City Plaza?", "M02", "14", "City Plaza", avoid=["M01"])
    d.ask(
        "List all functional charging points with their plug standard and rate per unit",
        "M01",
        "M02",
        "M04",
        "12",
        "14",
        "10",
        avoid=["M03"],
    )
    d.ask("Is there a functional point at Pearl Mill?", "no", "M03")
    d.ask("At Pearl Mill, is any charging point functional right now?", "no", "M03", avoid=["M01"])
    d.ask("At Quartz Park, is any charging point functional right now?", "yes", "M01")
    d.deny("At Quartz Park, is any charging point free and functional right now?")
    d.deny("Is the functional charging point at Quartz Park occupied?")
    d.ask("Maximum kW for L8?", "21", "kw")
    d.ask(
        "What is the rate per unit at the station where that plug is used?",
        "10",
        "City Plaza",
        same=True,
    )
    d.ask("List all functional K7 points with their rates", "M01", "M02", avoid=["M03", "M04"])
    d.ask("Which of these is the cheapest?", "M01", "12", avoid=["M02", "M04"], same=True)
    d.ask("What is the site name for the cheapest point?", "Quartz", same=True)
    d.deny("Who used the last available K7 point at City Plaza?")
