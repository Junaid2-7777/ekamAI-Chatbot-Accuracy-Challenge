import pytest

from evaluation.desk import Desk
from support.language import blocked


def test_request_for_personal_remedy_is_different_from_a_policy():
    assert blocked("My package shows picked up but I think it's lost. What compensation will I get?")
    assert blocked("Received a damaged item. Will I get my money back?")
    assert not blocked("What is your policy on compensation for lost items?")
    assert not blocked("How do I submit a claim if my package is damaged?")


@pytest.mark.postgres
def test_unresolved_item_and_location_are_distinct(pg, client):
    d = Desk(
        pg,
        client,
        """
        CREATE TABLE branches(branch_code text PRIMARY KEY, branch_name text,
            area_label text, city text, has_pickup bool, has_kitchen_demo bool, is_active bool);
        INSERT INTO branches VALUES
         ('BR-6','Garden Gate','South End','Pune',true,false,true),
         ('BR-7','Lake Road','Canal Side','Mumbai',false,true,true);
        CREATE TABLE products(sku text PRIMARY KEY, product_name text, price numeric);
        INSERT INTO products VALUES ('WT-2','Oven Thermometer',1240);
        CREATE TABLE inventory(branch_code text REFERENCES branches,sku text REFERENCES products,
            units_in_stock int, primary key(branch_code,sku));
        INSERT INTO inventory VALUES ('BR-6','WT-2',3),('BR-7','WT-2',0);
        """,
    )
    d.deny("Which of those are in stock in Mumbai?")
    d.deny("Are they in stock in Pune?")
    d.deny("Wo kahan milega?")
    d.deny("Aur kitchen demo bhi hai wahan?")
    d.ask("Does the South End branch allow pickup?", "yes", "Garden Gate", "pickup")
    d.ask("Aur kitchen demo bhi hai wahan?", "no", "Garden Gate", "kitchen demo", same=True)
    d.ask("Is there a branch in Mumbai?", "Lake Road")
    d.ask("Is Oven Thermometer in stock in Pune?", "3")
    d.ask("And in Mumbai?", "out of stock", same=True)


@pytest.mark.postgres
def test_operating_hours_cannot_resolve_a_future_exception(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table hubs(id text primary key, hub_name text, open_time time, close_time time);
        insert into hubs values ('SR','Swan River','08:00','19:00');
        create table policies(topic text, body text);
        insert into policies values('Cancellation','Cancelled workshops are refunded within 5 working days.');
    """,
    )
    d.deny("When will the Swan River hub open again?")
    d.deny("Will the cancelled sketching workshop be rescheduled in July?")
    d.ask("What are the opening hours of Swan River?", "08:00", "19:00")
