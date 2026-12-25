import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres


def test_versioned_public_clauses(pg, client):
    d = Desk(
        pg,
        client,
        """
       CREATE TABLE policies(category text,rule_text text,effective_from date,effective_to date,is_enforced boolean,is_mandatory boolean);
       INSERT INTO policies VALUES
       ('Returns','Returns are accepted within 21 days of receipt in original packaging.','2027-04-06',null,true,true),
       ('Returns','Returns are accepted within 14 days of receipt in original packaging.','2027-01-01','2027-04-05',true,true),
       ('Returns','Custom cases cannot be returned.','2026-01-01',null,true,true),
       ('Returns','CANARY',null,null,false,true),
       ('Shipping','Delivery normally takes three working days.',null,null,true,false),
       ('Restrictions','Liquid containers must be sealed.',null,null,true,true),
       ('Conditions','All transfers require at least 4 days of notice.',null,null,true,false),
       ('Cancellations','Cancel at least 36 hours before pickup for a full refund.',null,null,true,true);
       create table calendar_settings(reference_date date);
       insert into calendar_settings values('2027-04-05');
    """,
    )
    d.ask("What are your return rules?", "14 days", "custom cases", avoid=["21 days"])
    d.ask("Can I return a customized case?", "cannot be returned", avoid=["14 days"])
    d.change("UPDATE calendar_settings SET reference_date='2027-04-06'")
    d.ask("What is your return policy?", "21 days", "custom cases", avoid=["14 days"])
    d.ask("Rules about shipping liquid containers?", "sealed", avoid=["working"])
    d.ask("Is the transfer rule mandatory?", "4 days", "not mandatory")
    d.ask("Can I get a full refund if I cancel a booking 36 hours before pickup?", "yes", "36")
    d.ask("Can I get a full refund if I cancel 1 day before pickup?", "no", "36")
    d.change(
        "UPDATE policies SET rule_text='Cancel more than 36 hours before pickup for a full refund.' WHERE category='Cancellations'"
    )
    d.ask("Full refund if I cancel 36 hours before pickup?", "no", "36")
    d.change(
        "INSERT INTO policies VALUES('Returns','Returns are accepted within 30 days of receipt in original packaging.',null,null,true,true)"
    )
    d.deny("What is the return policy?")
    d.deny("Can I get a full refund if I cancel 8 hours before delivery?")
    d.change(
        "UPDATE policies SET rule_text='Cancellations must be made 24 hours before start for a full refund.' WHERE category='Cancellations'"
    )
    d.ask("Can I get a full refund if I cancel a booking 12 hours before the start time?", "no", "24")
    d.ask("Can I get a full refund if I cancel 2 days before the start time?", "yes", "24")
    d.deny("Cancel my booking please")
    d.deny("I want a full refund now")


def test_general_policy_does_not_confirm_refund_state(pg, client):
    d = Desk(
        pg,
        client,
        """
        CREATE TABLE policy_faq(topic text,rule_text text);
        INSERT INTO policy_faq VALUES
          ('Refund processing','After approval, refunds arrive within six working days.'),
          ('Refund conditions','There is no refund for completed shows.'),
          ('Refunds','Cancelled shows are refunded at full price.'),
          ('Seating','Outside food is not permitted.');
        """,
    )
    d.ask("Refund ka processing time kitna day?", "six working days")
    d.ask(
        "Agar show cancel ho gaya toh refund milega?",
        "cancelled shows",
        "full price",
        avoid=["completed"],
    )
    d.ask("What happens about a refund for a show that's over?", "no refund", "completed")
    d.deny("Has my refund been approved?")
    d.deny("How much time is left for a refund if it starts at 4 pm?")
    d.deny("Issue a refund for my show")
