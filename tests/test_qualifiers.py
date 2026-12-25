"""Quantified filters must bind to the right dimension and keep both endpoints."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_SERVICES = """
 create table service_categories(category_id integer primary key,category_name text,
       base_duration_minutes int,warranty_months int,is_available boolean,price_inr integer);
 insert into service_categories values
 (1,'Filter Change',35,2,true,530),(2,'Belt Inspection',25,0,true,120),
 (3,'Wheel Balancing',45,3,true,415),(4,'Body Polish',75,5,true,920),
 (5,'Gear Replacement',85,9,true,920),(6,'Engine Care',60,5,true,960),
 (7,'Sunroof Adjustment',70,4,false,670);
 create table support_faq(topic text,rule_text text,is_active boolean);
 insert into support_faq values
 ('Warranty','All gear replacements have cover for 9 months or 8000 km, whichever comes first.',true),
 ('Warranty','Warranty excludes intentional damage.',true),('Warranty','Warranty excludes snow.',false);
 create table vehicle_models(model_id int primary key, brand text,model_name text,service_interval_km int);
 insert into vehicle_models values (1,'Sirocco','Aquila',8500),(2,'Calcite','Apex',12500);
"""


def test_boundaries_and_qualifiers(pg, client):
    d = Desk(pg, client, _SERVICES)
    d.ask("Filter Change service mein kitna time lagta hai?", "35 minute", "Filter")
    d.ask("What is the recommended service interval for Sirocco Aquila?", "8500 km", avoid=["12500"])
    d.ask("Calcite Apex ki service interval kitna km hai?", "12500 km")
    d.ask(
        "Which services have a warranty of exactly 5 months?",
        "Body",
        "Engine",
        avoid=["Belt", "Sunroof", "Gear"],
    )
    d.ask("Which services have a warranty of 0 months?", "Belt", "0 month", avoid=["Engine"])
    d.ask(
        "Kaunsi services available hain jinki warranty 3 mahine se zyada nahi hai?",
        "Filter",
        "Wheel",
        "Belt",
        avoid=["Engine", "Body", "Gear"],
    )
    d.ask(
        "List services with at least 9 months of warranty",
        "Gear",
        "8000 km",
        "first",
        avoid=["Body", "Sunroof"],
    )
    d.ask(
        "Does the Filter Change warranty cover intentional damage?",
        "2 month",
        "intentional damage",
        avoid=["Gear", "snow"],
    )
    d.ask(
        "Which services take more than 45 but less than 85 minutes?",
        "Polish",
        "Engine",
        avoid=["Gear", "Wheel", "Sunroof"],
    )
    d.ask(
        "Kaunsi services hain jinka base duration 45 minute se zyada hai aur 75 se kam?",
        "Engine",
        avoid=["Body", "Wheel", "Sunroof"],
    )
    d.ask("Which services take 25 minutes or less?", "Belt", avoid=["Filter"])
    d.ask("Which services take 20 minutes or less?", "No active")
    d.ask(
        "Which service is cheapest with at least 60 minutes duration?",
        "Body",
        "Gear",
        "920",
        avoid=["Sunroof", "Engine"],
    )
    d.ask(
        "Which services take under 70 minutes and cost below INR 450?",
        "Belt",
        "Wheel",
        "415",
        avoid=["Filter", "Engine"],
    )
    d.deny("List services with at least 2 months of lifetime international warranty")
    d.deny("Which services take under 70 minutes and cost below USD 450?")
    d.deny("Which services take under 40 minutes or longer than 65 minutes?")
    d.deny("Change service for me")
    d.deny("Please change my filter appointment")
    d.ask("Which services have at least 5 months of warranty?", "Body", "Engine", "Gear")
    d.ask("And which of those is cheapest?", "Body", "Gear", "920", avoid=["Engine", "Belt"], same=True)
    d.change("update service_categories set price_inr=740 where category_id=6")
    d.ask("What is its price?", "Engine", "740", avoid=["Gear", "Body"], same=True)
    d.ask("What is its duration?", "Engine", "60 minute", same=True)
    d.ask("Belt Inspection price?", "120", avoid=["Engine"], same=True)
    d.change("update service_categories set base_duration_minutes=70 where category_id=5")
    d.ask(
        "Which service is longest with a duration of at least 30 minutes?",
        "Body",
        "75 minute",
        avoid=["Gear"],
    )
    d.change("update service_categories set warranty_months=null where category_id=1")
    d.deny("Which services have a warranty above 3 months?")
