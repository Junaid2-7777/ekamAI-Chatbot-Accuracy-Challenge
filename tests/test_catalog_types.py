"""A single business can sell one-off services alongside recurring access."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

MIXED = """
create table business_settings(currency text);
insert into business_settings values ('INR');
create table locations(site_id int primary key, site_name text, city text, active boolean);
insert into locations values (4,'Mango House','Nagpur',true);
create table salon_services(service_code text primary key, service_name text, base_price numeric, is_available boolean);
insert into salon_services values
 ('CA1','Garden Trim',1800,true), ('CA2','Steam Ritual',3200,true), ('CA3','Hand Spa',140,false);
create table membership_tiers(tier_code text primary key, tier_name text, monthly_fee numeric, priority_booking boolean);
insert into membership_tiers values
 ('TY1','Olive Select',299,false), ('TY2','Orchid Extra',399,true);
"""


def test_service_rank_does_not_include_a_monthly_fee(pg, client):
    d = Desk(pg, client, MIXED)
    d.ask(
        "Sabse sasta available service kaunsa hai?",
        "Garden Trim",
        "1800",
        avoid=["Olive", "Hand", "299"],
    )
    d.ask("Which is the cheapest membership plan?", "Olive Select", "299", "month", avoid=["Garden"])
    d.ask("Where is Mango House?", "Nagpur")
    d.ask(
        "Sabhi available services mein se sabse mehnga kaunsa hai aur uska price kya hai?",
        "Steam Ritual",
        "3200",
        same=True,
        avoid=["Mango", "Olive"],
    )
    d.ask("Which services cost less than 2,000?", "Garden Trim", avoid=["Hand", "Orchid", "Steam"])
    d.deny("Which is the cheapest option?")
    d.change("UPDATE locations SET site_name='Marigold Services', active=false")
    d.ask("Is Marigold Services active?", "no", "inactive", avoid=["Olive", "Steam"])
    d.change("UPDATE salon_services SET base_price=1800 WHERE service_code='CA2'")
    d.ask("Which service is cheapest?", "Steam", "Garden", avoid=["Olive"])
    d.change("UPDATE salon_services SET is_available=true WHERE service_code='CA3'")
    d.ask("Which is the lowest priced service?", "Hand Spa", "140", avoid=["Garden", "Olive"])


def test_boolean_filter_applies_only_to_the_requested_kind(pg, client):
    d = Desk(pg, client, MIXED)
    d.ask(
        "Priority booking wala membership tier kaunsa hai?",
        "Orchid Extra",
        "priority booking",
        avoid=["Olive"],
    )
    d.ask("Olive Select members ko priority booking milta hai kya?", "no", "Olive", "priority booking")
    d.ask("Does Orchid Extra include priority booking?", "yes", "priority booking")
    d.ask("Which plans do not include priority booking?", "Olive Select", avoid=["Orchid", "Steam"])
    d.deny("Do the services include priority booking?")
    d.change("UPDATE membership_tiers SET priority_booking=null WHERE tier_code='TY1'")
    d.deny("Does Olive Select include priority booking?")
    d.deny("Which membership tiers offer priority booking?")
