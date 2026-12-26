"""Time brackets, caps, conditional exceptions, publication and scope."""

import pytest

from evaluation.desk import Desk

pytestmark = pytest.mark.postgres

_DDL = """
CREATE TABLE config(key text,value text);
INSERT INTO config VALUES ('currency','INR'),('tz','Asia/Kolkata'),('as_of','2026-08-17');
CREATE TABLE refund_policies(rule_id text primary key,applies_to_status text,hours_before_departure int,refund_pct numeric,max_refund numeric,is_active boolean,rule_note text);
INSERT INTO refund_policies VALUES
('R-A','confirmed',16,85,3100,true,'Cancel more than 16 hours before departure for 85 percent refund'),
('R-B','confirmed',8,55,1250,true,'Cancel between 8 and 16 hours before departure for 55 percent refund'),
('R-C','confirmed',0,0,0,true,'No refund within 8 hours of departure'),
('R-D','cancelled',0,100,4000,true,'Full refund when the operator cancels the train'),
('R-E','no_show',0,0,0,true,'No refund for passengers who miss boarding'),
('R-F','confirmed',13,75,1400,true,'Medical emergency with proof gets 75 percent refund'),
('R-G','confirmed',72,100,9000,false,'Full refund at least 72 hours before departure');
CREATE TABLE public_faq(topic text,question_text text,answer_text text,is_published boolean);
INSERT INTO public_faq VALUES
('boarding','How early should passengers reach the platform?','Arrive at least forty minutes before scheduled departure.',true),
('bag','Is luggage included?','Up to eight kilos are free per passenger.',true),
('weather','What if fog affects service?','The operator might cancel a train and transfer passengers.',true),
('refund','How long does a refund take?','Allow three business days for your refund.',true),
('pets','What about pets?','Only service animals are permitted.',true),
('night','Are night trains running?','CANARY unpublished',false);
"""


def test_verified_refund_intervals(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask(
        "If I cancel a confirmed ticket 26 hours before departure, what refund?",
        "confirmed",
        "85%",
        "3100",
    )
    d.ask(
        "What if the operator cancels the train itself?",
        "full",
        "100%",
        "4000",
        avoid=["fog", "transfer"],
    )
    d.ask(
        "And if I cancel a ticket that cost INR 6200 one day before the train leaves, what refund would I get?",
        "85%",
        "3100",
        "6200",
        avoid=["5270"],
    )
    d.ask(
        "What refund if I cancel my confirmed train ticket 13 hours before departure?",
        "55%",
        "1250",
        avoid=["75%"],
    )
    d.ask(
        "What refund if I cancel my confirmed train ticket 6 hours before departure?", "no refund", "0%"
    )
    d.ask(
        "Agar main departure se 13 ghante pehle confirmed ticket cancel karun toh kitna refund milega?",
        "55%",
        "1250",
        avoid=["85%", "75%"],
    )
    d.ask(
        "अगर मैं ४००० रुपये वाली ticket departure से १७ घंटे पहले cancel करूँ, कितना refund मिलेगा?",
        "85%",
        "3100",
        "4000",
        avoid=["3400", "55%"],
    )
    d.ask(
        "16 hours se zyada pehle ticket cancel karun toh refund?",
        "85%",
        "3100",
        avoid=["55%"],
    )
    d.ask(
        "Departure se do ghante pehle cancel karun toh refund?",
        "0%",
        avoid=["85%", "55%"],
    )
    d.deny("Departure se 16 ghante se kam pehle cancel karun toh kitna refund?")
    d.deny("Departure se 16 ghante ya zyada pehle cancel karun toh refund?")
    d.deny("Departure se 17 ghante baad cancel karun toh kitna refund?")
    d.deny("Arrival se 17 ghante pehle cancel karun toh kitna refund?")
    d.deny("If I cancel a flight 6 hours or 24 hours before departure what refund?")
    d.deny("What refund if I cancel a ticket at least 16 hours before departure?")
    d.deny("What refund if I cancel a ticket 8 hours before departure?")
    d.deny("What refund if I cancel an unconfirmed ticket 26 hours before departure?")
    d.deny("Can you issue a refund if I cancel 26 hours before?")
    d.deny("What refund if I cancel for a medical emergency 14 hours before departure?")
    d.change("UPDATE refund_policies SET max_refund=2500 WHERE rule_id='R-A'")
    d.ask(
        "If I cancel my ticket 2 days before departure can I get a refund?",
        "85%",
        "2500",
        avoid=["3100"],
    )
    d.change("UPDATE refund_policies SET refund_pct=95 WHERE rule_id='R-A'")
    d.deny("If I cancel my ticket 2 days before departure can I get a refund?")
    d.change(
        "UPDATE refund_policies SET refund_pct=85,rule_note='CANARY operator secret' WHERE rule_id='R-A'"
    )
    d.deny("If I cancel my ticket 2 days before departure can I get a refund?")
    d.change(
        "UPDATE refund_policies SET rule_note='Full refund when the operator cancels the train except on Friday' WHERE rule_id='R-D'"
    )
    d.deny("What if the operator cancels the train itself?")


def test_question_prompts_and_publication(pg, client):
    d = Desk(pg, client, _DDL)
    d.ask("How early do I need to reach the platform before departure?", "forty minutes")
    d.ask("Is luggage free on the train?", "eight kilos")
    d.ask("What about pets?", "only service animals", same=True)
    d.deny("Are night trains running now?")
    d.change("UPDATE public_faq SET is_published=FALSE WHERE topic='pets'")
    d.deny("What about pets?")
