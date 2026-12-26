import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_catalog_parent_competes_with_named_independent_children(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table global_settings(currency text);
        insert into global_settings values ('INR');
        create table studio_locations(location_code text primary key,studio_name text,area text,city text,opened_on date,is_active bool,floor_capacity int);
        insert into studio_locations values('S17','Evening Arts','Cliff Road','Pune','2026-02-04',true,25),('S18','Evening Arts','Darbar Lane','Pune','2026-02-02',true,35),
          ('S19','Mount Rooms','Chowk','Indore','2022-01-07',false,40);
        create table class_formats(format_id text primary key,format_title text,discipline text,default_duration_min int,base_fee int);
        insert into class_formats values('CA1','Night Music','Sound',110,525),('CA2','Good Morning Bells','Sound',45,700),
         ('CA3','Noon Recital','Sound',60,800),('CA4','Late Clocks','Sound',20,675);
        create table scheduled_batches(batch_ref text primary key,format_id text references class_formats,location_code text references studio_locations,weekday_label text,seats_total int, seats_taken int);
        insert into scheduled_batches values ('V-202','CA1','S17','Saturday',25,16),('V-203','CA1','S18','Monday',32,18),('V-204','CA3','S17','Monday',16,1);
        create table supply_kits(kit_code text primary key,kit_label text,format_id text references class_formats,kit_price int);
        insert into supply_kits values ('K3','String Set','CA2',30),('K5','Bell Set','CA1',55),('K6','Voice Pad','CA3',65);
        create table membership_plans(plan_code text primary key,plan_name text,credits int,price_inr int);
        insert into membership_plans values('X1','Glass Four Pass',4,800),('X2','Silver Eight Pass',8,1200);
        """,
    )
    d.ask("What is the base fee for Night Music?", "525", avoid=["Bell", "55", "Saturday", "Monday"])
    d.ask(
        "Mujhe Sound classes chahiye under 700 INR base fee, which ones?",
        "Night Music",
        "Late Clocks",
        avoid=["Bell", "Noon", "Monday", "Set", "700", "Pad"],
    )
    d.ask("What is the duration of Good Morning Bells?", "45 minutes", avoid=["String"])
    d.ask("And for Noon Recital?", "60 minutes", same=True, avoid=["Monday", "Voice"])
    d.ask("How many seats left in batch V-202?", "9", avoid=["18 seats", "14 seats"])
    d.ask(
        "What is the total number of credits for one Glass Four and one Silver Eight pass together?",
        "12 credits",
        avoid=["2000", "800"],
    )
    d.ask("How much is the Bell Set kit?", "55", avoid=["525"])
    d.ask("What is the floor capacity of Evening Arts Cliff Road?", "25", avoid=["35", "Darbar"])
    d.ask("Show me all active studios in Pune", "Cliff Road", "Darbar Lane", avoid=["Mount"])
    d.ask("Which one opened first?", "Darbar", "2 Feb", same=True, avoid=["Cliff"])
    d.ask("Is the other one also active?", "yes", "Cliff", same=True, avoid=["Darbar"])
    d.change("UPDATE studio_locations SET opened_on='2026-02-01' where location_code='S17'")
    d.ask("Which of these two opened first?", "Cliff", "1 Feb", same=True, avoid=["Darbar"])
    d.ask("What is the area of S18?", "Darbar Lane", avoid=["Cliff"])
    d.deny("What is the combined cost of Night Music and a made up kit?")


def test_a_branch_can_hold_a_copy_that_cannot_be_loaned(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table library_branches(branch_id text primary key,branch_name text,city text,opens_at time,closes_at time);
        insert into library_branches values ('LL1','Highland Public Library','Pune','08:30','20:00'),('LL2','Lane Library','Agra','09:00','17:30');
        create table book_catalogue(isbn text primary key,title text,edition int, genre text);
        insert into book_catalogue values('IE1','Small Cars',2,'Auto'),('IE2','Brake Lights',1,'Auto'),
          ('IE3','Sea Kayaks',1,'Sport'),('IE4','White Water',2,'Sport');
        create table physical_copies(copy_id text primary key, isbn text references book_catalogue,branch_id text references library_branches,
          current_status text,is_damaged boolean);
        insert into physical_copies values('CP1','IE1','LL1','loaned',false),('CP2','IE2','LL2','maintenance',true),
          ('CP3','IE3','LL1','available',false),('CP4','IE4','LL2','loaned',false);
    """,
    )
    d.ask("Highland Public Library kitne baje band hota hai?", "20:00")
    d.ask("Is any copy of Brake Lights available to borrow?", "0", "maintenance")
    d.ask("Is Small Cars available in Pune?", "0", "loaned")
    d.ask("Which branch has it?", "Highland", "loaned", same=True, avoid=["1 copy", "available at"])
    d.ask("Which edition is that?", "2", same=True)
    d.ask(
        "I need books in Sport genre that are available right now. Any?",
        "Sea Kayaks",
        avoid=["White Water"],
    )
    d.ask("Show me books from Auto genre with edition 1", "Brake Lights", avoid=["Small Cars"])
    d.ask("Is it there in Agra?", "maintenance", "0 copies", same=True, avoid=["Small Cars"])
    d.ask("Which branch stocks it?", "Lane Library", "maintenance", same=True, avoid=["Highland"])
    d.ask("Do you have any copy of Sea Kayaks that can be borrowed?", "1 copy", avoid=["White Water"])
    d.change("update physical_copies set current_status='available' where isbn='IE2'")
    d.deny("Is any copy of Brake Lights available to borrow?")
    d.change("update physical_copies set is_damaged=false where isbn='IE2'")
    d.ask("Is any copy of Brake Lights available to borrow?", "1 copy")
    d.deny("Who borrowed Small Cars?")
