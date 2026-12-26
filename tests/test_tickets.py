"""Eligibility and live inclusion links on a ticket counter."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_GATE = """
    create table entrance_settings(currency_code text,business_date date);
    insert into entrance_settings values('EUR','2027-05-12');
    create table activities(activity_id text primary key, activity_title text, price_cents integer);
    insert into activities values('J78','Fishing with Nets',2700),('L90','Cloud Maze',800);
    create table ticket_products(product_id text primary key, product_name text, product_kind text,
      price_cents int, validity_days int, included_activity_id text references activities, is_active boolean);
    insert into ticket_products values
        ('X48','Adult Entry','general',1200,1,null,true),
        ('E33','Pensioner Pass','general',500,1,null,true),
        ('Y17','Plus Pass','bundle',1700,2,'J78',true),
        ('Y81','Hikers Pass','bundle',2000,4,'L90',true),
        ('E03','Historic Entry','bundle',300,1,'J78',false),
        ('X07','Team Pass','group',800,1,null,true);
    create table entry_policies(topic text, rule_text text, is_enforced boolean);
    insert into entry_policies values('Children','Children under seven years enter for free when accompanied by an adult.',true);
    create table season_passes(pass_id text primary key, visitor_id text, price_cents int,pass_name text);
    insert into season_passes values ('Z-801','TEST07',100,'CANARY');
"""


def test_compare_inclusions_before_ticket_prices(pg, client):
    d = Desk(pg, client, _GATE)
    d.ask(
        "What is the cheapest ticket that includes an activity?",
        "Plus",
        "€17",
        "Fishing",
        avoid=["Historic", "Hikers", "Pensioner"],
    )
    d.change("update ticket_products set price_cents=1450 where product_id='Y81'")
    d.ask(
        "And how long is it valid?",
        "Hikers",
        "€14.5",
        "4 day",
        "Cloud Maze",
        same=True,
        avoid=["Fishing"],
    )
    d.ask(
        "Which admission products are active without a bundled activity?",
        "Adult Entry",
        "Pensioner",
        "Team",
        avoid=["Historic", "Plus", "Hiker"],
    )
    d.ask(
        "Kaun se tickets active hain jo koi activity include nahi karti?",
        "Pensioner",
        "Adult",
        "Team",
        avoid=["Hikers", "Plus"],
    )
    d.ask("Can I buy Historic Entry now?", "inactive", "unavailable", "€3")
    d.ask("Which entry tickets are inactive?", "Historic", avoid=["Hikers", "Plus", "Team"])
    d.ask("What does the Plus Pass include?", "Fishing with Nets", "2 day")
    d.ask("What is the price of Hikers Pass?", "14.5")
    d.deny("Can I buy the Rainforest Climber ticket?")
    d.deny("Which ticket comes with an activity and free lunch?")
    d.deny("Which ticket comes with an activity and parking?")
    d.change("update ticket_products set is_active=null where product_id='Y17'")
    d.deny("What is the lowest priced ticket with an activity?")


def test_party_cost_requires_applicable_age_rule(pg, client):
    d = Desk(pg, client, _GATE)
    d.ask(
        "Cheapest entry for 4 adults and 2 children under 7 years?",
        "€48",
        "€12",
        "accompanied",
        "Adult Entry",
        avoid=["Pensioner", "Team"],
    )
    d.change("update ticket_products set price_cents=1575 where product_id='X48'")
    d.ask(
        "Agar 2 adults aur 3 children hain toh sabse sasti entry kya hogi? Children 6 saal se kam hain.",
        "€31.5",
        "€15.75",
        "adult",
    )
    d.deny("Total entry for 2 adults with 1 child under 8?")
    d.deny("Total entry for 2 adults with 1 child age 7?")
    d.deny("Total entry for 1 adult and 4 children under 7 including tax?")
    d.change("update entry_policies set is_enforced=false")
    d.deny("Cheapest entry for 4 adults and 2 kids under 7?")
    d.change("update entry_policies set is_enforced=true, rule_text=rule_text || ' Only on Sundays.'")
    d.deny("Cheapest entry for 4 adults and 2 kids under 7?")
