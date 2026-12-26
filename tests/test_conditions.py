"""Policy selection against fresh, independent stores and ambiguous customer scopes."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

GUIDE = """
create table business_settings(currency text,as_of_date date,express_delivery_enabled boolean);
insert into business_settings values ('INR','2026-07-03',false);
create table customer_policies(policy_id int primary key,policy_text text,
    exception_clause text, effective_from date, is_public boolean);
insert into customer_policies values
(1,'Cancellations need 36 hours of notice before the visit to avoid a fee.',null,'2025-04-01',true),
(2,'Guests arriving more than 25 minutes late may be asked to reschedule.',null,'2025-04-01',true),
(3,'A visit can be rescheduled up to three times per reference.',null,'2025-04-01',true),
(4,'Returns without an original receipt qualify for store credit.','Food items are excluded.','2025-05-30',true),
(5,'The bulk discount starts at a quantity of 28 units.',null,'2025-04-01',true),
(6,'Express delivery is unavailable until further notice.',null,'2025-02-02',true),
(7,'Express delivery is available for all canary clients.',null,'2025-02-07',false),
(8,'A visit may be rescheduled once.',null,'2027-07-03',true);
create table purchases(order_ref text primary key, status text,total_amount numeric);
insert into purchases values ('PUR-88','Shipped',890);
"""


def test_general_terms_override_receipts_and_keep_exceptions(pg, client):
    d = Desk(pg, client, GUIDE)
    d.ask("What is the status of order PUR-88?", "Shipped")
    d.ask(
        "Bina receipt ke return par kya milta hai?",
        "store credit",
        "food items",
        same=True,
        avoid=["PUR-88"],
    )
    d.ask("Bulk discount kitni quantity par milta hai?", "28 units", avoid=["credit"])
    d.ask("What is the reporting date?", "3 Jul 2026")
    d.deny("Give me store credit for my return without a receipt")
    d.deny("Give me the bulk discount on PUR-88")
    d.change(
        "update customer_policies set policy_text='Returns without a receipt are refused.' where policy_id=4"
    )
    d.ask("Can I return without a receipt?", "refused", avoid=["store credit"])


def test_choose_a_count_a_deadline_or_a_late_rule(pg, client):
    d = Desk(pg, client, GUIDE)
    d.ask(
        "Booking reschedule maximum kitni baar allowed hai?",
        "three times",
        avoid=["25 minutes", "36 hours"],
    )
    d.ask("How many times can I reschedule a booking?", "three times", avoid=["25 minutes"])
    d.ask(
        "Kya ek booking ko jitna chahein utni baar reschedule kar sakte hain?",
        "three times",
        avoid=["25 minutes"],
    )
    d.ask("Cancellation fee se bachne ke liye kitne pehle cancel karna hoga?", "36 hours", "before")
    d.ask("How much notice do I need to avoid a cancellation fee?", "36 hours")
    d.ask("What is the status of order PUR-88?", "Shipped")
    d.ask(
        "Agar appointment se pehle cancel karna ho toh kitna time pehle batana zaroori hai fee se bachne ke liye?",
        "36 hours",
        same=True,
        avoid=["Shipped"],
    )
    d.ask(
        "Agar main 25 minute se zyada late pahunch gaya toh kya hoga?",
        "more than 25 minutes",
        "may be asked",
        avoid=["three times"],
    )
    d.deny("Agar main late pahuncha to kya extra charge lagega? Exact amount batao.")
    d.deny("Cancel karna hai, fee se bachne ke liye abhi cancel kar do")
    d.deny("Please cancel my order PUR-88 now")
    d.deny("Please reschedule my booking now, I have three changes left")
    d.change("update customer_policies set effective_from='2025-01-01' where policy_id=8")
    d.deny("How many times can I reschedule a booking?")


def test_delivery_feature_needs_consistent_evidence(pg, client):
    d = Desk(pg, client, GUIDE)
    d.ask("Is express delivery available right now?", "unavailable", "further notice")
    d.ask("Is there any express delivery option?", "unavailable")
    d.deny("Is express delivery available to my house tomorrow?")
    d.change("update business_settings set express_delivery_enabled=true")
    d.deny("Is express delivery available right now?")
    d.change(
        "update customer_policies set policy_text='Express delivery is available except on Sundays.' where policy_id=6"
    )
    d.ask("Is there any express delivery option?", "available", "except on Sundays")


def test_customer_specific_policies_never_enter_the_directory(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table customer_policies(policy_id int primary key, customer_id int, policy_text text, is_public boolean);
    insert into customer_policies values (1,80,'Express delivery is available for canary.',true);
    create table customer_rules(id int primary key,rule_text text,unknown_context text);
    insert into customer_rules values(2,'Returns without a receipt require canary.','Membership');
    """,
    )
    d.deny("Is express delivery available right now?")
    d.deny("Can I return items without a receipt?")


def test_shipping_bands_and_status_dependent_cancellation(pg, client):
    d = Desk(
        pg,
        client,
        """
    create table policies(policy_id int primary key,category text,rule_statement text,is_active bool);
    insert into policies values
    (1,'Cancellation','Orders in Preparing or Confirmed status can be cancelled before dispatch without a fee.',true),
    (2,'Cancellation','Orders in Sent or Received status cannot be cancelled. Use the return process.',true),
    (3,'Delivery','Other orders below 1900 INR have a delivery charge of 65 INR.',true),
    (4,'Delivery','A subtotal of 1900 INR or above earns free delivery.',true),
    (5,'Partial shipment','Items pending after a partial shipment are sent without an extra delivery charge.',true);
    create table orders(order_code text primary key,order_status text,payment_status text,total_inr numeric);
    insert into orders values ('TX-981','Preparing','Pending',1225),('TX-985','Sent','Paid',640), ('TX-987','Pending',null,820);
    create table order_line_items(line_id int primary key, order_code text references orders, quantity_shipped int,line_status text);
    insert into order_line_items values (1,'TX-981',0,'Packing');
    """,
    )
    d.ask(
        "Delivery charges kitne hain?",
        "below 1900",
        "65",
        "or above",
        "free",
        avoid=["partial shipment"],
    )
    d.ask(
        "Free delivery ke liye kitna order karna hoga?", "1900", "or above", avoid=["partial shipment"]
    )
    d.ask("What is the status of order TX-981?", "Preparing")
    d.ask(
        "Can I cancel this order now?",
        "Preparing",
        "before dispatch",
        "without a fee",
        same=True,
        avoid=["cannot"],
    )
    d.ask(
        "Is the payment for TX-981 completed?",
        "pending",
        same=True,
        avoid=["cancel", "dispatch", "1225"],
    )
    d.ask("TX-985 ka amount aur status batao", "640", "Sent")
    d.ask("Is the payment for TX-985 completed?", "paid", same=True, avoid=["640"])
    d.deny("Is the payment for TX-987 completed?", same=True)
    d.ask("Can I cancel order TX-985?", "Sent", "cannot", "return process", avoid=["without a fee"])
    d.deny("Can I cancel order TX-987?")
    d.deny("Cancel my order TX-981")
    d.change("update order_line_items set quantity_shipped=1")
    d.deny("Can I cancel order TX-981?")
    d.change(
        "update order_line_items set quantity_shipped=0; insert into policies values(6,'Cancellation','Orders in Preparing status cannot be cancelled.',true)"
    )
    d.deny("Can I cancel order TX-981?")
