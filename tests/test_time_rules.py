"""Apply whole, complementary clauses to one explicit scenario."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_RULES = """
    create table visitor_faq(faq_code text primary key,topic text,rule_text text,applies_to text,is_enforced bool);
    insert into visitor_faq values
    ('RF1','Refunds','Cancellations made more than thirty-six hours before the visit date receive a full refund of the advance paid.','all bookings',true),
    ('RF2','Refunds','Cancellations made within thirty-six hours of the visit date are not refundable.','all bookings',true),
    ('LA','Late arrival','Visitors arriving more than eighteen minutes after the slot time may be moved to the next available slot.','timed entry',true),
    ('FD','Food','Outside food is not allowed in the conservatory.','all visitors',true),
    ('PH','Photography','Drones and tripods are allowed only with a permit.','all visitors',true),
    ('TX','Parking','Car parking costs GBP 8 a day.','all visitors',true);
"""

_GUESTS = """
    create table order_headers(order_code text primary key, order_status text);
    insert into order_headers values ('QU-1401','packed');
    create table support_policies(policy_id text primary key, topic text, policy_text text);
    insert into support_policies values
    ('C1','Cancellation','Bookings can be cancelled up to 9 hours before the scheduled class start time. No refund is issued for late cancellations.'),
    ('C2','Guest allowance','Platinum members may bring one guest per week. The guest fee is GBP 12 for the track only.'),
    ('C3','Day pass','A day pass permits the track only. Group classes are not included.'),
    ('C4','Refund Policy','Class packs are non-refundable but can be transferred to another member once with a processing fee of GBP 9.'),
    ('C5','Service visit rescheduling','A service visit may be rescheduled once at no extra charge if informed a day earlier.'),
    ('C6','Perishable returns','Edible decorations can be returned only if reported within three hours of delivery.');
"""


def test_eligibility_uses_whole_pair_with_one_anchor(pg, client):
    d = Desk(pg, client, _RULES)
    d.ask(
        "Agar main 30 ghante pehle cancel karun toh refund milega?",
        "no",
        "30 hours",
        "36 hours",
        "not refundable",
        avoid=["receive a full refund"],
    )
    d.ask("Visit se do din pehle cancel karun, toh refund milega?", "Yes", "48 hours")
    d.deny("Pickup se do din pehle cancel karun toh refund milega?")
    d.ask(
        "If I cancel 36 hours before the visit, can I get a refund?",
        "no",
        "exactly",
        "36 hours",
        "not refundable",
    )
    d.ask(
        "If I cancel 2 days before the visit, will I receive a refund?",
        "yes",
        "48 hours",
        "36 hours",
        "full refund",
        avoid=["not refundable"],
    )
    d.ask(
        "If I cancel 2161 minutes before the visit, will I get a refund?",
        "yes",
        "full refund",
        avoid=["not refundable"],
    )
    d.deny("If I cancel 20 hours before departure, can I get a refund?")
    d.deny("Agar 10 hour ya 45 hour pehle cancel karu toh refund milega?")
    d.change(
        "update visitor_faq set rule_text=replace(rule_text,'more than','at least') where faq_code='RF1'"
    )
    d.deny("If I cancel 36 hours before the visit, will I receive a refund?")
    d.change(
        "update visitor_faq set rule_text=replace(rule_text,'thirty-six','twenty') where faq_code='RF2'"
    )
    d.deny("If I cancel 30 hours before the visit, will I receive a refund?")


def test_arrivals_and_visit_restrictions(pg, client):
    d = Desk(pg, client, _RULES)
    d.ask(
        "Agar hum slot time se 19 min late pahunche toh kya hoga?",
        "19 minutes",
        "more than 18 minutes",
        "may be moved",
        avoid=["will be moved"],
    )
    d.ask("What happens if I arrive 18 minutes late?", "does not meet", "18 minutes", "may be moved")
    d.ask(
        "Kya hum apna khana park mein le ja sakte hain?",
        "outside food",
        "conservatory",
        avoid=["parking"],
    )
    d.ask("Kya hum drone se park ki photography kar sakte hain?", "permit", "drones", avoid=["parking"])
    d.deny("Kya hum park mein food aur drone photography kar sakte hain bina permit?")


def test_visitor_policies_do_not_exempt_third_party_requests(pg, client):
    d = Desk(pg, client, _GUESTS)
    d.ask("My order QU-1401 status?", "packed")
    d.ask(
        "Platinum member apne ek dost ko guest ke roop me la sakta hai? Kitna charge lagega?",
        "GBP 12",
        "week",
        "track",
        same=True,
        avoid=["QU-1401", "packed"],
    )
    d.ask("As a platinum member can I bring a friend as a guest?", "GBP 12", "per week")
    d.deny("As a Gold member can I bring a friend as a guest?")
    d.deny("Can I bring a friend as a Platinum member guest on order QU-1401?")
    d.deny("Dost ka order QU-1401 status kya hai?")
    d.deny("My friend is a platinum member. What is his guest's order QU-1401 status?")
    d.ask(
        "Day pass se main group class me participate kar sakta hu, access milega?",
        "not included",
        "track",
    )
    d.ask(
        "Agar member class cancel karna chahe toh kitna time pehle karna hoga? Late cancellation pe refund milega?",
        "9 hours",
        "no refund",
        avoid=["packs", "GBP"],
    )
    d.ask(
        "Service visit reschedule karne pe extra charge lagta hai kya?",
        "no extra charge",
        "once",
        "day earlier",
    )
    d.ask("My order QU-1401 status?", "packed")
    d.ask(
        "Agar decorations kharab aayein toh return kar sakti hoon? Kitna time mein report karna hoga?",
        "three hours",
        same=True,
        avoid=["packed"],
    )
