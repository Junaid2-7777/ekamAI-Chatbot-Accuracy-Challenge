"""Layout details, inclusion, applicability and historical event times."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

DDL = """
 create table business_settings(setting_key text primary key, setting_value text, description text);
 insert into business_settings values
   ('currency','INR',null),('as_of_date','2026-11-10',null),('timezone','Asia/Kolkata',null),
   ('gst_rate_percent','12','GST rate on venue rental services');
 create table venue_halls(hall_id text primary key,hall_name text,branch_location text,
   max_guests_theatre int,max_guests_banquet int,base_rent_numeric numeric,
   ac_furnished bool,projector_included bool,parking_slots int,active bool);
 insert into venue_halls values
   ('X1','Lake Pavilion','Hebbal, Bengaluru',600,400,42000,true,false,66,true),
   ('X2','Mango Terrace','Whitefield, Bengaluru',770,395,39000,false,true,130,true),
   ('X3','Marine Arcade','South, Chennai',600,450,12000,true,true,80,true),
   ('X4','Twin Pavilion','West, Bengaluru',700,520,80000,true,true,20,false);
 create table venue_layouts(layout_id text primary key,hall_id text references venue_halls,
    layout_name text,max_capacity int,setup_hours int,extra_chair_charge numeric,linen_included bool);
 insert into venue_layouts values
    ('A1','X1','Theatre Style',600,2,115,true),
    ('A2','X1','Gala Dinner',270,3,230,false),
    ('A3','X2','Theatre Style',770,1,150,false);
 create table add_ons(addon_id text primary key,addon_name text,category text,unit_measure text,
   unit_price numeric,applicable_halls text,active bool);
 insert into add_ons values
   ('C1','Rose Gate','Decor','per_event',7500,'X1;X3',true),
   ('C2','Twinkle Lights','Decor','per_event',8500,'X1;X2',true),
   ('C3','Silk Flowers','Decor','per_event',9000,'X1;X3',true),
   ('C4','Paper Drapes','Decor','per_event',4000,'X1;X2',false),
   ('C5','Projector and Screen','Audio Visual','per_event',3150,'X1;X3',true);
 create table venue_policies(policy_id integer primary key,category text,rule_text text,applies_to text);
 insert into venue_policies values
   (1,'Cancellation','Cancellations made 11 to 28 days before the event date incur a 27 percent penalty on the total payable amount.','All halls'),
   (2,'Cancellation','Exception: For bookings in X1 (Lake Pavilion), the penalty is reduced by 6 percentage points if the venue can be re-rented for the same date.','X1 only'),
   (3,'Cancellation','Cancellations made within 11 days of the event date forfeit the entire advance payment.','All halls');
 create table bookings(booking_ref text primary key,hall_id text references venue_halls,event_date date,
   event_start timestamptz,event_end timestamptz,actual_event_end timestamptz,
   teardown_end timestamptz,actual_teardown_end timestamptz,advance_paid numeric,total_payable numeric, status text);
 insert into bookings values
   ('BKG-2026-0342','X1','2026-02-06','2026-02-06T20:00+05:30','2026-02-06T23:55+05:30',
    '2026-02-07T00:15+05:30','2026-02-07T01:30+05:30','2026-02-07T01:20+05:30',8800,72100,'Completed');
"""


def test_seating_and_included_features(pg, client):
    d = Desk(pg, client, DDL)
    d.ask("What's the base rent for Mango Terrace in Whitefield?", "39000", "whitefield")
    d.ask(
        "Which halls in Bengaluru can seat at least 400 people banquet style and are AC furnished?",
        "Lake Pavilion",
        "400",
        avoid=("Twin", "Marine", "Mango"),
    )
    d.ask(
        "What's the extra chair charge for Theatre Style at Lake Pavilion?", "115", avoid=("150", "230")
    )
    d.ask("And is linen included?", "linen is included", same=True)
    d.ask("Is Lake Pavilion AC?", "AC furnished")
    d.ask("Projector bhi nahi hai na?", "not included", same=True)
    d.ask("How many parking spaces at Mango Terrace?", "130")
    d.deny("What's the base rent for Lake Pavilion in May next year?")
    d.deny("Is Mango Terrace available for a wedding tomorrow?")
    d.ask(
        "What's the extra chair charge for Lake Pavilion?", "gala dinner", "230", "theatre style", "115"
    )
    d.ask("Can Lake Pavilion seat 350 guests banquet style?", "400")
    d.ask("Can Lake Pavilion seat 401 guests banquet style?", "no", "400")
    d.deny("Is there a pool at Lake Pavilion?")


def test_extra_selection_price_and_tax_scope(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "List all active decor add-ons under ₹9,000 that work at Lake Pavilion or Mango Terrace.",
        "rose gate",
        "twinkle lights",
        avoid=("silk flowers", "paper drapes", "projector"),
    )
    d.ask("Twinkle Lights Mango me milega?", "8500", "Mango", same=True)
    d.change("update add_ons set unit_price=7250 where addon_id='C2'")
    s = d.ask("Aur sasta kaunsa hai un dono me?", "7250", "7500", avoid=("8500",), same=True)
    assert s.index("twinkle lights") < s.index("rose gate")
    d.ask("Is Rose Gate available at Mango Terrace?", "not listed", "mango")
    d.ask(
        "List active decor add-ons at both Lake Pavilion and Mango Terrace",
        "Twinkle",
        avoid=("Rose", "Paper", "Silk"),
    )
    d.ask("Is Paper Drapes active?", "inactive")
    d.ask(
        "If I book 4 Projector and Screen add-ons at ₹3150 each, what's the total?", "12600", "per event"
    )
    d.ask("GST lagega uspe?", "if", "1512", "14112", same=True)
    d.change("update add_ons set unit_price=4000 where addon_id='C5'")
    d.ask("Toh 4 projector ka final kitna?", "if", "16000", "17920", avoid=("14112",), same=True)
    d.deny("If I book 4 Projector and Screen add-ons at ₹150 each, what's the total?")
    d.deny("List decor add-ons under $9000 at Lake Pavilion")


def test_conditional_policy_and_overnight_event(pg, client):
    d = Desk(pg, client, DDL)
    d.ask(
        "If I cancel my Lake Pavilion booking 17 days before the event and it gets re-rented for the same date, what penalty applies?",
        "27 percent",
        "6 percentage points",
        "21%",
    )
    d.ask(
        "Agar main Lake Pavilion booking event se 17 din pehle cancel karun aur same date ke liye hall dobara rent ho toh kitni penalty lagegi?",
        "27 percent",
        "21%",
        "6 percentage points",
    )
    d.ask(
        "If I cancel my Mango Terrace booking 17 days before the event, what penalty applies?",
        "27 percent",
        avoid=("21%", "6 percentage"),
    )
    d.deny("If I cancel my Lake Pavilion booking 11 days before the event, what penalty applies?")
    d.ask(
        "For my BKG-2026-0342, what was the actual event end time and total payable?",
        "00:15",
        "72100",
        avoid=("01:20",),
    )
    d.ask("Kitna late chala?", "20 minutes late", "23:55", same=True)
    d.ask("Advance kitna tha?", "8800", same=True)
    d.ask("Was teardown late at my BKG-2026-0342?", "10 minutes early")
    d.deny("Was there a damage charge on BKG-2026-0342?")
    d.deny("How late did my friend's BKG-2026-0342 end?")
