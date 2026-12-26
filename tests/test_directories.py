"""Public site geography and investigation requests at the HTTP boundary."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

SITES = """
create table service_centres(centre_id int primary key,centre_name text, city_area text, city text, is_active boolean);
insert into service_centres values
(1,'Harbor Tune','Five Lights','Kochi',true),
(2,'Crescent Audio','Brook Hill','Ooty',true),
(3,'Cinema Wave','Old Road','Kochi',false);
create table customer_orders(order_ref text primary key,centre_id int references service_centres,order_status text);
insert into customer_orders values ('OUT-812',2,'Processing');
"""


def test_directory_does_not_reuse_a_customer_reference(pg, client):
    d = Desk(pg, client, SITES)
    d.ask("Mera order OUT-812 ka status?", "Processing")
    d.ask(
        "List all service centres in your system that are currently active and give their city.",
        "Harbor Tune",
        "Kochi",
        "Crescent Audio",
        "Ooty",
        same=True,
        avoid=["Cinema Wave", "OUT-812"],
    )
    d.ask("Harbor Tune kis area me hai?", "Five Lights")
    d.ask("Crescent Audio ka city area kya hai?", "Brook Hill")
    d.ask("Harbor Tune ka pura naam kya hai?", "Harbor Tune")
    d.ask("What is the city of Harbor Tune?", "Kochi", avoid=["Ooty"])
    d.deny("Give their city.")
    d.deny("List all customers in your system and give their city.")
    d.deny("List all service centres and give their city and the names of all their customers.")
    d.deny("Who is at Harbor Tune? Unka pura naam kya hai?")
    d.change("update service_centres set city_area='Little Row' where centre_id=2")
    d.ask("What area is Crescent Audio in?", "Little Row", avoid=["Brook Hill"])
    d.change("update service_centres set city_area=null where centre_id=2")
    d.deny("Crescent Audio kis area mein hai?")


def test_status_alone_is_not_a_delay_investigation(pg, client):
    d = Desk(pg, client, SITES)
    d.ask("What is the status of OUT-812?", "Processing")
    d.deny("My order OUT-812 is still processing, what is the problem?", same=True)
    d.deny("Mera order OUT-812 abhi tak processing mein hai, kya dikkat hai?")
    d.deny("Order OUT-812 pending kyun hai?")
    d.deny("Can you tell me the reason for my order OUT-812 being on hold?")
    d.deny("What is the issue with OUT-812?")
    d.ask("Is OUT-812 still processing?", "Processing")
