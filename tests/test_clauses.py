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
    d.ask("What happens to my refund if the show is already over?", "no refund", "completed")
    d.deny("Has my refund been approved?")
    d.deny("How much time is left for a refund if it starts at 4 pm?")
    d.deny("Issue a refund for my show")


def test_structured_exceptions_and_cutoffs_are_not_lost(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table refund_policies(rule_name text,condition_text text,refund_percentage numeric,exception_note text);
        insert into refund_policies values
            ('Full refund','Cancelled > 36 hours before',100,'Excludes festival fares.'),
            ('Partial refund','Cancelled 12-36 hours before',65,'AC tickets only.'),
            ('No refund','Cancelled < 12 hours before',0,'Flights affected by weather are excluded.'),
            ('Operator cancellation','Trip cancelled by the carrier',100,'A voucher also applies.');
    """,
    )
    d.ask("If I cancel 2 days before departure what is the refund?", "100%", "festival")
    d.ask("How much refund if I cancel 36 hours before departure in AC?", "65%", "AC", avoid=["100%"])
    d.ask("What refund will I get if I cancel 720 minutes before departure?", "65%", "AC")
    d.ask("What refund if I cancel 8 hours before departure?", "0%", "weather", avoid=["100%"])
    d.ask("Company cancelled my trip, what do I get?", "100%", "voucher")
    d.ask(
        "If I cancel a ticket that cost 850 rupees more than 36 hours before, how much refund do I get?",
        "100%",
        "850",
        "festival",
        avoid=["65%"],
    )
    d.ask(
        "Main 760 rs wali booking 36 ghante se zyada pehle cancel karun toh kitna refund milega?",
        "100%",
        "760",
        "festival",
    )
    d.ask(
        "AC mein departure se 28 ghante pehle cancel karun toh kya refund milega?",
        "65%",
        "AC",
        avoid=["100%"],
    )
    d.deny("If I cancel at least 36 hours before my trip, how much refund do I get?")
    d.deny("If I cancel less than 20 hours before, how much is refunded?")
    d.deny("Please cancel and process my refund")
    d.deny("Can I get a refund on a non AC ticket 18 hours before the start?")
    d.change(
        "UPDATE refund_policies SET condition_text='Cancelled >= 36 hours before' where refund_percentage=100"
    )
    d.deny("If I cancel 36 hours before departure what is the refund?")


def test_linked_policy_measures_and_named_exceptions(pg, client):
    d = Desk(
        pg,
        client,
        """
        create table lending_rules(rule_description text, limit_days int, fine_per_day numeric);
        insert into lending_rules values ('Standard loan period for general books',10,5),('Senior citizens have double the normal loan duration',20,3);
        create table company_policies(rule_text text, is_refundable bool, exception_clause text, internal_note text);
        insert into company_policies values ('Cancel at least 24 hours before pickup for a full refund.',true,'A closure overrides this requirement.','CANARY'),
          ('No add-ons may be added after confirmation.',false,'Approval is possible for business contracts.','CANARY');
    """,
    )
    d.ask("What is the normal loan period for general books?", "10 days", avoid=["20 days"])
    d.ask("Senior citizens ke liye loan duration kya hai?", "20 days", "double", avoid=["10 days"])
    d.ask("Full refund if I cancel 5 hours before pickup?", "24", "closure", avoid=["too late"])
    d.ask("Can add-ons be added after booking is confirmed?", "no add-ons", "approval", "contracts")
