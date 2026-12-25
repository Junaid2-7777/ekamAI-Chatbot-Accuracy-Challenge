"""Calculate only the explicit spend condition of a public customer offer."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_tier_conditions(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table shop_rules(rule_id int primary key,topic text,rule_text text,is_active boolean);
        insert into shop_rules values
        (1,'Membership offer','Amber tier members get a 12 percent discount on orders above 750 rupees.',true),
        (2,'Loyalty discount','A 7 percent discount applies to Indigo tier customers on labour charges.',true),
        (3,'Loyalty discount','Silver members get a 9 percent discount on purchases.',false),
        (4,'Orders','Large orders must be placed three days in advance.',true);
        create table orders(order_code text primary key,total_amount int);
        insert into orders values('1050',80);
    """,
    )
    d.ask(
        "Amber tier customer hu, mera order 1050 rupees ka hai, kya discount milega?",
        "12 percent",
        "126",
        "924",
        avoid=["7 percent", "80"],
    )
    d.ask("Amber member ko discount kaise milta hai?", "12 percent", "750", avoid=["Silver", "Indigo"])
    d.ask(
        "I am an Amber member. Is there a discount for an order of ₹750?",
        "does not meet",
        "750",
        avoid=["90"],
    )
    d.ask(
        "Which discount is available for Indigo tier customers?",
        "7 percent",
        "labour",
        avoid=["12 percent", "Silver"],
    )
    d.ask(
        "Kya koi discount hai? Mera tier Silver hai",
        "No matching silver",
        "Indigo",
        "Amber",
        avoid=["9 percent"],
    )
    d.ask("My order 1050, total amount?", "80", avoid=["924"])
    d.deny("I am an Amber member. How much discount did I get on my order?")
    d.change(
        "UPDATE shop_rules SET rule_text='Amber tier members get 4% off orders of at least INR 750.' WHERE rule_id=1"
    )
    d.ask("Amber member, discount on an order for INR 750?", "30", "720", avoid=["12 percent"])
    d.change(
        "UPDATE shop_rules SET rule_text='Amber tier members get 4% off orders of at least INR 750 on weekends only.' WHERE rule_id=1"
    )
    d.ask("Discount on an order for INR 750 for an Amber member?", "weekend", avoid=["720"])
    d.change("UPDATE shop_rules SET is_active=false")
    d.deny("Is there a discount for Amber members?")


def test_complementary_clauses(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table policies(topic text, policy_text text,is_active boolean);
        insert into policies values
          ('Cancellation','Appointments can be cancelled without penalty up to 8 hours before the start.',true),
          ('Cancellation','Cancellation within 8 hours means you forfeit the advance payment.',true),
          ('Warranty','Replacement wheels have an 18 month warranty.',true),
          ('Warranty','Paintwork is covered for four weeks.',true),
          ('Warranty','Warranty excludes water damage.',true),
          ('Warranty','Warranty does not cover punctures.',false);
    """,
    )
    d.ask(
        "Cancellation pe advance payment wapas milta hai? Kya conditions hain?",
        "without penalty",
        "forfeit",
        "8 hour",
    )
    d.ask(
        "Replacement wheels ki warranty ke rules kya hain?",
        "18 month",
        "water damage",
        avoid=["Paintwork", "punctures"],
    )
    d.deny("Cancel my appointment and return the advance payment.")


def test_free_cancellation_days_and_uncertain_boundaries(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table rules(topic text, body text);
    insert into rules values ('Cancellation','Free cancellation up to 4 days before the start time.');
    """,
    )
    d.ask("What is the cancellation policy if I cancel 6 days before the start time?", "meets", "4 days")
    d.ask(
        "What is the cancellation policy if I cancel 4 days before the start time?",
        "4 days",
        avoid=["meets", "charged"],
    )
    d.ask(
        "What is the cancellation policy if I cancel 2 days before the start time?",
        "4 days",
        avoid=["meets", "charged"],
    )
